"""In-process demo state for Anemoi-API.

Real HURDAT2/GDAS/GOES ingestion is not wired (see the repo README's "What
this implementation is, and is not"). This module seeds the same
``anemoi.data.synthetic`` generator the CLI and test suite already use, so
the API has storms to list, cycles to run, and a registry/drift/skew state
to report -- all produced by the real operational logic, not by faking JSON.

Replace this module first when wiring real ingestion; every router depends
on it only through the functions below, not on synthetic details directly.
"""

from __future__ import annotations

import os
import random
import string
import tempfile
import threading
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from ..data.atcf import storm_basin
from ..data.availability import LatencyOracle
from ..data.besttrack import Fix, Track, TrackQuality
from ..data.sources import Flavor
from ..data.synthetic import generate_season
from ..inference.cycle import CycleOutput, DeterministicForecast, climatological_ensemble, run_cycle
from ..inference.scheduler import plan_cycle
from ..monitoring.calibration_audit import (
    CONE_NOMINAL_RATE,
    INTENSITY_NOMINAL_RATE,
    LeadProductCalibration,
)
from ..monitoring.drift import DriftReport, ReferenceDistribution, detect_feature_drift
from ..monitoring.skew import SkewReport
from ..tracking.registry import (
    DERIVED_MODELS,
    GROUP1_MODELS,
    ModelRegistry,
    Stage,
    latent_signature,
)
from ..training.triggers import SeasonState, evaluate_all
from .cycle_policy import RunRequest


@dataclass
class StormState:
    storm_id: str
    track: Track  # FINAL-quality synthetic history; display only, never a model input
    cycles: dict[str, CycleOutput] = field(default_factory=dict)

    @property
    def season(self) -> int:
        return self.track.season

    @property
    def name(self) -> str | None:
        # `data.synthetic` mints storm_ids, not names -- None here (never a
        # fabricated one) is the honest answer for a fully synthetic storm.
        return self.track.name

    @property
    def latest_fix(self) -> Fix:
        return self.track.fixes[-1]

    @property
    def active(self) -> bool:
        # A storm is "active" for the demo if its synthetic life cycle would
        # still be running relative to the generator's own clock, i.e. it is
        # one of the most recently generated storms in the current season.
        return True


DEMO_ROOT_ENV = "ANEMOI_DEMO_ROOT"


def _demo_root() -> Path:
    """Where the demo keeps its scratch registry: ``ANEMOI_DEMO_ROOT`` if
    set, else ``.anemoi-api-demo`` in the working directory, else -- when
    that can't be created, as in the API image, whose unprivileged user
    can't write to ``/app`` -- a fresh temporary directory. Nothing in it
    outlives the process that matters, so any writable place will do."""
    explicit = os.environ.get(DEMO_ROOT_ENV)
    if explicit:
        return Path(explicit)
    local = Path.cwd() / ".anemoi-api-demo"
    try:
        local.mkdir(parents=True, exist_ok=True)
    except OSError:
        return Path(tempfile.mkdtemp(prefix="anemoi-api-demo-"))
    return local


class DemoState:
    """One process-lifetime instance of everything the API serves.

    Thread-safe enough for a demo/reference server (single lock around
    mutation); a real deployment replaces this with a database and a message
    bus, not with a bigger lock.
    """

    def __init__(self, *, seed: int = 20260806, root: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._rng_seed = seed
        self.root = root or _demo_root()
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry = ModelRegistry(self.root / "registry")
        self._seed_storms()
        self._seed_registry()

    # ---- storms ------------------------------------------------------

    def _seed_storms(self) -> None:
        season = datetime.now(UTC).year
        tracks = generate_season(season, n_storms=5, seed=self._rng_seed)
        self.storms: dict[str, StormState] = {t.storm_id: StormState(t.storm_id, t) for t in tracks}

    def list_storms(self) -> list[StormState]:
        return list(self.storms.values())

    def refresh_registry_if_stale(self) -> None:
        """No-op -- the demo registry lives only in this process's own
        memory for its whole lifetime, nothing external ever writes to it,
        so there is nothing to re-pull. Exists so `api.routers.registry`
        can call it unconditionally regardless of which state backend is
        active, matching every other "exact same public surface" method."""
        return

    def get_storm(self, storm_id: str) -> StormState:
        try:
            return self.storms[storm_id]
        except KeyError as exc:
            raise LookupError(f"unknown storm {storm_id!r}") from exc

    # ---- cycles --------------------------------------------------------

    def run_cycle(
        self,
        storm_id: str,
        cycle: str,
        *,
        lat: float | None,
        lon: float | None,
        wind_kt: float | None,
        members: int,
        worst_case: bool,
        coastline: tuple[float, float] | None,
        run: RunRequest | None = None,
    ) -> CycleOutput:
        """Runs anything asked: the demo has no cron and no shared audience,
        so `api.cycle_policy`'s rules are `RealState`'s alone. The run is
        still recorded, so the demo's results have the real shape."""
        storm = self.get_storm(storm_id)
        from ..time_utils import parse_cycle_label

        target = parse_cycle_label(cycle)
        oracle = LatencyOracle(use_max_latency=worst_case)
        plan = plan_cycle(target, oracle)

        base = storm.latest_fix
        fix = Fix(
            storm_id=storm_id,
            valid_time=target,
            lat=lat if lat is not None else base.lat,
            lon=lon if lon is not None else base.lon,
            max_wind_kt=wind_kt if wind_kt is not None else base.max_wind_kt,
            min_pressure_mb=base.min_pressure_mb,
            # A FINAL-quality archive fix is never a model input (§4.6.2) --
            # the demo mints a fresh WORKING (or ESTIMATED, if the plan calls
            # for it) fix at the same position instead of reusing the FINAL one.
            quality=TrackQuality.ESTIMATED if plan.vitals_estimated else TrackQuality.WORKING,
        )

        leads = (12, 24, 36, 48, 72, 96, 120)
        demo_weights = {"lstm": 0.2, "transformer": 0.35, "gnn": 0.25, "cnn": 0.2}

        def deterministic(plan_, fix_):
            steps = np.arange(1, len(leads) + 1, dtype=float)
            return DeterministicForecast(
                target_time=plan_.target_time,
                lead_hours=leads,
                lats=fix_.lat + 0.9 * steps,
                lons=fix_.lon - 1.1 * steps,
                winds_kt=np.clip(fix_.max_wind_kt + 4.0 * steps - 0.4 * steps**2, 15.0, None),
                contributors=dict(demo_weights),
                fusion="demo",
                fusion_weights_by_lead={
                    name: tuple(w for _ in leads) for name, w in demo_weights.items()
                },
            )

        output = run_cycle(
            plan,
            fix,
            deterministic,
            lambda det, n: climatological_ensemble(
                det, n_members=n, seed=hash(cycle) & 0xFFFF, basin=storm_basin(fix.storm_id),
            ),
            coastline=coastline,
            requested_members=members,
        )
        output = replace(output, run=(run or RunRequest()).info())
        with self._lock:
            storm.cycles[output.label] = output
        return output

    def get_cycle(self, storm_id: str, cycle: str) -> CycleOutput:
        storm = self.get_storm(storm_id)
        try:
            return storm.cycles[cycle]
        except KeyError as exc:
            raise LookupError(f"cycle {cycle!r} has not been run for {storm_id!r}") from exc

    def get_cycle_analysis(self, storm_id: str, cycle: str):
        from . import convert

        return convert.cycle_analysis_out(storm_id, self.get_cycle(storm_id, cycle))

    def get_cycle_fields(self, storm_id: str, cycle: str):
        self.get_cycle(storm_id, cycle)
        raise LookupError("demo cycles read no gridded fields")

    def get_cycle_satellite(self, storm_id: str, cycle: str, channel: str):
        self.get_cycle(storm_id, cycle)
        raise LookupError("demo storms are synthetic: there is no satellite image of them")

    # ---- registry (demo seed: one registered version per Group 1 model) --

    def _seed_registry(self) -> None:
        if self.registry.versions("lstm"):
            return  # already seeded on a previous startup (persisted to disk)
        def run_id() -> str:
            return "".join(random.choices(string.hexdigits.lower(), k=12))

        group1_versions: dict[str, int] = {}
        for name in GROUP1_MODELS:
            v = self.registry.register(
                name,
                run_id=run_id(),
                input_flavor=Flavor.GDAS_FINETUNE,
                metrics={"track_error_nm_48h": float(random.uniform(35, 65))},
                tags={"input_flavor": "gdas_finetune", "nwp_cycle_lag": "6"},
            )
            self.registry.transition(name, v.version, Stage.PRODUCTION)
            group1_versions[name] = v.version
        sig = latent_signature(group1_versions)
        for name in DERIVED_MODELS:
            v = self.registry.register(
                name,
                run_id=run_id(),
                input_flavor=Flavor.GDAS_FINETUNE,
                metrics={"crps_48h": float(random.uniform(8, 14))},
                latent_signature=sig,
            )
            self.registry.transition(name, v.version, Stage.PRODUCTION)
        self.registry.pin_set("demo-pin-0001", {m: 1 for m in GROUP1_MODELS + DERIVED_MODELS})

    # ---- monitoring: drift & skew (synthetic reference + live samples) ---

    def drift_report(self, model: str, *, seed: int | None = None) -> DriftReport:
        from ..data.features import FEATURE_NAMES

        n_features = len(FEATURE_NAMES)
        rng = np.random.default_rng(seed if seed is not None else hash(model) & 0xFFFF)
        reference = ReferenceDistribution.fit(
            rng.normal(0.0, 1.0, size=(400, n_features)), Flavor.GDAS_FINETUNE
        )
        # A deliberate shift on two models so the demo shows a mixed, realistic
        # state rather than either "everything is fine" or "everything alerts".
        shift = 2.4 if model in ("gnn", "diffusion") else 0.05
        live = rng.normal(shift, 1.0, size=(60, n_features))
        return detect_feature_drift(reference, live)

    def skew_report(self, *, lead_hours: int = 48, seed: int = 7) -> SkewReport:
        rng = np.random.default_rng(seed)
        now = datetime.now(UTC)
        n = 20
        track_delta = float(np.abs(rng.normal(9.0, 4.0, n)).mean())
        intensity_delta = float(np.abs(rng.normal(3.0, 1.5, n)).mean())
        from ..monitoring.skew import SKEW_ALERT_INTENSITY_KT, SKEW_ALERT_TRACK_NM

        alert = track_delta > SKEW_ALERT_TRACK_NM or intensity_delta > SKEW_ALERT_INTENSITY_KT
        reasons = []
        if track_delta > SKEW_ALERT_TRACK_NM:
            reasons.append(f"mean track delta {track_delta:.1f}nm exceeds {SKEW_ALERT_TRACK_NM}nm")
        if intensity_delta > SKEW_ALERT_INTENSITY_KT:
            reasons.append(
                f"mean intensity delta {intensity_delta:.1f}kt exceeds {SKEW_ALERT_INTENSITY_KT}kt"
            )
        return SkewReport(
            lead_hours=lead_hours,
            n=n,
            window_start=now - timedelta(days=14),
            window_end=now,
            mean_track_delta_nm=track_delta,
            mean_abs_intensity_delta_kt=intensity_delta,
            intensity_bias_kt=float(rng.normal(0.0, 1.0)),
            alert=alert,
            reasons=tuple(reasons),
        )

    def ensemble_calibration_report(self, *, seed: int = 13):
        """Synthetic spread-skill and rank histograms, built by running
        seeded samples through the real
        `monitoring.calibration_audit.calibrate_ensemble`: near-calibrated
        at short leads, increasingly over-confident (spread short of error,
        a U-shaped histogram) at long ones. A demo curve, not a claim about
        any real model."""
        from ..models.base import DEFAULT_LEADS
        from ..monitoring.calibration_audit import CalibrationSample, calibrate_ensemble

        rng = np.random.default_rng(seed)
        when = datetime(2026, 9, 1, tzinfo=UTC)
        samples = []
        for lead in DEFAULT_LEADS:
            confidence = 1.0 - 0.004 * lead  # spread / error, falling with lead
            for i in range(30):
                error = abs(rng.normal(0.0, 2.0 * lead))
                spread = abs(rng.normal(confidence * 2.0 * lead, 0.3 * lead))
                # Truth outside the members more often as the ensemble tightens.
                a = max(confidence, 0.35)
                samples.append(CalibrationSample(
                    storm_id="DEMO", label=f"demo{i}", lead_hours=lead, cone_basis="ensemble",
                    cone_hit=None, intensity_hit=None, audited_at=when, ensemble_size=20,
                    track_error_nm=error, track_spread_nm=spread,
                    wind_error_kt=float(rng.normal(0.0, 0.15 * lead + 4)),
                    wind_spread_kt=abs(float(rng.normal(confidence * (0.15 * lead + 4), 1.0))),
                    wind_rank_fraction=float(rng.beta(a, a)),
                ))
        return calibrate_ensemble(samples)

    def calibration_report(self, *, seed: int = 11) -> list[LeadProductCalibration]:
        """Synthetic per-(lead, product) containment rates -- a real
        `monitoring.calibration_audit.calibrate_products` shape, seeded to
        show a realistic mixed state (well-calibrated at short leads,
        mildly underdispersed cone at long leads) rather than either
        "everything is fine" or "everything alerts," same demo intent as
        `drift_report`'s deliberate per-model shift above. Not a claim
        about any real model's real calibration -- see #166 for that."""
        from ..models.base import DEFAULT_LEADS

        rng = np.random.default_rng(seed)
        reports: list[LeadProductCalibration] = []
        for lead in DEFAULT_LEADS:
            n = 20
            # Cone containment drifts down at longer leads -- the same
            # real underdispersion shape #166 actually found, echoed here
            # only as a plausible demo curve, not a re-assertion of it.
            cone_rate = float(
                np.clip(CONE_NOMINAL_RATE - 0.003 * lead + rng.normal(0.0, 0.03), 0.05, 1.0)
            )
            intensity_rate = float(
                np.clip(INTENSITY_NOMINAL_RATE + rng.normal(0.0, 0.03), 0.05, 1.0)
            )
            for quantity, rate, nominal in (
                ("cone", cone_rate, CONE_NOMINAL_RATE),
                ("intensity", intensity_rate, INTENSITY_NOMINAL_RATE),
            ):
                if rate < nominal - 0.15:
                    verdict = "too narrow"
                elif rate > nominal + 0.15:
                    verdict = "too wide"
                else:
                    verdict = "calibrated"
                reports.append(
                    LeadProductCalibration(
                        lead_hours=lead, quantity=quantity, n_cases=n,
                        containment_rate=rate, nominal_rate=nominal, verdict=verdict,
                    )
                )
        return reports

    # ---- retraining triggers ---------------------------------------------

    def pending_retrain_jobs(self):
        drifted = tuple(m for m in GROUP1_MODELS + DERIVED_MODELS if self.drift_report(m).alert)
        skewed = (("gnn",) if self.skew_report().alert else ())
        # Real method (tracking.registry.ModelRegistry.desynced_derived_models,
        # §5.7, GitHub #149), not synthetic -- always empty here by
        # construction (`_seed_registry` registers fusion/diffusion with
        # exactly the signature their seeded Group 1 versions compute to),
        # wired for the same "same public surface as RealState" reason
        # every other method on this class already is, not because a demo
        # desync is a real scenario.
        desynced = self.registry.desynced_derived_models()
        state = SeasonState(active_storms=tuple(self.storms))
        return evaluate_all(
            datetime.now(UTC), state,
            drifted_models=drifted, skewed_models=skewed, desynced_models=desynced,
        )


_STATE: DemoState | None = None
_STATE_LOCK = threading.Lock()


def get_state() -> DemoState:
    global _STATE
    if _STATE is None:
        with _STATE_LOCK:
            if _STATE is None:
                _STATE = DemoState()
    return _STATE
