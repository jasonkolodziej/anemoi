"""Real ingestion-backed state for Anemoi-API (#78/#85's real remainder).

Real storms from a real HURDAT2 archive (`data.hurdat2.parse_hurdat2_file`)
-- the most recent ``n_recent`` storms by season, since HURDAT2 is a
historical archive, not a live feed -- merged with real, currently-active
storms from `data.live_atcf.fetch_live_tracks` (NHC's real `CurrentStorms
.json` + TC-Vitals bulletins). The live merge closes the gap this
module's docstring used to describe as still-open: "can the API run a
real cycle against real trained models for a real storm," now including a
storm actually happening right now, not just the archive.

Real cycles run `training.real_inference_cycle.build_real_deterministic_fn`
/`training.real_inference_ensemble.build_real_ensemble_fn` (#78/#85)
against a real `ModelRegistry`/`CheckpointStore`, with the same synthetic
linear-extrapolation fallback `demo_state.DemoState` uses whenever the
real deterministic path can't contribute for a specific cycle
(`InferenceCycleError` -- unlike `ensemble_fn`, `run_cycle` doesn't catch
a `deterministic_fn` failure itself, so this module catches it instead,
the same "never fail a cycle over a missing/incomplete real model"
contract `run_cycle`'s own ensemble degradation already establishes).

Implements the exact same public surface `DemoState` does
(`list_storms`/`get_storm`/`run_cycle`/`get_cycle`/`registry`) --
`api.routers.storms`'s own docstring already promises "swap DemoState
for a real ingestion-backed store and every route below is unchanged."
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ..training.triggers import RetrainJob

from .. import provenance
from ..data.availability import LatencyOracle
from ..data.besttrack import Fix, Track, TrackQuality
from ..inference.cycle import (
    CycleError,
    CycleOutput,
    DeterministicForecast,
    extrapolate_fix,
    run_cycle,
)
from ..inference.scheduler import plan_cycle
from ..monitoring.calibration_audit import CalibrationSample, LeadProductCalibration
from ..monitoring.drift import DriftError, DriftReport, ReferenceDistribution, detect_feature_drift
from ..monitoring.skew import SkewMonitor, SkewReport, SkewSample
from ..time_utils import cycle_label
from ..tracking.registry import ALL_MODELS, ModelRegistry
from . import schemas
from .cycle_policy import InFlight, RunRequest, check_run
from .cycle_store import CycleHistory

#: How recently a storm's latest real fix must be to count as "active" --
#: still used for archive storms (HURDAT2 has no live signal to be exact
#: about); a live storm's own `active` is exact by construction (it's on
#: NHC's real CurrentStorms.json right now).
_ACTIVE_WINDOW = timedelta(days=14)

#: How long a fetched live-storm snapshot stays valid before the next
#: `list_storms`/`get_storm` call re-fetches -- real TC-Vitals bulletins
#: land roughly every synoptic cycle (see `data.sources.REGISTRY`'s
#: `besttrack_working` 45/90min typical/max latency), so re-fetching more
#: often than that just re-requests the same bulletin.
_LIVE_STORMS_TTL = timedelta(minutes=30)

#: How long the current season's archived storms (`data.atcf_archive`) stay
#: valid before the next storm-list request re-reads them from durable
#: storage. A storm only joins that list once it has left the live feed, and
#: the archive is written once per synoptic cycle, so hourly is plenty.
_SEASON_STORMS_TTL = timedelta(hours=1)

#: Where a storm's track comes from, served as `StormSummary.track_source`.
#: ``live``: NHC's current feed. ``season_archive``: a storm of a season
#: HURDAT2 doesn't cover yet, from its newest archived b-deck
#: (`data.atcf_archive.archived_bdeck_tracks`). ``hurdat2``: the final best
#: track.
TRACK_SOURCES = ("live", "season_archive", "hurdat2")

#: How long the registered-model registry stays valid before a real cycle
#: re-pulls it -- real promotions/registrations only ever happen once per
#: training run (hours apart) or a rare manual promotion, so this is
#: deliberately less aggressive than `_LIVE_STORMS_TTL`.
_REGISTRY_TTL = timedelta(minutes=15)

#: How long the real skew-sample corpus (#148) stays valid before a
#: process re-pulls it from durable storage -- new real samples land at
#: most as often as `anemoi skew-audit` is run (an offline, infrequent
#: batch job, not a per-cycle thing), so this is deliberately less
#: aggressive than `_REGISTRY_TTL`.
_SKEW_SAMPLES_TTL = timedelta(hours=6)

#: How long the real calibration-sample corpus (#166's live-monitoring
#: follow-up) stays valid before a process re-pulls it from durable
#: storage. New real samples land whenever `run_calibration_audit` (called
#: by the Worker after each synoptic cycle's runs) finds a newly-due lead --
#: more often than skew's offline audit, but still far less often than every
#: request, so this sits between the two.
_CALIBRATION_SAMPLES_TTL = timedelta(hours=1)

#: Real forecast lead times every real deterministic_fn/ensemble_fn this
#: module builds shares -- matches models.base.DEFAULT_LEADS.
_LEAD_HOURS = (12, 24, 36, 48, 72, 96, 120)


@dataclass
class RealStormState:
    storm_id: str
    #: FINAL-quality archive history for an archive storm, or a single
    #: WORKING-quality live track for a currently-active one (never mixed
    #: -- Track.__post_init__ forbids it; a storm gets one or the other,
    #: never both, since HURDAT2's archive and live storm-ids don't
    #: overlap in practice today).
    track: Track
    cycles: CycleHistory = field(default_factory=CycleHistory)
    #: One of `TRACK_SOURCES`.
    source: str = "hurdat2"

    @property
    def season(self) -> int:
        return self.track.season

    @property
    def name(self) -> str | None:
        return self.track.name

    @property
    def latest_fix(self) -> Fix:
        return self.track.fixes[-1]

    @property
    def active(self) -> bool:
        # A season-archive storm is listed only because it has left NHC's
        # current feed, so it has ended however recent its last fix is. The
        # cycle Workflow runs every active storm, so this must not say yes.
        if self.source == "season_archive":
            return False
        return (datetime.now(UTC) - self.latest_fix.valid_time) < _ACTIVE_WINDOW


def _synthetic_fallback_deterministic(plan, fix) -> DeterministicForecast:
    """The same linear-extrapolation fallback `demo_state.DemoState` uses
    -- not a stopgap invented for this module, the pre-existing "no real
    model available" answer, reused rather than duplicated."""
    steps = np.arange(1, len(_LEAD_HOURS) + 1, dtype=float)
    return DeterministicForecast(
        target_time=plan.target_time, lead_hours=_LEAD_HOURS,
        lats=fix.lat + 0.9 * steps, lons=fix.lon - 1.1 * steps,
        winds_kt=np.clip(fix.max_wind_kt + 4.0 * steps - 0.4 * steps**2, 15.0, None),
        contributors={},
        fusion="synthetic",
    )


#: Where a cycle's initial fix came from (#214), recorded in its provenance.
#: Before, every cycle used the storm's *latest* fix relabelled as the
#: target time -- for a past label, a position from days later -- and
#: reported `vitals: observed` whatever happened.
FIX_SOURCES = ("tcvitals", "archived_bdeck", "final_best_track", "extrapolated", "persisted")


def initial_fix(
    track: Track,
    target: datetime,
    *,
    lat: float | None = None,
    lon: float | None = None,
    wind_kt: float | None = None,
    withhold_vitals: bool = False,
    working_source: str = "tcvitals",
) -> tuple[Fix, str]:
    """The cycle's initial fix, and where it came from.

    * The storm's own fix at ``target``, as a WORKING fix (a live storm's
      TC-Vitals, or -- for an archive storm -- its final best-track fix,
      which is a label standing in for vitals nobody kept).
    * Otherwise the last motion vector extrapolated to ``target``
      (`inference.cycle.extrapolate_fix`, §6.2.2), ESTIMATED.
    * Otherwise, with fewer than two earlier fixes, the latest earlier fix
      held at its position, ESTIMATED.

    ``withhold_vitals`` (the API's ``worst_case``) skips the first, as if
    TC-Vitals hadn't landed. ``lat``/``lon``/``wind_kt`` override the
    result (recorded on the run as overrides). ``working_source`` names
    where a WORKING fix at ``target`` came from: ``tcvitals`` for a live
    storm, ``archived_bdeck`` for a season-archive storm, whose working
    b-deck may carry NHC's later corrections.
    """
    prior = tuple(f for f in track.fixes if f.valid_time <= target)
    if not prior:
        raise CycleError(f"{track.storm_id} has no fix at or before {target:%Y-%m-%d %HZ}")
    at = prior[-1] if prior[-1].valid_time == target and not withhold_vitals else None
    if at is not None:
        base, quality = at, TrackQuality.WORKING
        source = "final_best_track" if at.quality is TrackQuality.FINAL else working_source
    else:
        history = tuple(f for f in prior if f.valid_time < target)
        if len(history) >= 2:
            base, source = extrapolate_fix(history, target), "extrapolated"
        else:
            base, source = history[-1] if history else prior[-1], "persisted"
        quality = TrackQuality.ESTIMATED
    return Fix(
        storm_id=track.storm_id,
        valid_time=target,
        lat=lat if lat is not None else base.lat,
        lon=lon if lon is not None else base.lon,
        max_wind_kt=wind_kt if wind_kt is not None else base.max_wind_kt,
        min_pressure_mb=base.min_pressure_mb,
        quality=quality,
    ), source


class RealState:
    """One process-lifetime instance of the real, non-demo API state.

    Opt-in (`deps.state_dependency` selects this over `DemoState` only
    when ``ANEMOI_API_REAL_STATE`` is set) -- `DemoState` stays the
    default, unchanged, always-available path.
    """

    def __init__(
        self,
        *,
        hurdat2_path: str | Path | None = None,
        registry_root: str | Path | None = None,
        checkpoint_store=None,
        cache_dir: str | Path | None = None,
        n_recent: int = 5,
    ) -> None:
        from ..data.hurdat2 import parse_hurdat2_file

        hurdat2_path = hurdat2_path or os.environ.get("HURDAT2_PATH")
        if not hurdat2_path:
            raise RuntimeError(
                "RealState needs a real HURDAT2 archive -- set HURDAT2_PATH "
                "or pass hurdat2_path explicitly"
            )
        tracks = parse_hurdat2_file(hurdat2_path)
        # By when each storm ended, not by its place in the file: the
        # archive can hold several basins one after the other
        # (`data.hurdat2_source`), and the last rows of the file are then
        # one basin's storms, not the newest.
        recent = sorted(tracks, key=lambda t: (t.season, t.fixes[-1].valid_time))[-n_recent:]
        #: The newest season the archive covers. NHC publishes a season's
        #: final best track the next spring, so later seasons are listed from
        #: the ATCF archive instead (`_refresh_season_storms`).
        self._hurdat2_last_season = max((t.season for t in tracks), default=0)
        self._hurdat2_ids = frozenset(t.storm_id for t in tracks)
        #: Stored cycle labels by storm (#175), listed from durable storage
        #: once per process (`_ensure_cycle_index`); None until that works.
        self._cycle_index: dict[str, set[str]] | None = None
        self.storms: dict[str, RealStormState] = {
            t.storm_id: self._new_storm_state(t) for t in recent
        }
        #: Live storms, fetched lazily/re-fetched on TTL expiry rather than
        #: once here at construction -- this process/container instance
        #: can stay warm for hours (Cloudflare Containers run this as a
        #: long-lived singleton; a redeploy doesn't restart it), so a
        #: fetch-once-at-init snapshot would go stale for the rest of that
        #: lifetime. Kept separate from `self.storms` (not merged into it)
        #: so a live fetch failure can never evict an already-known live
        #: storm or disturb the archive storms.
        self._live_storms: dict[str, RealStormState] = {}
        self._live_storms_fetched_at: datetime | None = None
        #: Single-flight guard for `_refresh_live_storms`: the console fires
        #: several requests at once, and without this each one that arrived
        #: while the first fetch was in flight re-fetched NHC too.
        self._live_refresh_lock = threading.Lock()
        #: Storms of seasons newer than the archive that have left the live
        #: feed, from `data.atcf_archive` in durable storage. Without these a
        #: storm vanished from the site the moment NHC dropped it, until its
        #: season reached HURDAT2 the next spring.
        self._season_storms: dict[str, RealStormState] = {}
        self._season_storms_fetched_at: datetime | None = None
        self._season_refresh_lock = threading.Lock()

        registry_root = registry_root or os.environ.get(
            "REGISTRY_ROOT", str(Path.home() / ".anemoi" / "registry"),
        )
        self.registry = ModelRegistry(registry_root)
        #: Re-pulled on a TTL from run_cycle (below), not just once here --
        #: this registry was built with no checkpoint_store (construction
        #: must not need S3 credentials just to serve GET /storms), so its
        #: one-time `_load` only ever reads whatever `anemoi registry-pull`
        #: wrote to local disk at container cold-start (docker/api
        #: Dockerfile's CMD). Without a periodic reload, a long-lived warm
        #: container (same singleton-instance behaviour as the live-storms
        #: staleness above) would never see a training run's new
        #: registrations/promotions until its next cold start.
        self._registry_fetched_at: datetime | None = None

        #: Built lazily (`_checkpoint_store` property) -- listing/reading
        #: real storms needs no S3 credentials at all, only running a real
        #: cycle does, and real deployments shouldn't have to configure
        #: R2/S3 just to serve GET /storms.
        self._checkpoint_store_override = checkpoint_store
        self._checkpoint_store_cache = None
        self._cache_dir = cache_dir or os.environ.get(
            "GDAS_CACHE_DIR", str(Path.home() / "gdas_cache"),
        )
        self._lock = threading.Lock()
        #: GOES images fetched this process, by (storm, cycle, channel).
        self._satellite_images: dict[tuple[str, str, str], schemas.SatelliteImage] = {}
        #: One run per (storm, label) at a time (#212, `api.cycle_policy`).
        self._in_flight = InFlight()
        #: Why the most recent real deterministic_fn attempt degraded to
        #: the synthetic fallback, if it did -- InferenceCycleError's own
        #: message already carries a real per-model breakdown (#100), this
        #: just keeps the latest one around to inspect without needing
        #: container log access, which has repeatedly proven hard to get to
        #: on this deployment. Cheap to always capture (a short string);
        #: /debug/last-deterministic-error (main.py) only *exposes* it, and
        #: only when ANEMOI_API_DEBUG is set.
        self.last_deterministic_error: str | None = None

        #: Real drift-detection state (#148) -- a rolling in-memory window
        #: of this process's own real `env_features` (shared across models:
        #: `data.features.compute_environment_features` is model-agnostic,
        #: computed once per cycle regardless of which Group 1 models
        #: contributed). Saved to durable storage after each cycle and
        #: restored on first use (`_ensure_drift_restored`, #175) -- the
        #: container restarts on every deploy and sleeps when idle (#172),
        #: so an in-memory-only window rarely reached `detect_feature_drift`'s
        #: 30-sample minimum. Capped so it can't grow unbounded.
        self._live_env_features: list[np.ndarray] = []
        self._live_env_features_max = 500
        #: Which models have contributed to at least one real cycle this
        #: process's lifetime -- `drift_report(model)` for a model that
        #: never has is an honest n_live=0, not the shared assessment.
        self._models_ever_contributed: set[str] = set()
        #: Whether the durable drift window has been merged in yet. Until it
        #: has, nothing is written back, so a failed restore can never
        #: overwrite the stored history with just this process's samples.
        self._drift_restored = False
        #: Lazy, loaded at most once per process (not TTL-refreshed like
        #: the registry -- a reference is fit rarely, offline, by
        #: `anemoi drift-reference-fit`, not something that changes
        #: mid-process the way registrations/promotions do).
        self._drift_reference: ReferenceDistribution | None = None
        self._drift_reference_load_attempted = False

        #: Real skew-audit state (#148's remaining half). Unlike the drift
        #: reference (fit rarely, offline, loaded once per process), new
        #: real `SkewSample`s land continuously as `anemoi skew-audit` runs
        #: -- likely on a schedule, likely from a different machine -- so
        #: this is refreshed on a TTL rather than loaded once at cold
        #: start; see `_get_skew_samples`.
        self._skew_samples: list[SkewSample] | None = None
        self._skew_samples_fetched_at: datetime | None = None

        #: Real calibration-audit state (#166's live-monitoring follow-up).
        #: Mirrors the skew corpus's own lazy, TTL-refreshed load -- new
        #: real samples land continuously (every `_audit_calibration_due`
        #: pass that finds a newly-due lead), not once at cold start.
        self._calibration_samples: list[CalibrationSample] | None = None
        self._calibration_samples_fetched_at: datetime | None = None

    @property
    def _checkpoint_store(self):
        if self._checkpoint_store_override is not None:
            return self._checkpoint_store_override
        if self._checkpoint_store_cache is None:
            from ..tracking.checkpoint_store import CheckpointStore, S3Config

            self._checkpoint_store_cache = CheckpointStore(S3Config.from_env())
        return self._checkpoint_store_cache

    # ---- storms ------------------------------------------------------

    def _refresh_live_storms(self) -> None:
        """Re-fetch NHC's real current-storm feed if the last fetch is
        stale (or there hasn't been one yet). Best-effort: a failed fetch
        just keeps whatever live storms were already known, exactly the
        "no real X available must degrade, never crash" contract every
        other real-data fetch in this codebase follows -- see
        `data.live_atcf.fetch_live_tracks`, which itself never raises.

        Single-flight: while one request is fetching, others serve the live
        storms already known instead of fetching again. Only the very first
        fetch of a process makes concurrent callers wait, since until it
        lands there is nothing to serve."""
        if not self._live_storms_stale():
            return
        if not self._live_refresh_lock.acquire(blocking=self._live_storms_fetched_at is None):
            return
        try:
            if not self._live_storms_stale():
                return  # another caller refreshed while this one waited
            from ..data.live_atcf import fetch_live_tracks

            tracks = fetch_live_tracks()
            if tracks:
                # Carry each storm's cycle history over: rebuilding it empty
                # dropped every cycle run on a live storm on each refresh (#175).
                self._live_storms = {
                    t.storm_id: self._new_storm_state(
                        t, self._live_storms.get(t.storm_id), source="live",
                    )
                    for t in tracks
                }
            self._live_storms_fetched_at = datetime.now(UTC)
        finally:
            self._live_refresh_lock.release()

    def _refresh_season_storms(self) -> None:
        """Re-read the archived storms of every season newer than the
        HURDAT2 archive, up to this year, if the last read is stale.
        Best-effort like `_refresh_live_storms`: with no durable store, or
        one that can't be reached, the list just has no such storms, and the
        next read is tried after `_SEASON_STORMS_TTL`. Only the first read of
        a process makes concurrent callers wait."""
        if not self._season_storms_stale():
            return
        first = self._season_storms_fetched_at is None
        if not self._season_refresh_lock.acquire(blocking=first):
            return
        try:
            if not self._season_storms_stale():
                return
            from ..data.atcf_archive import archived_bdeck_tracks

            seasons = range(self._hurdat2_last_season + 1, datetime.now(UTC).year + 1)
            try:
                store = self._checkpoint_store
                tracks = [t for season in seasons for t in archived_bdeck_tracks(store, season)]
            except Exception:  # noqa: BLE001 - no store configured, or unreachable
                tracks = None
            if tracks is not None:
                # A storm leaving the live feed keeps the cycle history it had
                # there, restored and newly run cycles alike.
                self._season_storms = {
                    t.storm_id: self._new_storm_state(
                        t,
                        self._season_storms.get(t.storm_id) or self._live_storms.get(t.storm_id),
                        source="season_archive",
                    )
                    for t in tracks
                    if t.storm_id not in self._hurdat2_ids
                }
            self._season_storms_fetched_at = datetime.now(UTC)
        finally:
            self._season_refresh_lock.release()

    def _season_storms_stale(self) -> bool:
        return (
            self._season_storms_fetched_at is None
            or datetime.now(UTC) - self._season_storms_fetched_at >= _SEASON_STORMS_TTL
        )

    def _live_storms_stale(self) -> bool:
        return (
            self._live_storms_fetched_at is None
            or datetime.now(UTC) - self._live_storms_fetched_at >= _LIVE_STORMS_TTL
        )

    def run_calibration_audit(self) -> int:
        """Refresh the live feed if stale, then audit every live storm's
        stored cycles; returns how many new samples landed. The Worker calls
        this (`POST /v1/internal/calibration-audit`) after each synoptic
        cycle's runs -- it used to run inside `_refresh_live_storms`, i.e.
        inside whichever console request happened to find the feed stale,
        downloading every stored cycle of every live storm from R2 while
        that request waited."""
        self._refresh_live_storms()
        return self._audit_calibration_due()

    def run_skew_audit(self, max_records: int = 6) -> dict:
        """One bounded skew-audit pass (§4.6.3, #216): replay up to
        ``max_records`` recorded cycles that ERA5T has caught up with, in this
        same image and code that served them. The Worker's cycle Workflow
        calls it (`POST /v1/internal/skew-audit`) after each synoptic cycle;
        nothing scheduled `anemoi skew-audit` before, so the skew monitor
        never had samples. Reports, rather than raises, a missing store."""
        from ..monitoring.skew_audit import audit_run

        try:
            store = self._checkpoint_store
        except Exception as exc:  # noqa: BLE001 - no durable store configured
            return {"error": f"no durable store: {exc}"}
        self.refresh_registry_if_stale()
        summary = audit_run(
            self.registry, store, Path(self.registry.root) / "skew_cache", self.registry.root,
            max_records=max_records,
        )
        if summary.get("n_samples_added"):
            self._skew_samples = None  # re-read the corpus on the next report
        return summary

    def archive_atcf(self) -> dict:
        """Copy NHC's as-issued storm files to durable storage (#213,
        `data.atcf_archive`). The Worker's cycle Workflow calls this
        (`POST /v1/internal/archive-atcf`) after each synoptic cycle's runs,
        off the request path. Reports, rather than raises, a missing store or
        an unreachable NHC, so the Workflow's output says why."""
        from ..data.atcf_archive import archive_atcf

        try:
            store = self._checkpoint_store
        except Exception as exc:  # noqa: BLE001 - no durable store configured
            return {"error": f"no durable store: {exc}"}
        try:
            return archive_atcf(store).as_dict()
        except Exception as exc:  # noqa: BLE001 - NHC's index unreachable; next pass retries
            return {"error": f"{type(exc).__name__}: {exc}"}

    def _audit_calibration_due(self) -> int:
        """Real calibration audit pass (#166's live-monitoring follow-up) --
        see `monitoring.calibration_audit`'s own module docstring for why
        the real truth this needs (what a storm actually did next) is
        already arriving via the live feed refresh, not published days
        later by a separate pipeline the way skew's ERA5T is. Best-effort
        throughout: one storm's failure must not sink another's, the same
        contract `_record_drift_sample`/`_record_skew_sample` already
        establish for real monitoring hooks attached to `run_cycle`.

        `_ensure_cycle_index` runs first (idempotent after its own first
        real success) so a due cycle registered by an *earlier* container
        lifetime -- not just one this process itself ran -- is known to
        audit, not only whatever's accumulated in this process's own
        `storm.cycles` so far.
        """
        self._ensure_cycle_index()
        from ..monitoring.calibration_audit import audit_storm

        try:
            store = self._checkpoint_store
        except Exception:  # noqa: BLE001 - no real store configured -- nothing to audit against
            return 0
        added = 0
        for storm in list(self._live_storms.values()):
            try:
                added += len(audit_storm(
                    storm.storm_id, tuple(storm.cycles), storm.track.fixes,
                    store, self.registry.root, lead_hours=_LEAD_HOURS,
                ))
            except Exception:  # noqa: BLE001 - one storm's audit failure must not sink another's
                continue
        if added:
            self._calibration_samples = None  # re-read the corpus on next report
        return added

    def _new_storm_state(
        self, track: Track, previous: RealStormState | None = None, *, source: str = "hurdat2",
    ) -> RealStormState:
        cycles = previous.cycles if previous is not None else CycleHistory(
            track.storm_id, self._load_stored_cycle,
        )
        cycles.add_stored(self._stored_labels(track.storm_id))
        return RealStormState(track.storm_id, track, cycles, source)

    def _stored_labels(self, storm_id: str) -> tuple[str, ...]:
        """A copy, taken under the lock: `_persist_cycle` adds to these sets
        from other request threads."""
        if self._cycle_index is None:
            return ()
        with self._lock:
            return tuple(self._cycle_index.get(storm_id, ()))

    def _load_stored_cycle(self, storm_id: str, label: str) -> schemas.CycleResult:
        from .cycle_store import load_cycle_result

        return load_cycle_result(self._checkpoint_store, storm_id, label)

    def _ensure_cycle_index(self) -> None:
        """List stored cycle labels once per process and attach them to every
        known storm (#175). Only labels -- each result is downloaded when first
        read. Retried on the next request if storage isn't configured or
        reachable; storms still work without it, just without older cycles."""
        if self._cycle_index is not None:
            return
        from .cycle_store import list_cycle_labels

        try:
            index = list_cycle_labels(self._checkpoint_store)
        except Exception:  # noqa: BLE001 - no store configured, or unreachable right now
            return
        with self._lock:
            self._cycle_index = index
            known = {**self.storms, **self._season_storms, **self._live_storms}
            labels = {storm_id: tuple(index.get(storm_id, ())) for storm_id in known}
        for storm_id, storm in known.items():
            storm.cycles.add_stored(labels[storm_id])

    def list_storms(self) -> list[RealStormState]:
        self._refresh_live_storms()
        self._refresh_season_storms()
        self._ensure_cycle_index()
        # A storm on the live feed wins over its archived copy; the archive
        # only stands in once NHC has dropped it.
        merged = {**self.storms, **self._season_storms, **self._live_storms}
        return list(merged.values())

    def get_storm(self, storm_id: str) -> RealStormState:
        self._refresh_live_storms()
        self._refresh_season_storms()
        self._ensure_cycle_index()
        if storm_id in self._live_storms:
            return self._live_storms[storm_id]
        if storm_id in self._season_storms:
            return self._season_storms[storm_id]
        try:
            return self.storms[storm_id]
        except KeyError as exc:
            raise LookupError(f"unknown storm {storm_id!r}") from exc

    def refresh_registry_if_stale(self) -> None:
        """Re-pull the real registry if the last pull is stale (or there
        hasn't been one yet). Best-effort, same degrade-not-crash contract
        as `_refresh_live_storms`: `ModelRegistry.reload`'s own pull
        already swallows a durable-storage failure internally, so the
        only new failure mode here is resolving a checkpoint store at
        all, which is worth guarding explicitly since a real cycle must
        still run (on whatever registry state it already has) rather than
        500 just because a periodic background refresh couldn't reach
        S3/R2.

        Public (not `_refresh_registry`, its name before this) because
        `api.routers.registry` needs to call it too -- found for real: a
        registry write from outside this process (e.g. `anemoi registry-
        reconcile`, a real one-off registry correction run this session)
        never appeared on a live `/v1/registry` response for up to
        `_REGISTRY_TTL`, since only `run_cycle` ever triggered a refresh.
        Every other registry-reading route was silently serving a stale
        in-memory copy no cycle had happened to refresh yet.
        """
        now = datetime.now(UTC)
        if (
            self._registry_fetched_at is not None
            and now - self._registry_fetched_at < _REGISTRY_TTL
        ):
            return
        try:
            self.registry.reload(self._checkpoint_store)
        except Exception:  # noqa: BLE001 - a stale registry must never block a real cycle
            pass
        self._registry_fetched_at = now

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
        """Run (or refuse) one cycle -- see `api.cycle_policy` for who may run
        what. ``run`` defaults to a manual request with no user, the most
        restricted kind."""
        from ..time_utils import parse_cycle_label

        run = run or RunRequest()
        target = parse_cycle_label(cycle)
        storm = self.get_storm(storm_id)
        label = cycle_label(target)
        with self._in_flight.hold(storm_id, label):
            self._check_not_started(cycle, target)
            check_run(
                storm_id=storm_id, target=target,
                first_fix=storm.track.fixes[0].valid_time,
                latest_fix=storm.latest_fix.valid_time,
                active=storm.active, cycles=storm.cycles, request=run,
                now=datetime.now(UTC),
            )
            return self._run_cycle(
                storm, target, lat=lat, lon=lon, wind_kt=wind_kt, members=members,
                worst_case=worst_case, coastline=coastline, run=run,
            )

    @staticmethod
    def _check_not_started(cycle: str, target: datetime) -> None:
        # `LatencyOracle`/`plan_cycle` have no wall-clock concept of "now" --
        # by design, since a replay harness needs to plan a cycle before it
        # happens using only a hypothetical `as_of`. But this is the one real
        # call site running against real wall-clock time, and without a
        # guard here `plan_cycle` cheerfully "plans" a cycle whose synoptic
        # time hasn't started yet: `LatencyOracle.published_at` always
        # returns `valid_time + latency` regardless of whether that time has
        # actually elapsed, so a future `target` comes back `vitals_estimated
        # =False` -- the real bug this guard closes, found live against
        # EP172026 with a cycle label one full day ahead of real UTC time,
        # which returned `vitals: observed` using a stale position simply
        # relabeled with the future timestamp. A cycle whose target time has
        # already begun (including the one currently in progress, before its
        # real vitals have landed) is unaffected -- that in-progress case is
        # exactly what `vitals_estimated`'s own degraded mode already models
        # honestly.
        now = datetime.now(UTC)
        if target > now:
            raise CycleError(
                f"cycle {cycle} has not started yet (real UTC time is "
                f"{now:%Y-%m-%d %H:%M}Z); a forecast cycle can only be issued "
                "for a synoptic time that has already begun"
            )

    def _run_cycle(
        self,
        storm: RealStormState,
        target: datetime,
        *,
        lat: float | None,
        lon: float | None,
        wind_kt: float | None,
        members: int,
        worst_case: bool,
        coastline: tuple[float, float] | None,
        run: RunRequest,
    ) -> CycleOutput:
        from ..data.atcf import storm_basin
        from ..data.gdas_cache import GDAS_ARCHIVE_START
        from ..training.real_inference_cycle import build_real_deterministic_fn
        from ..training.real_inference_ensemble import build_real_ensemble_fn
        from ..training.real_inference_live import fetch_live_nwp

        started_at = datetime.now(UTC)
        self.refresh_registry_if_stale()
        self._ensure_drift_restored()
        storm_id = storm.storm_id
        oracle = LatencyOracle(use_max_latency=worst_case)
        fix, fix_source = initial_fix(
            storm.track, target, lat=lat, lon=lon, wind_kt=wind_kt, withhold_vitals=worst_case,
            working_source="archived_bdeck" if storm.source == "season_archive" else "tcvitals",
        )
        # The plan's `vitals_estimated` comes from a latency model; whether
        # this cycle's vitals were really estimated is known here (#214).
        plan = replace(
            plan_cycle(target, oracle),
            vitals_estimated=fix.quality is TrackQuality.ESTIMATED,
        )
        extra_flags = []
        if storm.track.quality is TrackQuality.FINAL:
            # An archive storm: its fixes are the final best track -- the
            # training *labels* -- standing in for vitals that were never
            # kept. Fine for a demonstration, never an as-issued forecast.
            extra_flags.append("input:final_best_track")
        if fix_source == "persisted":
            extra_flags.append("vitals_source:persisted")
        basin = storm_basin(storm_id)
        trained_basin = basin in self.registry.verified_basins()
        if not trained_basin:
            extra_flags.append(f"basin_untrained:{basin}")

        # The gridded fields, fetched once, before anything runs (#215): the
        # NWP cycle they come from -- t-6, or t-12 if that's missing -- is
        # what the plan, the payload's `nwp_cycle_lag_hours` and the
        # `nwp_stale` flag should say, instead of the latency model's guess.
        nwp_fields, nwp = fetch_live_nwp(storm.track, fix, self._cache_dir)
        if nwp is not None:
            plan = replace(plan, inputs=replace(plan.inputs, nwp=nwp))
        elif target >= GDAS_ARCHIVE_START:
            extra_flags.append("nwp_unavailable")
        fields: dict[str, object] = {"fields": nwp_fields}

        def live_fields(track_, current_, cache_dir_):
            return nwp_fields

        def deterministic(plan_, fix_):
            try:
                real_deterministic = build_real_deterministic_fn(
                    storm.track, self.registry, self._checkpoint_store, self._cache_dir,
                    fields_fetcher=live_fields,
                )
                return real_deterministic(plan_, fix_)
            except Exception as exc:  # noqa: BLE001 - no real model contributing must degrade
                # Covers InferenceCycleError (no registered version, no real
                # live feature, no checkpoint) and a missing/misconfigured
                # real checkpoint store (CheckpointStoreError) alike -- both
                # mean "no real model available for this cycle," and both
                # degrade to the same synthetic fallback DemoState uses.
                self.last_deterministic_error = f"{type(exc).__name__}: {exc}"
                return _synthetic_fallback_deterministic(plan_, fix_)

        def ensemble(det, n):
            # build_real_ensemble_fn's own InferenceEnsembleError (and a
            # missing/misconfigured checkpoint store) are already caught by
            # run_cycle itself (falls back to climatological_ensemble,
            # SS10.1) -- no extra wrapping needed here, unlike deterministic
            # above, which run_cycle does NOT guard on its own.
            real_ensemble = build_real_ensemble_fn(
                storm.track, self.registry, self._checkpoint_store, self._cache_dir,
            )
            return real_ensemble(det, n)

        output = run_cycle(
            plan, fix, deterministic, ensemble,
            coastline=coastline, requested_members=members,
            extra_flags=tuple(extra_flags),
            # The real time it finished, so `issued_at`/`on_time` are what
            # happened rather than the plan's target (#214).
            now=datetime.now(UTC),
        )
        if output.deterministic.input_skew:
            output = replace(output, flags=(
                *output.flags, "input_skew:" + ",".join(sorted(output.deterministic.input_skew)),
            ))
        if output.deterministic.fusion == "synthetic":
            # No real model ran: say so on the cycle, not only in a debug field.
            output = replace(
                output,
                flags=(*output.flags, "deterministic_fallback:synthetic"),
                products=replace(output.products, degraded=True),
            )
        output = replace(
            output,
            run=run.info(),
            provenance={
                "fix_source": fix_source,
                "fix": fix,
                "basin": basin,
                "trained_basin": trained_basin,
                "started_at": started_at,
                "nwp": nwp,
                **provenance.summary(),
            },
            fields=nwp_fields,
        )
        with self._lock:
            storm.cycles[output.label] = output
            self._record_drift_sample(output)
        # Outside the lock: unlike _record_drift_sample (in-memory only,
        # cheap), this does real disk I/O and a best-effort network upload
        # via CheckpointStore -- holding self._lock across that would block
        # every other request needing it (list_storms/get_storm/run_cycle
        # for an unrelated storm) for as long as a slow/stalled durable
        # store takes to time out. Nothing it does needs the lock: it only
        # reads storm/fix/output (all already-published-by-here values,
        # not shared mutable RealState state) and writes to durable
        # storage, not to any dict this class guards.
        self._record_skew_sample(storm, fix, output)
        self._persist_cycle(storm_id, output)
        self._persist_inputs(storm, output, fields.get("fields"))
        self._persist_analysis(storm_id, output)
        self._persist_drift_live()
        return output

    def _persist_analysis(self, storm_id: str, output: CycleOutput) -> None:
        """Best-effort durable copy of the signed-in analysis view, so it
        survives a restart the same way the served cycle does."""
        from . import convert
        from .cycle_store import save_cycle_analysis

        try:
            analysis = convert.cycle_analysis_out(storm_id, output)
            save_cycle_analysis(self._checkpoint_store, analysis)
        except Exception:  # noqa: BLE001 - best-effort, never fail a cycle over this
            pass

    def _persist_inputs(self, storm: RealStormState, output: CycleOutput, fields) -> None:
        """Best-effort durable record of what this cycle ran on (#214,
        `api.cycle_store.save_cycle_inputs`): written for every run, real
        model or synthetic fallback, scheduled or manual."""
        from . import convert
        from .cycle_store import save_cycle_inputs

        try:
            save_cycle_inputs(
                self._checkpoint_store, convert.cycle_result_out(storm.storm_id, output),
                storm.track, fields,
            )
        except Exception:  # noqa: BLE001 - best-effort, never fail a cycle over this
            pass

    def _persist_cycle(self, storm_id: str, output: CycleOutput) -> None:
        """Best-effort durable copy of the served result (#175), outside the
        lock for the same reason as `_record_skew_sample`: a failed or slow
        write must never fail or stall the cycle itself."""
        from . import convert
        from .cycle_store import save_cycle_result

        try:
            save_cycle_result(self._checkpoint_store, convert.cycle_result_out(storm_id, output))
        except Exception:  # noqa: BLE001 - best-effort, see docstring
            return
        with self._lock:
            if self._cycle_index is not None:
                self._cycle_index.setdefault(storm_id, set()).add(output.label)

    def _ensure_drift_restored(self) -> None:
        if self._drift_restored:
            return
        from .cycle_store import load_drift_live

        try:
            restored = load_drift_live(self._checkpoint_store)
        except Exception:  # noqa: BLE001 - retried next time; nothing is written back until it works
            return
        with self._lock:
            if self._drift_restored:
                return
            self._drift_restored = True
            if restored is not None:
                features, models = restored
                self._live_env_features = (features + self._live_env_features)[
                    -self._live_env_features_max:
                ]
                self._models_ever_contributed |= models

    def _persist_drift_live(self) -> None:
        from .cycle_store import save_drift_live

        with self._lock:
            if not self._drift_restored:
                return
            features = list(self._live_env_features)
            models = set(self._models_ever_contributed)
        try:
            save_drift_live(self._checkpoint_store, features, models)
        except Exception:  # noqa: BLE001 - best-effort
            pass

    def _record_drift_sample(self, output: CycleOutput) -> None:
        """Real drift-detection bookkeeping (#148) -- called under
        `self._lock` from `run_cycle` itself, not a separate public
        method, since a sample only exists in the context of a real cycle
        that just ran."""
        env_features = output.deterministic.env_features
        if env_features is not None:
            self._live_env_features.append(env_features)
            if len(self._live_env_features) > self._live_env_features_max:
                self._live_env_features = self._live_env_features[-self._live_env_features_max:]
        self._models_ever_contributed.update(output.deterministic.contributors)

    def _record_skew_sample(self, storm: RealStormState, fix: Fix, output: CycleOutput) -> None:
        """Best-effort durable persistence of this cycle's real replay
        inputs (#148's skew half) -- `monitoring.skew_audit
        .record_operational_cycle`'s own docstring covers why this must
        never fail the cycle it's attached to, and why it no-ops (not an
        exception) for a cycle no real model contributed to."""
        from ..monitoring.skew_audit import record_operational_cycle

        try:
            store = self._checkpoint_store
        except Exception:  # noqa: BLE001 - see _get_drift_reference: local-only must still work
            store = None
        try:
            record_operational_cycle(
                storm.storm_id, storm.track, fix, output,
                local_root=self.registry.root, checkpoint_store=store,
            )
        except Exception:  # noqa: BLE001 - best-effort, never fail a cycle over this
            pass

    def get_cycle(self, storm_id: str, cycle: str) -> CycleOutput | schemas.CycleResult:
        storm = self.get_storm(storm_id)
        try:
            return storm.cycles[cycle]
        except KeyError as exc:
            raise LookupError(f"cycle {cycle!r} has not been run for {storm_id!r}") from exc

    def get_cycle_analysis(self, storm_id: str, cycle: str) -> schemas.CycleAnalysis:
        """The signed-in analysis view (`schemas.CycleAnalysis`): built from
        the cycle when this process ran it, else read from storage.
        `LookupError` when the cycle doesn't exist or predates it."""
        from . import convert
        from .cycle_store import load_cycle_analysis

        output = self.get_cycle(storm_id, cycle)
        if not isinstance(output, schemas.CycleResult):
            return convert.cycle_analysis_out(storm_id, output)
        try:
            stored = load_cycle_analysis(self._checkpoint_store, storm_id, cycle)
        except Exception as exc:  # noqa: BLE001 - unreadable reads as missing
            raise LookupError(f"no analysis stored for {storm_id} {cycle}") from exc
        if stored is None:
            raise LookupError(f"{storm_id} {cycle} was run before its analysis was kept")
        return stored

    def get_cycle_fields(self, storm_id: str, cycle: str) -> schemas.CycleFields:
        """The gridded fields this cycle's models read (`schemas.CycleFields`).
        `LookupError` when the cycle had none."""
        from . import convert
        from .cycle_store import load_cycle_fields

        output = self.get_cycle(storm_id, cycle)
        if isinstance(output, schemas.CycleResult):
            if output.provenance is None:
                raise LookupError(f"{storm_id} {cycle} has no recorded inputs")
            try:
                fields = load_cycle_fields(self._checkpoint_store, output)
            except Exception as exc:  # noqa: BLE001 - unreadable reads as missing
                raise LookupError(f"no fields stored for {storm_id} {cycle}") from exc
            center = output.provenance.fix
        else:
            fields = output.fields
            center = (output.provenance or {}).get("fix")
        if fields is None or center is None:
            raise LookupError(f"{storm_id} {cycle} had no gridded fields")
        return convert.cycle_fields_out(storm_id, cycle, fields, center.lat, center.lon)

    def get_cycle_satellite(
        self, storm_id: str, cycle: str, channel: str,
    ) -> schemas.SatelliteImage:
        """One GOES infrared band around the cycle's fix
        (`schemas.SatelliteImage`): from this process's memory, else the
        store, else fetched from NOAA's archive and stored. `LookupError`
        when the cycle has no fix or no scan could be read."""
        from ..data import real_goes
        from ..data.atcf import storm_basin
        from . import convert
        from .cycle_store import load_satellite_image, save_satellite_image

        key = (storm_id, cycle, channel)
        with self._lock:
            cached = self._satellite_images.get(key)
        if cached is not None:
            return cached
        output = self.get_cycle(storm_id, cycle)
        if isinstance(output, schemas.CycleResult):
            fix = output.provenance.fix if output.provenance else None
        else:
            fix = (output.provenance or {}).get("fix")
        if fix is None:
            raise LookupError(f"{storm_id} {cycle} has no recorded fix to centre an image on")

        image = None
        try:
            image = load_satellite_image(self._checkpoint_store, storm_id, cycle, channel)
        except Exception:  # noqa: BLE001 - no store, or unreadable: fetch instead
            image = None
        if image is None:
            satellite = real_goes.satellite_for(storm_basin(storm_id), fix.valid_time)
            try:
                goes = real_goes.fetch_goes_image(
                    fix.valid_time, fix.lat, fix.lon, channel=channel, satellite=satellite,
                )
            except Exception as exc:  # noqa: BLE001 - no scan, off the disk, network
                raise LookupError(f"no GOES {channel} image for {storm_id} {cycle}: {exc}") from exc
            image = convert.satellite_image_out(storm_id, cycle, channel, goes, fix.lat, fix.lon)
            try:
                save_satellite_image(self._checkpoint_store, image)
            except Exception:  # noqa: BLE001 - best-effort; refetched after a restart
                pass
        with self._lock:
            self._satellite_images[key] = image
        return image

    # ---- monitoring: drift & skew ---------------------------------------
    #
    # A real bug, not a design choice: `api.routers.monitoring`/`retraining`
    # call `state.drift_report`/`skew_report`/`pending_retrain_jobs`
    # unconditionally, on whatever `state_dependency()` returns -- but this
    # class's own docstring's claim of "the exact same public surface
    # DemoState does" was never actually true for these three. Calling them
    # against a real deployment 500s (an AttributeError with no CORS
    # headers on the error response, which a browser reports as an opaque
    # "TypeError: Load failed" -- found by actually visiting the deployed
    # console's /monitoring page, not assumed).
    #
    # `DemoState`'s versions generate synthetic reference/live distributions
    # from `np.random.default_rng` -- fabricating numbers like that under a
    # *real* deployment would be actively misleading, not just incomplete.
    #
    # Drift is now real (#148): `_record_drift_sample` (called from
    # `run_cycle`) accumulates this process's own real `env_features` per
    # cycle, `_get_drift_reference` lazily loads the real Stage B
    # reference `anemoi drift-reference-fit` fits offline from cached
    # GDAS fields, and `drift_report` below compares them via the real
    # `monitoring.drift.detect_feature_drift`. Still degrades honestly,
    # not by fabricating: `n_live=0` when no reference has been fit yet,
    # a model hasn't contributed to a real cycle yet this process, or
    # fewer than `detect_feature_drift`'s own minimum sample count has
    # been collected.
    #
    # Skew is now real too (#148, 2026-09-22): `_record_skew_sample`
    # (called from `run_cycle`, mirroring `_record_drift_sample`) durably
    # persists each real cycle's replay inputs via `monitoring.skew_audit
    # .record_operational_cycle`; the offline `anemoi skew-audit` CLI
    # (`monitoring.skew_audit.audit_run`) finds every such record old
    # enough for ERA5T to have caught up with and replays it through the
    # same `training.real_inference_cycle.build_real_deterministic_fn`
    # path, just pointed at ERA5T instead of GDAS
    # (`training.real_inference_live.era5t_fields`); `skew_report` below
    # loads whatever real `SkewSample`s that's produced so far and feeds
    # them to the real, unchanged `monitoring.skew.SkewMonitor`. Still
    # degrades honestly, not by fabricating: an empty corpus, or fewer
    # than `SkewMonitor`'s own 8-sample minimum in the rolling 14-day
    # window, reads as `n=0` with an explicit `reasons` entry, not a
    # crash and not a synthetic estimate.

    def _get_drift_reference(self) -> ReferenceDistribution | None:
        """Lazy, at-most-once-per-process load of the real Stage B
        reference `anemoi drift-reference-fit` fit offline -- best-effort,
        same degrade-not-crash contract every other real fetch in this
        module follows. Tried again only if it hasn't been tried at all
        yet this process; a reference that's genuinely missing (nobody's
        fit one yet) doesn't get retried on every single request."""
        if self._drift_reference is not None or self._drift_reference_load_attempted:
            return self._drift_reference
        self._drift_reference_load_attempted = True
        from ..monitoring.reference_store import load_reference

        # Real gap this closes: `self._checkpoint_store` itself raises
        # CheckpointStoreError when no real S3_ARTIFACT_* env is configured
        # (confirmed live -- the same reason run_cycle's own deterministic
        # fallback message mentions it, see #100). A local-only reference
        # (no durable mirror configured at all) is still a real, valid
        # deployment mode -- resolving the store must not prevent even
        # attempting the local read.
        try:
            store = self._checkpoint_store
        except Exception:  # noqa: BLE001 - see above: local-only must still work
            store = None
        try:
            path = Path(self.registry.root) / "drift_reference.json"
            self._drift_reference = load_reference(path, store)
        except Exception:  # noqa: BLE001 - a missing/broken reference must never crash a cycle
            self._drift_reference = None
        return self._drift_reference

    def drift_report(self, model: str) -> DriftReport:
        self._ensure_drift_restored()
        reference = self._get_drift_reference()
        if reference is None or model not in self._models_ever_contributed:
            return DriftReport(features=(), n_live=0)
        live = np.array(self._live_env_features)
        try:
            return detect_feature_drift(reference, live)
        except DriftError:
            # Fewer than detect_feature_drift's own minimum (currently 30)
            # real samples collected so far this process -- an honest
            # empty report with the real count, not a fabricated one.
            return DriftReport(features=(), n_live=live.shape[0])

    def _get_skew_samples(self) -> list[SkewSample]:
        """Real skew corpus (#148), lazily loaded and TTL-refreshed from
        durable storage -- see `_SKEW_SAMPLES_TTL`'s own docstring for why
        this differs from the drift reference's load-once-per-process
        pattern."""
        now = datetime.now(UTC)
        if (
            self._skew_samples is not None
            and self._skew_samples_fetched_at is not None
            and now - self._skew_samples_fetched_at < _SKEW_SAMPLES_TTL
        ):
            return self._skew_samples
        from ..monitoring.skew_audit import load_skew_samples

        try:
            store = self._checkpoint_store
        except Exception:  # noqa: BLE001 - see _get_drift_reference: local-only must still work
            store = None
        try:
            # Must match monitoring.skew_audit.audit_run's own samples_path
            # (Path(local_root) / "skew" / "skew_samples.json") -- a real
            # bug this fixes: this used to read registry_root/skew_samples
            # .json (no "skew/" subdirectory), a path audit_run never
            # wrote to, so a durable-store hiccup (or no store configured
            # at all) would always degrade to an empty corpus even with a
            # real local file sitting one directory over.
            path = Path(self.registry.root) / "skew" / "skew_samples.json"
            samples = load_skew_samples(path, store)
            if not samples and not path.exists():
                # Best-effort fallback to the pre-fix flat path, in case a
                # local skew-audit run already wrote there against an
                # older build of this code -- never the primary source of
                # truth, just avoids silently losing a real local corpus.
                legacy_path = Path(self.registry.root) / "skew_samples.json"
                if legacy_path.exists():
                    samples = load_skew_samples(legacy_path)
            self._skew_samples = samples
        except Exception:  # noqa: BLE001 - a missing/broken corpus must never crash a cycle
            self._skew_samples = self._skew_samples or []
        self._skew_samples_fetched_at = now
        return self._skew_samples

    def skew_report(self, *, lead_hours: int = 48) -> SkewReport:
        now = datetime.now(UTC)
        samples = self._get_skew_samples()
        if not samples:
            return SkewReport(
                lead_hours=lead_hours, n=0, window_start=now, window_end=now,
                mean_track_delta_nm=0.0, mean_abs_intensity_delta_kt=0.0, intensity_bias_kt=0.0,
                alert=False,
                reasons=(
                    "no real ERA5T-vs-operational skew samples yet (anemoi "
                    "skew-audit hasn't found any real operational cycles old "
                    "enough to audit)",
                ),
            )
        monitor = SkewMonitor()
        for sample in samples:
            monitor.record(sample)
        report = monitor.report(now, lead_hours=lead_hours)
        if report is None:
            return SkewReport(
                lead_hours=lead_hours, n=0, window_start=now, window_end=now,
                mean_track_delta_nm=0.0, mean_abs_intensity_delta_kt=0.0, intensity_bias_kt=0.0,
                alert=False,
                reasons=(
                    f"fewer than {monitor.min_samples} real skew samples in the "
                    f"rolling {monitor.window.days}-day window yet",
                ),
            )
        return report

    def _get_calibration_samples(self) -> list[CalibrationSample]:
        """Real calibration corpus (#166's live-monitoring follow-up),
        lazily loaded and TTL-refreshed from durable storage -- mirrors
        `_get_skew_samples`'s own load pattern (see
        `_CALIBRATION_SAMPLES_TTL`'s docstring for why the TTL differs)."""
        now = datetime.now(UTC)
        if (
            self._calibration_samples is not None
            and self._calibration_samples_fetched_at is not None
            and now - self._calibration_samples_fetched_at < _CALIBRATION_SAMPLES_TTL
        ):
            return self._calibration_samples
        from ..monitoring.calibration_audit import load_calibration_samples

        try:
            store = self._checkpoint_store
        except Exception:  # noqa: BLE001 - see _get_drift_reference: local-only must still work
            store = None
        try:
            path = Path(self.registry.root) / "calibration" / "calibration_samples.json"
            self._calibration_samples = load_calibration_samples(path, store)
        except Exception:  # noqa: BLE001 - a missing/broken corpus must never crash a cycle
            self._calibration_samples = self._calibration_samples or []
        self._calibration_samples_fetched_at = now
        return self._calibration_samples

    def calibration_report(self) -> list[LeadProductCalibration]:
        """Real, per-(lead, product) served-cone/intensity-band
        containment rates, over every real audited sample so far. Empty
        list (not a fabricated report) when nothing has been audited yet
        -- `monitoring.calibration_audit.calibrate_products` on an empty
        corpus already returns ``[]``, the same honest-empty contract
        `drift_report`/`skew_report` use."""
        from ..monitoring.calibration_audit import calibrate_products

        return calibrate_products(self._get_calibration_samples())

    def ensemble_calibration_report(self):
        """Spread-skill and rank histograms per lead
        (`monitoring.calibration_audit.calibrate_ensemble`) over the same
        audited corpus; empty until a cycle that kept its members resolves."""
        from ..monitoring.calibration_audit import calibrate_ensemble

        return calibrate_ensemble(self._get_calibration_samples())

    def pending_retrain_jobs(self) -> list[RetrainJob]:
        """Real retraining triggers (§5.5), now genuinely detecting two
        real signals instead of always returning empty:

        - **Per-model drift** (#148's drift half): `drift_report(model)
          .alert` for every real model that has contributed to at least
          one real cycle this process's lifetime.
        - **Champion/latent desync** (§5.7, GitHub #149):
          `ModelRegistry.desynced_derived_models` -- real, live drift
          between fusion/diffusion's recorded `latent_signature` and the
          *current* Group 1 champion set, the exact "recovery path is
          structurally weak" gap #149 documented: nothing previously
          noticed or surfaced a desync caused by `registry-reconcile`
          re-staging an already-registered version (as opposed to a fresh
          retrain, which the existing CASCADE path already covers).

        Real skew is deliberately **not** mapped to a specific model here
        -- the same restraint `cli.cmd_retrain_check`'s own docstring
        already explains: a real skew alert is system-wide (one paired
        ERA5T-vs-operational comparison of the whole deterministic stack),
        not per-model, and nothing in this codebase's scope says which
        model(s) it should retrigger. A real skew alert is still visible
        directly via `skew_report()`/`GET /v1/monitoring/skew`; guessing a
        mapping here would be exactly the kind of fabrication this
        module's monitoring section already refuses to do elsewhere.

        This surfaces a real desync -- it does not auto-dispatch a
        retrain. `cli.cmd_retrain_check` only ever auto-dispatches
        calendar/data-volume triggers today (its own docstring: "a real
        dispatcher for [drift/skew/cascade] is separate, scoped future
        work"); `LATENT_DESYNC` gets the identical treatment for
        consistency, not a lesser one -- auto-launching unattended GPU
        retraining specifically for this trigger remains real, separate
        future work (Decision Log).
        """
        from ..training.triggers import SeasonState, evaluate_all

        drifted = tuple(m for m in ALL_MODELS if self.drift_report(m).alert)
        desynced = self.registry.desynced_derived_models()
        active_storms = tuple(s.storm_id for s in self.list_storms() if s.active)
        return evaluate_all(
            datetime.now(UTC), SeasonState(active_storms=active_storms),
            drifted_models=drifted, desynced_models=desynced,
        )


_REAL_STATE: RealState | None = None
_REAL_STATE_LOCK = threading.Lock()


def get_real_state() -> RealState:
    global _REAL_STATE
    if _REAL_STATE is None:
        with _REAL_STATE_LOCK:
            if _REAL_STATE is None:
                _REAL_STATE = RealState()
    return _REAL_STATE
