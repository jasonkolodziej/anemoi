"""Health, model catalog, and data source registry."""

from __future__ import annotations

import importlib.util
import os

from fastapi import APIRouter, Depends

from ... import __version__ as anemoi_version
from ...data.sources import REGISTRY
from .. import __api_version__, convert, schemas
from ..deps import require_api_key

# /health stays open: the Worker and the image smoke test poll it with no
# credential. The catalog and the source registry need one, like every other
# read (the Worker makes /sources signed-in only, too).
router = APIRouter(tags=["meta"])


@router.get("/health", response_model=schemas.HealthOut)
def health() -> schemas.HealthOut:
    # Mirrors deps.state_dependency's own selection exactly, rather than
    # importing/constructing RealState just to ask "which mode is this" --
    # the env var is the single source of truth for both.
    state_mode = "real" if os.environ.get("ANEMOI_API_REAL_STATE") else "demo"
    return schemas.HealthOut(
        status="ok",
        api_version=__api_version__,
        anemoi_version=anemoi_version,
        torch_available=importlib.util.find_spec("torch") is not None,
        state_mode=state_mode,
    )


@router.get("/models", response_model=schemas.ModelCatalog, dependencies=[Depends(require_api_key)])
def models() -> schemas.ModelCatalog:
    """The six wind gods plus the neutral Fusion colour (Branding Brief §5)."""
    return convert.model_catalog()


@router.get(
    "/sources", response_model=list[schemas.SourceOut], dependencies=[Depends(require_api_key)],
)
def sources() -> list[schemas.SourceOut]:
    """The §4.1 data source registry, sorted role then key -- matches
    ``anemoi sources``. ``role`` is what a source may be used for;
    ``used_by`` is who uses it today (``data.sources.used_by``)."""
    rows = sorted(REGISTRY.values(), key=lambda src: (src.role.value, src.key))
    return [convert.source_out(r) for r in rows]
