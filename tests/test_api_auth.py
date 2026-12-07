"""The container's two credentials (`anemoi.api.deps`): the API key and the
Worker's internal token. Both compared in constant time; `/v1/internal/*`
takes only the token and fails closed with the real state."""

from __future__ import annotations

import warnings

import pytest

pytest.importorskip("fastapi")
with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    from fastapi.testclient import TestClient

pytestmark = [pytest.mark.api, pytest.mark.filterwarnings("ignore::DeprecationWarning")]

TOKEN = "X-Anemoi-Internal-Token"
KEY = "X-Anemoi-Api-Key"


@pytest.fixture
def client(monkeypatch):
    names = ("ANEMOI_API_KEY", "ANEMOI_INTERNAL_TOKEN", "ANEMOI_API_REAL_STATE", "ANEMOI_API_DEBUG")
    for var in names:
        monkeypatch.delenv(var, raising=False)
    from anemoi.api.main import create_app

    return lambda: TestClient(create_app())


def test_with_nothing_configured_public_routes_are_open(client):
    assert client().get("/v1/storms").status_code == 200


def test_the_api_key_is_required_once_set(client, monkeypatch):
    monkeypatch.setenv("ANEMOI_API_KEY", "k")
    c = client()
    assert c.get("/v1/storms").status_code == 401
    assert c.get("/v1/storms", headers={KEY: "wrong"}).status_code == 401
    assert c.get("/v1/storms", headers={KEY: "k"}).status_code == 200


def test_behind_the_worker_only_its_token_or_the_key_gets_in(client, monkeypatch):
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "t")
    c = client()
    assert c.get("/v1/storms").status_code == 401
    assert c.get("/v1/monitoring/drift").status_code == 401
    assert c.get("/v1/retraining/triggers").status_code == 401
    assert c.get("/v1/storms", headers={TOKEN: "x"}).status_code == 401
    assert c.get("/v1/storms", headers={TOKEN: "t"}).status_code == 200
    assert c.get("/v1/monitoring/drift", headers={TOKEN: "t"}).status_code == 200


def test_an_empty_token_counts_as_unset(client, monkeypatch):
    """A Worker deployed without the secret passes ''; that must not turn
    into "the token is the empty string"."""
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "")
    assert client().get("/v1/storms", headers={TOKEN: ""}).status_code == 200


def test_internal_routes_take_only_the_token(client, monkeypatch):
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "t")
    monkeypatch.setenv("ANEMOI_API_KEY", "k")
    c = client()
    assert c.post("/v1/internal/calibration-audit").status_code == 404
    assert c.post("/v1/internal/calibration-audit", headers={KEY: "k"}).status_code == 404
    assert c.post("/v1/internal/calibration-audit", headers={TOKEN: "t"}).status_code == 200


def test_internal_routes_fail_closed_with_the_real_state(monkeypatch):
    """No token configured with the real state: nothing may call them."""
    from fastapi import HTTPException

    from anemoi.api import deps

    monkeypatch.delenv("ANEMOI_INTERNAL_TOKEN", raising=False)
    monkeypatch.setenv("ANEMOI_API_REAL_STATE", "1")
    with pytest.raises(HTTPException) as err:
        deps.require_internal_caller(x_anemoi_internal_token=None)
    assert err.value.status_code == 403
    monkeypatch.delenv("ANEMOI_API_REAL_STATE")
    deps.require_internal_caller(x_anemoi_internal_token=None)  # demo, local use


def test_comparisons_are_constant_time(monkeypatch):
    calls = []
    import hmac

    real = hmac.compare_digest
    monkeypatch.setattr(hmac, "compare_digest", lambda a, b: calls.append(1) or real(a, b))
    from anemoi.api import deps

    monkeypatch.setenv("ANEMOI_API_KEY", "k")
    monkeypatch.delenv("ANEMOI_INTERNAL_TOKEN", raising=False)
    deps.require_api_key(None, x_anemoi_api_key="k", x_anemoi_internal_token=None)
    assert calls


def test_the_real_api_fails_closed_with_no_credential_configured(client, monkeypatch):
    """Real data and neither the token nor the key set: every guarded route
    refuses, like /internal; health stays open for the smoke test."""
    monkeypatch.setenv("ANEMOI_API_REAL_STATE", "1")
    monkeypatch.setattr("anemoi.data.live_atcf.fetch_live_tracks", lambda: [])
    c = client()
    for path in ("/v1/storms", "/v1/monitoring/drift", "/v1/monitoring/calibration",
                 "/v1/retraining/triggers", "/v1/registry", "/v1/models", "/v1/sources",
                 "/v1/schedule?date=2026-09-01"):
        assert c.get(path).status_code == 403, path
    assert c.post("/v1/storms/AL012026/cycles", json={"cycle": "20260901_06Z"}).status_code == 403
    assert c.get("/v1/health").status_code == 200


def test_the_worker_headers_are_believed_only_with_its_token(monkeypatch):
    from anemoi.api.deps import from_worker

    for var in ("ANEMOI_INTERNAL_TOKEN", "ANEMOI_API_REAL_STATE"):
        monkeypatch.delenv(var, raising=False)
    assert from_worker(None) is True  # demo, nothing configured: local use
    monkeypatch.setenv("ANEMOI_API_REAL_STATE", "1")
    assert from_worker(None) is False
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "tok")
    assert from_worker("tok") is True
    assert from_worker("nope") is False
    assert from_worker(None) is False


def test_debug_mode_never_returns_a_traceback(client, monkeypatch):
    """ANEMOI_API_DEBUG used to switch on Starlette's debug mode, which sent
    any unhandled exception's traceback to whoever made the request."""
    monkeypatch.setenv("ANEMOI_API_DEBUG", "1")
    from anemoi.api.main import create_app

    app = create_app()
    assert app.debug is False

    @app.get("/v1/boom")
    def boom():
        raise RuntimeError("secret path /app/src/anemoi/x.py")

    r = TestClient(app, raise_server_exceptions=False).get("/v1/boom")
    assert r.status_code == 500
    assert "secret path" not in r.text and "Traceback" not in r.text


def test_the_catalog_sources_and_schedule_need_a_credential_once_one_is_set(client, monkeypatch):
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "tok")
    c = client()
    for path in ("/v1/models", "/v1/sources", "/v1/schedule?date=2026-09-01"):
        assert c.get(path).status_code == 401, path
        assert c.get(path, headers={TOKEN: "tok"}).status_code == 200, path
    assert c.get("/v1/health").status_code == 200  # polled with no credential


def _demo_from(address):
    from anemoi.api.main import create_app

    return TestClient(create_app(), client=(address, 40000))


@pytest.mark.parametrize("address", ["203.0.113.7", "192.168.1.20", "2001:db8::1"])
def test_the_demo_answers_only_this_machine_without_a_credential(client, monkeypatch, address):
    """A demo server bound to a public interface must not run cycles (or
    anything else) for whoever reaches it."""
    c = _demo_from(address)
    assert c.get("/v1/storms").status_code == 401
    assert c.post("/v1/storms/AL012026/cycles", json={"cycle": "20260901_06Z"}).status_code == 401
    assert c.get("/v1/health").status_code == 200
    from starlette.websockets import WebSocketDisconnect

    stream = "/v1/storms/AL012026/stream"
    with pytest.raises(WebSocketDisconnect), c.websocket_connect(stream) as ws:
        ws.receive_text()
    monkeypatch.setenv("ANEMOI_API_KEY", "k")  # a key lets a remote caller in
    assert _demo_from(address).get("/v1/storms", headers={KEY: "k"}).status_code == 200


@pytest.mark.parametrize("address", ["127.0.0.1", "127.8.9.10", "::1", "::ffff:127.0.0.1"])
def test_the_demo_stays_open_to_this_machine(client, address):
    assert _demo_from(address).get("/v1/storms").status_code == 200


def test_is_local_reads_the_peer_address_not_a_header():
    from types import SimpleNamespace

    from anemoi.api.deps import _is_local

    def conn(host):
        return SimpleNamespace(client=None if host is None else SimpleNamespace(host=host))

    assert _is_local(conn(None))  # a Unix socket
    assert _is_local(conn("testclient"))  # Starlette's in-process transport
    assert _is_local(conn("::ffff:127.0.0.1"))
    for remote in ("10.0.0.5", "0.0.0.0", "::", "localhost.evil.example", "not-an-ip"):
        assert not _is_local(conn(remote)), remote
