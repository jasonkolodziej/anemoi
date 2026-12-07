# Testing

```bash
uv run pytest                       # full suite
uv run pytest -m "not torch"        # skip model tests explicitly
uv run pytest tests/test_scheduler.py -v
uv run pytest --cov=anemoi
```

**241 passing, 15 skipped.** The skips are `torch`-marked model tests; `conftest.py` skips them automatically when the extra is absent, so a fresh `uv sync` still gives you a green run.

---

## Naming convention

Tests are named after **the behaviour they protect**, not the function they call:

```
test_same_cycle_nwp_is_never_selected_even_when_offered
test_untrained_pinn_is_the_identity
test_retraining_one_group1_model_invalidates_the_derived_models
test_nightly_latent_is_suppressed_while_a_storm_is_active
test_beat_rate_counts_ties_as_losses
```

rather than `test_select_nwp_cycle_2`. When one fails, the name should tell you what broke.

---

## Suite map

| File | Covers |
|---|---|
| `test_time_utils.py` | Synoptic arithmetic; `t−6` selection; `t−12` fallback |
| `test_sources.py` | Role assignment; operational guard; who uses each source (`used_by`) held to the code: adapter scan, runner and live-builder signatures, curriculum and planner tiers |
| `test_besttrack.py` | Working/final separation; emulator statistics; recalibration |
| `test_hurdat2.py` | HURDAT2 parsing; synoptic-hour filtering; missing-field handling; each kept fix's status |
| `test_atcf.py` | b-deck/TC-Vitals parsing; unit conversion; working/final pairing + recalibration |
| `test_availability.py` | Publication timing; outages; opportunistic feeds |
| `test_scheduler.py` | Cycle timeline; vitals gating; load shedding; deadlines |
| `test_curriculum.py` | Stage A/B ordering; flavor rules; deployability |
| `test_promotion.py` | Validation-only gates; manual gate; test-set budget; track/intensity threshold split |
| `test_registry.py` | Versioning; model-set pinning; rollback; MLflow degradation |
| `test_triggers.py` | Trigger conditions; cascade; nightly-latent suppression |
| `test_orchestrator.py` | Wave schedules; dependency handling; failure isolation |
| `test_skew.py` | ERA5T audit; alert thresholds; windowing |
| `test_drift.py` | Feature drift; reference flavor; validation-loss trigger |
| `test_metrics.py` | Track/intensity errors; beat rate; DM test; CRPS; spread-skill |
| `test_features_splits.py` | Dual-flavor parity; flavor guards; split leakage; inner-core moisture; cold wake; Emanuel PI closed form |
| `test_cycle.py` | End-to-end cycle; every degraded mode; extrapolation |
| `test_postprocess.py` | Cone construction and fallback; PDF; landfall; RI |
| `test_tags.py` | Tag validation; v2.1 additions |
| `test_synthetic.py` | Generator reproducibility and statistics |
| `test_satellite.py` | Synthetic GOES crop shape/channels; intensity-dependent structure; CNN integration |
| `test_real_gridded.py` | ERA5/GDAS unit conversion and cropping (synthetic-schema); grid-point coordinates line up with the crop; real endpoints behind `ANEMOI_RUN_NETWORK_TESTS=1`; GRIB2 fetches refused outside the allowed https hosts (plain http, other hosts, userinfo, other ports) |
| `test_api_smoke.py` | Every demo route answers in its documented shape: health and state mode, the six-god model catalog, sources and who uses them, the schedule's four cycles, storms, a cycle run (refusing more members than the ensemble runs), registry provenance, the active pin, drift, skew, calibration, retrain triggers; the API key gate; a cycle's analysis (members, fusion weight by lead) and ensemble calibration; the demo's scratch directory (working directory, `ANEMOI_DEMO_ROOT`, or a temporary one where the working directory is read-only, as in the API image) |
| `test_api_auth.py` | API key and internal token: the demo state open with neither set only to callers on this machine (loopback, IPv4-mapped, Unix socket; a remote peer gets 401, cycle runs and the stream included), the real state 403 on every guarded route (health open); either header once one is; `/internal/*` only with the token (404 otherwise); the Worker's run-source and user headers believed only with its token; no traceback under `ANEMOI_API_DEBUG`; constant-time compare |
| `.github/scripts/check-api-auth.sh` | The built API image under three credential setups (none, internal token, token + API key): with neither, everything but `/v1/health` fails closed (403), cycle runs included; `/internal` and `/debug` take only the token; the rest of `/v1`, `/v1/models`, `/v1/sources` and `/v1/schedule` included, takes the token or key; an API-key caller can't claim the schedule. Run in CI after the image smoke test |
| `test_real_microwave.py` (HTTPS, FTP backup) | The bytemap comes from `https://data.remss.com`; the TLS context requires a verified certificate and hostname; a self-signed certificate on a local TLS server fails before any request; a redirect is refused; a missing day says "not published". The deprecated FTP backup runs only on a 404 with RSS credentials: FTPS with a verified context, stopped before login when TLS is refused unless `RSS_FTP_ALLOW_PLAINTEXT=1`; a bad certificate, dropped connection or 5xx never falls back. `network`: a real recent file decodes to sane winds |
| `test_real_ohc.py` | CoastWatch OHC on synthetic NetCDF-3 and HDF5 files with the real grids: format from the first bytes; NA and NP nodes placed on the 721&times;1440 grid (latitude flipped, longitude wrapped), NA over NP's 0.0 in the 80W column and NP's lone 0.0 at 8.0N left out; fill to NaN and 0.0 kept; blank, wrong-grid, wrong-units and made-too-late files rejected; the `sshaE` degraded flag (fill on ~38% of cells, as in a real file, must not count; one degraded basin flags the field); the creation-day rule across the 2024 day 15 chain switch and the 2025 day 85 naming switch, stepping back past a missing or rejected file but not past a longer blank run (July 2025's five days), and refusing a naive or off-synoptic cycle time; `http_get` against a local HTTP server (only a 404 is stepped over; other statuses, a body cut off before its Content-Length, a broken chunked body and a bad status line raise; the size cap; the User-Agent); bilinear exact at and between nodes and on a file's north and east edges. `network`: one real file from each chain, and SHIPS' SOHC against the file named for the day before at the 555 open-ocean Atlantic 2021--2022 cases (all four corners valid, not within 0.25&deg; of 80.0W, where SHIPS takes NP's 0.0 column); a deterministic sample of at least 100, or all 555 with `ANEMOI_OHC_SHIPS_ALL=1` |
| `test_models.py` | Architecture shapes and latent contracts (**needs torch**) |
| `test_cycle_policy.py` | Who may run which cycle (#212): scheduled vs manual, `409` codes, operator replace, the track window, one run per label at a time, the image's caller requirement, the real-mode WebSocket |
| `docker/api/test/*.test.ts` | The Worker's routing and read-cache rules under Node's own runner (`pnpm test`): the decoded-path cycle gate, internal routes, the Workflow's handling of each API answer, cache keys, signed-in-only bypass, the container token replacing a forged header |
| `test_retrain_seasons.py` | The newest HURDAT2 picked and fetched (or the pinned one, said so); boundaries derived from the archive, Stage B's validation season unseen by Stage A; noise calibrated from as-issued fixes; run tags carry the commit, split and trigger; images and jobs fetch HURDAT2; the skew audit is scheduled |
| `test_nwp_lead.py` | Live cycles read the `t−6` `f006` (else `t−12` `f012`, else none), cached by position; the payload and provenance report the NWP really used; caches record their lead and refuse mixing; training tags the lead |
| `test_cycle_provenance.py` | A cycle starts from its own fix (not the latest relabelled), says where it came from, flags a synthetic track, an archive storm and an untrained basin, records its real issue time, and leaves a per-run input record with its gridded fields; its analysis (members, fusion weight by lead) and fields are served live and after a restart; a GOES image is fetched once, stored and quantised; the operational satellite is picked by basin and date |
| `test_atcf_archive.py` | NHC's as-issued files archived verbatim, every basin, only new content, never overwritten; storms kept a few days after leaving the index; every TC-Vitals revision read back in issue order; the live track uses NHC's latest revision; each storm's newest b-deck read back for the storm list |
| `test_vectorised_numerics.py` | The array forms of the geodesy, displacement conversion, verification pairs and `verify`, CRPS, rank histogram, calibration bearings, cone and landfall agree with per-point references; zero displacement, the antimeridian and tied members; a seed gives the same climatological ensemble; `haversine_nm` broadcasts one point against many (Decision Log 55) |
| `test_adeck.py` | a-deck rows matched by cyclone number, sentinels read as absent, wind-radii repeats, east longitudes and the dateline, unreadable rows counted; the cache fetcher keeps cached files, falls back to `aid_public`, records 404s and failures, never runs more than four requests; one `network` test on Alberto's 2024 a-deck |
| `test_nhc_verification.py` | NHC's per-forecast error file read by column name, `-9999` leads skipped, the initial-position domain read from the header; one `network` test that the real file gives NHC's 45.4 n mi over 214 forecasts |
| `test_homogeneous.py` | The sample is the intersection; an east-west error is the great-circle distance worked out by hand, across the dateline too; a track-only member leaves the intensity sample alone; an absent member is named, basins never pooled; equal to the registered per-basin scores when every member is present; skill, beat rate, storm-weighted means and the storm-block interval by hand; under 8 storms nothing is inferred |
| `test_baseline_backtest.py` | `joint_stage_windows` names the validation season and a longer training pass changes the fixes but not the cases; `extract_joint_latents` and `extract_validation_latents` hand the models exactly its windows (torch-free, with the model step stubbed); cases start at a storm's fifth fix and verify against the best track; a best-track gap is flagged, not raised; OFCO preferred, lagged runs read at `tau + lag`; samples A ⊃ B ⊃ C with known errors, one technique offset east and checked against the spherical law of cosines; the break-even bound by hand; the forecast file checks itself against the registry and joins only its own cases; reconciliation with NHC's file |
| `test_config_sync.py` | The runtime config loader: every key is read by some module; edited values take effect; each kind of invalid file is refused; the image layout finds `configs/`; the Worker cron and console copy of the run offset agree |

---

## Tests worth reading first

Each of these encodes a v2 defect so it cannot silently return.

| Test | Guards against |
|---|---|
| `test_same_cycle_nwp_is_never_selected_even_when_offered` | Consuming NWP that does not exist yet |
| `test_gdas_latency_exceeds_the_v2_forty_five_minute_assumption` | The latency fact that invalidated v2's schedule |
| `test_assert_input_safe_blocks_final_quality` | Final best-track leaking into inputs |
| `test_curriculum_must_end_on_the_operational_flavor` | Deploying ERA5-only weights |
| `test_test_split_metrics_cannot_gate_promotion` | Burning the held-out set |
| `test_retraining_one_group1_model_invalidates_the_derived_models` | v2's "retrain the affected model only" |
| `test_sequential_schedule_includes_fusion` | v2's omission of fusion from the sequential order |
| `test_nightly_latent_is_suppressed_while_a_storm_is_active` | Swapping the ensemble generator mid-storm |
| `test_reference_must_be_the_stage_b_distribution` | Measuring drift against the wrong reference |
| `test_vitals_timeout_is_derived_not_asserted` | The 10-minute margin shortfall |
| `test_absent_opportunistic_feeds_do_not_flag_the_cycle` | Flag inflation making degradation meaningless |

---

## Console end-to-end tests

```bash
cd console
pnpm run test:e2e                   # every spec: vite dev + the demo API
pnpm run build && pnpm run test:e2e:workerd   # what CI runs: the built Worker
```

CI (`deploy.yml`, *test-console*) runs `test:e2e:workerd`: `auth.spec.ts` and `storm-state-sync.spec.ts`. The storm spec mocks every API call in the browser (`e2e/fixtures/storm-page.json` holds a demo storm and cycle as templates), so it needs no backend. The other specs drive the demo API through the default config and are run by hand.

Specs are written as what someone does on the page and what they should see at each step (`storm-state-sync.spec.ts` is the model: *someone reading a storm*, *a signed-in forecaster running a cycle*).

- **Signing in.** Running a cycle needs an account (#171), so specs that run one sign a fresh user in first: `e2e/helpers/storm.ts`'s `signIn`. `runFreshCycle` runs a label the storm doesn't have yet, since the form won't run one it has.
- **Parallel sign-ins.** The local email simulator's files don't name their recipient, so `withEmailLock` (`e2e/helpers/auth.ts`) serializes the step from sending a magic link to reading it across workers.
- **Closed registration.** `auth.spec.ts`'s `@registration-closed` tests close sign-up for the whole local D1, so both configs run them as a separate project after everything else.
- **Can't pass offline.** `console-visuals`' map-tap tooltip test needs the map's base style (`tiles.openfreemap.org`); without network access the forecast dots it probes for are never drawn.

| Spec | Guards against |
|---|---|
| `storm-state-sync.spec.ts` | The storm page as its users go through it (Decision Log 54). **Reading:** the newest cycle stated everywhere, browsing older ones while new ones arrive, following the latest, the three cycle fields agreeing, an existing cycle offered to view, a failed view, moving between storms (and back), an archive storm, a phone screen. **Running:** the anonymous "sign in and come back", a successful run end to end, a refusal, a failure and retry, a 409, a storm switch mid-run, the sign-in redirect staying on-site |
| `cycle-context.spec.ts` | The page not saying which cycle it shows, or that the current one hasn't run yet (Decision Log 47) |
| `periodic-refresh.spec.ts` | The 60 s poll: firing at all, not mid-run, not raising the waiter, not moving a picked cycle, not chasing a failed one |
| `auth.spec.ts` | Sign-up, sign-out, passkeys and API keys on the Workers runtime |
| `analysis.spec.ts` | The model analysis page (Decision Log 72): signed out it sends you to sign in; signed in it draws members, fusion weights and the environment, overlays a model field and a GOES image, and says when a cycle predates the analysis. Mocks the API from `e2e/fixtures/analysis-api.json`; runs on workerd |

---

## Markers

```toml
markers = [
    "torch: requires the optional torch extra (skipped automatically if absent)",
    "slow: long-running training-shaped tests",
    "api: requires the optional api extra, fastapi (skipped automatically if absent)",
    "gridded: requires the optional gridded extra, xarray/zarr/eccodes (skipped automatically if absent)",
    "storage: requires the optional storage extra, boto3 (skipped automatically if absent)",
    "tracking: requires the optional tracking extra, mlflow (skipped automatically if absent)",
    "network: makes a real network call to a public data source (skipped by default; run with -m network)",
    "mlflow_live: makes a real network call to a configured MLflow tracking server (skipped automatically unless MLFLOW_TRACKING_URI is set)",
]
```

`conftest.py`'s `pytest_collection_modifyitems` auto-skips `torch`-marked tests when the extra isn't installed, `network`-marked tests unless `ANEMOI_RUN_NETWORK_TESTS=1` is set, and `mlflow_live`-marked tests unless `MLFLOW_TRACKING_URI` is actually set (its presence *is* the opt-in -- a private MLflow server, unlike a public data source, only exists when someone's configured one, so there's no separate flag). `api`-, `gridded`- and `storage`-marked test files self-skip via `pytest.importorskip(...)` at module level instead.

`tests/test_mlflow_client.py`'s `mlflow_live` test is the one real end-to-end check in the suite: source a real `.env` (`MLFLOW_TRACKING_URI`, and `CF_ACCESS_CLIENT_ID`/`CF_ACCESS_CLIENT_SECRET` if the server is behind Cloudflare Access) and `pytest -m mlflow_live` exercises the whole real path -- client construction, Access header injection (`tracking.cloudflare_access`), tunnel, MLflow REST API round trip -- not just unit-level plumbing. See [Model Registry](Model-Registry)'s "Real MLflow server and client" section.

---

## Fixtures

Deliberately few. Most tests construct exactly what they need inline, so a failing test is readable without chasing a fixture chain.

| Fixture | Provides |
|---|---|
| `target_time` | `2026-08-06 06:00 UTC`, a synoptic time |
| `oracle` | `LatencyOracle()` — nominal feed timing |
| `worst_case_oracle` | `LatencyOracle(use_max_latency=True)` |

Timing scenarios are built by configuring an oracle rather than mocking a clock:

```python
oracle = LatencyOracle()
oracle.set_arrival("besttrack_working", t, t + timedelta(hours=3))
oracle.set_missing("gdas_gfs", t - timedelta(hours=6))
```

Three lines for an outage scenario, and the same protocol would let a real season be replayed.

---

## Statistical tests

A few tests assert on distributions rather than exact values, and use large enough samples that they are not flaky:

- `test_emulated_position_error_matches_the_requested_rms` — 2,000 draws, asserts RMS falls in 13–17 nm for a requested 15 nm
- `test_recalibration_recovers_the_injected_error_scale` — 400 pairs, 20% relative tolerance
- `test_calibrated_ensemble_has_a_spread_skill_ratio_near_one` — 600 cases × 30 members, truth and members drawn from the same predictive distribution

All are seeded. If one of these starts failing intermittently, the sample size is the thing to raise — not the tolerance.

---

Related: [Codebase Map](Codebase-Map) · [Getting Started](Getting-Started) · [Decision Log](Decision-Log)
