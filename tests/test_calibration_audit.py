"""Real served-product calibration monitor (monitoring.calibration_audit,
#166's live-monitoring follow-up)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from anemoi.api.schemas import (
    ConeSegmentOut,
    CyclePayload,
    CycleProducts,
    CycleResult,
    IntensityPercentiles,
)
from anemoi.data.besttrack import Fix, TrackQuality
from anemoi.monitoring.calibration_audit import (
    CALIBRATION_SAMPLES_KEY,
    CONE_NOMINAL_RATE,
    INTENSITY_NOMINAL_RATE,
    MIN_CASES,
    CalibrationSample,
    audit_cycle,
    audit_due,
    audit_storm,
    calibrate_products,
    load_calibration_samples,
    save_calibration_samples,
)
from anemoi.tracking.checkpoint_store import CheckpointStore, S3Config

_TARGET = datetime(2026, 9, 1, 0, tzinfo=UTC)
_CONFIG = S3Config(
    endpoint_url="https://example.r2.cloudflarestorage.com",
    bucket="anemoi-checkpoints", access_key_id="key", secret_access_key="secret",
)


class _FakeClient:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key, local_path):
        self.objects[key] = local_path.read_bytes()

    def get(self, key, local_path):
        local_path.write_bytes(self.objects[key])

    def exists(self, key):
        return key in self.objects

    def list_keys(self, prefix):
        return sorted(k for k in self.objects if k.startswith(prefix))


def _fix(valid_time: datetime, lat: float, lon: float, wind_kt: float = 60.0) -> Fix:
    return Fix(
        storm_id="AL012026", valid_time=valid_time, lat=lat, lon=lon,
        max_wind_kt=wind_kt, min_pressure_mb=985.0, quality=TrackQuality.WORKING,
    )


def _result(
    lead_hours=(12, 24),
    cone=None,
    pdf=None,
    label="20260901_00Z",
) -> CycleResult:
    cone = cone if cone is not None else [
        ConeSegmentOut(lead_hours=h, lat=20.0, lon=-60.0, radius_nm=50.0, basis="ensemble")
        for h in lead_hours
    ]
    pdf = pdf if pdf is not None else [
        IntensityPercentiles(lead_hours=h, p10=50.0, p25=55.0, p50=60.0, p75=65.0, p90=70.0)
        for h in lead_hours
    ]
    return CycleResult(
        storm_id="AL012026",
        payload=CyclePayload(
            cycle=label, issued_at=_TARGET, advisory_deadline=_TARGET + timedelta(hours=3),
            nwp_cycle_lag_hours=6, vitals="observed", ensemble_size=20,
            rapid_intensification=False, ri_probability=0.0, cone=cone, flags=[],
        ),
        products=CycleProducts(
            deterministic_track=[], contributors={"lstm": 1.0}, per_model_tracks={},
            missing_model_reasons={}, intensity_pdf=pdf, landfall_probability=None,
            notes=[], degraded=False,
        ),
        on_time=True,
    )


def test_audit_due_exactly_at_the_leads_own_real_valid_time():
    assert not audit_due(_TARGET, 12, _TARGET + timedelta(hours=11, minutes=59))
    assert audit_due(_TARGET, 12, _TARGET + timedelta(hours=12))
    assert audit_due(_TARGET, 12, _TARGET + timedelta(hours=13))


def test_audit_cycle_scores_a_real_cone_hit_and_a_real_intensity_hit():
    """Truth lands inside both the served cone radius and the served
    p10-p90 band -- both real product checks should read as hits."""
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.05, lon=-60.05, wind_kt=62.0)
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    assert len(samples) == 1
    s = samples[0]
    assert s.lead_hours == 12
    assert s.cone_basis == "ensemble"
    assert s.cone_hit is True
    assert s.intensity_hit is True


def test_audit_cycle_scores_a_real_cone_miss_and_a_real_intensity_miss():
    """Truth lands well outside both the served cone radius and the
    served p10-p90 band -- both should read as real misses."""
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=25.0, lon=-65.0, wind_kt=120.0)
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    assert len(samples) == 1
    assert samples[0].cone_hit is False
    assert samples[0].intensity_hit is False


def test_audit_cycle_skips_a_lead_not_yet_due():
    result = _result(lead_hours=(12, 120))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0)
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    # Only the 12h lead is due at now=+12h; 120h isn't, and has no real
    # truth fix anyway.
    assert [s.lead_hours for s in samples] == [12]


def test_audit_cycle_skips_a_due_lead_with_no_real_truth_fix_yet():
    """Due by wall-clock time, but this storm's live feed hasn't produced
    a real fix at this exact synoptic time (yet, or ever) -- must not
    fabricate a sample from a nearby-but-wrong fix."""
    result = _result(lead_hours=(12,))
    samples = audit_cycle(
        "AL012026", result, {}, now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    assert samples == []


def test_audit_cycle_never_re_scores_an_already_audited_lead():
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0)
    already = {"AL012026:20260901_00Z:12"}
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=already,
    )
    assert samples == []


def test_audit_cycle_leaves_cone_hit_none_when_a_lead_has_no_cone_segment():
    """A real absence (e.g. a worst-case plan that skipped the cone for
    this lead) must read as `None`, never fabricated as a hit or a miss."""
    result = _result(
        lead_hours=(12,),
        cone=[],  # no cone segment for this lead at all
        pdf=[IntensityPercentiles(lead_hours=12, p10=50.0, p25=55.0, p50=60.0, p75=65.0, p90=70.0)],
    )
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0, wind_kt=62.0)
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    assert len(samples) == 1
    assert samples[0].cone_hit is None
    assert samples[0].cone_basis is None
    assert samples[0].intensity_hit is True


def test_calibration_samples_round_trip_through_save_and_load(tmp_path):
    samples = [
        CalibrationSample(
            storm_id="AL012026", label="20260901_00Z", lead_hours=12,
            cone_basis="ensemble", cone_hit=True, intensity_hit=False,
            audited_at=_TARGET,
        ),
    ]
    path = tmp_path / "calibration_samples.json"
    save_calibration_samples(samples, path)
    restored = load_calibration_samples(path)
    assert restored == samples


def test_calibration_samples_push_and_pull_through_a_real_durable_store(tmp_path):
    store = CheckpointStore(_CONFIG, client=_FakeClient())
    samples = [
        CalibrationSample(
            storm_id="AL012026", label="20260901_00Z", lead_hours=12,
            cone_basis="ensemble", cone_hit=True, intensity_hit=True,
            audited_at=_TARGET,
        ),
    ]
    save_calibration_samples(samples, tmp_path / "a.json", store)
    assert store.exists(CALIBRATION_SAMPLES_KEY)

    fresh_root = tmp_path / "fresh"
    restored = load_calibration_samples(fresh_root / "b.json", store)
    assert restored == samples


def test_audit_storm_persists_new_samples_and_skips_them_on_a_second_pass(tmp_path):
    store = CheckpointStore(_CONFIG, client=_FakeClient())
    from anemoi.api.cycle_store import save_cycle_result

    result = _result(lead_hours=(12,))
    save_cycle_result(store, result)
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0, wind_kt=62.0)

    first = audit_storm(
        "AL012026", ["20260901_00Z"], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=12),
    )
    assert len(first) == 1

    second = audit_storm(
        "AL012026", ["20260901_00Z"], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=13),
    )
    assert second == []  # already audited -- not re-scored


class _CountingClient(_FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.gets: list[str] = []

    def get(self, key, local_path):
        self.gets.append(key)
        super().get(key, local_path)


def test_audit_storm_does_not_download_a_cycle_with_no_lead_due_yet(tmp_path):
    """Run from the live refresh, this used to download every stored cycle
    of every live storm on each pass. With the lead set known, a cycle none
    of whose leads has come due can be skipped from its label alone."""
    client = _CountingClient()
    store = CheckpointStore(_CONFIG, client=client)
    from anemoi.api.cycle_store import cycle_key, save_cycle_result

    save_cycle_result(store, _result(lead_hours=(12,)))
    samples = audit_storm(
        "AL012026", ["20260901_00Z"], (), store, tmp_path,
        now=_TARGET + timedelta(hours=11), lead_hours=(12,),
    )
    assert samples == []
    assert cycle_key("AL012026", "20260901_00Z") not in client.gets


def test_audit_storm_does_not_download_a_cycle_whose_leads_are_all_audited(tmp_path):
    client = _CountingClient()
    store = CheckpointStore(_CONFIG, client=client)
    from anemoi.api.cycle_store import cycle_key, save_cycle_result

    save_cycle_result(store, _result(lead_hours=(12,)))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0, wind_kt=62.0)
    first = audit_storm(
        "AL012026", ["20260901_00Z"], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=12), lead_hours=(12,),
    )
    assert len(first) == 1

    client.gets.clear()
    second = audit_storm(
        "AL012026", ["20260901_00Z"], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=13), lead_hours=(12,),
    )
    assert second == []
    assert cycle_key("AL012026", "20260901_00Z") not in client.gets


def test_audit_storm_degrades_past_an_unreadable_stored_cycle(tmp_path):
    """A corrupted/missing stored cycle for one label must not sink the
    whole storm's audit pass -- the same per-record degrade contract
    `monitoring.skew_audit.list_operational_records` already uses."""
    store = CheckpointStore(_CONFIG, client=_FakeClient())
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0)
    samples = audit_storm(
        "AL012026", ["does-not-exist"], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=12),
    )
    assert samples == []


@pytest.mark.parametrize(
    ("hits", "quantity", "expected"),
    [
        ([True] * MIN_CASES, "cone", "too wide"),
        ([False] * MIN_CASES, "cone", "too narrow"),
        # 4/5 hits == 0.8 == INTENSITY_NOMINAL_RATE exactly.
        ([True, True, True, True, False], "intensity", "calibrated"),
    ],
)
def test_calibrate_products_real_verdicts(hits, quantity, expected):
    nominal = CONE_NOMINAL_RATE if quantity == "cone" else INTENSITY_NOMINAL_RATE
    samples = [
        CalibrationSample(
            storm_id="AL012026", label=f"c{i}", lead_hours=12,
            cone_basis="ensemble" if quantity == "cone" else None,
            cone_hit=hit if quantity == "cone" else None,
            intensity_hit=hit if quantity == "intensity" else None,
            audited_at=_TARGET,
        )
        for i, hit in enumerate(hits)
    ]
    reports = calibrate_products(samples)
    report = next(r for r in reports if r.quantity == quantity)
    assert report.n_cases == MIN_CASES
    assert report.nominal_rate == nominal
    assert report.verdict == expected


def test_calibrate_products_reports_not_enough_data_below_min_cases():
    samples = [
        CalibrationSample(
            storm_id="AL012026", label="c0", lead_hours=12,
            cone_basis="ensemble", cone_hit=True, intensity_hit=None,
            audited_at=_TARGET,
        ),
    ]
    reports = calibrate_products(samples)
    cone_report = next(r for r in reports if r.quantity == "cone")
    assert cone_report.n_cases == 1
    assert cone_report.verdict == "not enough data"
    intensity_report = next(r for r in reports if r.quantity == "intensity")
    assert intensity_report.n_cases == 0
    assert intensity_report.containment_rate is None
    assert intensity_report.verdict == "not enough data"


def test_calibrate_products_returns_nothing_for_an_empty_corpus():
    assert calibrate_products([]) == []


def test_a_cycle_stored_before_the_ri_interval_still_loads():
    """#188 added ri_probability_lo/hi/ri_uncertain to the *persisted* wire
    shape, not just the response one. Every cycle served before it is still
    in R2 without those fields (#175), including the ones this module reads
    back to score calibration -- so they must parse, as "not recorded",
    rather than failing and silently dropping the system's own history.
    """
    import json

    from anemoi.api import schemas

    fresh = json.loads(_result(lead_hours=(12,)).model_dump_json())
    legacy = json.loads(json.dumps(fresh))
    for field in ("ri_probability_lo", "ri_probability_hi", "ri_uncertain"):
        assert field in legacy["payload"], "the new fields should be persisted going forward"
        del legacy["payload"][field]

    parsed = schemas.CycleResult.model_validate(legacy)
    assert parsed.payload.ri_probability_lo is None
    assert parsed.payload.ri_probability_hi is None
    assert parsed.payload.ri_uncertain is None
    # The rest of the cycle is unaffected -- it is still fully scoreable.
    assert parsed.payload.cone
    assert parsed.payload.cycle == fresh["payload"]["cycle"]


def test_audited_samples_record_the_ensemble_they_were_served_from():
    """#188: raising DEFAULT_ENSEMBLE_MEMBERS 20 -> 50 makes this corpus
    heterogeneous, and the two sizes carry different finite-member
    containment biases (-4.9 and -2.3 points against a 67% nominal). A
    sample that doesn't record its own ensemble size can't be told apart
    later, so a verdict aggregated across both silently mixes them."""
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.05, lon=-60.05, wind_kt=62.0)
    samples = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=13), already_audited=set(),
    )
    assert samples
    assert all(s.ensemble_size == result.payload.ensemble_size for s in samples)


def test_a_sample_persisted_before_ensemble_size_was_tracked_still_loads(tmp_path):
    """The corpus is durable (R2) and predates this field, so a missing key
    must read as genuinely unknown rather than failing the load or being
    assumed to be either size."""
    import json

    path = tmp_path / "calibration_samples.json"
    legacy = {
        "storm_id": "AL012026",
        "label": "20260901_00Z",
        "lead_hours": 12,
        "cone_basis": "ensemble",
        "cone_hit": True,
        "intensity_hit": False,
        "audited_at": _TARGET.isoformat(),
    }
    path.write_text(json.dumps([legacy]))

    loaded = load_calibration_samples(path)
    assert len(loaded) == 1
    assert loaded[0].ensemble_size is None
    assert loaded[0].cone_hit is True


def test_the_report_surfaces_the_ensemble_range_behind_each_rate():
    """Reported, not stratified: splitting a corpus this small by member
    count would yield two 'not enough data' verdicts instead of one usable
    number. The range is what lets a reader see the mix."""
    def sample(size, hit):
        return CalibrationSample(
            storm_id="AL012026", label=f"2026090{size}_00Z", lead_hours=12,
            cone_basis="ensemble", cone_hit=hit, intensity_hit=hit,
            audited_at=_TARGET, ensemble_size=size,
        )

    reports = calibrate_products([sample(20, True), sample(50, False)])
    cone = next(r for r in reports if r.quantity == "cone" and r.lead_hours == 12)
    assert cone.ensemble_size_min == 20
    assert cone.ensemble_size_max == 50
    assert cone.to_dict()["ensemble_size_max"] == 50

    # Unknown stays unknown -- never defaulted to a number nobody recorded.
    legacy = CalibrationSample(
        storm_id="AL012026", label="20260901_00Z", lead_hours=12,
        cone_basis="ensemble", cone_hit=True, intensity_hit=True, audited_at=_TARGET,
    )
    only_legacy = next(
        r for r in calibrate_products([legacy]) if r.quantity == "cone"
    )
    assert only_legacy.ensemble_size_min is None
    assert only_legacy.ensemble_size_max is None


def _members(n: int, lead: int, lat: float, lon: float, winds) -> list:
    """``n`` members spread around (lat, lon) at one lead."""
    return [
        [(lead, lat + 0.1 * (i - (n - 1) / 2), lon, float(winds[i]))]
        for i in range(n)
    ]


def test_audit_cycle_scores_the_members_when_the_cycle_kept_them():
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0, wind_kt=62.5)
    members = _members(5, 12, 20.0, -60.0, [55, 60, 65, 70, 75])
    (s,) = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(), members=members,
    )
    # Members at -0.2..+0.2 deg of latitude around the truth.
    assert s.track_error_nm == pytest.approx(0.0, abs=0.1)
    assert s.track_spread_nm == pytest.approx(9.49, abs=0.1)  # sqrt(sum d^2 / (n-1))
    assert s.wind_error_kt == pytest.approx(2.5)
    assert s.wind_spread_kt == pytest.approx(7.906, abs=1e-3)
    # Two members below 62.5 kt: rank 2 of 6 slots -> (2 + 0.5) / 6.
    assert s.wind_rank_fraction == pytest.approx(2.5 / 6)


def test_audit_cycle_without_members_leaves_the_ensemble_scores_empty():
    result = _result(lead_hours=(12,))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0)
    (s,) = audit_cycle(
        "AL012026", result, {truth.valid_time: truth},
        now=_TARGET + timedelta(hours=12), already_audited=set(),
    )
    assert s.track_spread_nm is None and s.wind_rank_fraction is None


def test_member_scores_round_trip_and_aggregate(tmp_path):
    from anemoi.monitoring.calibration_audit import (
        RANK_BINS,
        CalibrationSample,
        calibrate_ensemble,
    )

    def sample(lead, spread, error, rank):
        return CalibrationSample(
            storm_id="AL012026", label=f"x{spread}{error}{rank}", lead_hours=lead,
            cone_basis="ensemble", cone_hit=True, intensity_hit=True, audited_at=_TARGET,
            ensemble_size=20, track_error_nm=error, track_spread_nm=spread,
            wind_error_kt=error / 10, wind_spread_kt=spread / 10, wind_rank_fraction=rank,
        )

    samples = [sample(24, 30.0, 60.0, 0.02), sample(24, 30.0, 60.0, 0.99), sample(48, 1, 1, 0.5)]
    # A sample from before member scores existed is left out, not counted as zero.
    samples.append(CalibrationSample(
        storm_id="AL012026", label="old", lead_hours=24, cone_basis="ensemble",
        cone_hit=True, intensity_hit=True, audited_at=_TARGET,
    ))
    path = tmp_path / "samples.json"
    save_calibration_samples(samples, path)
    loaded = load_calibration_samples(path)
    assert loaded == samples

    reports = {r.lead_hours: r for r in calibrate_ensemble(loaded)}
    r24 = reports[24]
    assert r24.n_cases == 2
    assert r24.track_ratio == pytest.approx(0.5)
    assert r24.wind_ratio == pytest.approx(0.5)
    assert len(r24.wind_rank_histogram) == RANK_BINS
    assert r24.wind_rank_histogram[0] == 1 and r24.wind_rank_histogram[-1] == 1
    assert reports[48].track_ratio == pytest.approx(1.0)
    assert calibrate_ensemble([]) == []


def test_audit_storm_reads_the_members_the_analysis_kept(tmp_path):
    from anemoi.api.cycle_store import save_cycle_analysis, save_cycle_result
    from anemoi.api.schemas import CycleAnalysis, EnsembleMemberOut, TrackPointOut

    store = CheckpointStore(
        S3Config(endpoint_url="https://example.r2.cloudflarestorage.com", bucket="t",
                 access_key_id="k", secret_access_key="s"),
        client=_FakeClient(),
    )
    result = _result(lead_hours=(12,))
    save_cycle_result(store, result)
    save_cycle_analysis(store, CycleAnalysis(
        storm_id="AL012026", cycle=result.payload.cycle, lead_hours=[12], fusion="learned",
        fusion_weights_by_lead={}, env_features=[], ensemble_basis="diffusion",
        members=[
            EnsembleMemberOut(member_id=i, track=[
                TrackPointOut(lead_hours=12, lat=20.0 + 0.1 * i, lon=-60.0, wind_kt=50.0 + i),
            ])
            for i in range(4)
        ],
        has_fields=False,
    ))
    truth = _fix(_TARGET + timedelta(hours=12), lat=20.0, lon=-60.0, wind_kt=80.0)
    (s,) = audit_storm(
        "AL012026", [result.payload.cycle], (truth,), store, tmp_path,
        now=_TARGET + timedelta(hours=13),
    )
    assert s.track_spread_nm is not None
    assert s.wind_rank_fraction == pytest.approx(4.5 / 5)  # above all four members
