import { apiFetch } from './client';
import type {
	ActivePin,
	ArchitectureOut,
	CycleAnalysis,
	CycleFields,
	CycleResult,
	DriftReportOut,
	HealthOut,
	LeadCalibrationOut,
	LeadEnsembleCalibrationOut,
	ModelCatalog,
	RegistryEntry,
	RetrainJobOut,
	RunCycleRequest,
	SatelliteImage,
	ScheduleOut,
	SkewReportOut,
	SourceOut,
	StormDetail,
	StormSummary
} from './types';

export const health = () => apiFetch<HealthOut>('/v1/health');
export const getModels = () => apiFetch<ModelCatalog>('/v1/models');
export const getSources = () => apiFetch<SourceOut[]>('/v1/sources');

export const getSchedule = (date: string, worstCase = false) =>
	apiFetch<ScheduleOut>('/v1/schedule', { query: { date, worst_case: worstCase } });

export const listStorms = () => apiFetch<StormSummary[]>('/v1/storms');
/** `fresh` skips anemoi-api-real's KV read cache (docker/api/src/readCache.ts)
 * -- for the read right after a cycle run, which must see that run. */
export const getStorm = (stormId: string, { fresh = false }: { fresh?: boolean } = {}) =>
	apiFetch<StormDetail>(`/v1/storms/${stormId}`, {
		headers: fresh ? { 'Cache-Control': 'no-cache' } : undefined
	});

export const runCycle = (stormId: string, body: RunCycleRequest) =>
	apiFetch<CycleResult>(`/v1/storms/${stormId}/cycles`, {
		method: 'POST',
		body: JSON.stringify(body)
	});

export const getCycle = (stormId: string, cycle: string) =>
	apiFetch<CycleResult>(`/v1/storms/${stormId}/cycles/${cycle}`);

/** Signed-in users only (anemoi-api-real's gate, docker/api/src/routing.ts). */
export const getCycleAnalysis = (stormId: string, cycle: string) =>
	apiFetch<CycleAnalysis>(`/v1/storms/${stormId}/cycles/${cycle}/analysis`);
/** Signed-in users only. */
export const getCycleFields = (stormId: string, cycle: string) =>
	apiFetch<CycleFields>(`/v1/storms/${stormId}/cycles/${cycle}/fields`);
/** Signed-in users only. The first read of each image fetches it from NOAA (seconds). */
export const getCycleSatellite = (stormId: string, cycle: string, channel: 'ir' | 'wv' = 'ir') =>
	apiFetch<SatelliteImage>(`/v1/storms/${stormId}/cycles/${cycle}/satellite`, { query: { channel } });

export const listRegistry = () => apiFetch<RegistryEntry[]>('/v1/registry');
export const getModelRegistry = (model: string) => apiFetch<RegistryEntry>(`/v1/registry/${model}`);
export const getActivePin = () => apiFetch<ActivePin | null>('/v1/registry/pins/active');
/** Signed-in users only (anemoi-api-real's gate, docker/api/src/routing.ts). */
export const getArchitecture = (model: string, version?: number) =>
	apiFetch<ArchitectureOut>(`/v1/registry/${model}/architecture`, { query: { version } });

export const getDriftAll = () => apiFetch<DriftReportOut[]>('/v1/monitoring/drift');
export const getDrift = (model: string) => apiFetch<DriftReportOut>(`/v1/monitoring/drift/${model}`);
export const getSkew = (leadHours = 48) =>
	apiFetch<SkewReportOut>('/v1/monitoring/skew', { query: { lead_hours: leadHours } });
export const getCalibration = () => apiFetch<LeadCalibrationOut[]>('/v1/monitoring/calibration');
/** Signed-in users only. */
export const getEnsembleCalibration = () =>
	apiFetch<LeadEnsembleCalibrationOut[]>('/v1/monitoring/ensemble-calibration');

export const getRetrainTriggers = () => apiFetch<RetrainJobOut[]>('/v1/retraining/triggers');
