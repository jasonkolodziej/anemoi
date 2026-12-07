"""Forecast cycle execution.

Scope v2.1 §6.1 and §10.1. The cycle is written around its failure modes,
because a hurricane forecast that arrives late or not at all is a worse outcome
than a degraded one that arrives on time:

* diffusion crash -> Anemoi-Core deterministic plus a climatological spread ensemble
* stale NWP      -> run on t-12 with a staleness flag on the payload
* late vitals    -> extrapolated fix, flagged ``vitals=estimated``

Every degradation is recorded on :class:`CycleOutput` so downstream consumers
can see what they are being handed. Silent degradation is the failure mode that
loses trust.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from ..data import sources
from ..data.atcf import storm_basin
from ..data.besttrack import Fix, TrackQuality, assert_input_safe
from ..data.sources import Flavor
from ..geo import offset_positions
from ..time_utils import cycle_label
from .postprocess import (
    EnsembleMember,
    ForecastProducts,
    build_products,
    climatological_cone_nm,
)
from .scheduler import CyclePlan


class CycleError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class DeterministicForecast:
    """Anemoi-Core output: one track and intensity series."""

    target_time: datetime
    lead_hours: tuple[int, ...]
    lats: np.ndarray
    lons: np.ndarray
    winds_kt: np.ndarray
    #: Which models contributed, and their fusion weights.
    contributors: dict[str, float] = field(default_factory=dict)
    #: Each contributing Group 1 model's own absolute (lat, lon, wind_kt)
    #: track, shape ``(n_leads, 3)`` per entry, keyed the same as
    #: ``contributors`` -- real, not derived: `training.real_inference_cycle
    #: .build_real_deterministic_fn` already computes each model's own
    #: prediction before fusing them into the single track above; this is
    #: that same array, just no longer discarded once fusion has it.
    #: Empty for the synthetic fallback and `DemoState` (neither runs a
    #: real per-model forward pass to have one).
    per_model_tracks: dict[str, np.ndarray] = field(default_factory=dict)
    #: Why each Group 1 model that *didn't* end up in `contributors` was
    #: skipped, keyed by architecture slug (e.g. "no registered staging/
    #: production version", "no real live feature (no cache, on-demand
    #: fetch failed)"). Real, not derived: `build_real_deterministic_fn`
    #: already computes this per model to build its own error message
    #: when *every* model fails -- this is that same dict, kept even when
    #: some models succeed, instead of being discarded the moment at
    #: least one contributes. Empty for the synthetic fallback and
    #: `DemoState`.
    missing_model_reasons: dict[str, str] = field(default_factory=dict)
    #: This cycle's real `data.features.FEATURE_NAMES`-shaped environment
    #: vector (shear/SST/OHC/RH/vorticity/PI/IVT), computed once from the
    #: same storm-centred `GriddedFields` the Group 1 models used -- real
    #: drift detection's live sample (#148). `None` when no real gridded
    #: field was available this cycle (the same conditions that leave
    #: `per_model_tracks` empty). Never set for the synthetic fallback or
    #: `DemoState`.
    env_features: np.ndarray | None = None
    #: Provenance (#214). Which registered version of each contributing
    #: model produced its track, the fusion fused with it (``fusion``
    #: included when learned fusion ran), how the tracks were combined, and
    #: the gridded analysis the models read -- what a later comparison or a
    #: retrain needs to know about this forecast, and none of which was
    #: recorded before.
    model_versions: dict[str, int] = field(default_factory=dict)
    #: ``learned`` (ConsensusFusion), ``inverse_error`` (the non-learned
    #: consensus, any time fewer than all five models contribute),
    #: ``synthetic`` (no real model: linear extrapolation), ``demo``, or
    #: ``unknown`` for a forecast built outside these paths.
    fusion: str = "unknown"
    gridded_source: str | None = None
    #: Gridded models fed fields of a different forecast hour than they were
    #: trained on, with what each was trained on and fed (#215).
    input_skew: dict[str, str] = field(default_factory=dict)
    #: The weight each contributing model got at each lead, keyed like
    #: ``contributors`` (``len(lead_hours)`` values each). ``learned``
    #: fusion weights every lead separately (`ConsensusFusion.weights`);
    #: ``contributors`` is their mean. The ``inverse_error`` consensus uses
    #: one weight for every lead, so its rows are flat. Empty for the
    #: synthetic fallback and `DemoState`.
    fusion_weights_by_lead: dict[str, tuple[float, ...]] = field(default_factory=dict)

    def at(self, lead: int) -> tuple[float, float, float]:
        i = self.lead_hours.index(lead)
        return float(self.lats[i]), float(self.lons[i]), float(self.winds_kt[i])


@dataclass(frozen=True, slots=True)
class RunInfo:
    """Who asked for a cycle, and what they changed (#212).

    ``source`` is ``"scheduled"`` for the operational run the cycle
    Workflow starts at t+1:30, or ``"manual"`` for one a user started from
    the console or the API. A scheduled run is the official cycle; a
    manual one only fills a cycle nothing has run, and the next scheduled
    run of that label replaces it. ``overrides`` names every request field
    that changed the inputs away from the operational defaults (``lat``,
    ``lon``, ``wind_kt``, ``members``, ``worst_case``, ``coastline``), so a
    reader of the stored cycle -- or a retrain filtering its history --
    can tell an as-issued forecast from an experiment.
    """

    source: str
    overrides: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CycleOutput:
    plan: CyclePlan
    deterministic: DeterministicForecast
    products: ForecastProducts
    flags: tuple[str, ...]
    completed_at: datetime
    #: The real coastal reference point `landfall_probability` was computed
    #: against, echoed back so a caller can render it (e.g. a map marker)
    #: without having to remember what it sent -- `None` whenever the
    #: caller didn't supply one, the same condition that leaves `products.
    #: landfall_probability` `None` too.
    coastline: tuple[float, float] | None = None
    #: Set by the API state that ran the cycle; `None` for a cycle run
    #: outside the API (tests, replay harnesses).
    run: RunInfo | None = None
    #: Set by the API state that ran the cycle (#214): where the initial fix
    #: came from, the fix itself, basin, start time, commit and config
    #: digest. Model versions, fusion and gridded source live on
    #: ``deterministic``. `None` outside the API.
    provenance: dict | None = None
    #: The ensemble the products were built from: Anemoi-Spread's members,
    #: or the climatological fallback's when it failed (the
    #: ``spread_fallback:`` flag says which). Kept for the signed-in
    #: analysis view; the served products only summarise them.
    members: tuple[EnsembleMember, ...] = ()
    #: The storm-centred gridded fields the Group 1 models read
    #: (`data.features.GriddedFields`), set by the API state that fetched
    #: them; `None` when there were none.
    fields: object | None = None

    @property
    def label(self) -> str:
        return cycle_label(self.plan.target_time)

    @property
    def degraded(self) -> bool:
        return bool(self.flags)

    @property
    def on_time(self) -> bool:
        return self.completed_at <= self.plan.advisory_deadline

    def payload(self) -> dict:
        """JSON-shaped dissemination payload (§6.1 output dissemination)."""
        return {
            "cycle": self.label,
            "issued_at": self.completed_at.isoformat(),
            "advisory_deadline": self.plan.advisory_deadline.isoformat(),
            "nwp_cycle_lag_hours": self.plan.inputs.nwp.lag_hours,
            "vitals": "estimated" if self.plan.vitals_estimated else "observed",
            "ensemble_size": self.products.ensemble_size,
            "rapid_intensification": self.products.rapid_intensification,
            "ri_probability": round(self.products.ri_probability, 3),
            "ri_probability_lo": round(self.products.ri_probability_lo, 3),
            "ri_probability_hi": round(self.products.ri_probability_hi, 3),
            "ri_uncertain": self.products.ri_uncertain,
            "cone": [
                {
                    "lead_hours": c.lead_hours,
                    "lat": round(c.center_lat, 3),
                    "lon": round(c.center_lon, 3),
                    "radius_nm": round(c.radius_nm, 1),
                    "basis": c.basis,
                }
                for c in self.products.cone
            ],
            "flags": list(self.flags),
            "coastline_lat": self.coastline[0] if self.coastline else None,
            "coastline_lon": self.coastline[1] if self.coastline else None,
        }


DeterministicFn = Callable[[CyclePlan, Fix], DeterministicForecast]
#: The second argument is the requested member count (``CyclePlan.
#: requested_ensemble_members``) -- reduced under load shedding, so the
#: generator plugged in here is what actually makes the reduction real.
EnsembleFn = Callable[[DeterministicForecast, int], list[EnsembleMember]]


def climatological_ensemble(
    deterministic: DeterministicForecast,
    n_members: int = 20,
    seed: int = 0,
    basin: str | None = None,
) -> list[EnsembleMember]:
    """Fallback ensemble when Anemoi-Spread is unavailable (§10.1).

    Members are drawn around the deterministic track using the climatological
    cone radii, so the resulting spread is honest about being climatology rather
    than a learned distribution. It is emphatically not a substitute for the
    diffusion ensemble -- it carries no flow-dependent structure -- but it keeps
    a probabilistic product on the wire.
    """
    rng = np.random.default_rng(seed)
    climo = climatological_cone_nm(basin)
    base_lat = np.asarray(deterministic.lats, dtype=float)
    base_lon = np.asarray(deterministic.lons, dtype=float)
    members: list[EnsembleMember] = []
    for i in range(n_members):
        # Drawn lead by lead in the same order as always (distance, bearing,
        # wind), so a seed gives the same members; only the position maths
        # is done for all leads at once.
        dists, bearings, winds = [], [], []
        for k, lead in enumerate(deterministic.lead_hours):
            radius = climo.get(lead, 60.0)
            # 67th-percentile radius -> sigma via the Rayleigh quantile.
            sigma = radius / np.sqrt(-2.0 * np.log(1.0 - 0.67))
            dists.append(float(abs(rng.normal(0.0, sigma))))
            bearings.append(float(rng.uniform(0.0, 360.0)))
            winds.append(float(deterministic.winds_kt[k] + rng.normal(0.0, 8.0)))
        lats, lons = offset_positions(base_lat, base_lon, np.array(dists), np.array(bearings))
        members.append(
            EnsembleMember(
                member_id=i,
                lead_hours=deterministic.lead_hours,
                lats=lats,
                lons=lons,
                winds_kt=np.clip(np.array(winds), 0.0, None),
            )
        )
    return members


def run_cycle(
    plan: CyclePlan,
    initial_fix: Fix,
    deterministic_fn: DeterministicFn,
    ensemble_fn: EnsembleFn,
    *,
    now: datetime | None = None,
    coastline: tuple[float, float] | None = None,
    ensemble_seed: int = 0,
    requested_members: int | None = None,
    extra_flags: tuple[str, ...] = (),
) -> CycleOutput:
    """Run one forecast cycle end to end.

    Guardrails applied before any model runs:

    * the initial fix must not be FINAL-quality (§4.6.2 -- final best-track is a
      label, and in real time it does not exist yet anyway);
    * every source the plan resolved must be operational-role (§4.6).

    ``requested_members``, when given, is a caller-side cap (e.g. a real API
    request's own ``members`` field) -- real, distinct from ``plan.
    requested_ensemble_members``, which is the *scheduler's* own number
    (``DEFAULT_ENSEMBLE_MEMBERS``, reduced to ``REDUCED_ENSEMBLE_MEMBERS``
    under load shedding). The effective count is always the smaller of the
    two, applied identically whether ``ensemble_fn`` succeeds or the
    climatological fallback below takes over. Found for real: previously
    only ``ensemble_fn`` itself (via whatever ad hoc clamping a caller
    wrapped it in, e.g. real_state.py's own ``min(members, n)``) ever saw
    the caller's request -- the fallback path always used the scheduler's
    raw number, so a caller-requested member count was silently discarded
    the moment Anemoi-Spread failed and climatology substituted (the
    common case today, see #100/PINN's live-ensemble gap), even though
    the cycle's own ``flags``/``payload`` never signalled anything wrong.

    ``extra_flags`` are degradations only the caller knows about (#214):
    where the initial fix came from, a synthetic deterministic fallback, an
    untrained basin. They are recorded like the cycle's own, so they also
    mark the products degraded.
    """
    flags: list[str] = list(extra_flags)

    assert_input_safe([initial_fix])
    if initial_fix.valid_time != plan.target_time:
        raise CycleError(
            f"initial fix valid {initial_fix.valid_time:%Y-%m-%d %HZ} does not match "
            f"cycle {plan.label}"
        )
    for key in plan.inputs.available_keys():
        sources.assert_not_operational(key)

    if plan.vitals_estimated:
        flags.append("vitals=estimated")
        if initial_fix.quality is not TrackQuality.ESTIMATED:
            raise CycleError(
                "plan expects an extrapolated fix but the supplied fix is "
                f"{initial_fix.quality.value}"
            )
    if plan.inputs.nwp.degraded:
        flags.append(f"nwp_stale={plan.inputs.nwp.lag_hours}h")
    for status in plan.inputs.statuses:
        if status.unexpectedly_missing:
            flags.append(f"missing:{status.source_key}")

    # The storm's basin picks its cone's climatological radii (NHC publishes
    # its own for the Eastern and Central Pacific).
    basin = storm_basin(initial_fix.storm_id)
    deterministic = deterministic_fn(plan, initial_fix)
    effective_members = plan.requested_ensemble_members
    if requested_members is not None:
        effective_members = min(effective_members, requested_members)
    if plan.load_shed:
        flags.append(f"load_shed:members={effective_members}")

    try:
        members = ensemble_fn(deterministic, effective_members)
        if not members:
            raise CycleError("ensemble generator returned no members")
    except Exception as exc:  # noqa: BLE001 - any Anemoi-Spread failure degrades, never blocks
        flags.append(f"spread_fallback:{type(exc).__name__}")
        members = climatological_ensemble(
            deterministic, n_members=effective_members, seed=ensemble_seed, basin=basin,
        )

    products = build_products(
        members, coastline=coastline, degraded=bool(flags), basin=basin,
    )
    return CycleOutput(
        plan=plan,
        deterministic=deterministic,
        products=products,
        flags=tuple(flags),
        completed_at=now or plan.spread_ready_target,
        coastline=coastline,
        members=tuple(members),
    )


def extrapolate_fix(history: tuple[Fix, ...], target_time: datetime) -> Fix:
    """Extrapolate a fix when TC-Vitals is late (§6.2.2 degraded mode).

    Linear extrapolation of the last motion vector, with intensity held
    constant. Persistence is the right choice here: over the ~45 minutes we are
    bridging, any cleverer intensity model adds variance without adding skill.
    """
    if len(history) < 2:
        raise CycleError("need at least two prior fixes to extrapolate")
    prev, last = history[-2], history[-1]
    dt_prior = (last.valid_time - prev.valid_time).total_seconds() / 3600.0
    dt_target = (target_time - last.valid_time).total_seconds() / 3600.0
    if dt_prior <= 0 or dt_target <= 0:
        raise CycleError("fix history must precede the target time")

    scale = dt_target / dt_prior
    return Fix(
        storm_id=last.storm_id,
        valid_time=target_time,
        lat=last.lat + (last.lat - prev.lat) * scale,
        lon=last.lon + (last.lon - prev.lon) * scale,
        max_wind_kt=last.max_wind_kt,
        min_pressure_mb=last.min_pressure_mb,
        quality=TrackQuality.ESTIMATED,
    )


def fusion_weights(
    recent_errors: dict[str, float], *, floor: float = 0.02
) -> dict[str, float]:
    """Inverse-error fusion weights (§6.1 fusion layer, §10.1 divergence).

    Weights are inversely proportional to recent validation error, with a floor
    so no model is fully zeroed on a short noisy record -- mid-season there may
    be only a handful of verifying storms, and a model discarded on three cases
    is unrecoverable for the rest of the season.
    """
    if not recent_errors:
        raise CycleError("no models to weight")
    if any(v <= 0 for v in recent_errors.values()):
        raise CycleError("recent errors must be positive")
    raw = {k: 1.0 / v for k, v in recent_errors.items()}
    total = sum(raw.values())
    weights = {k: max(v / total, floor) for k, v in raw.items()}
    norm = sum(weights.values())
    return {k: v / norm for k, v in weights.items()}


def assert_operational_flavor(flavor: Flavor) -> None:
    """Inference may only use operational-flavor features (§4.6.1)."""
    if flavor is not Flavor.GDAS_FINETUNE:
        raise CycleError(
            f"inference received {flavor.value} features; production runs on "
            f"{Flavor.GDAS_FINETUNE.value} only"
        )
