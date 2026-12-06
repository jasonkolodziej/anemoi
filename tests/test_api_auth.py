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
    deps.require_api_key(x_anemoi_api_key="k", x_anemoi_internal_token=None)
    assert calls
