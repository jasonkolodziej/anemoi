"""Real RSS SSMIS microwave radiometer data (DMSP F16/F17/F18 satellites).

The ``microwave`` source registered in :mod:`anemoi.data.sources` had no
real fetch implementation at all before this -- see the wiki's Data-Sources
"Implementation status" table and GitHub #147.

**Fetched over HTTPS from data.remss.com, no account.** The files used to
come from ``ftp.remss.com`` with an RSS login (its anonymous FTP was
discontinued). That server refuses FTPS (``502 Explicit TLS authentication
not allowed``, nothing on 990 or 22; checked live 2026-12-06), so the login
could only ever cross the network in clear text. RSS serves the same tree at
``https://data.remss.com`` without a login: the same path returned the same
gzip'd bytemap, which decodes to realistic winds. The certificate and
hostname are verified, and a redirect is an error rather than followed.
Checked against the FTP listing (2026-12-06): F18's newest daily file had
the same name, size and 19:04 UTC timestamp on both servers.

**FTP is a deprecated backup**, used only when HTTPS answers 404 for a day
and ``RSS_FTP_USERNAME``/``RSS_FTP_PASSWORD`` are set (a file FTP might have
first). It tries FTPS, which RSS currently refuses, so in practice it also
needs ``RSS_FTP_ALLOW_PLAINTEXT=1``, which sends the password in clear text.
Any other HTTPS failure -- a certificate that doesn't verify, a dropped
connection -- is an error and never falls back: falling back then would let
whoever broke the connection push the fetch onto plain FTP and read the
password.

**Byte layout verified two independent ways, not guessed:** RSS's own
reference Python reader (``/ssmi/ssmi_support/python/
ssmis_daily_v7.py`` + ``bytemaps.py``, fetched and read directly), and
cross-checked against their public documentation
(https://remss.com/missions/ssmi/, "Gridded Binary Files" section) -- both
agree exactly on every scale/offset/grid value below. A gzip'd file is a
headerless ``uint8`` array shaped ``(2, 5, 720, 1440)``: (ascending/
descending pass, variable, latitude, longitude), 0.25-degree global grid,
cell (0, 0) centred at -89.875 lat / 0.125 lon. Five variables in file
order: time (fractional GMT hour), 10 m wind speed, columnar water vapor,
cloud liquid water, rain rate. Byte value ``v <= 250`` is real data
(``v * scale + offset``); ``v > 250`` is a real flag (251 = missing due to
rain, 252 = sea ice, 253 = bad observation, 254 = no observation, 255 =
land) -- this module treats all of those as missing (NaN) rather than
distinguishing land/ice from a true gap, since nothing here needs that
distinction yet; a caller that does can be built without re-deriving the
byte layout.

Confirmed live against the real 2026 hurricane season (2026-09-22): F18's
``bmaps_v08/y2026/m09/`` updates same-day, and RSS's storm-specific
``TC-winds`` product (a separate, ATCF-fix-format-derived dataset, not
implemented here -- its exact field semantics beyond the leading basin/
cyclone/time/sensor/lat/lon columns aren't documented anywhere RSS
publishes, so guessing at the wind-radii columns risked mislabelling real
data) has real live fix records for the exact storms this system already
tracks (confirmed: EP172026's real lat/lon from RSS's SMAP fix matched the
live API's own value almost exactly).
"""

from __future__ import annotations

import gzip
import http.client
import io
import logging
import os
import ssl
import urllib.request
from dataclasses import dataclass
from datetime import date
from ftplib import FTP, FTP_TLS, error_perm
from urllib.error import HTTPError, URLError

import numpy as np

log = logging.getLogger(__name__)

RSS_BASE_URL = "https://data.remss.com"
_TIMEOUT_S = 30.0

# --- deprecated FTP backup -----------------------------------------------------
_RSS_FTP_HOST = "ftp.remss.com"

#: Set to "1" to let the FTP backup fall back to plain FTP when the server
#: refuses TLS (it does, as of 2026-12-06). Plain FTP sends the RSS password
#: in clear text.
ALLOW_PLAINTEXT_ENV = "RSS_FTP_ALLOW_PLAINTEXT"

_ENV_VARS = {"username": "RSS_FTP_USERNAME", "password": "RSS_FTP_PASSWORD"}

#: A daily bytemap is ~1 MB gzip'd; anything far larger isn't one.
_MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024



def _tls_context() -> ssl.SSLContext:
    """Verifies the server certificate and hostname (``CERT_REQUIRED``,
    ``check_hostname``). Prefers certifi's current Mozilla roots when it is
    installed: data.remss.com chains to Sectigo's newer R46 root, which
    macOS's OpenSSL bundle (/etc/ssl/cert.pem) lacks even though the
    Keychain and Debian's ca-certificates have it. Without certifi the
    system store is used; either way nothing unverified is accepted."""
    try:
        import certifi  # noqa: PLC0415
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


_TLS_CONTEXT = _tls_context()

#: Real SSMIS satellites RSS currently distributes daily bytemaps for.
SSMIS_SATELLITES: tuple[str, ...] = ("f16", "f17", "f18")

#: (byte-array index, scale, offset) per variable, in the file's real
#: on-disk order.
_VARIABLES: dict[str, tuple[int, float, float]] = {
    "time_hours_gmt": (0, 0.1, 0.0),
    "wind_speed_mps": (1, 0.2, 0.0),
    "vapor_mm": (2, 0.3, 0.0),
    "cloud_mm": (3, 0.01, -0.05),
    "rain_mm_hr": (4, 0.1, 0.0),
}

_N_LAT = 720
_N_LON = 1440
_GRID_LAT = np.array([0.25 * i - 89.875 for i in range(_N_LAT)])
_GRID_LON = np.array([0.25 * i + 0.125 for i in range(_N_LON)])

#: Byte codes above this are all real flags (missing/ice/bad/land), never
#: real data -- see the module docstring for what each one means.
_MAX_VALID_BYTE = 250


class MicrowaveFetchError(RuntimeError):
    """A real fetch or decode failure for an RSS bytemap."""


class MicrowaveNotPublished(MicrowaveFetchError):
    """RSS's HTTPS server has no file for that day (404)."""


@dataclass(frozen=True, slots=True)
class RSSFtpCredentials:
    """Deprecated: only the FTP backup needs an RSS account."""

    username: str
    password: str

    @classmethod
    def from_env(cls) -> RSSFtpCredentials | None:
        """The configured credentials, or None when either is unset."""
        username = os.environ.get(_ENV_VARS["username"])
        password = os.environ.get(_ENV_VARS["password"])
        if not username or not password:
            return None
        return cls(username=username, password=password)


def _bytemap_path(satellite: str, valid_date: date) -> str:
    if satellite not in SSMIS_SATELLITES:
        raise MicrowaveFetchError(
            f"unknown SSMIS satellite {satellite!r}; expected one of {SSMIS_SATELLITES}"
        )
    return (
        f"/ssmi/{satellite}/bmaps_v08/y{valid_date:%Y}/m{valid_date:%m}/"
        f"{satellite}_{valid_date:%Y%m%d}v8.gz"
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect becomes an HTTPError instead of being followed: the URL is
    always RSS's own https host, and nothing should move it elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ARG002
        return None


_OPENER = urllib.request.build_opener(
    _NoRedirect(), urllib.request.HTTPSHandler(context=_TLS_CONTEXT)
)


def _http_get(url: str) -> bytes:
    """GET ``url`` with a verified certificate and no redirects."""
    with _OPENER.open(url, timeout=_TIMEOUT_S) as resp:
        body = resp.read(_MAX_DOWNLOAD_BYTES + 1)
    if len(body) > _MAX_DOWNLOAD_BYTES:
        raise MicrowaveFetchError(f"{url}: more than {_MAX_DOWNLOAD_BYTES} bytes")
    return body


def bytemap_url(satellite: str, valid_date: date) -> str:
    return RSS_BASE_URL + _bytemap_path(satellite, valid_date)


def _fetch_https(satellite: str, valid_date: date) -> bytes:
    url = bytemap_url(satellite, valid_date)
    try:
        return _http_get(url)
    except HTTPError as exc:
        if exc.code == 404:
            raise MicrowaveNotPublished(f"{url}: not published (yet)") from exc
        raise MicrowaveFetchError(f"{url}: HTTP {exc.code}") from exc
    except (URLError, OSError, http.client.HTTPException) as exc:
        # URLError wraps a certificate that fails verification
        # (ssl.SSLCertVerificationError): never retried without it.
        raise MicrowaveFetchError(f"{url}: fetch failed -- {exc!r}") from exc


def _connect() -> FTP:
    """Deprecated backup. An explicit-TLS (FTPS) session with a verified
    certificate and hostname; plain FTP only when the server refuses
    ``AUTH TLS`` and ``RSS_FTP_ALLOW_PLAINTEXT=1`` says that's acceptable --
    a certificate that fails verification is an error, never a reason to
    fall back."""
    ftp = FTP_TLS(_RSS_FTP_HOST, timeout=_TIMEOUT_S, context=_TLS_CONTEXT)
    try:
        ftp.auth()
    except error_perm as exc:
        ftp.close()
        if os.environ.get(ALLOW_PLAINTEXT_ENV) != "1":
            raise MicrowaveFetchError(
                f"{_RSS_FTP_HOST} refused TLS ({exc}); set {ALLOW_PLAINTEXT_ENV}=1 to "
                "accept plain FTP, which sends the password in clear text"
            ) from exc
        return FTP(_RSS_FTP_HOST, timeout=_TIMEOUT_S)  # noqa: S321 - explicit opt-in
    return ftp


def _fetch_ftp(satellite: str, valid_date: date, creds: RSSFtpCredentials) -> bytes:
    """Deprecated backup: the same file from ``ftp.remss.com``."""
    path = _bytemap_path(satellite, valid_date)
    buf = io.BytesIO()
    try:
        ftp = _connect()
        try:
            ftp.login(user=creds.username, passwd=creds.password)
            if isinstance(ftp, FTP_TLS):
                ftp.prot_p()  # encrypt the data channel too, not only the login
            ftp.retrbinary(f"RETR {path}", buf.write)
        finally:
            ftp.quit()
    except error_perm as exc:
        raise MicrowaveFetchError(
            f"{path}: FTP permission error (bad credentials or no such file) -- {exc}"
        ) from exc
    except OSError as exc:
        raise MicrowaveFetchError(f"{path}: FTP connection failed -- {exc}") from exc
    return buf.getvalue()


def fetch_ssmis_daily_bytemap(
    satellite: str, valid_date: date, credentials: RSSFtpCredentials | None = None,
) -> bytes:
    """Real gzip'd bytemap bytes for ``satellite`` on ``valid_date`` -- the
    caller decodes them with :func:`decode_ssmis_bytemap`. Kept separate
    (matching ``real_gridded``'s fetch/decode split) so a decode can be
    tested against a small real or constructed fixture without a real
    download every time. A cut-off body is caught by the decoder's exact
    byte-count check.

    HTTPS first. Only a 404 there tries the deprecated FTP backup, and only
    with RSS credentials (``credentials`` or the environment); every other
    HTTPS failure is raised as is (see the module docstring).
    """
    try:
        return _fetch_https(satellite, valid_date)
    except MicrowaveNotPublished:
        creds = credentials or RSSFtpCredentials.from_env()
        if creds is None:
            raise
        log.warning(
            "RSS %s %s: not on https://data.remss.com; trying the deprecated FTP backup",
            satellite, valid_date,
        )
        return _fetch_ftp(satellite, valid_date, creds)


@dataclass(frozen=True, slots=True)
class SSMISDaily:
    """One real day's SSMIS bytemap -- ascending and descending passes.

    Each array in ``variables`` is shape ``(2, 720, 1440)`` -- (pass, lat,
    lon), pass 0 = ascending (local AM), pass 1 = descending (local PM),
    per RSS's real file layout. NaN where the source byte was a
    missing/bad/ice/land code (see module docstring).
    """

    satellite: str
    valid_date: date
    variables: dict[str, np.ndarray]
    lat: np.ndarray
    lon: np.ndarray


def decode_ssmis_bytemap(raw_gzip_bytes: bytes, satellite: str, valid_date: date) -> SSMISDaily:
    """Decode real gzip'd SSMIS bytemap bytes into real geophysical arrays.

    Raises :class:`MicrowaveFetchError` on a malformed/truncated file
    (wrong byte count for the real ``(2, 5, 720, 1440)`` shape) rather than
    silently reshaping into something wrong.
    """
    try:
        raw = gzip.decompress(raw_gzip_bytes)
    except gzip.BadGzipFile as exc:
        raise MicrowaveFetchError(f"{satellite} {valid_date}: not a valid gzip file") from exc

    expected = 2 * len(_VARIABLES) * _N_LAT * _N_LON
    if len(raw) != expected:
        raise MicrowaveFetchError(
            f"{satellite} {valid_date}: decompressed to {len(raw)} bytes, "
            f"expected {expected} for a (2, {len(_VARIABLES)}, {_N_LAT}, {_N_LON}) bytemap"
        )
    bmap = np.frombuffer(raw, dtype=np.uint8).reshape(2, len(_VARIABLES), _N_LAT, _N_LON)

    variables: dict[str, np.ndarray] = {}
    for name, (index, scale, offset) in _VARIABLES.items():
        byte_values = bmap[:, index, :, :]
        real = byte_values.astype(np.float64) * scale + offset
        real[byte_values > _MAX_VALID_BYTE] = np.nan
        variables[name] = real

    return SSMISDaily(
        satellite=satellite, valid_date=valid_date, variables=variables,
        lat=_GRID_LAT, lon=_GRID_LON,
    )


def fetch_and_decode_ssmis_daily(
    satellite: str, valid_date: date, credentials: RSSFtpCredentials | None = None,
) -> SSMISDaily:
    """Convenience: fetch + decode in one call."""
    raw = fetch_ssmis_daily_bytemap(satellite, valid_date, credentials)
    return decode_ssmis_bytemap(raw, satellite, valid_date)
