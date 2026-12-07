"""Storms, and running/retrieving forecast cycles against them.

Storm state here is the demo seed layer (``anemoi.api.demo_state``): synthetic
FINAL-quality tracks for display, with each ``POST .../cycles`` call minting a
fresh WORKING/ESTIMATED fix and running the real ``anemoi.inference.cycle.run_cycle``
against it. Swap ``DemoState`` for a real ingestion-backed store and every
route below is unchanged.
"""

from __future__ import annotations

import os
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import JSONResponse

from ...data.atcf import storm_basin
from ...inference.cycle import CycleError
from ...inference.scheduler import DEFAULT_ENSEMBLE_MEMBERS
from .. import convert, schemas
from ..cycle_policy import MANUAL, REQUIRE_CALLER_ENV, SCHEDULED, CycleConflict, RunRequest
from ..deps import from_worker, require_api_key, state_dependency

router = APIRouter(prefix="/storms", tags=["storms"], dependencies=[Depends(require_api_key)])


def _storm_summary(storm, verified_basins: frozenset[str]) -> schemas.StormSummary:
    last = max(storm.cycles) if storm.cycles else None
    basin = storm_basin(storm.storm_id)
    return schemas.StormSummary(
        storm_id=storm.storm_id,
        name=storm.name,
        season=storm.season,
        active=storm.active,
        latest_fix=schemas.FixOut(
            valid_time=storm.latest_fix.valid_time,
            lat=storm.latest_fix.lat,
            lon=storm.latest_fix.lon,
            max_wind_kt=storm.latest_fix.max_wind_kt,
            min_pressure_mb=storm.latest_fix.min_pressure_mb,
            quality=storm.latest_fix.quality.value,
        ),
        peak_wind_kt=storm.track.peak_wind_kt,
        last_cycle=last,
        basin=basin,
        trained_basin=basin in verified_basins,
        track_source=getattr(storm, "source", None),
    )


def _served_basins(state) -> frozenset[str]:
    """`ModelRegistry.verified_basins` -- the basins a forecast is in
    distribution for -- after the same refresh the registry routes do: a
    promotion or rollback made elsewhere shows up here within the
    registry's refresh interval, not only after a restart."""
    state.refresh_registry_if_stale()
    return state.registry.verified_basins()


@router.get("", response_model=list[schemas.StormSummary])
def list_storms(state=Depends(state_dependency)) -> list[schemas.StormSummary]:
    verified = _served_basins(state)
    return [_storm_summary(s, verified) for s in state.list_storms()]


@router.get("/{storm_id}", response_model=schemas.StormDetail)
def get_storm(storm_id: str, state=Depends(state_dependency)) -> schemas.StormDetail:
    try:
        storm = state.get_storm(storm_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    summary = _storm_summary(storm, _served_basins(state))
    return schemas.StormDetail(
        **summary.model_dump(),
        history=[
            schemas.FixOut(
                valid_time=f.valid_time,
                lat=f.lat,
                lon=f.lon,
                max_wind_kt=f.max_wind_kt,
                min_pressure_mb=f.min_pressure_mb,
                quality=f.quality.value,
            )
            for f in storm.track.fixes
        ],
        cycles=sorted(storm.cycles),
    )


@router.post(
    "/{storm_id}/cycles",
    response_model=schemas.CycleResult,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Refused by the cycle rules (`api.cycle_policy`)"}},
)
def run_cycle(
    storm_id: str,
    body: schemas.RunCycleRequest,
    state=Depends(state_dependency),
    x_anemoi_user_id: str | None = Header(default=None),
    x_anemoi_run_source: str | None = Header(default=None),
    trusted: bool = Depends(from_worker),
):
    coastline = (
        (body.coastline_lat, body.coastline_lon)
        if body.coastline_lat is not None and body.coastline_lon is not None
        else None
    )
    if not trusted:
        # Only the Worker may say who is running this or that the schedule is.
        x_anemoi_user_id = x_anemoi_run_source = None
    source = SCHEDULED if x_anemoi_run_source == SCHEDULED else MANUAL
    if source == MANUAL and x_anemoi_user_id is None and os.environ.get(REQUIRE_CALLER_ENV):
        # The Worker resolves every cycle POST to a user before forwarding it
        # and the Workflow marks its own; a request with neither got past the
        # Worker's gate somehow, and is refused here too (#212).
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "cycle runs need a signed-in caller")
    run = RunRequest(
        source=source,
        user_id=x_anemoi_user_id,
        replace=body.replace,
        overrides=_overrides(body, coastline),
    )
    try:
        output = state.run_cycle(
            storm_id,
            body.cycle,
            lat=body.lat,
            lon=body.lon,
            wind_kt=body.wind_kt,
            members=body.members,
            worst_case=body.worst_case,
            coastline=coastline,
            run=run,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except CycleConflict as exc:
        # `detail` stays a string (the console shows it as is); `code` is what
        # the cycle Workflow branches on: `exists` is done, `in_progress` is
        # retried.
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc), "code": exc.code},
        )
    except CycleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return convert.cycle_result_out(storm_id, output)


def _overrides(
    body: schemas.RunCycleRequest, coastline: tuple[float, float] | None,
) -> tuple[str, ...]:
    """Request fields that move a run off the operational inputs."""
    changed = [name for name in ("lat", "lon", "wind_kt") if getattr(body, name) is not None]
    if body.members != DEFAULT_ENSEMBLE_MEMBERS:
        changed.append("members")
    if body.worst_case:
        changed.append("worst_case")
    if coastline is not None:
        changed.append("coastline")
    return tuple(changed)


@router.get("/{storm_id}/cycles/{cycle}", response_model=schemas.CycleResult)
def get_cycle(storm_id: str, cycle: str, state=Depends(state_dependency)) -> schemas.CycleResult:
    try:
        output = state.get_cycle(storm_id, cycle)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return convert.cycle_result_out(storm_id, output)


@router.get("/{storm_id}/cycles/{cycle}/analysis", response_model=schemas.CycleAnalysis)
def get_cycle_analysis(
    storm_id: str, cycle: str, state=Depends(state_dependency),
) -> schemas.CycleAnalysis:
    """Model internals for the console's signed-in analysis page: fusion
    weights at each lead, the environment vector, every ensemble member."""
    try:
        return state.get_cycle_analysis(storm_id, cycle)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/{storm_id}/cycles/{cycle}/fields", response_model=schemas.CycleFields)
def get_cycle_fields(
    storm_id: str, cycle: str, state=Depends(state_dependency),
) -> schemas.CycleFields:
    """The storm-centred gridded fields the cycle's models read."""
    try:
        return state.get_cycle_fields(storm_id, cycle)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/{storm_id}/cycles/{cycle}/satellite", response_model=schemas.SatelliteImage)
def get_cycle_satellite(
    storm_id: str, cycle: str, channel: Literal["ir", "wv"] = "ir",
    state=Depends(state_dependency),
) -> schemas.SatelliteImage:
    """GOES infrared (``ir``, band 14) or water vapour (``wv``, band 9)
    around the cycle's fix. Imagery only: no model reads GOES yet."""
    try:
        return state.get_cycle_satellite(storm_id, cycle, channel)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
