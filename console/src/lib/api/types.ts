/**
 * TypeScript mirror of `anemoi.api.schemas` (see the wiki's API page in the
 * anemoi repo). Field names match the FastAPI response models exactly --
 * `CyclePayload` in particular is byte-for-byte the CLI's dissemination
 * JSON, so keep it that way rather than "improving" field names here.
 */

export interface WindGodOut {
	slug: string;
	name: string;
	direction: string;
	color: string;
	architecture: string;
	module: string;
	persona: string;
}

export interface ModelCatalog {
	gods: WindGodOut[];
	fusion_color: string;
	structural_colors: Record<string, string>;
}

export interface SourceOut {
	key: string;
	provider: string;
	role: 'operational' | 'pretrain_only' | 'labels_only';
	is_operational: boolean;
	typical_latency_minutes: number;
	max_latency_minutes: number;
	fmt: string;
	retention: string;
	notes: string;
	/** Who uses the source today, in a fixed order: the models that read it
	 * as an input (`lstm`, `cnn`, `transformer`, `gnn`, `pinn`), then
	 * `labels`, then `verification` (kept for verifying forecasts, never a
	 * model input). `[]`: registered, and nothing uses it yet. `role` is
	 * what a source may be used for; this is what uses it.
	 *
	 * Optional because the API and the console deploy separately: an API
	 * from before the field leaves it out, and that is "unknown", not
	 * "unused". */
	used_by?: string[];
}

export interface StageOut {
	stage: string;
	start: string;
	end_target: string;
	end_max: string;
}

export interface CyclePlanOut {
	label: string;
	target_time: string;
	cycle_start: string;
	advisory_deadline: string;
	core_ready_target: string;
	spread_ready_target: string;
	spread_ready_max: string;
	margin_target_minutes: number;
	margin_max_minutes: number;
	meets_advisory_deadline: boolean;
	vitals_estimated: boolean;
	load_shed: boolean;
	degraded: boolean;
	stages: StageOut[];
}

export interface ScheduleOut {
	date: string;
	worst_case: boolean;
	plans: CyclePlanOut[];
}

export interface ConeSegmentOut {
	lead_hours: number;
	lat: number;
	lon: number;
	radius_nm: number;
	basis: 'ensemble' | 'climatology';
}

/** Exact shape of CycleOutput.payload() -- the dissemination JSON. */
export interface CyclePayload {
	cycle: string;
	issued_at: string;
	advisory_deadline: string;
	nwp_cycle_lag_hours: number;
	vitals: 'observed' | 'estimated';
	ensemble_size: number;
	rapid_intensification: boolean;
	ri_probability: number;
	/**
	 * 95% Wilson bounds on `ri_probability`, and whether they span the 30%
	 * alert threshold (#188). Null on cycles served before that landed --
	 * those are still readable from durable storage, so this is "not
	 * recorded", not "zero".
	 */
	ri_probability_lo: number | null;
	ri_probability_hi: number | null;
	ri_uncertain: boolean | null;
	cone: ConeSegmentOut[];
	flags: string[];
	/** The real coastal reference point `landfall_probability` was computed
	 * against -- null whenever the run_cycle request didn't supply one. */
	coastline_lat: number | null;
	coastline_lon: number | null;
}

export interface IntensityPercentiles {
	lead_hours: number;
	p10: number;
	p25: number;
	p50: number;
	p75: number;
	p90: number;
}

export interface TrackPointOut {
	lead_hours: number;
	lat: number;
	lon: number;
	wind_kt: number;
}

export interface CycleProducts {
	deterministic_track: TrackPointOut[];
	contributors: Record<string, number>;
	/** Each contributing Group 1 model's own track, keyed by architecture
	 * slug (lstm/cnn/transformer/gnn/pinn) -- real, not derived; empty for
	 * the synthetic fallback and demo cycles. */
	per_model_tracks: Record<string, TrackPointOut[]>;
	/** Why each Group 1 model that *isn't* in `contributors`/`per_model_tracks`
	 * was skipped, keyed the same way (architecture slug) -- real, not
	 * derived after the fact. Empty for the synthetic fallback and demo
	 * cycles. */
	missing_model_reasons: Record<string, string>;
	intensity_pdf: IntensityPercentiles[];
	landfall_probability: number | null;
	notes: string[];
	degraded: boolean;
}

/** Who ran a cycle and what they changed (#212). `scheduled` is the
 * official run; `manual` fills a cycle nothing ran, until the scheduled run
 * replaces it. */
export interface RunInfo {
	source: 'scheduled' | 'manual';
	overrides: string[];
}

/** What a cycle actually ran on (#214). */
export interface ProvenanceOut {
	fix_source: 'tcvitals' | 'archived_bdeck' | 'final_best_track' | 'extrapolated' | 'persisted';
	fix: FixOut;
	model_versions: Record<string, number>;
	fusion: string;
	gridded_source: string | null;
	basin: string;
	trained_basin: boolean;
	started_at: string;
	git_sha: string | null;
	config_sha256: string;
}

export interface CycleResult {
	storm_id: string;
	payload: CyclePayload;
	products: CycleProducts;
	on_time: boolean;
	/** `null` for a cycle stored before #212. */
	run?: RunInfo | null;
	/** `null` for a cycle stored before #214. */
	provenance?: ProvenanceOut | null;
}

export interface FixOut {
	valid_time: string;
	lat: number;
	lon: number;
	max_wind_kt: number;
	min_pressure_mb: number;
	quality: 'working' | 'final' | 'emulated' | 'estimated';
}

export interface StormSummary {
	storm_id: string;
	/** The storm's public name (e.g. "Fay"), when the source carries one --
	 * null for an unnamed archive storm or a fully synthetic demo storm. */
	name: string | null;
	season: number;
	active: boolean;
	latest_fix: FixOut;
	peak_wind_kt: number;
	last_cycle: string | null;
	/** Two-letter ATCF basin code, e.g. "AL"/"EP" -- a direct slice of storm_id. */
	basin: string;
	/** False for any basin outside the Atlantic -- real storm data, but
	 * out-of-distribution for every currently trained model (see wiki). */
	trained_basin: boolean;
	/** Where the track comes from: `live` (NHC's current feed),
	 * `season_archive` (an ended storm of a season HURDAT2 doesn't cover yet,
	 * from its newest archived working b-deck) or `hurdat2` (final best
	 * track). Absent from the demo API and from an API older than this field. */
	track_source?: 'live' | 'season_archive' | 'hurdat2' | null;
}

export interface StormDetail extends StormSummary {
	history: FixOut[];
	cycles: string[];
}

export interface RunCycleRequest {
	cycle: string;
	lat?: number | null;
	lon?: number | null;
	wind_kt?: number | null;
	members?: number;
	worst_case?: boolean;
	coastline_lat?: number | null;
	coastline_lon?: number | null;
	/** Re-run an existing cycle -- operators only (#212). */
	replace?: boolean;
}

export interface ModelVersionOut {
	name: string;
	version: number;
	stage: 'none' | 'staging' | 'production' | 'archived';
	run_id: string;
	metrics: Record<string, number>;
	created_at: string;
	tags: Record<string, string>;
	input_flavor: string;
	latent_signature: string | null;
	checkpoint_uri: string | null;
}

export interface RegistryEntry {
	model: string;
	latest: ModelVersionOut | null;
	production: ModelVersionOut | null;
	versions: ModelVersionOut[];
}

export interface TensorOut {
	name: string;
	shape: number[];
}

export interface LayerOut {
	/** Dotted module path from the model's root; "" is the model itself. */
	path: string;
	type: string;
	depth: number;
	output_shape: number[] | null;
	own_params: number;
	total_params: number;
}

/** `GET /v1/registry/{model}/architecture` -- signed-in users only. */
export interface ArchitectureOut {
	model: string;
	version: number | null;
	stage: string | null;
	arch_params: Record<string, unknown>;
	/** True when described from the builder's defaults, not a version's arch_params. */
	defaults: boolean;
	/** False for the GNN, whose leading dimension is graph nodes. */
	batched: boolean;
	input_dim: number;
	latent_dim: number;
	lead_hours: number[];
	output_dim: number;
	inputs: TensorOut[];
	outputs: TensorOut[];
	layers: LayerOut[];
	total_params: number;
	trainable_params: number;
}

export interface ActivePin {
	label: string;
	latent_signature: string;
	members: Record<string, number>;
}

export interface FeatureDriftOut {
	name: string;
	standardized_shift: number;
	variance_ratio: number;
	drifted: boolean;
}

export interface DriftReportOut {
	model: string;
	flavor: string;
	generated_at: string;
	features: FeatureDriftOut[];
	n_live: number;
	alert: boolean;
	summary: string;
}

export interface SkewReportOut {
	lead_hours: number;
	n: number;
	window_start: string;
	window_end: string;
	mean_track_delta_nm: number;
	mean_abs_intensity_delta_kt: number;
	intensity_bias_kt: number;
	alert: boolean;
	reasons: string[];
}

export interface LeadCalibrationOut {
	lead_hours: number;
	quantity: 'cone' | 'intensity';
	n_cases: number;
	containment_rate: number | null;
	nominal_rate: number;
	verdict: 'too narrow' | 'too wide' | 'calibrated' | 'not enough data';
}

export interface RetrainJobOut {
	model: string;
	reason: string;
	mode: string;
	cascaded: boolean;
	note: string;
	trigger_tag: string;
}

export interface HealthOut {
	status: string;
	api_version: string;
	anemoi_version: string;
	torch_available: boolean;
	/** "demo" (synthetic, always available) or "real" (real HURDAT2 storms + real trained models). */
	state_mode: 'demo' | 'real';
}

export interface StreamMessage {
	type: 'cycle' | 'error';
	data?: CycleResult;
	detail?: string;
}

/** Signed-in only (anemoi-api-real's gate): `GET .../cycles/{cycle}/analysis`. */
export interface EnvFeatureOut {
	name: string;
	value: number;
}

export interface EnsembleMemberOut {
	member_id: number;
	track: TrackPointOut[];
}

export interface CycleAnalysis {
	storm_id: string;
	cycle: string;
	lead_hours: number[];
	fusion: string;
	fusion_weights_by_lead: Record<string, number[]>;
	env_features: EnvFeatureOut[];
	ensemble_basis: 'diffusion' | 'climatological';
	members: EnsembleMemberOut[];
	has_fields: boolean;
}

export interface FieldGridOut {
	name: string;
	units: string;
	/** (lats, lons), north row first; null where the source had no value. */
	values: (number | null)[][];
	min: number;
	max: number;
	/** A fixed placeholder, not a measurement. */
	constant: boolean;
}

/** Signed-in only: `GET .../cycles/{cycle}/fields`. */
export interface CycleFields {
	storm_id: string;
	cycle: string;
	valid_time: string;
	nwp_lead_hours: number;
	source: string;
	lats: number[];
	lons: number[];
	fields: FieldGridOut[];
}

/** Signed-in only: `GET .../cycles/{cycle}/satellite`. */
export interface SatelliteImage {
	storm_id: string;
	cycle: string;
	satellite: string;
	channel: 'ir' | 'wv';
	band: number;
	wavelength_um: number;
	scan_start: string;
	center_lat: number;
	center_lon: number;
	size: number;
	pixel_km: number;
	/** [lon, lat] of the top-left, top-right, bottom-right, bottom-left pixels. */
	corners: [number, number][];
	min_k: number;
	max_k: number;
	/** size*size bytes: 0..254 linear over min_k..max_k, 255 = rejected pixel. */
	data_b64: string;
}

/** Signed-in only: `GET /v1/monitoring/ensemble-calibration`. */
export interface LeadEnsembleCalibrationOut {
	lead_hours: number;
	n_cases: number;
	track_spread_nm: number | null;
	track_rmse_nm: number | null;
	track_ratio: number | null;
	wind_spread_kt: number | null;
	wind_rmse_kt: number | null;
	wind_ratio: number | null;
	wind_rank_histogram: number[];
}
