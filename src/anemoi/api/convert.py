"""Dataclass -> Pydantic conversion. Kept separate from the routers so a
router's job stays "parse request, call the domain layer, convert result" --
never re-deriving a field the dataclass already computed.
"""

from __future__ import annotations

from ..branding import FUSION_COLOR, GODS, STRUCTURAL_COLORS, WindGod
from ..data import sources
from ..data.sources import DataSource
from ..inference.cycle import CycleOutput
from ..inference.scheduler import CyclePlan
from ..monitoring.calibration_audit import LeadProductCalibration
from ..monitoring.drift import DriftReport
from ..monitoring.skew import SkewReport
from ..tracking.registry import ModelVersion
from ..training.triggers import RetrainJob
from . import schemas as s


def god_out(g: WindGod) -> s.WindGodOut:
    return s.WindGodOut(
        slug=g.slug,
        name=g.name,
        direction=g.direction,
        color=g.color,
        architecture=g.architecture,
        module=g.module.value,
        persona=g.persona,
    )


def model_catalog() -> s.ModelCatalog:
    return s.ModelCatalog(
        gods=[god_out(g) for g in GODS],
        fusion_color=FUSION_COLOR,
        structural_colors=dict(STRUCTURAL_COLORS),
    )


def source_out(src: DataSource) -> s.SourceOut:
    return s.SourceOut(
        key=src.key,
        provider=src.provider,
        role=src.role,
        is_operational=src.is_operational,
        typical_latency_minutes=src.typical_latency.total_seconds() / 60.0,
        max_latency_minutes=src.max_latency.total_seconds() / 60.0,
        fmt=src.fmt,
        retention=src.retention,
        notes=src.notes,
        used_by=list(sources.used_by(src.key)),
    )


def cycle_plan_out(plan: CyclePlan) -> s.CyclePlanOut:
    return s.CyclePlanOut(
        label=plan.label,
        target_time=plan.target_time,
        cycle_start=plan.cycle_start,
        advisory_deadline=plan.advisory_deadline,
        core_ready_target=plan.core_ready_target,
        spread_ready_target=plan.spread_ready_target,
        spread_ready_max=plan.spread_ready_max,
        margin_target_minutes=plan.margin_target.total_seconds() / 60.0,
        margin_max_minutes=plan.margin_max.total_seconds() / 60.0,
        meets_advisory_deadline=plan.meets_advisory_deadline,
        vitals_estimated=plan.vitals_estimated,
        load_shed=plan.load_shed,
        degraded=plan.degraded,
        stages=[
            s.StageOut(
                stage=st.stage.value, start=st.start, end_target=st.end_target, end_max=st.end_max,
            )
            for st in plan.stages
        ],
    )


def cycle_payload_out(output: CycleOutput) -> s.CyclePayload:
    return s.CyclePayload.model_validate(output.payload())


def cycle_products_out(output: CycleOutput) -> s.CycleProducts:
    det = output.deterministic
    track = [
        s.TrackPointOut(
            lead_hours=lh, lat=round(float(lat), 3), lon=round(float(lon), 3),
            wind_kt=round(float(w), 1),
        )
        for lh, lat, lon, w in zip(det.lead_hours, det.lats, det.lons, det.winds_kt, strict=True)
    ]
    per_model_tracks = {
        name: [
            s.TrackPointOut(
                lead_hours=lh, lat=round(float(row[0]), 3), lon=round(float(row[1]), 3),
                wind_kt=round(float(row[2]), 1),
            )
            for lh, row in zip(det.lead_hours, abs_pred, strict=True)
        ]
        for name, abs_pred in det.per_model_tracks.items()
    }
    pdf = [
        s.IntensityPercentiles(
            lead_hours=lead,
            p10=round(pct[10], 1),
            p25=round(pct[25], 1),
            p50=round(pct[50], 1),
            p75=round(pct[75], 1),
            p90=round(pct[90], 1),
        )
        for lead, pct in output.products.intensity_pdf.items()
    ]
    return s.CycleProducts(
        deterministic_track=track,
        contributors=dict(det.contributors),
        per_model_tracks=per_model_tracks,
        missing_model_reasons=dict(det.missing_model_reasons),
        intensity_pdf=pdf,
        landfall_probability=output.products.landfall_probability,
        notes=list(output.products.notes),
        degraded=output.products.degraded,
    )


def cycle_result_out(storm_id: str, output: CycleOutput | s.CycleResult) -> s.CycleResult:
    if isinstance(output, s.CycleResult):
        return output  # restored from durable storage, already in served form (#175)
    return s.CycleResult(
        storm_id=storm_id,
        payload=cycle_payload_out(output),
        products=cycle_products_out(output),
        on_time=output.on_time,
        run=(
            s.RunInfoOut(source=output.run.source, overrides=list(output.run.overrides))
            if output.run is not None
            else None
        ),
        provenance=provenance_out(output),
    )


def provenance_out(output: CycleOutput) -> s.ProvenanceOut | None:
    p = output.provenance
    if p is None:
        return None
    fix = p["fix"]
    det = output.deterministic
    return s.ProvenanceOut(
        fix_source=p["fix_source"],
        fix=s.FixOut(
            valid_time=fix.valid_time, lat=fix.lat, lon=fix.lon, max_wind_kt=fix.max_wind_kt,
            min_pressure_mb=fix.min_pressure_mb, quality=fix.quality.value,
        ),
        model_versions=dict(det.model_versions),
        fusion=det.fusion,
        gridded_source=det.gridded_source,
        nwp_cycle=p["nwp"].nwp_cycle if p.get("nwp") is not None else None,
        nwp_forecast_hour=p["nwp"].forecast_hour if p.get("nwp") is not None else None,
        input_skew=dict(det.input_skew),
        basin=p["basin"],
        trained_basin=p["trained_basin"],
        started_at=p["started_at"],
        git_sha=p.get("git_sha"),
        config_sha256=p["config_sha256"],
    )


def model_version_out(v: ModelVersion) -> s.ModelVersionOut:
    return s.ModelVersionOut(
        name=v.name,
        version=v.version,
        stage=v.stage.value,
        run_id=v.run_id,
        metrics=dict(v.metrics),
        created_at=v.created_at,
        tags=dict(v.tags),
        input_flavor=v.input_flavor.value,
        latent_signature=v.latent_signature,
        checkpoint_uri=v.checkpoint_uri,
    )


def drift_report_out(model: str, flavor: str, report: DriftReport) -> s.DriftReportOut:
    from datetime import UTC, datetime

    return s.DriftReportOut(
        model=model,
        flavor=flavor,
        generated_at=datetime.now(UTC),
        features=[
            s.FeatureDriftOut(
                name=f.name,
                standardized_shift=round(f.standardized_shift, 3),
                variance_ratio=round(f.variance_ratio, 3),
                drifted=f.drifted,
            )
            for f in report.features
        ],
        n_live=report.n_live,
        alert=report.alert,
        summary=report.summary(),
    )


def skew_report_out(report: SkewReport) -> s.SkewReportOut:
    return s.SkewReportOut(
        lead_hours=report.lead_hours,
        n=report.n,
        window_start=report.window_start,
        window_end=report.window_end,
        mean_track_delta_nm=round(report.mean_track_delta_nm, 2),
        mean_abs_intensity_delta_kt=round(report.mean_abs_intensity_delta_kt, 2),
        intensity_bias_kt=round(report.intensity_bias_kt, 2),
        alert=report.alert,
        reasons=list(report.reasons),
    )


def calibration_out(report: LeadProductCalibration) -> s.LeadCalibrationOut:
    return s.LeadCalibrationOut(
        lead_hours=report.lead_hours,
        quantity=report.quantity,
        n_cases=report.n_cases,
        containment_rate=(
            round(report.containment_rate, 3) if report.containment_rate is not None else None
        ),
        nominal_rate=report.nominal_rate,
        verdict=report.verdict,
        ensemble_size_min=report.ensemble_size_min,
        ensemble_size_max=report.ensemble_size_max,
    )


def retrain_job_out(job: RetrainJob) -> s.RetrainJobOut:
    return s.RetrainJobOut(
        model=job.model,
        reason=job.reason.value,
        mode=job.mode.value,
        cascaded=job.cascaded,
        note=job.note,
        trigger_tag=job.trigger_tag.value,
    )


def _track_points(lead_hours, lats, lons, winds) -> list[s.TrackPointOut]:
    return [
        s.TrackPointOut(
            lead_hours=lh, lat=round(float(lat), 3), lon=round(float(lon), 3),
            wind_kt=round(float(w), 1),
        )
        for lh, lat, lon, w in zip(lead_hours, lats, lons, winds, strict=True)
    ]


def cycle_analysis_out(storm_id: str, output: CycleOutput) -> s.CycleAnalysis:
    """The signed-in analysis view of a cycle (`schemas.CycleAnalysis`)."""
    from ..data.features import FEATURE_NAMES

    det = output.deterministic
    env = det.env_features
    env_out = (
        [] if env is None
        else [
            s.EnvFeatureOut(name=name, value=round(float(v), 3))
            for name, v in zip(FEATURE_NAMES, env, strict=True)
        ]
    )
    fallback = any(flag.startswith("spread_fallback:") for flag in output.flags)
    return s.CycleAnalysis(
        storm_id=storm_id,
        cycle=output.label,
        lead_hours=list(det.lead_hours),
        fusion=det.fusion,
        fusion_weights_by_lead={
            name: [round(float(w), 4) for w in row]
            for name, row in det.fusion_weights_by_lead.items()
        },
        env_features=env_out,
        ensemble_basis="climatological" if fallback else "diffusion",
        members=[
            s.EnsembleMemberOut(
                member_id=m.member_id,
                track=_track_points(m.lead_hours, m.lats, m.lons, m.winds_kt),
            )
            for m in output.members
        ],
        has_fields=output.fields is not None,
    )


#: Units of each `GriddedFields` array, in the order the view lists them.
FIELD_UNITS: dict[str, str] = {
    "mslp": "hPa",
    "z500": "m",
    "u850": "m/s",
    "v850": "m/s",
    "u200": "m/s",
    "v200": "m/s",
    "rh700": "%",
    "t700": "K",
    "sst": "°C",
    "ohc": "kJ/cm²",
}


def cycle_fields_out(
    storm_id: str, cycle: str, fields, center_lat: float, center_lon: float,
) -> s.CycleFields:
    """A cycle's `GriddedFields` with grid coordinates (`schemas.CycleFields`)."""
    import numpy as np

    from ..data.real_gridded import crop_box_coords

    grids = []
    for name, units in FIELD_UNITS.items():
        arr = np.asarray(getattr(fields, name), dtype=float)
        finite = arr[np.isfinite(arr)]
        lo = float(finite.min()) if finite.size else 0.0
        hi = float(finite.max()) if finite.size else 0.0
        grids.append(s.FieldGridOut(
            name=name, units=units,
            values=[[round(float(v), 2) if np.isfinite(v) else None for v in row] for row in arr],
            min=round(lo, 2), max=round(hi, 2), constant=hi == lo,
        ))
    lats, lons = crop_box_coords(center_lat, center_lon, fields.mslp.shape)
    return s.CycleFields(
        storm_id=storm_id, cycle=cycle, valid_time=fields.valid_time,
        nwp_lead_hours=int(getattr(fields, "nwp_lead_hours", 0)),
        source=str(getattr(fields, "source", "") or ""),
        lats=[round(v, 3) for v in lats], lons=[round(v, 3) for v in lons],
        fields=grids,
    )


def satellite_image_out(
    storm_id: str, cycle: str, channel: str, image, center_lat: float, center_lon: float,
) -> s.SatelliteImage:
    """A `data.real_goes.GoesImage` quantised to one byte a pixel."""
    import base64

    import numpy as np

    from ..data.real_goes import DISPLAY_CHANNELS, DISPLAY_PIXEL_KM

    values = np.asarray(image.values, dtype=float)
    finite = np.isfinite(values)
    lo = float(values[finite].min()) if finite.any() else 0.0
    hi = float(values[finite].max()) if finite.any() else 0.0
    span = hi - lo or 1.0
    scaled = np.where(finite, np.round((values - lo) / span * 254.0), 255.0).astype(np.uint8)
    return s.SatelliteImage(
        storm_id=storm_id, cycle=cycle, satellite=image.satellite,
        channel=channel, band=image.band, wavelength_um=DISPLAY_CHANNELS[channel][1],
        scan_start=image.scan_start, center_lat=center_lat, center_lon=center_lon,
        size=values.shape[0], pixel_km=DISPLAY_PIXEL_KM,
        corners=[list(c) for c in getattr(image, "corners", ())],
        min_k=lo, max_k=hi,  # unrounded: the bytes decode against exactly these
        data_b64=base64.b64encode(scaled.tobytes()).decode("ascii"),
    )


def ensemble_calibration_out(report) -> s.LeadEnsembleCalibrationOut:
    def r(v, nd=2):
        return None if v is None else round(float(v), nd)

    return s.LeadEnsembleCalibrationOut(
        lead_hours=report.lead_hours, n_cases=report.n_cases,
        track_spread_nm=r(report.track_spread_nm, 1), track_rmse_nm=r(report.track_rmse_nm, 1),
        track_ratio=r(report.track_ratio, 3),
        wind_spread_kt=r(report.wind_spread_kt, 1), wind_rmse_kt=r(report.wind_rmse_kt, 1),
        wind_ratio=r(report.wind_ratio, 3),
        wind_rank_histogram=list(report.wind_rank_histogram),
    )
