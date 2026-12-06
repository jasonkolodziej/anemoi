"""Anemoi-API application factory.

Run it with:

    uv sync --extra api
    uv run python -m anemoi.api            # http://127.0.0.1:8000
    uv run python -m anemoi.api --reload

Or directly with uvicorn: ``uvicorn anemoi.api.main:app --reload``.
"""

from __future__ import annotations

import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__ as anemoi_version
from . import __api_version__
from .docs import get_custom_redoc_html
from .routers import internal, meta, monitoring, registry, retraining, schedule, storms
from .stream import router as stream_router

_STATIC_DIR = Path(__file__).parent / "static"

TAGS_METADATA = [
    {"name": "meta", "description": "Health, the model/god catalog, and the data source registry."},
    {
        "name": "schedule",
        "description": "Cycle timing -- the HTTP equivalent of `anemoi schedule`.",
    },
    {"name": "storms", "description": "Storms, and running or retrieving forecast cycles."},
    {"name": "registry", "description": "Model versions, stages, and the active model-set pin."},
    {"name": "monitoring", "description": "Train/serve drift and skew audits."},
    {"name": "retraining", "description": "Pending retrain triggers."},
    {"name": "stream", "description": "WebSocket push of cycle completions."},
]


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Build the real state as soon as the process starts, on a background
    thread, instead of inside whichever request arrives first -- a cold
    container's first `GET /v1/storms` otherwise also paid for parsing the
    whole HURDAT2 archive. Requests that land before it finishes wait on
    `get_real_state`'s own lock, no worse than before."""
    if os.environ.get("ANEMOI_API_REAL_STATE"):
        from .real_state import get_real_state

        threading.Thread(target=get_real_state, name="real-state-warmup", daemon=True).start()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=_lifespan,
        title="Anemoi-API",
        description=(
            "Many winds. One forecast. Developer interface over the Anemoi reference "
            "implementation."
        ),
        version=__api_version__,
        openapi_tags=TAGS_METADATA,
        # The default /redoc is unstyled (fastapi.openapi.docs.get_redoc_html
        # has no theming hook at all) -- replaced below with a real
        # Anemoi-branded one (#159, api.docs.get_custom_redoc_html).
        redoc_url=None,
        # Starlette's own debug mode: an unhandled exception returns its
        # real traceback in the response body instead of a bare "Internal
        # Server Error". Off by default (never leak internals in normal
        # operation) -- opt in only to debug a deployment where the
        # container's own stdout/stderr isn't easily reachable (e.g.
        # Cloudflare Containers without SSH access configured).
        debug=bool(os.environ.get("ANEMOI_API_DEBUG")),
    )
    app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

    @app.get("/redoc", include_in_schema=False)
    def redoc_html() -> HTMLResponse:
        return get_custom_redoc_html(openapi_url=app.openapi_url, title=f"{app.title} - ReDoc")

    origins = os.environ.get("ANEMOI_API_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in origins.split(",") if o.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(LookupError)
    def _not_found(request: Request, exc: LookupError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    def _bad_request(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})

    app.include_router(meta.router, prefix="/v1")
    app.include_router(schedule.router, prefix="/v1")
    app.include_router(storms.router, prefix="/v1")
    app.include_router(registry.router, prefix="/v1")
    app.include_router(monitoring.router, prefix="/v1")
    app.include_router(retraining.router, prefix="/v1")
    app.include_router(stream_router, prefix="/v1")
    app.include_router(internal.router, prefix="/v1")

    if os.environ.get("ANEMOI_API_DEBUG"):
        # Opt-in only -- real cycle failure detail (which model, why) is
        # not secret, but there is no reason to expose it by default.
        # real_state.RealState.last_deterministic_error is always captured
        # regardless of this flag (cheap: one short string); this route
        # only controls whether it's ever served over HTTP. The container
        # log access this exists in place of has repeatedly proven hard to
        # get to on this deployment (see docker/api/README.md's "problem
        # 4"/"problem 6") -- found real, useful this way for #100.
        # Behind `require_internal_caller` too: the message names models and
        # paths, which only an operator needs.
        from fastapi import Depends

        from .deps import require_internal_caller

        @app.get(
            "/debug/last-deterministic-error",
            include_in_schema=False,
            dependencies=[Depends(require_internal_caller)],
        )
        def _debug_last_deterministic_error() -> dict:
            from .deps import state_dependency

            state = state_dependency()
            return {"error": getattr(state, "last_deterministic_error", None)}

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "product": "Anemoi-API",
            "tagline": "Many winds. One forecast.",
            "anemoi_version": anemoi_version,
            "api_version": __api_version__,
            "docs": "/docs",
        }

    return app


app = create_app()
