"""Pydantic v2 response/request models for Anemoi-API v1.

Field names in :class:`CyclePayload` intentionally mirror
``CycleOutput.payload()`` (the wire shape documented on the wiki's
Inference Cycle page) exactly, so the API's ``/cycles/{cycle}`` response is
byte-for-byte the same JSON a consumer already reading dissemination output
would recognise. Everything else here is additive.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..data.sources import Role
from ..inference.scheduler import DEFAULT_ENSEMBLE_MEMBERS


class WindGodOut(BaseModel):
    slug: str
    name: str
    direction: str
    color: str
    architecture: str
    module: str
    persona: str


class ModelCatalog(BaseModel):
    gods: list[WindGodOut]
    fusion_color: str
    structural_colors: dict[str, str]


class SourceOut(BaseModel):
    key: str
    provider: str
    role: Role = Field(
        description=(
            "What the source may be used for. `operational`: may be read "
            "during a forecast cycle, and in Stage B fine-tuning. "
            "`pretrain_only`: Stage A pretraining only, never read during a "
            "cycle. `labels_only`: supervision targets and verification, "
            "never a model input. A role is permission: who reads the source "
            "is `used_by`."
        ),
    )
    is_operational: bool
    typical_latency_minutes: float
    max_latency_minutes: float
    fmt: str
    retention: str
    notes: str = ""
    used_by: list[str] = Field(
        description=(
            "Who uses the source today, in a fixed order: the Group 1 models "
            "that read it as an input (`lstm`, `cnn`, `transformer`, `gnn`, "
            "`pinn`), then `labels` (it supplies the supervision targets), then "
            "`verification` (kept for verifying forecasts, not a model input). "
            "A model is listed whether it reads the source in training, in a "
            "forecast cycle or both; `role` tells them apart, and no cycle "
            "reads a `pretrain_only` source. Empty: no model, label or "
            "verification code reads the source yet, though the cycle planner "
            "may still track it and flag a late one `missing:{source}`. These "
            "are the uses the list names, not every reader: fusion also reads "
            "`besttrack_working`, every model's forecast is placed from the "
            "current working fix, the calibration monitor scores served cones "
            "against later working fixes, and a cycle on an archive storm "
            "takes `besttrack_final` as its track, flagged "
            "`input:final_best_track`. On `dropsonde` and `ndbc`, "
            "`verification` is a designation: no verification code reads them "
            "yet."
        ),
    )


class StageOut(BaseModel):
    stage: str
    start: datetime
    end_target: datetime
    end_max: datetime


class CyclePlanOut(BaseModel):
    """A planned (not yet run) cycle -- what ``anemoi schedule`` prints."""

    label: str
    target_time: datetime
    cycle_start: datetime
    advisory_deadline: datetime
    core_ready_target: datetime
    spread_ready_target: datetime
    spread_ready_max: datetime
    margin_target_minutes: float
    margin_max_minutes: float
    meets_advisory_deadline: bool
    vitals_estimated: bool
    load_shed: bool
    degraded: bool
    stages: list[StageOut]


class ScheduleOut(BaseModel):
    date: str
    worst_case: bool
    plans: list[CyclePlanOut]


class ConeSegmentOut(BaseModel):
    lead_hours: int
    lat: float
    lon: float
    radius_nm: float
    basis: str = Field(description="'ensemble' or 'climatology'")


class CyclePayload(BaseModel):
    """Exact shape of ``CycleOutput.payload()`` -- the dissemination JSON."""

    model_config = ConfigDict(populate_by_name=True)

    cycle: str
    issued_at: datetime
    advisory_deadline: datetime
    nwp_cycle_lag_hours: int
    vitals: str
    ensemble_size: int
    rapid_intensification: bool
    ri_probability: float
    #: 95% Wilson bounds on `ri_probability`, and whether they straddle the
    #: 0.3 alert threshold (#188). `ri_probability` is a fraction of a finite
    #: ensemble, so a bare point estimate cannot distinguish "clearly above
    #: the threshold" from "too few members to tell".
    #:
    #: Optional because this is a *persisted* wire shape, not just a response
    #: one: `api.cycle_store` writes `CycleResult` JSON to R2 (#175), so every
    #: cycle served before #188 is still sitting there without these fields --
    #: including the ones `monitoring.calibration_audit` reads back. `None`
    #: means "this cycle predates the interval", which is true, rather than
    #: failing to parse its own history.
    ri_probability_lo: float | None = None
    ri_probability_hi: float | None = None
    ri_uncertain: bool | None = None
    cone: list[ConeSegmentOut]
    flags: list[str]
    #: The real coastal reference point `landfall_probability` was computed
    #: against -- `None` whenever the run_cycle request didn't supply one
    #: (the same condition that leaves `products.landfall_probability` `None`).
    coastline_lat: float | None = None
    coastline_lon: float | None = None


class IntensityPercentiles(BaseModel):
    lead_hours: int
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float


class TrackPointOut(BaseModel):
    lead_hours: int
    lat: float
    lon: float
    wind_kt: float


class CycleProducts(BaseModel):
    """Extended products payload -- the parts of ``ForecastProducts`` that
    ``CycleOutput.payload()`` does not disseminate (§6.1 full product suite).
    Proposed v1 addition; see docs/api.md ("The payload is a contract, not a
    convenience") and the wiki's API page for the full shape.
    """

    deterministic_track: list[TrackPointOut]
    contributors: dict[str, float]
    #: Each contributing Group 1 model's own track, keyed by architecture
    #: slug (lstm/cnn/transformer/gnn/pinn) -- same real per-model
    #: prediction `deterministic_track`/`contributors` are fused from, not
    #: derived after the fact. Empty for the synthetic fallback and demo
    #: cycles (neither runs a real per-model forward pass).
    per_model_tracks: dict[str, list[TrackPointOut]]
    #: Why each Group 1 model that *isn't* in `contributors`/`per_model_
    #: tracks` was skipped, keyed the same way (architecture slug). Real,
    #: not derived after the fact -- see `DeterministicForecast.missing_
    #: model_reasons`. Empty for the synthetic fallback and demo cycles.
    missing_model_reasons: dict[str, str]
    intensity_pdf: list[IntensityPercentiles]
    landfall_probability: float | None
    notes: list[str]
    degraded: bool


class RunInfoOut(BaseModel):
    """Who ran a cycle and what they changed -- see `inference.cycle.RunInfo`."""

    source: Literal["scheduled", "manual"]
    overrides: list[str] = Field(default_factory=list)


class FixOut(BaseModel):
    valid_time: datetime
    lat: float
    lon: float
    max_wind_kt: float
    min_pressure_mb: float
    quality: str


class ProvenanceOut(BaseModel):
    """What a cycle actually ran on, and with what (#214). Stored with the
    result, so a later comparison or a retrain can slice by any of it."""

    #: Where the initial fix came from: ``tcvitals`` (the storm's own
    #: working fix at the cycle time), ``archived_bdeck`` (an ended storm's
    #: archived working b-deck, which may carry NHC's later corrections),
    #: ``final_best_track`` (an archive
    #: storm's label standing in for vitals), ``extrapolated`` (last motion
    #: vector, vitals late or withheld) or ``persisted`` (too little history
    #: to extrapolate). Overrides are on ``run``.
    fix_source: Literal[
        "tcvitals", "archived_bdeck", "final_best_track", "extrapolated", "persisted"
    ]
    fix: FixOut
    #: Registered version of each contributing model (``fusion`` included
    #: when learned fusion ran).
    model_versions: dict[str, int] = Field(default_factory=dict)
    #: ``learned``, ``inverse_error``, ``synthetic`` (no real model ran) or ``demo``.
    fusion: str
    #: The gridded fields the models read (a GFS object URL); ``None`` when
    #: none were available.
    gridded_source: str | None = None
    #: The GFS cycle and forecast hour those came from (#215): normally the
    #: ``t-6`` cycle's ``f006``; ``t-12``/``f012`` when that was missing.
    nwp_cycle: datetime | None = None
    nwp_forecast_hour: int | None = None
    #: Gridded models fed a different forecast hour than they trained on.
    input_skew: dict[str, str] = Field(default_factory=dict)
    basin: str
    trained_basin: bool
    started_at: datetime
    git_sha: str | None = None
    config_sha256: str


class CycleResult(BaseModel):
    storm_id: str
    payload: CyclePayload
    products: CycleProducts
    on_time: bool
    #: `None` for a cycle stored before #212 recorded this. Those were all
    #: run before manual runs were restricted, so nothing says which they
    #: were; `api.cycle_policy` treats them as official.
    run: RunInfoOut | None = None
    #: `None` for a cycle stored before #214, or run outside the real state.
    provenance: ProvenanceOut | None = None


class EnvFeatureOut(BaseModel):
    name: str
    value: float


class EnsembleMemberOut(BaseModel):
    member_id: int
    track: list[TrackPointOut]


class CycleAnalysis(BaseModel):
    """Model internals for one cycle, for signed-in console users: what the
    served products summarise or leave out. Stored next to the cycle
    (`api.cycle_store.save_cycle_analysis`) and served at
    ``GET /storms/{id}/cycles/{cycle}/analysis``. Nothing here is computed
    for the view; every value is one the cycle already produced.
    """

    storm_id: str
    cycle: str
    lead_hours: list[int]
    #: ``learned``, ``inverse_error``, ``synthetic`` or ``demo`` -- see
    #: `DeterministicForecast.fusion`.
    fusion: str
    #: The weight each model got at each lead, in ``lead_hours`` order.
    #: Flat rows for ``inverse_error``; empty when no real model ran.
    fusion_weights_by_lead: dict[str, list[float]]
    #: This cycle's environment vector (`data.features.FEATURE_NAMES`), the
    #: same one drift monitoring samples. Empty when no gridded field was
    #: available.
    env_features: list[EnvFeatureOut]
    #: ``diffusion`` (Anemoi-Spread) or ``climatological`` (its §10.1
    #: fallback, flagged ``spread_fallback:`` on the cycle).
    ensemble_basis: Literal["diffusion", "climatological"]
    members: list[EnsembleMemberOut]
    #: Whether ``GET .../fields`` has the gridded fields for this cycle.
    has_fields: bool


class FieldGridOut(BaseModel):
    name: str
    units: str
    #: ``(len(lats), len(lons))``, north row first; ``None`` where the
    #: source had no finite value.
    values: list[list[float | None]]
    min: float
    max: float
    #: Every value the same: a fixed placeholder, not a measurement (GFS
    #: has no SST or ocean heat content; see `data.real_gridded`).
    constant: bool


class CycleFields(BaseModel):
    """The storm-centred gridded fields a cycle's models read (0.25 deg),
    for signed-in console users."""

    storm_id: str
    cycle: str
    valid_time: datetime
    #: Forecast hour of the NWP file: 6 for the live path's ``t-6`` ``f006``.
    nwp_lead_hours: int
    source: str
    #: Grid point latitudes (north first) and longitudes (-180..180).
    lats: list[float]
    lons: list[float]
    fields: list[FieldGridOut]


class SatelliteImage(BaseModel):
    """One GOES infrared band around the storm at a cycle's fix, for
    signed-in console users. Imagery only: no model reads GOES yet."""

    storm_id: str
    cycle: str
    satellite: str
    channel: Literal["ir", "wv"]
    band: int
    wavelength_um: float
    scan_start: datetime
    center_lat: float
    center_lon: float
    #: Pixels a side; about ``pixel_km`` each near the sub-satellite point.
    size: int
    pixel_km: float
    #: ``[lon, lat]`` of the top-left, top-right, bottom-right and
    #: bottom-left pixels, from the scan's projection: where a map puts the
    #: image. Empty when unknown.
    corners: list[list[float]] = Field(default_factory=list)
    #: Brightness temperature range the bytes scale over, K.
    min_k: float
    max_k: float
    #: ``size * size`` bytes, base64, north row first: ``0..254`` maps
    #: linearly onto ``min_k..max_k``; ``255`` is a pixel the quality flag
    #: rejected.
    data_b64: str


class StormSummary(BaseModel):
    storm_id: str
    #: The storm's public name (e.g. "Fay"), when the source carries one --
    #: None for an unnamed archive storm or a fully synthetic demo storm,
    #: never a fabricated placeholder.
    name: str | None = None
    season: int
    active: bool
    latest_fix: FixOut
    peak_wind_kt: float
    last_cycle: str | None = None
    #: Two-letter ATCF basin code, e.g. "AL"/"EP" -- a direct slice of
    #: storm_id (see `data.atcf.storm_basin`), not a new data source.
    basin: str
    #: False for any basin the served models haven't all trained on and
    #: beaten persistence in (`ModelRegistry.verified_basins`) -- real storm
    #: data, but out of distribution for at least one model the forecast
    #: may combine.
    trained_basin: bool
    #: Where the track comes from: ``live`` (NHC's current feed),
    #: ``season_archive`` (an ended storm of a season HURDAT2 doesn't cover
    #: yet, from its newest archived working b-deck) or ``hurdat2`` (the
    #: final best track). None from the demo state.
    track_source: Literal["live", "season_archive", "hurdat2"] | None = None


class StormDetail(StormSummary):
    history: list[FixOut]
    cycles: list[str]


class RunCycleRequest(BaseModel):
    cycle: str = Field(description="Cycle label, e.g. '20260806_06Z'")
    lat: float | None = Field(default=None, description="Override fix latitude")
    lon: float | None = Field(default=None, description="Override fix longitude")
    wind_kt: float | None = Field(default=None, description="Override fix max wind (kt)")
    members: int = Field(
        default=DEFAULT_ENSEMBLE_MEMBERS,
        ge=1,
        le=DEFAULT_ENSEMBLE_MEMBERS,
        description=(
            "Ensemble members to request, at most the full ensemble the "
            f"scheduler runs ({DEFAULT_ENSEMBLE_MEMBERS}). `run_cycle` only ever "
            "applies this as a cap, never as a way to ask for more, so a larger "
            "number used to be accepted here and then silently reduced (#187) -- "
            "it is refused instead. Under load shedding the served count can "
            "still be lower than this; that case is flagged on the cycle itself."
        ),
    )
    worst_case: bool = False
    coastline_lat: float | None = None
    coastline_lon: float | None = None
    replace: bool = Field(
        default=False,
        description=(
            "Re-run a cycle that already exists. Honoured only for an operator "
            "(ANEMOI_OPERATOR_USER_IDS); anyone else gets 409 for an existing cycle."
        ),
    )


class ModelVersionOut(BaseModel):
    name: str
    version: int
    stage: str
    run_id: str
    metrics: dict[str, float]
    created_at: datetime
    tags: dict[str, str]
    input_flavor: str
    latent_signature: str | None
    checkpoint_uri: str | None


class RegistryEntry(BaseModel):
    model: str
    latest: ModelVersionOut | None
    production: ModelVersionOut | None
    versions: list[ModelVersionOut]


class TensorOut(BaseModel):
    name: str
    shape: list[int]


class LayerOut(BaseModel):
    path: str
    type: str
    depth: int
    output_shape: list[int] | None
    own_params: int
    total_params: int


class ArchitectureOut(BaseModel):
    """What a model version is made of (`models.architecture.describe`):
    built from its ``arch_params`` tag, one example input of the shape
    training feeds it, every module's output shape and parameters."""

    model: str
    #: The version described; None when no registered version has
    #: ``arch_params`` and the builder's defaults were used.
    version: int | None
    stage: str | None
    arch_params: dict[str, Any]
    defaults: bool
    batched: bool
    input_dim: int
    latent_dim: int
    lead_hours: list[int]
    output_dim: int
    inputs: list[TensorOut]
    outputs: list[TensorOut]
    layers: list[LayerOut]
    total_params: int
    trainable_params: int


class ActivePin(BaseModel):
    label: str
    latent_signature: str
    members: dict[str, int]


class FeatureDriftOut(BaseModel):
    name: str
    standardized_shift: float
    variance_ratio: float
    drifted: bool


class DriftReportOut(BaseModel):
    """``DriftReport`` plus the API-level context (model, flavor, when) it
    does not itself carry -- drift is reported per model on request, not
    stored on the dataclass."""

    model: str
    flavor: str
    generated_at: datetime
    features: list[FeatureDriftOut]
    n_live: int
    alert: bool
    summary: str


class SkewReportOut(BaseModel):
    lead_hours: int
    n: int
    window_start: datetime
    window_end: datetime
    mean_track_delta_nm: float
    mean_abs_intensity_delta_kt: float
    intensity_bias_kt: float
    alert: bool
    reasons: list[str]


class LeadCalibrationOut(BaseModel):
    """Real served-product calibration for one (lead, product) pair
    (#166's live-monitoring follow-up) -- was the cone/intensity band
    this system actually served right, once the real truth became
    known. ``containment_rate`` is ``None`` (not 0.0) only when
    ``n_cases`` is 0 -- no real sample has resolved for this lead yet.
    Once ``n_cases >= 1`` it is a real numeric rate even when too low
    to trust; ``verdict`` is ``"not enough data"`` in that case -- see
    ``monitoring.calibration_audit.MIN_CASES``."""

    lead_hours: int
    quantity: str = Field(description="'cone' or 'intensity'")
    n_cases: int
    containment_rate: float | None
    nominal_rate: float
    #: Ensemble-size range behind this rate (#188). Raising the default
    #: 20 -> 50 makes the corpus heterogeneous, and the two carry different
    #: finite-member containment biases, so a rate aggregated across both
    #: means less near the verdict margin than one from a single size.
    ensemble_size_min: int | None = None
    ensemble_size_max: int | None = None
    verdict: str = Field(
        description="'too narrow', 'too wide', 'calibrated', or 'not enough data'"
    )


class LeadEnsembleCalibrationOut(BaseModel):
    """Spread-skill and the intensity rank histogram for one lead, over
    audited cycles that kept their ensemble members
    (`monitoring.calibration_audit.calibrate_ensemble`). Ratios are
    spread / RMSE: near 1 is consistent with calibration, well below 1
    with an over-confident ensemble."""

    lead_hours: int
    n_cases: int
    track_spread_nm: float | None
    track_rmse_nm: float | None
    track_ratio: float | None
    wind_spread_kt: float | None
    wind_rmse_kt: float | None
    wind_ratio: float | None
    #: Where the observed intensity fell among the members, in equal bins
    #: from below every member (first) to above every member (last).
    wind_rank_histogram: list[int]


class RetrainJobOut(BaseModel):
    model: str
    reason: str
    mode: str
    cascaded: bool
    note: str
    trigger_tag: str


class DegradedFlagRef(BaseModel):
    """One entry in the documented flag vocabulary (see docs/api.md)."""

    pattern: str
    meaning: str
    severity: str


class HealthOut(BaseModel):
    status: str
    api_version: str
    anemoi_version: str
    torch_available: bool
    #: "demo" (synthetic storms/models, always available) or "real"
    #: (real HURDAT2 storms + real trained models via #78/#85) -- which
    #: `deps.state_dependency` is currently serving, so a client (the
    #: console frontend) can label data honestly instead of always
    #: saying "demo" even once real state is opted into.
    state_mode: str
