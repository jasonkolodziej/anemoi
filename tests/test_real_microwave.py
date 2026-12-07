"""Real RSS SSMIS microwave bytemap fetch/decode (data.real_microwave, #147).

The byte layout under test here was verified two independent ways before
writing any of this -- RSS's own reference Python reader (fetched directly
from RSS's /ssmi/ssmi_support/python/) and their public "Gridded Binary
Files" documentation (https://remss.com/missions/ssmi/) -- see the module
docstring for the full citation. The network-marked tests at the bottom hit
the real https://data.remss.com (no account) and real badly-certified hosts;
skipped unless ANEMOI_RUN_NETWORK_TESTS=1.
"""

from __future__ import annotations

import gzip
import http.server
import ssl
import threading
from datetime import date
from urllib.error import HTTPError, URLError

import numpy as np
import pytest

from anemoi.data.real_microwave import (
    SSMIS_SATELLITES,
    MicrowaveFetchError,
    MicrowaveNotPublished,
    RSSFtpCredentials,
    _bytemap_path,
    decode_ssmis_bytemap,
    fetch_and_decode_ssmis_daily,
)

_N_VARS = 5
_N_LAT = 720
_N_LON = 1440


def _make_bytemap(cell_overrides: dict[tuple[int, int, int, int], int] | None = None) -> bytes:
    """A real-shape (2, 5, 720, 1440) uint8 array, all zero except the
    given (pass, var, lat, lon) -> byte overrides, gzip'd like a real file."""
    bmap = np.zeros((2, _N_VARS, _N_LAT, _N_LON), dtype=np.uint8)
    for (pass_i, var_i, lat_i, lon_i), value in (cell_overrides or {}).items():
        bmap[pass_i, var_i, lat_i, lon_i] = value
    return gzip.compress(bmap.tobytes())


def test_bytemap_path_matches_the_real_verified_layout():
    expected = "/ssmi/f18/bmaps_v08/y2026/m09/f18_20260922v8.gz"
    assert _bytemap_path("f18", date(2026, 9, 22)) == expected


def test_bytemap_path_rejects_an_unknown_satellite():
    with pytest.raises(MicrowaveFetchError, match="unknown SSMIS satellite"):
        _bytemap_path("f99", date(2026, 9, 22))


def test_every_registered_satellite_produces_a_valid_path():
    for sat in SSMIS_SATELLITES:
        path = _bytemap_path(sat, date(2026, 1, 1))
        assert path.startswith(f"/ssmi/{sat}/bmaps_v08/")


def test_decode_applies_the_real_scale_and_offset_per_variable():
    # byte 100 at wind_speed_mps (var index 1): 100 * 0.2 + 0.0 = 20.0 m/s
    # byte 100 at cloud_mm (var index 3): 100 * 0.01 - 0.05 = 0.95 mm
    raw = _make_bytemap({
        (0, 1, 10, 20): 100,
        (0, 3, 10, 20): 100,
    })
    result = decode_ssmis_bytemap(raw, "f18", date(2026, 9, 22))
    assert result.variables["wind_speed_mps"][0, 10, 20] == pytest.approx(20.0)
    assert result.variables["cloud_mm"][0, 10, 20] == pytest.approx(0.95)


def test_decode_masks_every_byte_above_250_as_missing():
    # 251 (missing-due-to-rain), 252 (ice), 253 (bad obs), 254 (no obs),
    # 255 (land) -- all real flag values, all must decode to NaN.
    raw = _make_bytemap({
        (0, 1, 0, i): value for i, value in enumerate([251, 252, 253, 254, 255])
    })
    result = decode_ssmis_bytemap(raw, "f18", date(2026, 9, 22))
    wind = result.variables["wind_speed_mps"][0, 0, :5]
    assert np.isnan(wind).all()


def test_decode_keeps_the_zero_pass_as_ascending_and_one_as_descending():
    raw = _make_bytemap({(0, 1, 5, 5): 50, (1, 1, 5, 5): 150})
    result = decode_ssmis_bytemap(raw, "f18", date(2026, 9, 22))
    wind = result.variables["wind_speed_mps"]
    assert wind[0, 5, 5] == pytest.approx(50 * 0.2)
    assert wind[1, 5, 5] == pytest.approx(150 * 0.2)


def test_decode_grid_matches_the_real_documented_cell_centres():
    raw = _make_bytemap()
    result = decode_ssmis_bytemap(raw, "f18", date(2026, 9, 22))
    # RSS's own docs: cell (0,0) is centred at -89.875 lat, 0.125 lon.
    assert result.lat[0] == pytest.approx(-89.875)
    assert result.lon[0] == pytest.approx(0.125)
    assert result.lat[-1] == pytest.approx(89.875)
    assert result.lon[-1] == pytest.approx(359.875)


def test_decode_raises_on_a_truncated_file_instead_of_silently_reshaping():
    truncated = gzip.compress(b"\x00" * 100)
    with pytest.raises(MicrowaveFetchError, match="expected"):
        decode_ssmis_bytemap(truncated, "f18", date(2026, 9, 22))


def test_decode_raises_on_invalid_gzip():
    with pytest.raises(MicrowaveFetchError, match="gzip"):
        decode_ssmis_bytemap(b"not gzip data", "f18", date(2026, 9, 22))


# --- the HTTPS fetch -----------------------------------------------------------


def test_the_fetch_asks_rss_https_host_for_the_bytemap(monkeypatch):
    import anemoi.data.real_microwave as rm

    asked = []
    monkeypatch.setattr(rm, "_http_get", lambda url: asked.append(url) or b"x")
    assert rm.fetch_ssmis_daily_bytemap("f18", date(2026, 9, 22)) == b"x"
    assert asked == ["https://data.remss.com/ssmi/f18/bmaps_v08/y2026/m09/f18_20260922v8.gz"]


def test_tls_verifies_the_server_certificate_and_hostname():
    import anemoi.data.real_microwave as rm

    assert rm._TLS_CONTEXT.verify_mode == ssl.CERT_REQUIRED
    assert rm._TLS_CONTEXT.check_hostname is True


class _Server(http.server.BaseHTTPRequestHandler):
    status = 200
    hits: list = []

    def do_GET(self):  # noqa: N802
        self.hits.append(self.path)
        self.send_response(self.status)
        if self.status == 302:
            self.send_header("Location", "http://169.254.169.254/latest/meta-data")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def local_server(monkeypatch):
    import anemoi.data.real_microwave as rm

    _Server.hits = []
    # No RSS account here, so a 404 can't wander into the real FTP backup.
    monkeypatch.delenv("RSS_FTP_USERNAME", raising=False)
    monkeypatch.delenv("RSS_FTP_PASSWORD", raising=False)
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(rm, "RSS_BASE_URL", f"http://127.0.0.1:{srv.server_port}")
    yield rm
    srv.shutdown()


def test_a_redirect_is_refused_not_followed(local_server):
    _Server.status = 302
    with pytest.raises(MicrowaveFetchError, match="HTTP 302"):
        local_server.fetch_ssmis_daily_bytemap("f18", date(2026, 9, 22))
    assert len(_Server.hits) == 1  # the redirect target was never requested


def test_a_missing_day_says_not_published(local_server):
    _Server.status = 404
    with pytest.raises(MicrowaveFetchError, match="not published"):
        local_server.fetch_ssmis_daily_bytemap("f18", date(2026, 9, 22))


# --- network tests (real endpoints, opt-in) -------------------------------------


@pytest.mark.network
def test_fetch_and_decode_reads_a_real_recent_ssmis_file():
    from datetime import timedelta

    # Two days back: a day's file lands ~13:00-21:00 UTC the next day.
    day = date.today() - timedelta(days=2)
    result = fetch_and_decode_ssmis_daily("f18", day)
    assert result.variables["wind_speed_mps"].shape == (2, _N_LAT, _N_LON)
    valid = result.variables["wind_speed_mps"]
    valid = valid[~np.isnan(valid)]
    # Real global ocean wind speed climatology -- not exact, just physically sane.
    assert valid.size > 0
    assert 0.0 <= valid.mean() <= 20.0


@pytest.fixture
def untrusted_https_server(tmp_path, monkeypatch):
    """A local HTTPS server whose certificate no trust store has: a
    self-signed one, made with the openssl CLI."""
    import shutil
    import subprocess

    import anemoi.data.real_microwave as rm

    if shutil.which("openssl") is None:
        pytest.skip("openssl CLI not installed")
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True,
    )
    _Server.status, _Server.hits = 200, []
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Server)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(rm, "RSS_BASE_URL", f"https://localhost:{srv.server_port}")
    yield rm
    srv.shutdown()


def test_an_untrusted_certificate_is_refused(untrusted_https_server):
    """No fallback: the request fails before any HTTP is exchanged."""
    with pytest.raises(MicrowaveFetchError, match="CERTIFICATE_VERIFY_FAILED"):
        untrusted_https_server.fetch_ssmis_daily_bytemap("f18", date(2026, 9, 22))
    assert _Server.hits == []


# --- deprecated FTP backup ------------------------------------------------------


class _FakeFTP:
    """Stands in for ftplib's FTP/FTP_TLS; records what the backup did."""

    refuse_tls = False
    log: list = []
    context = None

    def __init__(self, host, timeout=None, context=None):
        self.log.append(("connect", type(self).__name__))
        type(self).context = context

    def auth(self):
        from ftplib import error_perm

        if self.refuse_tls:
            raise error_perm("502 Explicit TLS authentication not allowed")
        self.log.append(("auth",))

    def login(self, user, passwd):
        self.log.append(("login", user))

    def prot_p(self):
        self.log.append(("prot_p",))

    def retrbinary(self, cmd, callback):
        callback(b"ftp-data")

    def quit(self):
        pass

    def close(self):
        pass


class _FakeTLS(_FakeFTP):
    pass


class _FakePlain(_FakeFTP):
    pass


def _https_fails_with(exc):
    def get(url):
        raise exc

    return get


@pytest.fixture
def backup(monkeypatch):
    """HTTPS answers 404; RSS credentials set; FTP faked."""
    import anemoi.data.real_microwave as rm

    _FakeFTP.log, _FakeFTP.refuse_tls, _FakeFTP.context = [], False, None
    monkeypatch.setattr(rm, "FTP_TLS", _FakeTLS)
    monkeypatch.setattr(rm, "FTP", _FakePlain)
    monkeypatch.setattr(
        rm, "_http_get", _https_fails_with(HTTPError("u", 404, "Not Found", {}, None))
    )
    monkeypatch.setenv("RSS_FTP_USERNAME", "u")
    monkeypatch.setenv("RSS_FTP_PASSWORD", "p")
    monkeypatch.delenv(rm.ALLOW_PLAINTEXT_ENV, raising=False)
    return rm


def test_without_credentials_a_404_stays_an_error(backup, monkeypatch):
    monkeypatch.delenv("RSS_FTP_USERNAME")
    with pytest.raises(MicrowaveNotPublished):
        backup.fetch_ssmis_daily_bytemap("f17", date(2026, 9, 1))
    assert _FakeFTP.log == []


def test_a_404_tries_ftps_with_a_verified_context(backup):
    assert backup.fetch_ssmis_daily_bytemap("f17", date(2026, 9, 1)) == b"ftp-data"
    assert _FakeFTP.log == [("connect", "_FakeTLS"), ("auth",), ("login", "u"), ("prot_p",)]
    assert _FakeTLS.context.verify_mode == ssl.CERT_REQUIRED
    assert _FakeTLS.context.check_hostname is True


def test_ftps_refused_stops_before_login_unless_plaintext_is_allowed(backup, monkeypatch):
    _FakeFTP.refuse_tls = True  # what ftp.remss.com does, as of 2026-12-06
    with pytest.raises(MicrowaveFetchError, match="refused TLS"):
        backup.fetch_ssmis_daily_bytemap("f17", date(2026, 9, 1))
    assert ("login", "u") not in _FakeFTP.log  # the password was never sent

    monkeypatch.setenv(backup.ALLOW_PLAINTEXT_ENV, "1")
    _FakeFTP.log = []
    assert backup.fetch_ssmis_daily_bytemap("f17", date(2026, 9, 1)) == b"ftp-data"
    assert ("connect", "_FakePlain") in _FakeFTP.log


@pytest.mark.parametrize(
    "failure",
    [
        URLError(ssl.SSLCertVerificationError("certificate verify failed")),
        URLError(ConnectionResetError(54, "Connection reset by peer")),
        HTTPError("u", 503, "Service Unavailable", {}, None),
    ],
    ids=["bad-certificate", "connection-reset", "http-503"],
)
def test_no_other_https_failure_falls_back_to_ftp(backup, monkeypatch, failure):
    """Otherwise whoever broke the HTTPS connection could push the fetch
    onto plain FTP and read the password -- even with the opt-in set."""
    monkeypatch.setenv(backup.ALLOW_PLAINTEXT_ENV, "1")
    monkeypatch.setattr(backup, "_http_get", _https_fails_with(failure))
    with pytest.raises(MicrowaveFetchError) as info:
        backup.fetch_ssmis_daily_bytemap("f17", date(2026, 9, 1))
    assert not isinstance(info.value, MicrowaveNotPublished)
    assert _FakeFTP.log == []


def test_credentials_are_none_when_unset(monkeypatch):
    monkeypatch.delenv("RSS_FTP_USERNAME", raising=False)
    monkeypatch.delenv("RSS_FTP_PASSWORD", raising=False)
    assert RSSFtpCredentials.from_env() is None
