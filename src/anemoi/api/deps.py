"""Shared FastAPI dependencies: demo/real state and the optional API key gate.

Two credentials, both compared in constant time:

* ``ANEMOI_API_KEY`` -- a static ``X-Anemoi-Api-Key`` for running the API on
  its own (local use, tests, a deployment without the Worker).
* ``ANEMOI_INTERNAL_TOKEN`` -- the shared secret the anemoi-api-real Worker
  (docker/api) sends as ``X-Anemoi-Internal-Token`` on every request it
  makes to this container. Behind the Worker, the container trusts only
  that: the Worker does the per-user auth, and nothing else can call the
  container directly even if it becomes reachable.

With neither set, every route except ``/v1/internal/*`` is open (local and
demo use). ``/v1/internal/*`` and the debug route take only the internal
token, and with the real state they refuse every call until one is set --
see docs/api.md ("Authentication and versioning").
"""

from __future__ import annotations

import hmac
import ipaddress
import os

from fastapi import Header, HTTPException, status
from starlette.requests import HTTPConnection

from .demo_state import DemoState, get_state

StateDep = DemoState


def state_dependency() -> DemoState:
    """``DemoState`` (synthetic, always available) by default; opt into
    `real_state.RealState` (real HURDAT2 storms, real trained models via
    #78/#85's real inference wiring) by setting ``ANEMOI_API_REAL_STATE``
    -- every router already depends on this dependency's return value
    only through the shared list_storms/get_storm/run_cycle/get_cycle
    surface, per `routers.storms`'s own docstring, so no route changes
    when this switches."""
    if os.environ.get("ANEMOI_API_REAL_STATE"):
        from .real_state import get_real_state

        return get_real_state()
    return get_state()


#: The header the Worker sends with ``ANEMOI_INTERNAL_TOKEN`` on every call.
INTERNAL_TOKEN_HEADER = "X-Anemoi-Internal-Token"


def _internal_token() -> str | None:
    """The configured internal token; an empty value counts as unset, since
    a Worker deployed without the secret passes ``""``."""
    return os.environ.get("ANEMOI_INTERNAL_TOKEN") or None


def _matches(given: str | None, expected: str) -> bool:
    """Constant-time comparison, so response timing says nothing about how
    much of a guessed key was right."""
    return given is not None and hmac.compare_digest(given.encode(), expected.encode())


#: Starlette's TestClient reports this as its peer: an in-process
#: transport, never a network address (a real peer is always an IP).
_IN_PROCESS_CLIENT = "testclient"


def _is_local(conn: HTTPConnection) -> bool:
    """Whether the caller is this machine. Read from the connection's own
    peer address (not a header), so a remote caller can't claim it. No
    address at all means a Unix socket, which is local by construction."""
    if conn.client is None:
        return True
    host = conn.client.host
    if host == _IN_PROCESS_CLIENT:
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return addr.is_loopback


def require_api_key(
    conn: HTTPConnection,
    x_anemoi_api_key: str | None = Header(default=None),
    x_anemoi_internal_token: str | None = Header(default=None),
) -> None:
    """Every public route: the API key or the Worker's internal token.

    With neither configured: the real state fails closed (403), like
    ``require_internal_caller``; the demo state answers only callers on
    this machine (local development), so a demo server bound to a public
    interface can't be driven -- cycle runs included -- by anyone who
    reaches it (401)."""
    expected = os.environ.get("ANEMOI_API_KEY") or None
    token = _internal_token()
    if expected is None and token is None:
        if os.environ.get("ANEMOI_API_REAL_STATE"):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "the real API needs ANEMOI_INTERNAL_TOKEN or ANEMOI_API_KEY set",
            )
        if _is_local(conn):
            return  # local development against the demo state
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "the demo API answers only this machine unless ANEMOI_API_KEY is set",
        )
    if token is not None and _matches(x_anemoi_internal_token, token):
        return
    if expected is not None and _matches(x_anemoi_api_key, expected):
        return
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing X-Anemoi-Api-Key")


def from_worker(
    x_anemoi_internal_token: str | None = Header(default=None),
) -> bool:
    """Whether the Worker's own headers (``X-Anemoi-User-Id``,
    ``X-Anemoi-Run-Source``) can be believed on this request: it carries the
    internal token. With no token configured, only the demo state believes
    them (local use); an API-key caller never can, or it could claim to be
    the scheduler or any user."""
    token = _internal_token()
    if token is None:
        return not os.environ.get("ANEMOI_API_REAL_STATE")
    return _matches(x_anemoi_internal_token, token)


def require_internal_caller(
    x_anemoi_internal_token: str | None = Header(default=None),
) -> None:
    """Operator-only routes (``/v1/internal/*``, the debug route): only the
    Worker's internal token, never an API key. Fails closed: with the real
    state and no token configured, nothing may call them. The demo state
    (local use) keeps them open when no token is set."""
    token = _internal_token()
    if token is None:
        if os.environ.get("ANEMOI_API_REAL_STATE"):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "internal routes need ANEMOI_INTERNAL_TOKEN set",
            )
        return
    if not _matches(x_anemoi_internal_token, token):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
