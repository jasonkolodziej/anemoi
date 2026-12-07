"""What a cycle actually ran on, recorded honestly (#214).

Before: every cycle used the storm's *latest* fix relabelled as the target
time (for a past label, a position from days later) and said `vitals:
observed`; `issued_at`/`on_time` came from the plan, not the clock; a cycle
no real model ran on carried no flag; and nothing recorded model versions,
the fusion used, the gridded source, the commit or the config.
"""

from __future__ import annotations

import json
import warnings
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    from fastapi.testclient import TestClient

from anemoi import provenance
from anemoi.api.real_state import initial_fix
from anemoi.data.besttrack import Fix, Track, TrackQuality
from anemoi.time_utils import cycle_label, floor_synoptic

pytestmark = [
    pytest.mark.api,
    pytest.mark.filterwarnings("ignore::UserWarning"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

T0 = datetime(2026, 9, 1, 0, tzinfo=UTC)
SCHED = {"X-Anemoi-Run-Source": "scheduled"}


def _track(quality=TrackQuality.WORKING, hours=(0, 6, 12, 18), storm_id="AL012026"):
    return Track(storm_id=storm_id, fixes=tuple(
        Fix(storm_id=storm_id, valid_time=T0 + timedelta(hours=h), lat=20.0 + h / 10,
            lon=-60.0 - h / 10, max_wind_kt=40.0 + h, min_pressure_mb=1000.0 - h, quality=quality)
        for h in hours
    ))


# ---- initial_fix --------------------------------------------------------------


def test_the_fix_at_the_cycle_time_is_used_not_the_latest():
    fix, source = initial_fix(_track(), T0 + timedelta(hours=6))
    assert source == "tcvitals"
    assert (fix.lat, fix.max_wind_kt, fix.quality) == (20.6, 46.0, TrackQuality.WORKING)


def test_an_archive_storm_says_its_fix_is_the_final_best_track():
    fix, source = initial_fix(_track(TrackQuality.FINAL), T0 + timedelta(hours=6))
    assert source == "final_best_track"
    assert fix.quality is TrackQuality.WORKING  # never a FINAL model input


def test_missing_vitals_are_extrapolated_and_estimated():
    fix, source = initial_fix(_track(hours=(0, 6, 12)), T0 + timedelta(hours=18))
    assert source == "extrapolated"
    assert fix.quality is TrackQuality.ESTIMATED
    assert fix.lat == pytest.approx(21.8)  # 12Z + one more 6 h step of +0.6


def test_withheld_vitals_are_extrapolated_too():
    fix, source = initial_fix(_track(), T0 + timedelta(hours=18), withhold_vitals=True)
    assert source == "extrapolated"
    assert fix.lat == pytest.approx(21.8)


def test_one_earlier_fix_is_persisted():
    fix, source = initial_fix(_track(hours=(0,)), T0 + timedelta(hours=6))
    assert source == "persisted"
    assert (fix.lat, fix.quality) == (20.0, TrackQuality.ESTIMATED)


def test_overrides_apply_on_top():
    fix, _ = initial_fix(_track(), T0 + timedelta(hours=6), lat=25.0, wind_kt=100.0)
    assert (fix.lat, fix.lon, fix.max_wind_kt) == (25.0, -60.6, 100.0)


# ---- provenance helpers -----------------------------------------------------


def test_git_sha_and_config_digest(monkeypatch):
    provenance.git_sha.cache_clear()
    monkeypatch.setenv("ANEMOI_GIT_SHA", "abc123")
    assert provenance.summary()["git_sha"] == "abc123"
    provenance.git_sha.cache_clear()
    digest = provenance.config_digest()
    assert len(digest) == 64 and digest == provenance.config_digest()


def test_build_info_is_read_from_next_to_configs(monkeypatch, tmp_path):
    import shutil

    from anemoi import config

    shutil.copytree(config.config_dir(), tmp_path / "configs")
    (tmp_path / "build-info.json").write_text(json.dumps({"git_sha": "feedbeef"}))
    monkeypatch.setenv("ANEMOI_CONFIG_DIR", str(tmp_path / "configs"))
    monkeypatch.delenv("ANEMOI_GIT_SHA", raising=False)
    provenance.build_info.cache_clear()
    provenance.git_sha.cache_clear()
    try:
        assert provenance.git_sha() == "feedbeef"
    finally:
        provenance.build_info.cache_clear()
        provenance.git_sha.cache_clear()


# ---- through the real API ---------------------------------------------------

RADII = ", ".join(["-999"] * 12)
_HURDAT2 = f"""\
AL012026,     PROVTEST,     4,
20260901, 0000,  , TS, 20.0N,  60.0W,  40, 1005, {RADII},
20260901, 0600,  , TS, 20.5N,  61.0W,  45, 1002, {RADII},
20260901, 1200,  , TS, 21.0N,  62.0W,  50,  995, {RADII},
20260901, 1800,  , HU, 21.6N,  63.2W,  65,  985, {RADII},
"""


class _MemoryS3:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key, local_path):
        self.objects[key] = Path(local_path).read_bytes()

    def get(self, key, local_path):
        Path(local_path).write_bytes(self.objects[key])

    def exists(self, key):
        return key in self.objects

    def list_keys(self, prefix):
        return [k for k in self.objects if k.startswith(prefix)]


@pytest.fixture
def s3():
    return _MemoryS3()


@pytest.fixture
def client(tmp_path, monkeypatch, s3):
    from anemoi.api import real_state
    from anemoi.tracking.checkpoint_store import CheckpointStore, S3Config

    hurdat2 = tmp_path / "hurdat2.txt"
    hurdat2.write_text(_HURDAT2)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANEMOI_API_REAL_STATE", "1")
    monkeypatch.setattr("anemoi.data.live_atcf.fetch_live_tracks", lambda: [])
    # No network: no gridded analysis unless a test supplies one.
    monkeypatch.setattr(
        "anemoi.training.real_inference_live.fetch_live_nwp", lambda *a, **k: (None, None),
    )
    store = CheckpointStore(
        S3Config(endpoint_url="https://example.r2.cloudflarestorage.com", bucket="t",
                 access_key_id="k", secret_access_key="s"),
        client=s3,
    )
    real_state._REAL_STATE = real_state.RealState(
        hurdat2_path=str(hurdat2), registry_root=str(tmp_path / "registry"),
        checkpoint_store=store, cache_dir=str(tmp_path / "gdas"),
    )
    from anemoi.api.main import app

    # The real API fails closed without a credential; the Worker always
    # sends its internal token, so these clients do too.
    monkeypatch.setenv("ANEMOI_INTERNAL_TOKEN", "worker-token")
    yield TestClient(app, headers={"X-Anemoi-Internal-Token": "worker-token"})
    real_state._REAL_STATE = None


def test_a_past_cycle_starts_from_its_own_fix_and_says_so(client):
    r = client.post("/v1/storms/AL012026/cycles", json={"cycle": "20260901_06Z"}, headers=SCHED)
    assert r.status_code == 201
    body = r.json()
    p = body["provenance"]
    # The 06Z fix, not the storm's latest (18Z, 21.6N) relabelled as 06Z.
    assert (p["fix"]["lat"], p["fix"]["lon"]) == (20.5, -61.0)
    assert p["fix_source"] == "final_best_track"
    assert p["fusion"] == "synthetic" and p["model_versions"] == {}
    assert p["gridded_source"] is None
    assert (p["basin"], p["trained_basin"]) == ("AL", True)
    assert len(p["config_sha256"]) == 64
    flags = body["payload"]["flags"]
    assert "input:final_best_track" in flags
    assert "deterministic_fallback:synthetic" in flags
    assert body["products"]["degraded"] is True
    # Issued when it actually ran, so a cycle six weeks late is not on time.
    issued = datetime.fromisoformat(body["payload"]["issued_at"])
    assert abs(issued - datetime.now(UTC)) < timedelta(minutes=5)
    assert body["on_time"] is False


def test_every_run_leaves_an_input_record(client, s3):
    assert client.post(
        "/v1/storms/AL012026/cycles", json={"cycle": "20260901_12Z"}, headers=SCHED,
    ).status_code == 201
    (key,) = [k for k in s3.objects if k.startswith("archive/cycles/2026/AL012026/20260901_12Z/")]
    assert key.endswith("/manifest.json")
    manifest = json.loads(s3.objects[key])
    assert manifest["result"]["provenance"]["fix_source"] == "final_best_track"
    assert manifest["result"]["run"]["source"] == "scheduled"
    assert [f["valid_time"][11:13] for f in manifest["fix_window"]] == ["00", "06", "12"]
    assert manifest["fields"] is None  # no gridded fields were available


def test_the_gridded_fields_a_cycle_read_are_kept(client, s3, monkeypatch):
    import numpy as np

    from anemoi.data.features import GriddedFields
    from anemoi.data.sources import Flavor

    grid = np.full((5, 5), 1.0)
    fields = GriddedFields(
        valid_time=T0 + timedelta(hours=18), flavor=Flavor.GDAS_FINETUNE,
        u200=grid, v200=grid, u850=grid, v850=grid, z500=grid * 5750, rh700=grid * 60,
        t700=grid * 280, mslp=grid * 1010, sst=grid * 28, ohc=grid * 60,
    )
    from anemoi.time_utils import NWPCycleSelection

    target = T0 + timedelta(hours=18)
    selection = NWPCycleSelection(
        target_time=target, nwp_cycle=target - timedelta(hours=6),
        lag_hours=6, forecast_hour=6, degraded=False,
    )
    monkeypatch.setattr(
        "anemoi.training.real_inference_live.fetch_live_nwp", lambda *a, **k: (fields, selection),
    )
    assert client.post(
        "/v1/storms/AL012026/cycles", json={"cycle": "20260901_18Z"}, headers=SCHED,
    ).status_code == 201
    prefix = "archive/cycles/2026/AL012026/20260901_18Z/"
    keys = sorted(k for k in s3.objects if k.startswith(prefix))
    assert [k.rsplit("/", 1)[1] for k in keys] == ["fields.npz", "manifest.json"]
    assert json.loads(s3.objects[keys[1]])["fields"] == "fields.npz"


def test_analysis_and_fields_are_served_and_survive_a_restart(client, s3, monkeypatch, tmp_path):
    """The signed-in analysis view: members, per-lead weights and the
    gridded fields the cycle read, from memory and again after a restart."""
    import numpy as np

    from anemoi.api import real_state
    from anemoi.data.features import GriddedFields
    from anemoi.data.sources import Flavor
    from anemoi.time_utils import NWPCycleSelection

    grid = np.linspace(1000.0, 1012.0, 41 * 41).reshape(41, 41)
    flat = np.full((41, 41), 1.0)
    target = T0 + timedelta(hours=18)
    fields = GriddedFields(
        valid_time=target, flavor=Flavor.GDAS_FINETUNE, u200=flat, v200=flat,
        u850=flat, v850=flat, z500=flat * 5750, rh700=flat * 60, t700=flat * 280,
        mslp=grid, sst=flat * 28, ohc=flat * 60, nwp_lead_hours=6, source="gfs-test",
    )
    selection = NWPCycleSelection(
        target_time=target, nwp_cycle=target - timedelta(hours=6),
        lag_hours=6, forecast_hour=6, degraded=False,
    )
    monkeypatch.setattr(
        "anemoi.training.real_inference_live.fetch_live_nwp", lambda *a, **k: (fields, selection),
    )
    ran = client.post(
        "/v1/storms/AL012026/cycles", json={"cycle": "20260901_18Z", "members": 6},
        headers=SCHED,
    )
    assert ran.status_code == 201
    fix = ran.json()["provenance"]["fix"]

    def check(analysis, served_fields):
        assert analysis["fusion"] == "synthetic"
        assert analysis["ensemble_basis"] == "climatological"  # no diffusion model here
        assert len(analysis["members"]) == 6
        assert analysis["has_fields"] in (True, False)
        assert served_fields["nwp_lead_hours"] == 6
        assert served_fields["source"] == "gfs-test"
        assert len(served_fields["lats"]) == len(served_fields["lons"]) == 41
        assert abs(served_fields["lats"][20] - fix["lat"]) <= 0.125
        assert abs(served_fields["lons"][20] - fix["lon"]) <= 0.125
        by_name = {f["name"]: f for f in served_fields["fields"]}
        assert by_name["mslp"]["units"] == "hPa"
        assert by_name["mslp"]["constant"] is False
        assert by_name["mslp"]["min"] == pytest.approx(1000.0)
        assert by_name["sst"]["constant"] is True  # a placeholder, and labelled one

    base = "/v1/storms/AL012026/cycles/20260901_18Z"
    first = client.get(f"{base}/analysis").json()
    assert first["has_fields"] is True
    check(first, client.get(f"{base}/fields").json())
    assert any(k.startswith("api/cycle-analysis/AL012026/") for k in s3.objects)

    # A cold start: nothing in memory, everything read back from the store.
    old = real_state._REAL_STATE
    real_state._REAL_STATE = real_state.RealState(
        hurdat2_path=str(tmp_path / "hurdat2.txt"), registry_root=str(tmp_path / "registry2"),
        checkpoint_store=old._checkpoint_store, cache_dir=str(tmp_path / "gdas2"),
    )
    restored = client.get(f"{base}/analysis")
    assert restored.status_code == 200
    assert restored.json() == first
    check(restored.json(), client.get(f"{base}/fields").json())


def test_a_satellite_image_is_fetched_once_and_quantised(client, s3, monkeypatch, tmp_path):
    import base64

    import numpy as np

    from anemoi.api import real_state
    from anemoi.data.real_goes import GoesImage

    calls = []
    values = np.linspace(200.0, 300.0, 16).reshape(4, 4)
    values[0, 0] = np.nan  # a pixel the quality flag rejected

    def fake_fetch(valid_time, lat, lon, *, channel, satellite, size=256):
        calls.append((valid_time, lat, lon, channel, satellite))
        return GoesImage(satellite=satellite, band=14, values=values,
                         scan_start=valid_time.replace(tzinfo=None), url="https://x/y")

    monkeypatch.setattr("anemoi.data.real_goes.fetch_goes_image", fake_fetch)
    ran = client.post("/v1/storms/AL012026/cycles", json={"cycle": "20260901_18Z"}, headers=SCHED)
    assert ran.status_code == 201
    fix = ran.json()["provenance"]["fix"]

    url = "/v1/storms/AL012026/cycles/20260901_18Z/satellite"
    body = client.get(url).json()
    assert (body["channel"], body["band"], body["size"]) == ("ir", 14, 4)
    # A 2026 Atlantic storm is GOES-East, which G19 has been since 2025.
    assert body["satellite"] == "G19" and calls[0][4] == "G19"
    assert (body["center_lat"], body["center_lon"]) == (fix["lat"], fix["lon"])
    raw = np.frombuffer(base64.b64decode(body["data_b64"]), dtype=np.uint8)
    assert raw[0] == 255 and raw[1] == 0 and raw[-1] == 254
    assert (body["min_k"], body["max_k"]) == pytest.approx((values[0, 1], 300.0))

    assert client.get(url).status_code == 200
    assert len(calls) == 1  # served from memory

    old = real_state._REAL_STATE
    real_state._REAL_STATE = real_state.RealState(
        hurdat2_path=str(tmp_path / "hurdat2.txt"), registry_root=str(tmp_path / "registry3"),
        checkpoint_store=old._checkpoint_store, cache_dir=str(tmp_path / "gdas3"),
    )
    assert client.get(url).json() == body
    assert len(calls) == 1  # and from the store after a restart

    assert client.get(url, params={"channel": "vis"}).status_code == 422


def test_satellite_for_picks_the_operational_goes():
    from anemoi.data.real_goes import satellite_for

    assert satellite_for("AL", datetime(2024, 9, 1, tzinfo=UTC)) == "G16"
    assert satellite_for("AL", datetime(2026, 9, 1, tzinfo=UTC)) == "G19"
    assert satellite_for("EP", datetime(2022, 9, 1, tzinfo=UTC)) == "G17"
    assert satellite_for("CP", datetime(2026, 9, 1, tzinfo=UTC)) == "G18"


def test_late_vitals_on_a_live_storm_read_as_estimated(client, monkeypatch):
    now_start = floor_synoptic(datetime.now(UTC))
    live = Track(storm_id="EP972026", fixes=tuple(
        Fix(storm_id="EP972026", valid_time=now_start - timedelta(hours=h), lat=15.0,
            lon=-100.0 - h / 6, max_wind_kt=50.0, min_pressure_mb=995.0,
            quality=TrackQuality.WORKING)
        for h in (12, 6)
    ))
    monkeypatch.setattr("anemoi.data.live_atcf.fetch_live_tracks", lambda: [live])
    r = client.post(
        "/v1/storms/EP972026/cycles", json={"cycle": cycle_label(now_start)}, headers=SCHED,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["payload"]["vitals"] == "estimated"
    assert body["provenance"]["fix_source"] == "extrapolated"
    assert body["provenance"]["fix"]["lon"] == pytest.approx(-100.0)  # -102, -101, then -100
    assert "basin_untrained:EP" in body["payload"]["flags"]
    assert body["provenance"]["trained_basin"] is False


def test_an_archived_storms_fix_is_labelled_as_its_bdeck():
    """A season-archive storm's working fix came from its archived b-deck,
    which may carry NHC's later corrections: not a TC-Vitals bulletin."""
    _, source = initial_fix(_track(), T0 + timedelta(hours=6), working_source="archived_bdeck")
    assert source == "archived_bdeck"
    # A final fix stays final whatever the caller says.
    _, source = initial_fix(
        _track(TrackQuality.FINAL), T0 + timedelta(hours=6), working_source="archived_bdeck",
    )
    assert source == "final_best_track"
