# Decision Log

What changed between scope v2 and v2.1, and what changed again during implementation. Each entry names the defect, the fix, and where the fix is enforced.

---

## v2 → v2.1

### 1. Train/serve skew (§4.6) — *major*

**Defect.** Models trained on ERA5 reanalysis and final HURDAT2, served on GFS analyses and real-time ATCF. Permanent distribution shift presented as a fallback.

**Fix.** Two-stage curriculum: ERA5 pretrains, GDAS fine-tunes and serves. Roles on every source. Promotion evaluated on Stage B only.

**Enforced by** `sources.assert_not_operational`, `curriculum.assert_deployable`, `registry.register`, `promotion.evaluate_promotion`.

### 2. Best-track leakage (§4.1, §4.6.2) — *major*

**Defect.** HURDAT2 is post-season reanalysed and smoothed; models fed operational ATCF would degrade against it.

**Fix.** Working and final treated as distinct products. Working is a model input; final is labels only. A noise emulator reconstructs working-quality inputs for historical Stage B.

**Enforced by** `besttrack.assert_input_safe`, `TrackQuality`, `StageSpec.__post_init__`.

### 3. Test-set contamination (§5.3, §8.1) — *major*

**Defect.** §5.3 Stage 6 promoted on **test** metrics; §8.1 re-validated on test storms pre-season. Repeated selection against a held-out set destroys the unbiasedness it was reserved for.

**Fix.** Promotion decided on validation. The test set is metered by an explicit budget requiring written justification.

**Enforced by** `promotion.evaluate_promotion`, `promotion.TestSetBudget`.

### 4. Fragile latent coupling (§5.5, §5.7) — *major*

**Defect.** The drift trigger said "retrain affected model only," silently invalidating diffusion and fusion, which train on Group 1 latents. Nothing errors — the ensemble just gets worse in an unattributable way.

**Fix.** Latent signatures on the Group 1 set. Derived models record what they trained against. Pinning refuses an incoherent set; triggers cascade automatically.

**Enforced by** `registry.latent_signature`, `registry.pin_set`, `triggers.expand_jobs`.

### 5. Infeasible cycle timing (§6.2) — *major*

**Defect.** "00:45 Anemoi-Core ready" assumed same-cycle GFS. GFS 0.25° publishes ~3.5–4 h after cycle time. Not tight — impossible.

**Fix.** Cycle `t` consumes the `t−6` cycle. Cycle gated on TC-Vitals arrival. Delivery targeted ahead of the t+3:00 advisory, which is the operative deadline.

**Enforced by** `time_utils.select_nwp_cycle`, `data.availability`, `inference.scheduler`.

### 6. Retention contradicted the training plan (§4.1, §9.2) — *moderate*

**Defect.** 1-year GOES and 2-year GFS retention against 1980–2025 splits. Also GOES-16/17 named, outdated for 2026.

**Fix.** Raw imagery stays rolling for cost; storm-relative crops retained permanently. GOES-18/19 operational, older satellites in the archive.

### 7. Split criteria contradicted themselves (§4.4) — *moderate*

**Defect.** "Storm-wise, not time-wise" while defining splits by year ranges.

**Fix.** It is in fact both, and both properties are worth keeping. `assert_no_leakage` asserts storm-wise disjointness **and** chronological ordering.

### 8. Pipeline-order omissions (§5.1, §6.1, §3.6) — *moderate*

**Defects.** Fusion missing from the sequential order. PINN missing from the inference flow. PINN's "Input" listed governing equations — they are loss constraints.

**Fix.** Fusion added to both orders; PINN placed as the corrector before fusion output; `physics_residuals()` separated from the forward pass, with the corrector zero-initialised so it starts as the identity.

### 9. Version mismatch — *minor*

Filename said v2, header said v1.1. Now consistent at v2.1.

### 10. Absolute targets may trail the baseline (Appendix B) — *flagged, not fixed*

v2's `<75 nm @ 48 h` may already be behind current NHC official performance (~55–65 nm). Flagged for re-baselining; **beat-rate metrics remain the primary criteria** because they measure against a live baseline.

---

## Raised in review, still open

These were not defects with a clean fix. They are risks worth tracking. See [Roadmap](Roadmap).

- **Sample size.** ~10–15k synoptic fixes total is thin for a 6-layer transformer and a diffusion model.
- **Ensemble underdispersion.** Anemoi-Spread conditioned on Anemoi-Core latents will tend to underdisperse at recurvature, where the distribution is bimodal.
- **Mid-storm model churn.** Addressed for the nightly refresh; the general principle (pin during storms) is worth extending.
- **HPA scales pods, not nodes.** Autoscaling a training job on a fixed-size cluster accomplishes nothing.

---

## Found during implementation

Both are places where the arithmetic did not agree with the v2.1 text.

### 11. The vitals timeout is ~10 minutes too generous

**Defect.** §6.2.2 wrote the timeout as a flat `t+1:30`. With the reduced-ensemble profile's 70-minute worst case and a 30-minute advisory margin, a cycle starting at t+1:30 finishes at t+2:40 — a **20**-minute margin.

**Fix.** Derive it: `advisory_offset − reduced_worst_case − margin` = 3:00 − 1:10 − 0:30 = **t+1:20**. Deriving rather than asserting keeps the three numbers consistent when any one is retuned; change a stage budget and the timeout follows.

Also added the reduced-ensemble **load-shedding** profile so a late fix sheds members rather than missing the advisory.

**Enforced by** `scheduler.derive_vitals_timeout`, `test_vitals_timeout_is_derived_not_asserted`.

### 12. `spread_skill` cannot gate a cone at forecast time

**Defect.** The natural implementation of "only draw an ensemble cone if the spread is calibrated" calls `spread_skill`. But calibration requires an observation, and at forecast time there is none. `spread_skill` is a **post-hoc verification tool only**.

**Fix.** `build_cone` uses a real-time proxy: ensemble radius at the longest lead versus the climatological radius. Below 50% of climatology it falls back to climatological radii and records why in the notes.

An ensemble dramatically tighter than climatology five days out is displaying the underdispersion signature of a diffusion model over-anchored to its conditioning — and that is exactly when under-drawing the cone matters most.

### 14. The Appendix B absolute targets are further off than v2.1 admits

**Defect.** v2.1's Appendix B note said recent NHC 48 h track errors of "~55–65 nm" suggest the absolute targets "may trail" the baseline. The verification record is harsher: NHC official 48 h Atlantic track error was **45.4 n mi in 2024** (a record) and **53.4 n mi in 2025**, with NOAA's own GPRA target for 2026 at 51.0 n mi.

Against a 45–55 nm baseline, a production threshold of 90 nm would admit a system roughly twice as bad as the incumbent.

**Status: flagged, not fixed.** The beat-rate gate is what prevents that admission, which is why it is the primary criterion. The absolute thresholds should be re-derived from the verification database rather than adjusted by intuition. Two related points belong in the verification layer: the baseline has moved ~75% over twenty years, so a fixed threshold is meaningless across a multi-decade backtest; and NHC normalises by season difficulty using CLIPER5, which beat rate alone does not capture. See [References](References).

### 13. Flag inflation from opportunistic feeds — *minor*

**Defect.** Treating dropsonde and microwave as "optional" meant every cycle without aircraft recon shipped marked degraded, which destroys the flag's information content.

**Fix.** A third tier. `InputStatus.opportunistic` separates "normally missing" from "unexpectedly missing"; only the latter flags.

---

## Found live in the deployed registry (2026-09-22)

Four related defects, found investigating why the deployed lstm's staging pick was worse than two older, unstaged versions — the underlying cause of all four is the same: staging was never actually being protected against regression.

### 15. Promotion compared against the wrong incumbent (§5.3, §5.7) — *major*

**Defect.** `real_orchestrator.py`/`cli.cmd_train` computed a candidate's promotion incumbent as `registry.versions(name)[-1]` — whichever version was registered *last*, regardless of stage. A candidate only ever had to beat its immediate predecessor, not the version real inference was actually using. Confirmed live: lstm's staging pick (`track_error_48h_nm=300.5`) was worse than two older, never-staged versions (274.3, 274.6) that had simply never been compared against each other.

**Fix.** `ModelRegistry.champion(name)` — production, else staging, else `None` — the same lookup `real_inference_cycle.py` already used to pick which checkpoint to serve. Both call sites now compare against it instead of `versions(...)[-1]`.

**Enforced by** `ModelRegistry.champion`, `test_registry.py`'s champion tests, `test_real_orchestrator.py::test_incumbent_is_the_champion_not_the_most_recently_registered_version`.

### 16. `transition` never archived a staging incumbent (§5.3) — *moderate*

**Defect.** `ModelRegistry.transition`'s own docstring always promised "archiving any incumbent in that stage," but the code only ever did it for `Stage.PRODUCTION`. Two versions promoted to staging in sequence could both end up marked `staging` simultaneously — the on-disk state was inconsistent even though `in_stage`'s `reversed()` search papered over it by always returning the newest match.

**Fix.** Generalised the archiving check to `Stage.PRODUCTION` and `Stage.STAGING` alike.

**Enforced by** `test_promoting_a_new_staging_version_archives_the_incumbent`.

### 17. Fusion never checked whether its latent signature still matched what was being served (§5.7) — *major*

**Defect.** `tracking.registry` has recorded a real `latent_signature` per derived model since #22 (decision #4 above), but `real_inference_cycle._real_fusion_forecast` never checked it — `production`/`in_stage` were looked up independently per model, with zero cross-model consistency check before combining their outputs through a learned `ConsensusFusion`. A Group 1 model's staging pick changing (including via #15's own fix, or #18's remediation below) could silently desync it from what fusion was actually trained on, with nothing erroring or even flagging it.

**Fix.** `_real_fusion_forecast` now computes the real signature of the Group 1 versions actually in use and refuses (degrades to the honest non-learned consensus, the same fallback already used for "fewer than five real") whenever it doesn't match the champion fusion version's own recorded `latent_signature`.

**Enforced by** `test_real_fusion_forecast_refuses_a_stale_latent_signature`.

### 18. Remediation: `anemoi registry-reconcile` — *operational*

A real, safe (no training, no GPU — `registry.transition` is the only state it touches) command that re-evaluates staging for every model's already-registered versions against the corrected comparison, for versions mis-staged by #15 before the fix landed. Skips any model with a production version (§5.3's manual gate stays manual). Excludes non-finite (`NaN`) metrics from consideration — found while building this tool: several models' early real runs (v1, sometimes v2/v3) had a `NaN` `track_error_48h_nm`, and Python's `min()` over values including `NaN` is unreliable (`NaN` never compares less than anything). Warns when re-staging a Group 1 model desyncs a derived model's `latent_signature` — see #17.

Applied live 2026-09-22: lstm v1 (274.3), cnn v5 (248.3), gnn v4 (284.7), and pinn v3 (298.1) replaced worse, more-recently-registered staging picks; transformer/diffusion/fusion were already correctly staged.

### 19. Applying #18 live surfaced one more real gap: registry routes never refreshed — *moderate*

**Defect.** `RealState._refresh_registry` (renamed `refresh_registry_if_stale`, now public) was only ever called from `run_cycle`. `/v1/registry`, `/v1/registry/{model}`, and `/v1/registry/pins/active` read `state.registry` directly with no refresh at all — found applying #18 live: the real `registry-reconcile` write landed in R2 immediately (confirmed via a fresh `anemoi registry-pull`), but the deployed API's warm in-memory copy kept serving the old, worse staging picks (`/v1/registry/lstm` still showed v7 staging) until an unrelated `run_cycle` call happened to both occur and find the 15-minute TTL already expired.

**Fix.** `refresh_registry_if_stale` called at the top of all three registry routes now, same TTL-gated best-effort semantics `run_cycle` already had. `DemoState` gained a real no-op of the same name (nothing external ever writes to the demo registry, so there is nothing to refresh) rather than a per-caller `hasattr` check, matching the "exact same public surface" contract every other real/demo state method already keeps.

**Enforced by** `test_registry_route_refreshes_a_stale_registry`.

### 20. The same class of gap, one layer up: the console never refreshed either — *moderate*

**Defect.** `console/src/routes/+page.svelte` (storms + today's schedule) and the storm detail page both fetched their real data exactly once, in `onMount`, with no refresh at all — found responding to a real question ("does this properly update?") about the homepage's cycle-schedule section. `getSchedule`'s own `plan_day` is a pure function of the date (confirmed against its real implementation, no wall-clock dependency once a date is picked), so the actual bug wasn't the schedule *content* going stale — it was `today` itself only ever being computed once at mount. A tab left open past 00:00 UTC would keep showing the previous day's plan under a "Today's cycle schedule" header. The storm detail page had the same one-shot pattern for `storm`/`cycle`/`skew` — the page someone watching a live storm would leave open the longest.

**Fix.** Both pages now poll every 60s, re-deriving `today` fresh each time rather than caching it. The storm detail page's poll skips itself entirely while a cycle run (`running`) is in flight, so a poll can never land mid-run and clobber the result `handleRunCycle` just produced; it also never touches `cycleInput`/`members`/`coastlineLat`/`coastlineLon`, so an in-progress form edit is never overwritten by a background refresh.

**Enforced by** `e2e/periodic-refresh.spec.ts`, using Playwright's virtual clock (`page.clock`) to prove a real second fetch fires without the test waiting 60 real seconds.

### 21. The footer's own version was hardcoded and never moved — *minor*

**Defect.** The sidebar/mobile-drawer footer said "Scope v2.1 · Reference implementation" as a plain string literal — found asking why it didn't change when the package moved to v2.2.0. It couldn't have: nothing in the UI ever read `/v1/health`'s real `anemoi_version` field at all (defined in `api/types.ts`, never consumed anywhere). Two genuinely separate facts were being conflated: "Scope v2.1" names the external spec this implementation targets, which this session's own amendment didn't change (recorded as Decision-Log deviations *within* v2.1, not a new scope version — see #15-20) — that part of the string is correctly still v2.1, not stale. The package version is the part that was actually wrong to hardcode.

**Fix.** `+layout.svelte` fetches `/v1/health` once and appends the real `anemoi_version` ("Scope v2.1 · Reference implementation · v2.2.0"), passed down to `MobileNav`'s own copy of the same footer rather than fetched twice. Self-correcting for every future version bump — nothing to remember to update by hand next time.

### 22. #20's own fix introduced a real regression: the map reset itself mid-interaction — *moderate*

**Defect.** `ConeMap.svelte`'s `fitBounds` effect guarded against re-fitting by comparing `JSON.stringify(bounds)` against the last value it fitted — correct for the infinite-loop bug it was built to close (§ Decision Log's earlier ConeMap entry), but it only skips re-fitting when the bounds *value* is byte-identical. #20's periodic-refresh fix made that a real problem: a live storm's real `history`/`latest_fix` genuinely shifts a little between some 60s polls, which changes `bounds`'s real value even though the user is still looking at the exact same cycle — so the map silently recentered/rezoomed on its own, discarding the user's pan/zoom, roughly every 60 seconds. Reported live against `EP172026`, an active storm, described as "after every so often, or during scroll or map touch" — the poll firing mid-interaction isn't caused by the interaction, it just happens to land then, which is what made it read as the touch itself triggering a reset.

**Fix.** The guard now keys on `CyclePayload.cycle` (a new `cycleLabel` prop) instead of the bounds value — the map re-fits exactly once per cycle the user actually loaded (first view, running a new one, clicking a past-cycle button), and never again while a background poll quietly refreshes the same cycle's storm history underneath them. Still closes the original infinite-loop bug: `cycleLabel` doesn't change across the camera-sync feedback's repeated re-invocations of this effect either, so every re-schedule after the first is still a no-op.

**Enforced by** `cone-map.spec.ts`'s new pan/zoom-preservation test — confirmed to actually catch the regression (not just pass vacuously) by re-running it against the pre-fix code and watching it fail on a real, if small (1px), camera shift before restoring the fix.

### 23. `registry-reconcile`'s candidacy was metrics-only, and staged three unloadable checkpoints live — *major*

**Defect.** #18's `registry-reconcile` compared candidates purely on `track_error_48h_nm`, with no check that a candidate was actually servable. `#78` introduced the `arch_params` tag every real checkpoint needs so `training.real_inference.load_trained_model` can reconstruct its architecture — every version registered before #78 lacks it and can never be loaded, regardless of how good its metric looks on paper. Found live, queuing a diffusion/fusion retrain and then running a real cycle to confirm fusion would actually be used afterward: `lstm v1`, `cnn v5`, and `gnn v4` — all pre-#78, all staged by #18's own reconcile run — produced `InferenceLoadError` on every real cycle. Only `transformer`/`pinn` could serve at all; `fusion` (needs all five Group 1 models) never engaged.

**Fix.** Candidacy in `anemoi registry-reconcile` now also requires a real `arch_params` tag and `checkpoint_uri` — actually loadable, not just well-scored. Re-run live afterward: `lstm` → v8, `cnn` → v7, `gnn` → v5 (the best *loadable* version of each), restoring real 5-model Group 1 serving.

**Enforced by** `test_registry_reconcile_skips_an_unloadable_version_even_with_better_metrics`.

### 24. Storm names were parsed and then discarded — *enhancement*

Both real sources carry a storm's public name — HURDAT2's header line (`AL092020, LAURA, ...`) and NHC's `CurrentStorms.json` (`{"id": "AL062026", "name": "Fay"}`) — but `Track` had no field for it, so every route downstream only ever exposed `storm_id`. Added `Track.name: str | None`, threaded through `data.hurdat2`'s header parsing (HURDAT2's own `UNNAMED` sentinel becomes `None`, not the literal string) and `data.live_atcf.fetch_current_storms` (TC-Vitals bulletins carry no name, so it's captured from `CurrentStorms.json` and passed in separately), into `StormSummary.name` and the console's storm card / detail header. `None` for an unnamed archive storm or a fully synthetic demo storm — never a fabricated name.

### 25. `torch.load` without `weights_only` — *security*

`training.real_inference._download_state_dict`'s `torch.load` defaulted to `weights_only=False`, which deserializes via pickle and can execute arbitrary code from a malicious checkpoint. Flagged by a security scanner. Every real save site in this codebase (`real_run.py`/`real_run_cnn.py`/`real_run_transformer.py`/`real_run_gnn.py`/`real_run_pinn.py`/`real_run_diffusion.py`/`real_run_fusion.py`) only ever writes `torch.save(model.state_dict(), ...)` — a plain tensor dict — so `weights_only=True` is a pure hardening with no functional change. Verified against all 14 `test_real_inference.py` tests (a real `load_trained_model` round-trip for all 7 architectures) unchanged.

### 26. numpy's declared floor was stale, not the resolved version — *security, false positive*

A scanner flagged numpy for 3 vulnerabilities, recommending 2.5.3. Investigated rather than assumed: GitHub's numpy security advisories are empty, Snyk's vulnerability DB shows zero issues across 2.4.2-2.5.3, and `uv.lock` already resolved to numpy's newest installable release per Python version (2.4.6 for <3.12, 2.5.3 for >=3.12 -- 2.5.3 itself requires Python>=3.12, which this project's `>=3.11` floor can't universally satisfy). The real gap: `pyproject.toml` declared `numpy>=1.26`, a 2023-era floor a manifest-only scanner would read instead of the resolved lock. Raised to `numpy>=2.4.6` -- the real minimum across the whole supported Python range. The resolved lock was never vulnerable; only the declared constraint was stale.

### 27. `registry-reconcile`'s loadability fix, applied live, re-desynced fusion a third time in one day — *major, structural gap identified*

Applying #23's fix live (`lstm`→v8, `cnn`→v7, `gnn`→v5, all now loadable, closing GitHub #100) desynced `fusion` v5's `latent_signature` yet again -- the same class of event as #17/#23, now confirmed a third time in a single day. Root cause is structural, not a bug in any one fix: `training.real_latents` requires all 5 Group 1 models trained in the *same* session before fusion/diffusion can build at all, but each model's champion is independently metric-driven with no guarantee a fresh joint retrain's versions become every model's new champion -- so even the retrain queued specifically to fix a desync (#22's remediation) didn't fully fix it, and the very next correction (#23) desynced it again. Tracked as GitHub #149 rather than fixed ad hoc again -- needs a real design decision (pin fusion's dependency set independent of current champions vs. auto-triggering a retrain on any Group 1 champion change vs. accepting degradation as the norm), not another one-off re-stage.

### 28. Storm-detail Verification card silently rendered zeros -- the underlying feature was never built — *moderate*

**Defect.** `RealState.skew_report()`/`drift_report()` (`api/real_state.py`) are honest hardcoded stubs in production -- always `n=0`/all-zero, `skew_report` at least carrying a real `reasons` string ("not yet available for real-ingested storms, needs a real paired ERA5T dataset, not yet built"). The request succeeds (real 200), so the storm-detail page's "Verification" card always rendered -- just four meaningless zeros under a "nominal" badge, since (unlike `/monitoring`, which already rendered `reasons`) this copy of the panel never surfaced that explanation. Reported live as "nothing populates."

**Fix.** Storm-detail's Verification card now renders `skew.reasons`, matching `/monitoring`'s existing pattern.

**Enforced by** a new `landfall-and-verification.spec.ts` test faking the real stub response via `page.route` (the demo backend's synthetic skew never reliably has a non-empty `reasons` array to rely on for a deterministic test).

**Note.** This only fixes the console's honesty about the gap -- the real skew/drift audit itself is unbuilt, tracked as GitHub #148. Also surfaced two other real, previously-untracked gaps during the same review: GOES satellite ingestion is synthetic-only (GitHub #146) and five more registered data sources (`ndbc`/`dropsonde`/`microwave`/`sst_ohc`/`ensemble_perturbations`) have no real fetch implementation at all, only availability-simulation stand-ins (GitHub #147).

### 29. Real SSMIS microwave fetch/decode -- first of #147's five sources closed — *enhancement*

`data.real_microwave` implements real RSS SSMIS (DMSP F16/F17/F18) fetch and decode -- the first of #147's five unimplemented sources to close, prompted by the user registering a real RSS account and asking to verify FTP login before building anything.

**Two products exist at RSS; only one was implemented, deliberately.** `/TC-winds` (storm-specific ATCF-fix-format-derived records) was investigated first -- confirmed live against `EP172026`'s real position -- but RSS doesn't publish the exact wind-radii column semantics anywhere findable, and this codebase's standing rule against guessing at field meanings (real risk: mislabelling real data as something it isn't) ruled it out for now. `/ssmi/{sat}/bmaps_v08/` -- a fully-specified binary bytemap -- was implemented instead, verified two independent ways (RSS's own reference Python reader, fetched directly from their FTP support directory, and their public documentation) before any parsing code was written; both agreed exactly.

**Correctness verified beyond "didn't crash":** decoded real 2026-09-21 data end to end (physically sane value ranges for all five variables), then checked real coverage density by latitude band -- 11-17% in the tropics vs ~29% at -60°/-30°, matching expected single-polar-orbiter swath geometry. A real zero-coverage box directly over `EP172026` turned out to be a genuine same-day gap in that satellite's tropical coverage that day, not a decode bug -- worth recording since it's the kind of result that looks like a bug until checked.

**Deliberately fetch + decode only** -- no storm-relative crop contract the way `data.satellite` has for GOES, since no model architecture currently consumes this shape yet.

**Two stale things corrected along the way:** `sources.py`'s `microwave` entry claimed HDF5 (real format is a gzip'd raw uint8 bytemap); `real_gridded.py`'s SST placeholder comment still named RTG_SST (see #26's numpy entry for the "stale reference, not a resolved-state defect" pattern -- same class of issue, different source, second occurrence in one day).

**Enforced by** `tests/test_real_microwave.py` -- 11 unit tests (byte-layout decode, all 5 real flag codes, grid convention, error handling) plus 1 real network test against the live FTP endpoint (opt-in, needs real credentials).

### 30. #147 closed -- the remaining four sources, and OHC declined a second way — *enhancement*

`data.real_ndbc`, `data.real_sst`, `data.real_ensemble`, `data.real_dropsonde` close out the rest of #147, same session as #29. Each verified live before any parsing code was written, same standard as microwave:

- **NDBC**: header-driven parsing (reads the real header row rather than hardcoding column positions) after confirming live that a C-MAN land station's real column set can omit wave-sensor fields a moored buoy has.
- **SST**: NCEI OISST v2.1, a small (~1.5 MB/day) real NetCDF fetch -- needed a real NetCDF reader the `gridded` extra never had; added `h5netcdf`/`h5py` (pure-Python wheels, no compiled system library, unlike `eccodes`).
- **GEFS ensemble**: reused `real_gridded`'s `GDAS_LEVEL_MESSAGES`/`_parse_grib2_index` directly rather than duplicating, after confirming live that GEFS's `.idx` sidecar carries the exact same messages in the identical format GDAS already reads.
- **Dropsonde**: real WMO BUFR via `eccodes`, no proprietary format to reverse-engineer (unlike RSS's TC-winds in #29). Hit and fixed a real bug along the way: `eccodes.codes_new_from_message` (works for GRIB2 bytes, already used for GEFS) turned out to be GRIB-specific under the hood and can't read BUFR directly from bytes -- needs `codes_bufr_new_from_file` with a real file descriptor instead, same tempfile pattern GDAS's own decode already uses.

**OHC declined a second time, more thoroughly.** #4/#26's placeholder note pointed at "an ocean reanalysis, e.g. GODAS/ORAS5" as the real path; this pass additionally checked NOAA OSPO's ERDDAP `UOHC_2026`/`TCHP` products specifically, since they looked like a plausible live alternative (real 200, real schema, units matching the existing placeholder constant's naming exactly). They aren't: querying the actual data showed it stops at 2026-01-26, ~8 months stale as of this writing -- confirmed via a real query, not assumed from documentation looking current. Recorded so a future pass doesn't re-discover this the hard way; GODAS/ORAS5's exact access point still wasn't found in the time spent.

> **Correction (2026-11-13):** the stale "stops 2026-01-26" endpoint was AOML's HDB ERDDAP (`erddap.aoml.noaa.gov/hdb` `UOHC_2026`/`TCHP`), not the state of OHC as a product. NOAA OSPO's CoastWatch OHC files (`na14`/`np14` QG3, 0.25&deg; NetCDF) are current -- `na14/2026/` had day 316 (Nov 12) posted Nov 13, no gaps since Jul 17. They post up to ~48h late, so a live cycle reads D&minus;2 (`OHC_VALID_LAG` in `data.availability`). The archive covers every Stage B season through the older `na`/`np` chain (2020 day 121 to 2024 day 18), which agrees with `na14`/`np14` to RMS 0.0016 kJ/cm&sup2;. What remains is the adapter, Phase 2b of [`docs/skill_gap_plan.md`](https://github.com/jasonkolodziej/anemoi/blob/main/docs/skill_gap_plan.md).

**Also corrects two more stale registry entries** (same pattern as #29's HDF5/RTG_SST fixes): `ndbc`'s format was claimed as JSON/NetCDF (real format is whitespace-separated text) with an unverified "rolling 3yr" retention (real is 45 days in the product actually fetched); `ensemble_perturbations`'s retention was claimed as "rolling 1yr" (real GEFS archive on `noaa-gefs-pds` goes back to 2017-01-01, verified via direct S3 listing).

None of the five sources from #147 are wired into a real model input contract -- fetch/decode only throughout, since nothing currently consumes any of these shapes. That's real, separate future work.

**Enforced by** `test_real_ndbc.py` (7 tests + 1 network), `test_real_sst.py` (3 tests + 1 network), `test_real_ensemble.py` (4 tests + 2 network), `test_real_dropsonde.py` (6 tests + 2 network) -- all network tests run locally against the real live endpoints during this pass, not just left to CI's default skip.

### 31. Real GOES-18/19 satellite ingestion -- #146 closed, the last unimplemented registered source — *enhancement*

`data.real_goes` implements the sixth and last unimplemented source, closing [GitHub #146](https://github.com/jasonkolodziej/anemoi/issues/146). Unlike #29/#30's five sources (fetch/decode only, nothing consumes the shape yet), this one is wired all the way to its real consumer: `models.cnn.build_cnn` already expects `data.satellite.SatelliteCrop`'s exact 5-channel shape, so this fills that shape with real data rather than inventing a new contract.

**Five real NOAA products, one per CNN channel** -- `ABI-L2-CMIPF` (channels 14/9/2 for IR/WV/VIS), `ABI-L2-SSTF` for SST, `ABI-L2-RRQPEF` for rain rate. Each verified live (real file, real variable name, real units) before writing any fetch code, same standard as every #147 source.

**Two real engineering problems solved, not just "fetch a file":**

1. **Full-object download isn't viable.** A real full-disk channel-2 file is ~430 MB -- too large to fetch per crop per cycle. Resolved a previously-open question on this page ("GOES imagery has no byte-range `.idx` trick"): confirmed live that lazy reads via `fsspec`'s HTTP filesystem + `h5netcdf`'s chunked HDF5 access transfer only ~8 MB for a real 64x64 storm-relative crop, not the full object.
2. **GOES imagery isn't on a lat/lon grid.** It's the ABI Fixed Grid, a geostationary projection (scan angles in radians from the sub-satellite point). Added `pyproj` -- deliberately not hand-rolled trigonometry, since a projection bug there would silently misplace every crop rather than raise anything loud. Verified against a real active storm's real position (`AL062026` "Fay") before trusting it for anything: the projected pixel index landed on 100% real, non-missing data in the physically sane range.

**Real `DQF` (data quality flag) is honoured.** Confirmed this matters in practice: a real SST crop near an active storm came back entirely `DQF=2` (out-of-range, 4095/4096 pixels) -- a real, physically plausible cloud-cover gap (SST retrieval needs clear sky), not a decode bug. Cross-checked the real DQF values directly rather than assuming a code path was broken.

**Satisfies all four of #146's acceptance criteria**, including the dual-source parity check against `data.satellite`'s synthetic-generator ranges, verified with a real network test rather than asserted without running it.

**Enforced by** `tests/test_real_goes.py` -- 8 unit tests (including a projection-correctness test: the real sub-satellite point must project to the exact centre of a constructed grid carrying the real projection attributes) plus 3 real network tests against the live NOAA archive.

### 32. Real drift detection for RealState -- #148's drift half closed — *enhancement*

`RealState.drift_report()` was a hardcoded stub (always `n_live=0`) since #78/#85 -- fabricating synthetic numbers the way `DemoState` does for demo purposes would be actively misleading under a real deployment, so it stayed honestly empty rather than fake. Real detection now runs, wiring three previously-disconnected pieces: a real live sample (`compute_environment_features` computed once per real cycle, independent of which Group 1 models contribute -- a new `DeterministicForecast.env_features` field), a real reference distribution (`anemoi drift-reference-fit`, a new CLI command, fits `ReferenceDistribution` from real cached GDAS fields and persists it via the new `monitoring.reference_store` module -- local JSON plus a durable mirror through the same `CheckpointStore` the registry already uses), and `RealState.drift_report(model)` itself, comparing a rolling in-memory window of real live samples against the real reference via the existing, unchanged `detect_feature_drift`.

**Investigated first, not assumed: does #148 depend on real ERA5T ingestion at all?** Confirmed live that `data.real_gridded.open_era5` already reads it -- ARCO-ERA5's own store (the same one already used for final ERA5) carries a real `valid_time_stop_era5t` attribute, confirmed running about 6 days behind real time when checked. That closes #148's stated "Depends On" for the skew half too, even though skew itself isn't wired yet (see below).

**A real bug the tests caught, not inspection.** The first implementation of the lazy reference loader accessed `self._checkpoint_store` -- a property that raises `CheckpointStoreError` when no real S3 credentials are configured -- as a direct argument to `load_reference(...)`. Python evaluates that before the call happens, so any deployment without durable-storage credentials would never even attempt to read a perfectly real *local* reference file: `load_reference` was never reached at all. Fixed to resolve the store separately, degrading to local-only rather than silently skipping the read entirely. Found because a test wrote a real local reference file and then asserted `drift_report` would see it -- it didn't, on the first pass.

**Skew (#148's other half) is not yet wired**, and deliberately not rushed to match drift's pace: it's a materially larger task than "fetch ERA5T" (already solved, see above) -- it means re-running the *entire* deterministic stack against ERA5T-sourced `GriddedFields` for a storm/time an operational cycle already ran days earlier, then pairing the two, which needs a way to look back at what operationally ran and to swap the input source through the existing inference path. Real, separate future work, tracked as the remainder of #148.

**A real gap recorded, not hidden:** the live-sample window is in-memory only, not durably persisted -- it resets on every cold start. A long-lived warm container accumulates real signal over its own lifetime; one that recycles often may rarely reach `detect_feature_drift`'s own 30-sample minimum. Cross-restart persistence of live samples is separate future work.

**Enforced by** `test_reference_store.py` (7 tests, including the durable round-trip and the unreachable-store degradation), `test_cli.py`'s 4 new `drift-reference-fit` tests, `test_real_inference_cycle.py`'s `env_features` coverage, and `test_api_real_state.py`'s 5 new tests exercising `RealState`'s real bookkeeping directly.

---

### 33. Real ERA5T-vs-operational skew audit for RealState -- #148 closed — *enhancement*

`RealState.skew_report()` was the last hardcoded stub in the monitoring surface (always `n=0`, `reasons=("... not yet built",)`). Closing it needed the two real pieces entry #32 named and deliberately deferred: a durable record of what operationally ran (a live process's in-memory `storm.cycles` doesn't survive the audit's own 5-day `AUDIT_DELAY`, let alone a Cloudflare Container cold start), and a way to swap the input source through the *existing* inference path rather than build a second, parallel one that could quietly drift out of sync with production.

**The swap.** `training.real_inference_cycle.build_real_deterministic_fn` and every `training.real_inference_live.build_live_*_x` builder now take an optional `fields_fetcher` override (default `None` -- unchanged real live/operational GDAS path via `_current_fields`). The one real caller that passes something else is the new `monitoring.skew_audit` module: `real_inference_live.era5t_fields`, backed by a new `data.real_gridded.fetch_era5t_one` (reuses the already-open `open_era5`/`era5_to_gridded_fields` ERA5T read entry #32 confirmed live). This re-runs the actual deterministic stack -- CNN/Transformer/GNN/PINN's real forward passes, the real learned fusion layer when all five Group 1 models contribute -- pointed at ERA5T instead of GDAS, not an approximation of it.

**The durable record.** `RealState.run_cycle` now calls `_record_skew_sample` (mirroring `_record_drift_sample`) right after a real, non-synthetic-fallback cycle completes: `monitoring.skew_audit.record_operational_cycle` persists the storm's trailing real fixes and the exact `Fix` the cycle ran against, plus the real fused output, as local JSON with a best-effort durable mirror (same `CheckpointStore` contract as the drift reference, a new `monitoring/skew_operational/{storm_id}/{label}.json` key). A new offline CLI command, `anemoi skew-audit`, is the real entry point: it lists every durably-recorded operational cycle old enough for ERA5T to have caught up with (`monitoring.skew.audit_due`) and not yet audited, replays each through `audit_one` (the swap above), and appends any resulting real `monitoring.skew.SkewSample`s to a durably-persisted corpus (`monitoring/skew_samples.json`) that `RealState.skew_report` reads and feeds to the real, unchanged `SkewMonitor`.

**A real cutoff, not an infinite retry.** A cycle whose ERA5T replay keeps coming back empty (a genuinely stale/missing hour, not just "not due yet") is still marked audited once it's more than twice `AUDIT_DELAY` past its own target time -- otherwise a permanently-unreachable cycle would be re-fetched from durable storage and re-attempted forever. Confirmed by test (`test_audit_run_replays_only_due_records_and_persists_the_result`).

**Enforced by** `test_skew_audit.py` (7 tests: JSON round-trips, the synthetic-fallback no-op, the local+durable persistence round-trip, and the full `audit_run` due-filtering/give-up/no-re-audit wiring), 4 new `test_api_real_state.py` tests exercising `RealState`'s own skew bookkeeping directly, and the unchanged `test_real_inference_cycle.py`/`test_real_inference_live.py` suites (23 tests) confirming the `fields_fetcher` plumbing didn't change any existing GDAS-path behaviour.

---

### 34. Anemoi-branded `/redoc` -- #159 closed — *enhancement*

FastAPI's default `/redoc` route (`fastapi.openapi.docs.get_redoc_html`) has no theming hook at all -- its own docstring says you'd only call it yourself "if you needed to override some parts." It renders the open-source `redoc` npm package via a bare `<redoc spec-url="...">` element, unstyled.

**A real correction to how #159 was scoped, found before writing any code, not after.** The issue's two reference links looked like they described the same mechanism; only one does. Redocly's [customize-styles](https://redocly.com/docs/realm/branding/customize-styles) guide -- a plain `@theme/styles.css` of CSS custom properties -- is for **Redocly Realm**, a separate paid product, confirmed by fetching the page directly rather than assumed from its URL. It has zero effect on the open-source bundle FastAPI actually embeds; declaring a `styles.css` per that guide would have loaded and silently done nothing. The real mechanism, confirmed against `Redocly/redoc`'s own `src/theme.ts` source, is a nested JS object passed to `Redoc.init(specUrl, {theme}, element)`.

**The fix.** `anemoi.api.docs.REDOC_THEME` is that object -- every colour traced to `anemoi.branding` (`STATUS_COLORS`/`FUNCTIONAL_COLORS`, never a `WindGod.color`; `test_theme_never_uses_a_god_color` asserts this structurally, mirroring `test_branding.py`'s own `test_structural_colors_are_never_model_colors`). `main.py` sets `redoc_url=None` on the `FastAPI(...)` constructor and replaces it with a route calling `get_custom_redoc_html`, which calls `Redoc.init` from a `<script>` instead of the declarative element (a nested theme object cannot be serialized into an HTML attribute). A real, small `static/redoc-theme.css` is still declared and served -- the issue's own literal deliverable -- covering what the JS theme object doesn't: the `<body>` background before `redoc.standalone.js` mounts (otherwise a white flash against this app's dark-only palette), and the scrollbar.

**Verified live, not just via the embedded JSON.** Started the API locally, fetched `/redoc` with a real Playwright `chromium` browser (the same tool the console's own e2e suite already depends on), and screenshotted it: dark chrome throughout, cyan GET / blue POST badges, blue active-sidebar highlight matching `--color-action`, zero console errors, no unstyled flash.

**Enforced by** `tests/test_api_docs.py` (7 tests: the custom route replaces the default, the theme JSON is actually embedded in the served HTML, the static CSS serves with the right content-type, the god-colour exclusion, HTTP-method-colour distinctness, and `/docs` staying untouched).

---

### 35. Real champion/latent-desync detection closes #149 — *enhancement*

**The decision, as #149's acceptance criteria required.** Three options were on the table: (1) decouple fusion/diffusion's training set from live Group 1 champions entirely (pin specific checkpoints, not "whatever's currently staged"), (2) auto-trigger a fusion/diffusion retrain whenever a Group 1 champion changes, (3) accept graceful degradation as the permanent steady state and only document it. **Chosen: option 2, scoped to real *detection and surfacing*, not real *auto-dispatch* of a retrain.** Auto-launching unattended GPU training specifically off this trigger is separate future work, deliberately -- `anemoi retrain-check` already draws this exact line for drift/skew (only `scheduled_monthly`/`preseason`/`data_volume` are ever dispatched; its own docstring: "a real dispatcher for [the rest] is separate, scoped future work"), and there was no real reason for a champion desync to get different treatment. Option 1 is architecturally the more complete long-term fix but touches `training.real_latents`'s joint-training requirement -- a real, separate, larger change, not this issue's scope. Option 3 was rejected outright: it would have left the actual reported problem (real desyncs going unnoticed) unfixed, documentation alone doesn't close a visibility gap.

**What was actually missing, confirmed by reading the code before writing any:** `_real_fusion_forecast`'s consistency check (§5.7, the "#17" fix) already refuses to *serve* a desynced combination -- that part worked. `pin_set` already refuses to *pin* a derived model whose recorded `latent_signature` doesn't match its pinned Group 1 set -- that part worked too. But `champion()` -- what a real cycle actually uses -- is looked up independently per model and never goes through `pin_set` at all, so a Group 1 champion changing via `registry-reconcile` re-staging an *already-registered* version (the real, repeated cause #149 documented -- confirmed three times in one day, 2026-09-22) produced a desync neither check ever saw. Nothing computed or compared the live signature outside a real fusion cycle actually running.

**The fix.** `ModelRegistry.desynced_derived_models()` -- a pure, real read of already-loaded registry state (no network, no training-time concept) -- computes the *current* signature from live `champion()` calls and compares it against each derived model's own recorded one. `training.triggers` gained `Reason.LATENT_DESYNC`/`on_latent_desync`/an `evaluate_all(desynced_models=...)` parameter, following the exact same shape `drifted_models`/`skewed_models` already use -- this module stays pure logic over caller-supplied values, not an I/O consumer of the registry. `api.real_state.RealState.pending_retrain_jobs()` -- a hardcoded `[]` since #148 closed drift/skew, the last real stub in the monitoring/retraining surface -- now calls it on every request and feeds real per-model drift alerts plus this new signal into `evaluate_all`. `api.demo_state.DemoState.pending_retrain_jobs()` gained the identical wiring for "same public surface" parity (always empty there by construction -- `_seed_registry` registers derived models with exactly the signature their seeded Group 1 set computes to -- but real, not synthetic, the same restraint this codebase's monitoring section already applies elsewhere).

**Real skew deliberately excluded from the model-specific list here**, the same restraint `cli.cmd_retrain_check`'s own docstring already explains for itself: a real skew alert is system-wide, and nothing in this codebase's scope says which model(s) it should retrigger. Guessing one here would be exactly the kind of fabrication `RealState`'s own monitoring section already refuses to do elsewhere; real skew stays visible directly via `GET /v1/monitoring/skew`.

**A real, pre-existing test flakiness this change surfaced, not caused.** `test_real_state_monitoring_and_retraining_routes_do_not_500` asserted `GET /v1/retraining/triggers == []` unconditionally -- true only because `pending_retrain_jobs()` was a hardcoded stub. `evaluate_all` calls real `datetime.now(UTC)` internally, and `nightly_latent` legitimately fires at 02:00 UTC with no active storms -- caught immediately because the suite happened to run at 02:07 UTC the same day. `DemoState.pending_retrain_jobs()` had this exact same real-time dependency already; nothing before this ever exercised it against a hardcoded-empty expectation. Fixed by loosening that one assertion to shape-only, with the real per-model desync/drift behaviour now covered precisely by dedicated tests using explicit `now` values instead.

**Enforced by** `tests/test_registry.py` (5 new tests: coherent-set/no-op, a real detected desync, incomplete-champion-set honesty, no-derived-model-registered honesty, and that only the *champion* derived version matters, not a stale archived one), `tests/test_triggers.py` (5 new tests: fires without any Group 1 job in the same pass, doesn't cascade further, `evaluate_all` wiring, and a specific reason winning over a generic `CASCADE` placeholder for the same model), and `tests/test_api_real_state.py` (3 new tests: RealState-level detection, and the real HTTP route round-tripping the new `Reason`/`Trigger` enum values end to end).

---

### 36. Real diffusion ensemble collapse found and fixed via #10's own backtest — *bugfix*

**Found by using the tool #10 just built, on real data, immediately.** The first real run of `anemoi spread-backtest` (against the champions #149 had just re-synced) showed the deployed diffusion model (v6) severely underdispersed at *every* lead and quantity -- real spread/skill ratio 0.10-0.19 where calibrated is ~1.0, truth outside every ensemble member in 74-89% of real validation cases, the served cone missing 100% of the cases it used its own spread for. Not the recurvature-specific failure #10 hypothesized -- a global collapse, evidence pointing at the model itself rather than a conditioning gap.

**Root cause, confirmed with a real per-epoch loss curve, not guessed from the architecture alone.** `TrajectoryDenoiser.sample`'s own docstring already recorded a real 2026-09-18 finding (`val_loss ≈ 8x train_loss`) -- this investigation logged the real curve behind that number for the first time: real val loss hit its minimum at epoch 35 of a fixed 200, then rose monotonically to 2.1x that minimum by epoch 199 while train loss kept falling. A real, clean overfitting curve. Three real, pre-existing facts explain why: no dropout or weight decay anywhere in the architecture/training loop, no early stopping, and ~1000 real training samples against a 6-layer, 256-hidden-dim model -- a real recipe for exactly this.

**The fix.** `train_diffusion_stage` now tracks every real epoch's val loss and stops after `patience` (default 20) epochs with no improvement, returning the real best-val-loss checkpoint rather than whichever epoch the fixed budget happened to land on (#167). `run_spread_backtest`/`anemoi spread-backtest` gained a `--diffusion-version` override (#168) -- a real, previously-missing need: `evaluate_promotion` only ever compares a candidate's `track_error_48h_nm` (the ensemble *mean*'s point accuracy) against the incumbent, with zero visibility into calibration, so a real candidate needs a way to be measured on the axis the gate can't see *before* a promotion decision.

**Real retrain, real validation, real promotion -- all three, not just the code.** Retrained (`train-schedule --derived-from-champions`) and backtested both the old and new checkpoint against the exact same real validation data:

| | v6 (overfit) | v7 (early-stopped) |
|---|---|---|
| spread/skill ratio, track, 12-120h | 0.11-0.17 | 0.44-0.94 |
| truth outside every member | 74-87% | 14-46% |
| served cone @120h: ensemble basis used | 52/346 cases | 346/346 cases |
| served cone @120h: miss rate | 100% | 81% (nominal ~33%) |

A real, deliberate trade-off: v7's point metric is 7% worse (295nm vs 276nm), which is why `evaluate_promotion` didn't auto-stage it -- but a collapsed-yet-accurate-on-average ensemble is worse for every real product that depends on spread (cone, intensity PDF, landfall probability) than a slightly-less-accurate, honestly-spread one. Staged manually; confirmed durably persisted via a fresh pull from R2 with no local cache.

**Not fully solved -- v7 is still underdispersed at 72-120h (ratio 0.4-0.7), just not *severely*.** #10's original `extra_conditioning_dim` question is real, live follow-up now, on a healthy baseline instead of a collapsed one. Tracked as the remainder of [GitHub #166](https://github.com/jasonkolodziej/anemoi/issues/166), left open.

**Enforced by** `test_real_run_diffusion.py` (a real overfitting scenario that must stop before the epoch cap; the real invariant that a longer epoch budget never returns a worse val_loss), `test_spread_backtest.py` (3 new tests for the version override: measures the given version, still enforces the real latent-signature check, raises cleanly for an unknown version).

### 36b. 2026-09-23 status update on #166 regularization follow-up — *status*

**Current status.** The original problem was real and is now effectively resolved at the root cause: diffusion was severely underdispersed at every lead, and the sequence of fixes proved the underlying issue was model overfit/regularization rather than a missing conditioning signal. Early stopping recovered most of the gap, but the remaining long-lead underdispersion was closed by the real regularization ablation, with dropout=0.1 emerging as the specific, effective fix.

**What is still open.** The remaining gap is not the original underdispersion bug. Diffusion v8 now calibrates well at the long leads, but it shows a mild short-lead overdispersion in a subset of cells and cross-track cases (spread/skill ratio 1.2-2.3 at 12-48h). That is a real calibration-tuning question, but it is materially different from the original issue and not a blocker for the main calibration fix.

**Current best live model set (staging only).** `lstm v8`, `cnn v7`, `transformer v5`, `gnn v5`, `pinn v6`, `diffusion v8`, and `fusion v8` are all at `staging`; no model is at `production` right now. The active latent signature is `lstmv8-cnnv7-transformerv5-gnnv5-pinnv6`, matching the live Group 1 set exactly.

**The real follow-up options, in order.** 1) re-check `extra_conditioning_dim` now that the baseline is healthy; 2) tune the short-lead overdispersion, likely with a value between 0.05 and 0.1 or a lead-dependent regularization if product impact matters; 3) evaluate `n_augment` for more real training data; 4) add a live calibration-monitoring surface so future de-calibration is caught automatically instead of requiring another one-off Cloud Run backtest.

**Decision.** This issue should stay open only for the remaining calibration-tuning question, not for the original underdispersion bug. The original root cause is no longer a live blocker on the current staging set; the remaining work is product-level tuning and monitoring, not a regression fix to the model family itself.

### 37. Consistency distillation evaluated for Anemoi-Spread -- not yet warranted (#15) — *evaluation*

**The question.** #15 asked whether distilling a consistency model (Song et al. 2023) from the trained Anemoi-Spread diffusion teacher could give the 13-minute diffusion-stage budget a graded one-step/multistep response, supplementing the existing binary load-shedding path (#8) instead of relying on it alone. Paused since it was filed, pending #22's trained model and then #166's real fix (distilling from an overfit, collapsed teacher would have measured nothing useful) -- resumed once v7 was live and healthy.

**Built and run for real, not simulated.** `models/consistency.py` (`TrajectoryConsistencyModel`, an exact boundary condition `f(x, 0) = x` via a skip-connection parametrisation anchored to the teacher's own cosine schedule) and `training/consistency_distillation.py` (discrete-time consistency distillation, Song et al. Algorithm 2, with an EMA target network) shipped in #170. `anemoi consistency-distill` then ran end to end on the training VM against the real production diffusion champion (v7) and its real 637-case validation split, mirroring #10's own measurement pipeline so the numbers are directly comparable.

| config | NFE | wall time | track_error_48h_nm | long-lead track ratio range |
|---|---|---|---|---|
| teacher (200-step ancestral) | 200 | 253.0s | 296.4nm | 0.45-0.73 |
| student, 1-step | 1 | 2.4s | 407.4nm | 0.43-0.69 |
| student, 2-step | 2 | 3.8s | 408.6nm | 0.41-0.69 |
| student, 4-step | 4 | 6.2s | 433.2nm | 0.59-0.87 |

**The compute story is exactly what the theory promised** (~100x fewer network evaluations, real wall-clock to match) **-- the quality story is not there yet.** Calibration is close to the teacher at most leads and even *better* for the 4-step student at several -- but every tested student configuration's `track_error_48h_nm` is 37-46% worse than the teacher's, consistently across step counts, not noise.

**Decision: not warranted as a production supplement to load shedding, load shedding (#8) remains the sole real response.** The applied bar (student long-lead calibration within 70% of the teacher's own, point error within 115%) fails at every step count, on the point-accuracy axis specifically. This is the real reason it matters for the replace-vs-supplement question #15 posed: load shedding's cost (20→10 members) never biases the point forecast, only tail resolution; this first-pass distillation's cost is the opposite shape -- fast and comparably calibrated, but a systematic point-accuracy regression, the one number `evaluate_promotion` and NHC advisories weight most. A worse trade for an operational track product. Recorded as a real, evidence-based "not yet" rather than pursued further -- a single training run with no schedule/EMA-decay tuning and no refinement stage beyond the base algorithm, so the gap is plausibly closeable later, and `anemoi consistency-distill` makes re-measuring it cheap whenever that's worth revisiting.

**Enforced by** `tests/test_models.py` (consistency model boundary condition, one-step/multistep sampling), `tests/test_consistency_distillation.py` (the distillation loop, a real device-mutation regression caught by Copilot review on #170, the tradeoff harness and decision rule). Full report: `docs/backtests/2026-09-23-consistency-distill-diffusion-v7.json`.

### 38. The API container never got to scale to zero -- #172 closed — *bugfix, cost*

**Found while pricing the service (#171).** Cloudflare's billed-usage analytics showed the real-mode API container (`standard-1`, 4 GiB, billed per awake second) awake 49% of the time over 2026-09-21 to 23, and 14.8 h on 2026-09-22 alone, while using just 1,671 CPU-seconds in total. With zero Worker requests after 12:09, it stayed up until 12:26, not the configured `sleepAfter = '5m'`.

**Root cause, confirmed with `wrangler tail`, not guessed.** The stop fired at 12:26:02, exactly 5 minutes after an alarm at 12:21:02 at which nothing else happened. `@cloudflare/containers` 0.3.7 (the latest release) keeps the idle deadline `sleepAfterMs` only in memory and resets it to now + `sleepAfter` in its constructor. Every time the runtime re-created the Durable Object that manages the container, the container got a fresh window no matter how long it had really been idle. Three plausible suspects were checked and ruled out first: the WebSocket stream (nothing opens it), background threads in the API (there are none), and SIGTERM handling (`exec uvicorn`; the container stopped within 1.8 s once asked to).

**Fix (#173).** `AnemoiRealApi` overrides `renewActivityTimeout()` to persist the deadline in the Durable Object's own SQLite storage (`ctx.storage.kv`). The first, constructor-driven call restores it instead of renewing. Separately, the console's 60 s refresh (shorter than the 5-minute timer, so any open tab kept the container awake) now pauses while the tab is hidden and refreshes when it becomes visible again (`console/src/lib/poll.ts`).

**Verified live after deploy.** The last request was at 12:52:45; `Activity expired` fired at 12:57:45 and the container stopped at 12:57:47. Billed usage shows it asleep from 12:58 onwards. That also gave the first real cold-start measurement: a cycle from a stopped container took 26.2 s vs. about 6 s warm, so a cold start adds about 20 s. Worth up to about $27/month, the gap between always-awake and scale-to-zero, roughly a third of the service's monthly cost.

**Enforced by** `console/e2e/periodic-refresh.spec.ts` (a hidden tab makes no requests across five poll intervals and refreshes on becoming visible). The Worker override has no automated test: the behaviour depends on the Containers runtime re-creating the Durable Object, which can't be reproduced locally. It was verified against production instead, as above.

### 39. Cycle results lived only in container memory -- #175 closed — *bugfix*

**Found asking "are the API and console out of sync?"** They were, and the console wasn't at fault: it showed exactly what the API returned, and the API forgot. `RealState` kept each storm's cycle results and the drift monitor's live samples only in the container's memory. Confirmed in production: 12 cycles run on `AL172023` earlier in the day, and `GET /v1/storms/AL172023` then returned `"cycles": []`. Container restarts (every deploy, and since #38/#172 every sleep, 5 minutes after the last request) wiped it all. A second, independent cause surfaced on the way: `_refresh_live_storms` rebuilt every live storm's state from scratch on each 30-minute feed refresh, dropping cycles on the storms people actually watch, even with the container warm.

**Fix (#176).** Each cycle's served `CycleResult` is saved to R2 (`api/cycles/{storm}/{label}.json`) when it runs. It stores the served shape rather than the internal `CycleOutput`, because the routers only ever serve the converted form and it's plain JSON with nothing to round-trip. A storm's `cycles` is now a `CycleHistory` that learns every stored label from one listing per process and downloads a result only when first read, so cold starts don't slow down as history grows. Live-feed refreshes carry history over. The drift window is saved and restored the same way, and never written back until the stored one has been merged in, so a failed read can't overwrite history. Copilot review caught a real cross-thread race on the label index (FastAPI serves sync handlers from a thread pool); fixed with locked copies and snapshot iteration.

**Verified live across a real sleep.** A cycle ran at 17:55:16, the container stopped at 18:00:17, and after the cold start the storm listed the cycle and `GET` returned a response identical to the original.

**Still open:** production has never had a drift reference fit (`monitoring/drift_reference_gdas_finetune.json` is absent from R2), so the drift page reports `n_live: 0` regardless of how many samples are saved.

**Enforced by** `tests/test_api_real_state.py`: cycles surviving a simulated restart through the real routes, a failed write never failing a cycle, a live storm keeping cycles across a feed refresh, drift samples surviving a restart, and an unrestored drift window never being written back.

### 40. Live served-product calibration monitoring — closes #166 follow-up item 4 — *enhancement*

**The gap.** #36b's real follow-up list (item 4) named it directly: "add a live calibration-monitoring surface so future de-calibration is caught automatically instead of requiring another one-off Cloud Run backtest." `training.spread_backtest` (#10) already answers that question offline, but only from raw ensemble-member positions, which are sampled and then discarded once the served cone/intensity-PDF aggregates are computed -- nothing durable keeps them, and threading them through `inference.cycle.run_cycle` just for monitoring would be an invasive change to the pipeline itself.

**Fix (#184).** `monitoring.calibration_audit` answers a narrower, product-facing question instead, using data that's already durably stored: was the cone and intensity band this system actually *served* right, once the real truth became known? It scores each already-persisted `CycleResult` (#175) against a storm's own real subsequent fixes -- the same live NHC feed poll `RealState._refresh_live_storms` already runs every 30 minutes, so no new slow data source or offline-replay machinery (`skew_audit`'s ERA5T-lag design) is needed. `GET /v1/monitoring/calibration` exposes per-(lead, product) containment rate, and the console's Monitoring page renders it as a real line chart against each product's own nominal rate (cone ~67%, intensity 80%), with an honest empty state until real cycles have actually been audited.

**Decision.** This closes follow-up item 4 from #36b. The remaining short-lead overdispersion (item 2) and `extra_conditioning_dim`/`n_augment` questions (items 1, 3) are unaffected and stay open on #166 -- this surface exists so *future* de-calibration (including a regression in the current fix) is caught from real production traffic rather than requiring another manual backtest.

**Enforced by** `tests/test_calibration_audit.py` (16 tests: due logic, hit/miss scoring, persistence, idempotency, aggregation verdicts), `tests/test_api_real_state.py` (a full simulated-restart integration test), `tests/test_api_smoke.py`, and `console/e2e/console-visuals.spec.ts`.

### 41. Four defects found by actually using the deployed console — *bugfix*

Reported together after real use of the live site, not from tests. Each had shipped as part of something that was itself correct, which is why none of them surfaced earlier.

**The served diffusion sampler was never seeded (#188).** `real_inference_ensemble` called `model.sample(z_t, n_members=n_members)` with no `generator`, so it drew from torch's global RNG and every re-run of one cycle was a fresh draw. `spread_backtest` and `real_run_diffusion` both already passed a generator, and `run_cycle`'s climatological fallback is seeded (`ensemble_seed=0`) — production serving was the only non-reproducible path. Real consequence on EP172026, cycle `20260929_00Z`: four runs in ~70 seconds returned RI fractions of 20 / 30 / 35 / 25 %, straddling the 30 % alert threshold, so the flag flipped while nothing about the storm had changed. Now seeded from `cycle_sample_seed(storm_id, target_time)` — SHA-256, not the builtin `hash()`, which Python salts per process and would therefore be stable inside one container and different across restarts and replicas. The underlying estimator noise (±10 points at 20 members, against a threshold at 30 %) is a real but separate question, deliberately not conflated with this fix.

**A `members` request above 20 was accepted and silently reduced (#187).** `run_cycle` only ever applies a caller's request as a cap (`min(plan.requested_ensemble_members, requested)`, entry 8's own design), but `RunCycleRequest` advertised `le=100` and the console offered it — so `members: 30` produced a normal 20-member cycle, with the form still reading 30 beside `ensemble: 20 members`. Fixed with a bound, not a flag: `build_products(degraded=bool(flags))` means any flag marks the entire cycle degraded, and a full ensemble is not degraded because somebody asked for more than exists. Load shedding keeps its flag, since that one genuinely is degradation.

**The 60 s poll pulled the view back to the newest cycle (#186).** `load()` always re-fetched `[...cycles].sort().at(-1)`, so selecting an older cycle from **Past cycles** was undone within a minute — usually landing on a climatology-fallback cycle nobody had asked to see. Only visible once #175/#176 made cycle history durable enough to be worth clicking and #178/#179 started generating new labels on their own. A `viewedLabel` now pins what the user is actually looking at; `null` still means "follow the newest", which is the right default on first open.

**The waiter fired on every background poll, with no backdrop (#185).** `load()` set the global waiter unconditionally, so a refresh nobody asked for threw a full-screen, click-blocking `Please wait...` over the page once a minute — and with no background of its own it rendered as text floating over a fully-lit map, reading as a glitch rather than a loading state. Background refreshes are now silent, and the overlay that does show sits on a translucent dim above the mobile header's stacking context.

**Why these four are one entry.** They share a cause worth naming: each addition was correct in isolation and wrong in combination. Polling (#173) was right. Durable history (#176) was right. Automatic cycles (#179) were right. A loading indicator was right. Nobody re-examined what the page does when all four are true at once and a person is sitting in front of it — which is only observable by using the thing, not by testing the parts.

**Enforced by** `tests/test_real_inference_ensemble.py` (re-running one cycle returns identical members, with the global RNG deliberately perturbed between the two calls, plus seed stability/cycle-specificity), `tests/test_api_smoke.py` (over-large `members` refused, exact sizes honoured), `console/e2e/periodic-refresh.spec.ts` (a background poll neither raises the waiter nor moves the selected cycle).

### 42. Ensemble size raised to 50, and the RI flag made three-state (#188) — *enhancement*

**Found by following the reproducibility fix to its actual root.** Entry 41 seeded the served sampler so re-running a cycle reproduces it. That removed the symptom the user reported, but not the cause underneath it: `ri_probability` is a fraction of a finite ensemble compared against a hard 0.3 threshold, so consecutive real cycles six hours apart would keep flipping for the same reason re-runs had.

**The scope was wider than RI.** Every §6.1 product is a quantile or fraction over the same draws — cone radius is the 67th percentile of member distance, the intensity band is p10/p90, landfall and RI are member fractions. At 20 members, with zero model error, a true 62 nm cone radius reads 48–76 nm and a true 109 kt p90 reads 99–116 kt, which crosses a Saffir-Simpson boundary. And the smallest probability representable at all is 1/n, so a reported `0%` landfall meant "below our resolution", indistinguishable in the payload from "will not happen". Nobody had complained about those two because neither has a threshold making the noise visible.

**It was also quietly biasing #184.** A perfectly calibrated ensemble — truth drawn from exactly the member distribution — measures 62.1% containment at n=20 against a 67% nominal, because the cone is centred on the ensemble mean (off by ~σ/√n) and its radius is a 20-sample percentile. That −4.9 point error is a third of `_VERDICT_MARGIN` and leans "too narrow", the direction #166 has been chasing. It does not retract #166, whose finding was far larger, but the residual tuning question sits where a 5-point structural bias matters.

**Measured before changing anything.** `TrajectoryDenoiser.sample` carries members as a batch dimension, so cost is sublinear: 20 → 50 members is 0.06 s → 0.09 s at production architecture, and under 2 s even at 16× the model size, against a 13-minute budget. The budget is spent on Group 1 forward passes and input fetches. `DEFAULT_ENSEMBLE_MEMBERS` 20 → 50, `REDUCED_ENSEMBLE_MEMBERS` 10 → 25 to preserve #8's 2:1 shed ratio.

**A corollary nobody asked for but which follows.** Load shedding's member reduction buys almost no wall time — roughly 0.02 s at production size. Recorded, deliberately not acted on here.

**Three states, because two cannot be honest.** More members narrows the estimate; it does not make a point estimate honest about itself. `ForecastProducts` carries a 95% Wilson interval and `ri_uncertain`, and the banner renders flagged / undetermined / no signal. Wilson over the normal approximation because the latter is worst exactly here — small n, proportions near 0 or 1, where it returns bounds outside [0, 1].

**The compatibility trap.** `CyclePayload` is a *persisted* shape, not just a response one (#175). Adding required fields would have broken every cycle already in R2 — including the ones `calibration_audit` reads back to score calibration. They are optional; `None` means "predates the interval", which is true.

**Enforced by** `tests/test_postprocess.py` (Wilson bounds bracket the estimate and stay in [0,1] across every k for n in 5..200, and narrow as n grows; the uncertain band resolves correctly), `tests/test_calibration_audit.py` (a pre-#188 stored cycle still parses), `tests/test_api_smoke.py` (the payload contract, and the point estimate inside its own interval), `tests/test_cycle.py` (member assertions bound to the scheduler constants rather than literals), and `console/e2e/ri-banner.spec.ts` (all three states plus the legacy-null fallback).

### 43. #166 re-measured at 50 members — original defect closed, residual split in two — *evaluation*

**Re-run deliberately at 50, not 20.** Entry 42 quantified a finite-member bias in exactly the estimators #166 is judged by, so re-measuring at the old ensemble size would have answered the residual question through the bias. `spread-backtest --diffusion-version 8 --members 50`, 637 validation windows, Cloud Run execution `anemoi-train-schedule-4f2bs` (2026-09-29).

**The original defect is resolved.** Long-lead spread/skill went 0.11–0.17 (v6, collapsed) → 0.44–0.94 (v7, early-stopped) → **0.86–1.04** (v8 @ 50). Every long lead reads `calibrated`; the backtest's own verdict on #10's founding question is `extra_conditioning_dim: not_warranted`; and the cone drew on the ensemble basis for 346/346 cases, so the underdispersion guard never tripped.

**The residual is real and narrower than entry 36b recorded.** 36b described "mild short-lead overdispersion in a subset of cells and cross-track cases (1.2–2.3 at 12–48h)". At 50 members it is specifically **cross-track at 12–36h** (1.54 / 1.70 / 1.43), with along-track and wind calibrated at those same leads; the recurving subset is worse (2.14 at 12h). I had suggested the 20-member bias might explain part of it -- it does not: that bias is ~0.025 on the ratio against a 0.5–0.7 effect. A genuine model property, not a measurement artifact.

**A separate defect fell out of the same run, now #192.** The served 120h cone misses 44% against a ~33% nominal *while both per-axis ratios read calibrated*. Simulating `build_cone`'s own estimator against the measured parameters decomposes it: ~1.7 points from finite members, ~0.7 from anisotropy, ~5.5 from mild per-axis underdispersion that passes the 0.8–1.25 band, ~3.5 unexplained.

**Worth recording that the obvious explanation was wrong.** The first reading was shape mismatch -- a circular cone fitted to an anisotropic ensemble. Measuring it put anisotropy at 0.7 points of the 11. An elliptical cone would not have fixed this, and building one on the strength of the hypothesis would have been wasted work. The real lesson is narrower and more useful: a per-axis verdict of "calibrated" does not imply the 2-D product built from it is calibrated, and ratios of 0.91/0.95 -- comfortably inside the band -- already cost ~5.5 points of containment.

**Scope call.** #166 keeps only the short-lead cross-track overdispersion. The per-axis-vs-2-D calibration gap is #192.

### 44. Every console view woke the API container -- storm reads now served from KV (#206) — *bugfix, performance*

**Reported from real use:** an absurd wait before the console showed current storms and which ones had cycles. Traced through the code, since the deployed site couldn't be timed from the investigating environment: every page view and every 60 s poll went console Worker → `anemoi-api-real` Worker → container, with no caching anywhere. The container sleeps 5 minutes after its last request (#38/#172), so most visits paid for, in one request:

1. a container cold start (~20 s measured in #38), with `RealState` (including a full HURDAT2 parse) built inside the first request;
2. a serial NHC fetch -- `CurrentStorms.json`, then one TC-Vitals bulletin per active storm, each with its own 10 s timeout -- repeated by every concurrent request that arrived while the first was in flight;
3. inside that same request, the calibration audit (#40/#184): `_refresh_live_storms` called `_audit_calibration_due`, which downloaded **every stored cycle of every live storm** from R2, one at a time, every 30 minutes. That cost grew with each cycle a storm accumulated.

**Fix.**
- **KV read cache in the Worker** (`docker/api/src/readCache.ts`, binding `READ_CACHE`). `GET /v1/storms`, `/v1/storms/{id}` and `/v1/storms/{id}/cycles/{label}` are answered from KV without waking the container. Storm list and storm entries are served for up to 30 minutes and then refreshed in the background (stale-while-revalidate); they expire after 7 h so a dead cron makes data disappear instead of look current. Cycle results don't change once run and are kept 90 days. A miss falls through to the container and fills the entry; a 404 is never cached. Every successful cycle run, cron or manual, writes the result and refreshes that storm's entries. Responses carry `X-Anemoi-Cache: hit|stale|miss|bypass`.
- **`Cache-Control: no-cache`** skips the lookup and refills. KV reads can lag a write by up to a minute, so the console sends it for the one read that must see a write it just caused: the storm, right after running a cycle on it.
- **Calibration audit off the request path.** It moved to `POST /v1/internal/calibration-audit`, called once per synoptic cycle after the cron's runs (entry 46). `audit_storm(lead_hours=...)` now skips downloading a stored cycle whose leads are all not yet due or already audited. `/v1/internal/*` returns 404 on the Worker's public route, checked on the percent-decoded path.
- **NHC refresh single-flight and parallel.** One request fetches; concurrent ones serve the storms already known rather than each fetching again (only a process's very first fetch makes callers wait). Per-storm bulletins are fetched concurrently.
- **`RealState` built at startup** on a background thread (FastAPI lifespan), not inside the first request.

**Behaviour change worth knowing:** calibration samples now land once per synoptic cycle, not up to every 30 minutes while someone had the console open.

**Found on the way:** `test_real_state_merges_a_live_storm` hardcoded a 2026-09-22 fix; once that fell outside the 14-day active window (2026-10-06) the test failed on `main` and every PR. It's now dated relative to now.

**Enforced by** `tests/test_api_real_state.py` (listing storms never runs the audit; concurrent requests share one NHC fetch; a stale refresh in flight doesn't block other readers; the internal route is absent from the public schema), `tests/test_calibration_audit.py` (no download for a cycle with no due lead, or with every lead audited), `tests/test_live_atcf.py` (bulletins fetched concurrently, index order kept). The Worker cache has no automated test (`docker/api` has no test runner); it was exercised against a fake KV and container for hit, miss, stale refresh, bypass, uncached 404 and snapshot.

### 45. Return visits drew a blank page until the API answered (#207) — *enhancement*

Even with entry 44, a cache miss still meant waiting on a cold container, behind the full-page waiter, with nothing on screen. Each console page now keeps its last API answer in `localStorage` (`console/src/lib/lastKnown.ts`, keys versioned `anemoi:last:v1:`), draws it at once on the next visit and refreshes behind it; the homepage shows **Updating…** until the fresh answer lands, and reuses the schedule only for the same UTC day. Per-browser convenience only: it never decides what's true, and unavailable or unparseable storage reads as nothing remembered. The storm page also fetches the storm and the cycle it is showing at the same time when that label is already known, instead of one after the other.

**Enforced by** `console/e2e/instant-load.spec.ts` (with the API request held open, a return visit still renders the homepage and the storm; a first visit loads normally). Both return-visit tests fail without the change.

### 46. The cron became a durable Workflow (#208) — *reliability*

`runDueCycles` (#178) ran every active storm's cycle one after another inside a single `scheduled()` invocation, with no retries: a storm whose cycle failed or timed out waited six hours for the next synoptic time, and a busy day risked outrunning the cron's own time limit before the last storms ran. Entry 44 added two more steps to that same invocation.

**Now** the cron (`30 1,7,13,19 * * *`, t+1:30) starts one instance of the `anemoi-cycle` Cloudflare Workflow (`docker/api/src/cycleWorkflow.ts`) per cycle label, with instance id `cycle-<label>` -- so an at-least-once duplicate cron firing finds the instance already exists rather than starting a second run. Steps: **find due storms** → **run cycle {storm}**, one durable step each (retried twice on a 5xx or unreachable container, 2 min exponential backoff, 20 min timeout) → **refresh read cache** → **calibration audit**. One storm's failure never stops the rest.

**Two decisions worth stating.** A 4xx is recorded as `refused`, not thrown as `NonRetryableError`: that error fails the whole instance, not just one storm's step. And a retry first checks the storm's own cycle list, so an attempt that ran but lost its response isn't run twice.

**Review finding fixed before merge (Copilot):** the Workflows runtime re-runs `run` from the top on every resume, replaying finished steps from stored results, so log lines outside step bodies repeated once per later step. Every log line now comes from inside its step; the instance output carries each storm's final outcome.

**Where to look:** Cloudflare dashboard → **Workers & Pages → Workflows → anemoi-cycle** (its own sidebar entry, not a tab on the Worker), or `wrangler workflows instances list anemoi-cycle`. Empty until the first cron after a deploy.

**Enforced by** `pnpm check` and a `wrangler deploy --dry-run` bundle; `CycleWorkflow.run` was exercised with the `cloudflare:*` modules stubbed (recovery on retry, refusal without retry, a permanently failing storm not stopping the next one or the audit, `already run` on retry, replay emitting no duplicate logs). Not runnable under real Workflows locally.

### 47. The storm page never said which cycle it was showing (#209) — *bugfix*

**Reported from production** (AL092026 Isaias, ~07:00Z): the page looked like it showed the 06Z forecast, while the highlighted chip at the bottom said 00Z. The data was right -- the cron runs each cycle at t+1:30, so at 07:00Z the 06Z cycle hadn't run and 00Z was the newest forecast. The page made it look otherwise: the header's `06:00Z` was the storm's latest *fix*, unlabelled; the run form's cycle input defaults to the current synoptic time (06Z) and read as a readout; and the map put `12h, 24h, …` leads, counted from 00Z, beside the 06Z current-fix marker. The only sign of the cycle actually shown was that chip.

**Fix.** A panel under the storm name states the cycle shown ("the latest run", or "an older run; the latest is X" with **Show latest**), that map times count from that cycle and not from the latest fix, and -- for an active storm -- that the current synoptic cycle hasn't run yet: *scheduled for 07:30Z (with the viewer's local time)*, *should appear within a few minutes*, or *overdue; the scheduled run may have failed* (45+ minutes past due). The fix line is labelled **latest fix**; the run form is a labelled **Run a new cycle** group; map points are labelled with their valid time (`08/12Z · 71kt · CAT 1`), the tooltip keeping `+12h from 00Z`. `CYCLE_RUN_DELAY_MIN = 90` in `console/src/lib/utils.ts` mirrors the cron by hand.

**Not caused by entries 44–46**, though found right after them: the page had always worked this way. It only became prominent once automatic cycles (#178) made "the newest cycle" and "the current synoptic time" routinely differ for 90 minutes four times a day.

**Enforced by** `console/e2e/cycle-context.spec.ts`, which pins the clock to 07:00Z with a storm whose latest fix is 06Z and newest cycle 00Z, and checks the stated cycle, the scheduled/running/overdue line, and the older-cycle callout.

### 48. The configs were never read -- every value is now loaded at runtime (#211) — *enhancement*

**Asked to validate that `configs/*.yaml` are used by the code.** They weren't: nothing loaded them. `pyyaml` was a declared core dependency nothing under `src/` imported, every value lived as a module constant or function default, and the files' own comments said "kept in sync by hand, there is no loader". The only enforcement was a test checking 3 values of about 70 -- added after #188 left `ensemble.members` at 20 for a release.

**What the audit found**, checking every key against what the code actually ran (including callers -- none of `plan_cycle`, `build_products`, `build_cone`, `landfall_probability` or the curriculum stages was called with an override, so their defaults were what ran):

- **All ~70 values matched.** No runtime behaviour was wrong.
- **Missing parameters:** the calibration audit's four constants had no config entry; the load-shed ensemble size (25) existed only in prose; the cone percentile (67) and landfall radius (60 nm) that define two served products were undocumented; and the production run offset (t+1:30), hand-copied into the Worker's cron and the console, appeared nowhere.
- **Duplication:** the 12 h max NWP lag was a literal default in four places (`time_utils`, `scheduler`, twice in `availability`); the vitals timeout was hardcoded as `ADVISORY_OFFSET − 70 min − margin` beside the function that derives it.
- **Wiki mismatch:** [Configuration Reference](Configuration-Reference) showed Stage B's `season_range` as `[2015, 2019]` -- a range with no real GDAS data -- while the YAML and code said `[2021, 2023]`.
- **Stale comments:** `inference.scheduler` gave the vitals timeout as t+1:30 (it is t+1:20, entry 11) and the load-shed ensemble as "10 instead of 20-50" (25 instead of 50 since #188).

**Fix: a runtime loader.** `anemoi.config` reads the files at import into the same constants and defaults, so no call site changed and every value is written once. The missing parameters were added; the four lag defaults and the hardcoded timeout now come from one place.

- **No built-in fallbacks.** A missing directory, file or key is a `ConfigError` naming the file and key. A fallback would let a misdeployed config run on numbers nobody can see -- the same silent drift, moved.
- **Fixed keys are refused if changed**, with the reason: synoptic hours, the t−6 lag, product lead times (the models' output heads), stage names and flavors, the drift reference flavor, promotion's split and flavor, nightly-refresh suppression during active storms. `vitals_timeout_minutes` is refused unless it equals the value derived from the budgets.
- **Deployment.** `configs/` was excluded from the image build context and copied by neither runtime stage, so the API container would have failed at import. Both images now ship it at `/app/configs`; and since a config edit is now a behaviour change, `configs/` counts as an API change in the deploy plan.
- **Images are built and started before they ship.** No workflow built the API image before production: the first build was inside `wrangler deploy`, so an image that couldn't start would have been found live. "Test: docker/api" now builds the `api` target and runs `.github/scripts/smoke-test-image.sh` -- the image's own `CMD`, no env, until `/v1/health` answers in real mode -- on every PR touching the API or `configs/` and before every deploy. The two training-image paths (GHCR workflow, Cloud Build) run the same script's training check before pushing.
- **Behaviour unchanged.** Every loaded value equals the constant it replaced; `cone_nominal_rate` is written as `0.6666666666666666` (exactly 2/3) rather than `0.667` so loading it shifted nothing. The full suite passes unchanged apart from the sync test itself.

**Enforced by** `tests/test_config_sync.py`: every key in the files is read by some module (a key nothing reads fails -- it is a setting someone would edit expecting an effect); edited values reach the code in a fresh interpreter; 16 kinds of invalid file are each refused with their message (fixed keys, a budget change without re-deriving the timeout, wrong types including `true` for a number, a missing key, an impossible date, a labels-only source as an input, …); a copy of the image layout (`/app/src` + `/app/configs`) imports with no env var and fails clearly without `configs/`; both Dockerfile stages copy it and `.dockerignore` admits it; `deploy-plan.sh` redeploys on it; and the Worker's cron and the console's `CYCLE_RUN_DELAY_MIN` match `scheduled_run_offset_minutes`. Each was confirmed to fail on the drift it guards against.

### 49. Anyone signed in could overwrite the official forecast (#212) — *security, bugfix*

**Found in a review of the console → Worker → API → R2/KV path after #211.**

- **The cycle gate could be bypassed.** The Worker matched `POST /v1/storms/{id}/cycles` against the raw path, while uvicorn decodes it. `POST /v1/storms/AL012026%2Fcycles` skipped the 401, the rate limiter, metering and the KV update, and the API ran the cycle anyway (reproduced: `201`). The KV entry then served the replaced cycle for up to 90 days.
- **A run replaced the shared forecast.** `run_cycle` had no notion of an existing label. Any signed-in POST overwrote it in memory, R2 and KV -- with the caller's `lat`/`lon`/`wind_kt`, `members=1`, `worst_case`, or a label years outside the storm (`20200101_00Z` on a 2026 storm: `201`). A tab opened at 07:00Z still holds `…_06Z` in its run form; clicking Run at 14:00 silently replaced the scheduled 06Z cycle.
- **A manual run cancelled the scheduled one.** The Workflow skipped any storm whose `last_cycle` equalled the label, and the form defaults to the current synoptic label. A run at t+0:45 became the official cycle, on the estimated vitals the t+1:30 schedule exists to avoid.
- **Scheduled cycles ran 20 members.** The Workflow hard-coded `members: 20`; #188 raised the default to 50. Every scheduled cycle was a reduced ensemble, and the calibration audit mixed both sizes.
- **Two runs of one label could execute at once** (a manual POST racing the Workflow, or a Workflow retry racing its own lost attempt); the last to finish won in R2 and KV.
- **Smaller:** the home page's `Promise.all` blanked a KV-served storm list when `/v1/health` failed on a cold start; health, schedule and skew weren't cached, so a visible tab kept the container awake; an anonymous `Cache-Control: no-cache` woke it at will; a typed `…_6Z` label pinned the page to a cycle stored as `…_06Z`, 404ing every poll; and the WebSocket read the demo state in real mode ("unknown storm" for every real storm).

**Fix.**

- **The Worker matches the decoded path** (`routing.ts`, as `isInternalPath` already did), refuses an undecodable one, and strips `X-Anemoi-Run-Source` from public requests. Only a signed-in caller can bypass the cache.
- **`api.cycle_policy`**, enforced by `RealState.run_cycle`. The Workflow marks its runs `scheduled` (a header only it can send) and they are the official cycle: a second one is `409 exists`, a manual run of the label is replaced. A manual run only fills a label nothing has run (`409 exists` otherwise, unless an operator asks to `replace`), waits for an active storm's scheduled run time (`409 not_scheduled_yet`), and must fall within the storm's track (`400`). One run per (storm, label) executes at a time (`409 in_progress`, which the Workflow retries). The API image also refuses a manual run with no resolved user (`ANEMOI_REQUIRE_CALLER`), in case anything ever gets past the Worker again.
- **Every result records its run** (`run.source`, `run.overrides`), in the served JSON and in R2, so the console can label a manual run and a retrain can tell an as-issued forecast from an experiment.
- **The Workflow sends no `members`**, so scheduled cycles get the configured full ensemble; it no longer filters on `last_cycle`.
- **Console:** `Promise.allSettled` on the home page; the pinned label comes from the stored result; a manual run is labelled as such. **Read cache:** `/v1/health`, `/v1/schedule` and `/v1/monitoring/skew` are cached, keyed by exactly the query they depend on. **WebSocket:** reads the configured state off the event loop and closes after 15 minutes so it can't keep the container awake.

**Not changed:** the demo state still runs anything (no cron, no shared audience). Three console e2e tests that run cycles without signing in (`landfall-and-verification` "coastline", `periodic-refresh` "in flight" and "leaves the cycle the user selected") fail on `main` too since #171 required sign-in; CI runs only the auth suite.

**Enforced by** `tests/test_cycle_policy.py` (each rule, through the real API too: run info stored in R2, the scheduled run replacing a manual one, an operator replace, the `not_scheduled_yet` window, a concurrent run refused, the image's caller requirement, the real-mode WebSocket) and `docker/api/test/*.test.ts` under `pnpm test` (encoded-slash and encoded-letter cycle paths, undecodable paths, the Workflow's reading of each API answer, cache keys for the new routes, anonymous vs signed-in bypass), now run by "Test: docker/api".

### 50. The as-issued working fixes were never kept (#213) — *data*

**Found reviewing whether current-year storms are collected well enough to retrain on.** Training builds its inputs from final best-track positions plus noise (`besttrack.emulate_working_track`) whose sizes -- 15 nm, 5 kt, 3 mb -- are placeholders. The fix the code already has, `recalibrate_from_pairs`, needs (working, final) pairs for the same storm and time. The final half arrives in HURDAT2 each spring. The working half was not being kept by anyone in a form we can rely on:

- the live feed was held in memory for 30 minutes; only the last 20 fixes of cycles a *real model* contributed to reached R2 (`monitoring/skew_operational/`);
- NHC overwrites the working b-deck (`atcf/btk/`) with the final best track after the season, and documents no retention for `atcf/com/*-tcvitals-arch.dat` or `CurrentStorms.json`;
- `fetch_live_track` kept the *first* bulletin per valid time, so NHC's own corrections never reached the live track either.

**Fix.** `data.atcf_archive` copies NHC's files verbatim to R2 `archive/atcf/{year}/` after every synoptic cycle -- a new last step of the cycle Workflow (`archive atcf`, via `POST /v1/internal/archive-atcf`), so it never delays a forecast -- and by hand with `anemoi atcf-archive`:

- `CurrentStorms.json`, and per storm its TC-Vitals archive, working b-deck and public a-deck (whose CARQ lines carry the as-issued initial conditions);
- **every basin** NHC lists, not only the trained one -- an EP storm's pairs estimate the same noise, and choosing later is free;
- **only new content is written**, keyed `{fetched}_{sha12}`; nothing is overwritten, so every revision NHC served is kept exactly once;
- a storm stays on the list for 3 days after it leaves `CurrentStorms.json`, so its last bulletins and the post-storm b-deck are caught;
- best-effort per file: a missing a-deck is `not_published`, one failed fetch doesn't stop the rest; only an unreachable index fails the step (retried, and the next cycle tries again).

`archived_tcvitals(store, season)` reads a season back: every bulletin once, in issue order, revisions included -- the first is what was used at the time, the last is NHC's correction. The live track now uses the latest revision per valid time.

**Not in this change:** using the archive. Pairing it against HURDAT2 to recalibrate the noise, and counting it toward the data-volume trigger, need a HURDAT2 newer than the pinned 2023 file -- entry 53. `data.sources`' `besttrack_working.retention` said "permanent"; it now says what's true.

**Enforced by** `tests/test_atcf_archive.py`: verbatim bytes for every product and basin; identical content not rewritten and nothing overwritten; the 3-day window; per-file failure isolation; an unreachable index raising; revisions read back in issue order; the live track taking the corrected position; the internal route and Workflow step existing.

### 51. A served cycle didn't say what it ran on -- and some of what it said wasn't true (#214) — *bugfix, provenance*

**Found in the same review (training/serving skew).**

- **The initial fix was the storm's latest, relabelled.** `RealState.run_cycle` built every cycle's fix from `storm.latest_fix` with the target time stamped on it. For a past label that was a position from later in the storm's life -- a manual 06Z run on a storm last fixed at 18Z started from the 18Z position. `extrapolate_fix` (§6.2.2) existed and was never called.
- **`vitals: observed`, `nwp_cycle_lag_hours: 6`, `issued_at` and `on_time` came from the plan, not from what happened.** The plan uses a static latency model, so every cycle reported observed vitals and an on-time issue at the plan's target, whatever the clock said.
- **A cycle no trained model ran on carried no flag.** Only `contributors: {}` gave the straight-line placeholder away.
- **Nothing recorded which model versions ran, how they were combined, which gridded analysis they read, the commit or the config** -- so no later comparison (skew, calibration, a retrain's evaluation) could be sliced by any of it. Neither image carries `.git`, so even training runs had no commit.
- **EP/CP/WP storms ran through AL-trained models** with nothing on the cycle saying so.

**Fix.**

- `initial_fix()`: the storm's own fix at the cycle time (WORKING; `final_best_track` for an archive storm, whose fixes are labels), else the last motion vector extrapolated (`extrapolate_fix`, ESTIMATED), else the last earlier fix held. `vitals_estimated` follows what happened; `worst_case` withholds the fix.
- `issued_at`/`on_time` are when the cycle finished (`nwp_cycle_lag_hours` is entry 52's). New flags: `deterministic_fallback:synthetic`, `input:final_best_track`, `vitals_source:persisted`, `basin_untrained:<basin>`.
- The real deterministic path records `model_versions` (with `fusion` when learned fusion ran), `fusion` (`learned`/`inverse_error`/`synthetic`/`demo`) and `gridded_source`; it now reads the gridded fields once per cycle and shares them across models.
- Every result carries `provenance` (fix source and the fix itself, model versions, fusion, gridded source, basin, start time, commit, configs digest), served and stored. The console says in a line what the cycle started from and how it was combined.
- **A record per run** at `archive/cycles/{year}/{storm}/{label}/{started}/`: `manifest.json` (the result and the storm's fixes up to the cycle time) and `fields.npz` (the gridded fields the models read). With the commit, enough to rebuild every model's input. Written for every run, real model or not -- the skew record only covered cycles a real model ran on.
- **`anemoi.provenance`**: the commit from `ANEMOI_GIT_SHA`, else `build-info.json` (written by CI before every image build -- test, deploy, GHCR, Cloud Build -- and copied into both images), else `git rev-parse`, else `None`; and a sha256 over `configs/*.yaml`. The smoke test checks the image reports the commit CI built it from.

**Enforced by** `tests/test_cycle_provenance.py` (the fix at the cycle time not the latest; each fix source; overrides; the commit from env and from `build-info.json`; through the API: provenance, flags, a real `issued_at`, `on_time` false for a late cycle, the input record with and without gridded fields, an extrapolated EP storm flagged untrained) and new assertions in `tests/test_real_inference_cycle.py` (versions and fusion recorded for four models and for the learned five).

### 52. The gridded models couldn't join a scheduled cycle (#215) — *bugfix, train/serve consistency*

**Found in the skew review.** §6.2.1 says cycle `t` consumes the `t−6` NWP cycle; `select_nwp_cycle` plans it and the payload reported `nwp_cycle_lag_hours: 6`. No feature builder read it. `_current_fields` fetched the GFS **analysis valid at `t`** -- published around t+3:30, while the scheduled cycle runs at t+1:30. So the CNN, Transformer, GNN and PINN almost never contributed to a scheduled cycle; learned fusion and diffusion need all five, so scheduled cycles were LSTM-only with a climatological cone. Stage B trained on analyses too, so even where a live fetch succeeded it matched training only by accident of timing. And the live cache was keyed by storm and time alone: a run with a position override reused a patch centred somewhere else.

**Fix.**

- **Live:** `fetch_live_nwp` reads the `t−6` cycle's `f006` (`gfs_url(t, 6)`), else `t−12`/`f012`, else nothing -- once per cycle, shared by every gridded model, cached by storm, time, forecast hour and position. `RealState` fetches it before anything runs, so the plan, `nwp_cycle_lag_hours`, `nwp_stale` and `provenance.nwp_cycle`/`nwp_forecast_hour` describe the NWP actually used; none at all is `nwp_unavailable`.
- **Training:** `curriculum.yaml` `stage_b.nwp_lead_hours: 6` is what `anemoi gdas-cache` fetches by default (`--nwp-lead-hours` to override; `0` for analyses). A cache directory records its lead in `_meta.json` and refuses another (`CacheLeadMismatch`) -- a pre-#215 directory, which has no `_meta.json`, holds analyses. Forecast caches archive under `gdas_archive_f006/`. Registered versions carry an `nwp_lead_hours` tag.
- **Mismatch is visible, not refused:** a gridded model fed a forecast hour other than its tag still runs -- a 6 h forecast is close to an analysis, and refusing would leave no gridded model at all until the next retrain -- but `input_skew:<models>` and `provenance.input_skew` say so. Every version registered before #215 has no tag (= analyses), so live cycles are flagged until Stage B is retrained on an `f006` cache (entry 53's retrain picks this up).
- `GriddedFields` records `nwp_lead_hours` and `source` (cached with the fields); `gdas_likely_unpublished` judges the `f006`.

**Not changed:** the skew audit still replays on ERA5T analyses -- that difference is what it measures. Patch centring in *training* (patches centred on the final best-track position, fixes noised around it) is unchanged; the noise calibration in entry 53 is the first step.

**Enforced by** `tests/test_nwp_lead.py` (URLs across a day boundary; `f006` first, `f012` fallback, none; the cache keyed by position; lead and source surviving the cache and a pre-#215 cache reading as analyses; one lead per cache directory; the training tag; through the API, the payload and provenance reporting a `t−12` fallback and `nwp_unavailable`), the refusal case for a non-synoptic `nwp_lead_hours` in `tests/test_config_sync.py`, and `input_skew` assertions in `tests/test_real_inference_cycle.py`.

### 53. A retrain would never have seen a new season (#216) — *data, training*

**Found reviewing whether current-year storms are collected well enough to retrain on.**

- **One pinned HURDAT2.** Both images downloaded `hurdat2-atl-1851-2023-042624.txt`; every training run parsed it. NHC publishes each season's final best track the following spring, so 2024's (and later) was never trained on.
- **The data-volume trigger could never fire.** It counted fixes *valid after* the newest registration -- in a file that never changed, and a published season's fixes are all dated last year anyway.
- **The fixed split tables didn't move and overlapped.** Stage B's test seasons (2024–25) were empty; Stage A's test season (2023) was Stage B's validation season, which promotion is decided on.
- **No provenance from training.** The Cloud Run image has no `.git`, so `build_run_tags` returned None and no MLflow stage run was logged; `trigger` was `manual_sweep` for every run; nothing recorded which HURDAT2 a model trained on.
- **The noise emulator stayed on placeholders** (15 nm / 5 kt / 3 mb) -- nothing paired real working fixes with final ones (the working half is kept since entry 50).
- **Nothing ran the skew audit.**

**Fix.**

- `anemoi hurdat2-fetch` (`data.hurdat2_source`): the newest Atlantic file in NHC's listing -- latest season, latest release -- with a manifest (file, URL, sha256, last season); the pinned file, flagged, if the listing can't be read. Run at both image builds and at the start of every training job.
- `data.splits.season_boundaries(N)`: Stage B trains 2021..N−2, validates N−1, tests N; Stage A trains 1980–2019, validates 2020..N−2, tests N. Every real training path derives them from the archive it's given (`boundaries_for_tracks`), and so does `gdas-cache`.
- Data volume counts fixes in seasons newer than every Group 1 model's `hurdat2_last_season` tag (none = 2023).
- Registered versions carry `hurdat2_file`, `hurdat2_sha256`, `hurdat2_last_season`, `config_sha256`; run tags carry the real commit (`anemoi.provenance`), the derived split and the real trigger (`train-schedule --trigger`, set by `retrain-check` from what fired).
- `anemoi noise-calibrate --season N`: the archived as-issued TC-Vitals (first bulletin per time) paired with HURDAT2's final track; prints the `working_track_noise` values and stores the measurement in R2. Applying them is a reviewed config change.
- **The skew audit runs as a step of the cycle Workflow** (`skew audit`, `POST /v1/internal/skew-audit`), after every synoptic cycle, in the API container -- the same image and inference code that served the cycles it replays, with its storage credentials already in place. Each pass takes the oldest six due cycles (`audit_run(max_records=)`) so the step stays short and retryable; the rest wait for the next cycle. `anemoi skew-audit` remains for a by-hand backfill. (A GitHub Actions schedule was considered first; it would have needed the bucket's credentials as repository secrets and replayed on a runner, not the serving image.)

**Not changed:** the `TestSetBudget` log is still in memory only; nothing instantiates it yet. Patch centring in training (entry 52) is unchanged.

**Enforced by** `tests/test_retrain_seasons.py` (the listing picker incl. a NE Pacific file and two releases of one season; the manifest; the pinned fallback; derived boundaries for several archives, Stage B's validation season absent from every Stage A split and the test season from every train/val split; a 2024 archive's test season non-empty; as-issued pairing and RMS; run tags with commit, split and trigger; the Dockerfile, entrypoint and scheduled workflow), the data-volume count test in `tests/test_cli.py`, and the real-run fixtures, now with a 2022 storm for Stage B validation.

### 54. The storm page's run form, pickers, and cycle shown drifted apart (#217) — *bugfix*

**Reported from production** (EP212026 Trudy, 15 Oct, ~13:40Z): latest cycle 12Z, viewing 06Z from Past cycles, and the **Run a new cycle** form on `20261015_00Z` -- a cycle the storm had, typed by nobody -- with a `409 … already has a 20261015_00Z cycle` banner above it.

- **The form's cycle was fixed when the page was created.** It defaulted to the synoptic time at mount and never moved, so a tab opened just after midnight offered 00Z all day, and **Run cycle** could only 409. A storm whose track ended months ago defaulted to today's label, which the API refuses as outside the track.
- **The hour select could disagree with the text field.** A label at a non-synoptic hour (`_07Z`) has no option, and the select fell back to showing 00Z.
- **Nothing cleared a run's error** except the next poll, up to a minute later, and a 409 left no way to the cycle it named.
- **A failed Past-cycles click still selected its chip** ("Viewing an older cycle") while the panel and map showed the previous cycle; a slower earlier click or poll could also land after a newer one.
- **Every per-storm value survived a move to another storm.** A client-side navigation on the same route reuses the page component, and only `onMount` loaded data, so the next storm kept the last one's pinned cycle, form, and error -- and asked the API for the old storm's cycle labels.
- **Signed-out visitors learned only by clicking.** **Run cycle** silently went to the sign-in page, and signing in landed on `/profile`, not back on the storm.

**Fix** (`console/src/routes/storms/[stormId]/+page.svelte`, `CycleDateTimePicker.svelte`, `utils.ts`).

- **Form.** It follows `defaultCycleToRun(storm, now)` until the user edits it. That is the current synoptic cycle while it is within `CYCLE_LIFETIME_GRACE_H` (12 h, mirroring `cycle_policy.LIFETIME_GRACE`) of the latest fix; otherwise it is the storm's newest cycle not yet run. The default re-evaluates on every poll, and the poll still never touches an edit.
- **Run button.** A malformed or off-synoptic label shows why and disables **Run cycle**. A label the storm already has says "has already run" and offers **View it**.
- **Errors.** Editing the cycle clears the banner. A 409 re-reads the storm (bypassing KV), so Past cycles and the form show the cycle that exists.
- **Viewing a cycle.** It pins only after the cycle loads, clears a stale error, and lets the newest click win. A poll's answer is dropped if the user picked another cycle meanwhile.
- **Changing storm.** `openStorm(id)` runs whenever the route's `stormId` changes. It resets the storm, the cycle, the pinned label, the error, the form (members back to 50, coastline cleared) and the hover. A response for a previous storm is dropped, including a run's result arriving after the user moved on (Copilot review).
- **Signing in to run.** A signed-out visitor sees "Running a cycle needs an account — sign in and you'll come back here." Both that link and **Run cycle** go to `/auth/login?next=/storms/{id}`. The login form's callback and the signed-in redirect honour `next` only as a same-site path (`$lib/auth-return.ts` `safeNext`), so it can't be used as an open redirect.

**Enforced by** `console/e2e/storm-state-sync.spec.ts`, written first and failing on the old page. Each test is one thing a user does and what they should see at each step; every one checks that the panel, the chips, the callout and the three form fields agree.

*Someone reading a storm*:

- opening on the newest cycle, with the next one offered to run;
- being told running needs an account, and coming back after signing in;
- browsing an older cycle while newer ones arrive, then **Back to latest**;
- following the latest as a new cycle lands (the form moving on with it);
- the text field, date button and hour select agreeing;
- an existing cycle offered to view;
- a past cycle that won't load;
- moving to another storm and back;
- an archive storm;
- a phone-width screen with no sideways scroll.

*A signed-in forecaster running a cycle*:

- the sign-in redirect staying on-site;
- a successful run, from **Running…** to the cycle shown, with the request body checked;
- a `not_scheduled_yet` refusal, resolved by the cron's run;
- a failure, then a retry;
- a 409 `exists`;
- moving to another storm mid-run.

The spec mocks the API, so CI now runs it against the built Worker next to `auth.spec.ts`.

**Also fixed in the suite.** The 14 older specs that click **Run cycle** had failed since #171 by being sent to sign in. They now sign in and run a label the storm doesn't have. Signing in from parallel workers is serialized (`withEmailLock`). The closed-registration tests run as their own project, after the rest.

### 55. Numba evaluated for the Python numerics -- not adopted; the loops vectorised instead (#218) — *evaluation, performance*

**The question.** Would compiling the Python-side numerics with Numba speed the project up?

**Where the time goes, measured.** Training is torch forward and backward passes, which Numba can't compile. A live cycle's cost is model inference and the NOAA/GCS fetches. The Python numerics that remained were small loops making one NumPy call per point:
- per-member distances in the cone and landfall;
- displacement-to-position conversion in every training runner's validation, the latents, the PINN, the spread backtest and consistency distillation;
- one distance and bearing per pair in `verify()`;
- per-row CRPS and rank histogram;
- per-case motion bearings in the ensemble calibration.

Each NumPy call carries ~10 µs of overhead, and that overhead was most of the time.

**Benchmarked, three ways** (`numba 0.68.0`, NumPy 2.5.3, Python 3.13):

| loop | as written | vectorised NumPy | Numba |
|---|---|---|---|
| displacement → position, 20k windows × 7 leads | 926 ms | 22 ms | 21 ms + 2.7 s compile |
| CRPS, 2,000 cases × 50 members | 26 ms | 0.8 ms | 4.1 ms + 1.3 s compile |

**Decision: Numba is not adopted.**
- Vectorised NumPy was as fast or faster on every loop.
- Numba's import (~1.3 s) and per-function compile (1–3 s on first call) would land on every cold start of the scale-to-zero API container (entry 38), unless cached to disk, which is fragile in a read-only image.
- It adds llvmlite (57 MB) to every install, including the CPU-only API image.
- It pins NumPy (`<2.6` for 0.68), and this project tracks the newest NumPy.

Worth revisiting only for a loop that is genuinely sequential (each step depending on the last) over large arrays. Nothing here is.

**What changed instead.** Every one of those loops became array maths, with no new dependency and no public signature changed.
- `geo` gained `bearings_deg`, `offset_positions` and `cross_along_track_nms`. The scalar forms delegate to them, so each formula exists once.
- `training.real_run` gained `displacements_to_latlon`, `displacements_to_absolute` and `verification_pairs`. The last replaced three copies of the same pair-building loop.
- The climatological fallback ensemble keeps its random draws in the same order, so a seed gives the same members.

Measured on the same inputs, main vs this change:
- converting 20k × 7 displacements: 822 → 30 ms;
- building 140k verification pairs: 2.22 → 0.64 s;
- `verify()` over 140k pairs: 1.32 → 0.13 s;
- CRPS: 22.6 → 0.8 ms;
- rank histogram: 9.1 → 0.13 ms;
- a 50-member cycle's products: 8.2 → 2.7 ms;
- the whole demo cycle: 12.6 → 5.6 ms.

**A bug found on the way.** `geo.haversine_nm` decided its result was a scalar from the *first* point alone. A single point against an array of points therefore called `float()` on an array and raised. No caller passed that combination until the cone did; it now decides from the result's shape.

**Enforced by** `tests/test_vectorised_numerics.py`. It checks every array form against an independent per-point reference in plain `math`:
- the geodesy, and displacement conversion, including zero displacement and the antimeridian;
- `verification_pairs` (same pairs, same order) and `verify`, with and without motion bearings;
- CRPS against the O(m²) pairwise form, including ties;
- the rank histogram, including ties;
- the calibration bearings and member errors;
- the cone and landfall;
- the seeded climatological ensemble;
- the `haversine_nm` broadcast.

The API job in `deploy.yml` runs it, since the cycle's product maths is what the API serves.

### 56. Which basins the models know came from a constant, not the models — *provenance, design*

`data.atcf.TRAINED_BASINS = {"AL"}` decided whether a storm's forecast was flagged `basin_untrained:<basin>` and whether the console showed its badge. That was true, since training has only read the Atlantic HURDAT2, but nothing tied it to the models: training on another basin would have left every one of its storms flagged until someone edited the constant, and once someone had, rolling back to an Atlantic-only champion would have left them unflagged.

**Fix.**

- A version's registry tag `trained_basins` (`"AL"`, `"AL,CP,EP"`) says which basins it trained on. It must come from the examples training consumed -- the archive a run is given also holds held-out seasons and storms a model may skip -- so the archive's provenance (`training_data_tags`) never sets it; phase 1's runners do, from their sample counts.
- `ModelRegistry.trained_basins()` is the basins **every** Group 1 champion trained on, since a cycle can combine any of them. A champion without the tag counts as Atlantic-only (`LEGACY_TRAINED_BASINS`), which every version so far is.
- The storm list, the storm page and the cycle (`basin_untrained:<basin>`, `provenance.trained_basin`) read it; the storm routes refresh the registry first, as the registry routes do, so a promotion or rollback made elsewhere shows within its refresh interval. The constant is gone.

**Plan.** `docs/multi_basin.md` proposes how the other basins come in: one model per architecture rather than per basin, Southern Hemisphere storms mirrored into the Northern, the basin as an input, 1-minute winds only (JTWC's columns in IBTrACS outside NHC's basins), and per-basin promotion gates with the Atlantic unable to regress. Phases: Eastern/Central Pacific, then Western Pacific and North Indian, then the Southern Hemisphere.

**Enforced by** `tests/test_registry.py` (no champion, a champion without the tag, champions tagged, one Atlantic-only champion keeping a basin out, an unpromoted candidate changing nothing), `tests/test_retrain_seasons.py` (the tag on a run), `tests/test_api_real_state.py` (an Eastern Pacific storm flagged until every champion is tagged with it).

### 57. One model, three basins: the Eastern and Central Pacific (phase 1 of docs/multi_basin.md) — *data, training, design*

**Decided:** one model per architecture for every basin, not one per basin; the Atlantic is the basin that can block a promotion.

- **Data.** `curriculum.yaml` `data.basins: [AL, EP, CP]`. `anemoi hurdat2-fetch` writes the Atlantic and Northeast Pacific HURDAT2 to one file, all or nothing, each source in the manifest. Every training and cache command reads the configured basins from it. The API lists the newest archive storms by end time, not file order.
- **Basin input.** All five Group 1 models take a one-hot of the storm's basin: columns on track sequences and graph nodes, constant channels on field stacks, entries on PINN's environment vector (`training.basin_input`). Each version records its columns (`basin_inputs`); serving builds inputs from the tag, blanking a column for a basin the version never had samples from. A version without the tag gets none, as it was trained.
- **Per-basin scores.** Every validation run records each basin's errors and sample counts (`metrics.basin`); twelve hand-written metric blocks now share `real_run.validation_metrics`. Each run also scores persistence on exactly the windows and leads the model was scored on (`StageWindow.persistence`). `trained_basins` becomes the basins a run had training samples from -- a gridded model with no cached fields for a basin didn't train there -- and `verified_basins` the ones it trained in *and* beat persistence in. Basin input columns a model never trained on are blanked once, on the artifacts, before the joint latents or the `basin_inputs` tag read them (`basin_gates.resolve_basin_inputs`); PINN's candidate keeps its own (`candidate_basin_inputs`). With no reference-basin score, promotion refuses rather than read another basin's.
- **Serving.** A basin is in distribution once every Group 1 champion is verified in it (`ModelRegistry.verified_basins`); before the tag, the Atlantic.
- **Promotion.** Compared on the Atlantic alone, thresholds read there; must stay verified wherever the incumbent is; up to `new_basin_tolerance` (5%) worse on the Atlantic when newly verified elsewhere.

**Not changed:** the cone radii are still NHC's Atlantic values for every basin.

**Enforced by** `tests/test_basin_gates.py`, `tests/test_retrain_seasons.py` (the multi-archive fetch), `tests/test_real_run.py` and `tests/test_real_run_cnn.py` (real two-basin training runs), `tests/test_real_orchestrator.py`, `tests/test_api_real_state.py`, `tests/test_config_sync.py` (bad basin and tolerance values refused).

---

### 58. The training image builds on GitHub runners, its dependencies cached as one layer (#224, #225, #227, #229) — *build, ci*

**Decided:** CI builds the Cloud Run training image (CUDA torch, unchanged) on every push to `main` that changes it, on a GitHub-hosted runner, and points the `anemoi-train-schedule` job at it. Cloud Build stays for a build by hand.

- **Why not Cloud Build.** Each build there took ~11 minutes: ~4 reinstalling every dependency (no cache between builds) and ~5.6 pushing the whole 3.45 GB image, because the runtime stage copied the dependencies and the project install as one venv layer that changed with every code change. Its upload had also been broken since #211 (`.gcloudignore` left out `configs/` and `.github/scripts/`, #224), and its default staging bucket needs project-wide bucket listing (#225).
- **Layers.** `training-deps` installs the dependencies alone, keyed on `uv.lock` and `pyproject.toml`; the runtime image copies that venv as one layer, then what the project install added (12 files, ~112 KB), then `src/` and `configs/`. With BuildKit's registry cache in Artifact Registry (`anemoi-train:buildcache`), a code change reuses the dependency layer and the push skips it.
- **Checks before push.** The smoke test, and torch's version against the one `uv.lock` pins from PyPI with CUDA set (`2.14.0+cu130`, CUDA 13.0) -- not the `+cpu` build. A PR that changes how the image is built runs both without GCP access.
- **Auth.** Workload Identity Federation, trusting only this repository's `main` branch, as `anemoi-ci-build`: `artifactregistry.writer` on the repository, `run.developer` on the job, `iam.serviceAccountUser` on the account the job runs as (`docker/cloud-run-training/setup-ci.sh`). Cloud Run checks that whoever updates a job can pull its image (#227).

**Enforced by** `tests/test_config_sync.py` (smoke-tested before pushed), and the workflow's own checks.

---

### 59. ERA5 caching is bandwidth-bound: read each variable once, and shard across tasks (#226, #228) — *data, performance*

**Found** filling the caches for phase 1 (decision 57): ERA5 on Cloud Run ran at 0.07 fixes/s, ~64 hours for the 16,044 new train-split fixes.

- **Cause.** ARCO-ERA5 stores each time step of a 3D variable as one chunk of all 37 levels over the whole globe (~150 MB raw), read whole whatever is selected. `era5_to_gridded_fields` selected 200 and 850 hPa separately, reading u and v twice: ~800 MB per sample (measured). More threads don't help: they share one machine's network link (4 fetches on 4 threads or 4 processes took as long as 4 in a row).
- **Fix.** u and v are read once for both levels: 544 MB per sample (measured, fields identical). `era5-cache`/`gdas-cache` take `--shard-index`/`--shard-count`, defaulting to `CLOUD_RUN_TASK_INDEX`/`CLOUD_RUN_TASK_COUNT`, so `--tasks N` fetches N disjoint shards on N instances (`gridded_cache.shard_tracks`, striding by fix).
- **Also (#226).** Cached `.npz` files are written in one sequential write. `np.savez` to a path seeks back to fill in zip headers, which gcsfuse's streaming upload can't take on the Cloud Run `/cache` mount: one `OutOfOrderError` per file, then a slower fallback. The files were intact either way (177 checked).

**Enforced by** `tests/test_real_gridded.py` (each variable read once, levels in the right fields), `tests/test_gridded_cache.py` (shards disjoint, covering, balanced; one write per file).

### 60. A live system view, read from the models, behind sign-in with the other Develop pages — *console, api, security*

**Decided:** the console's **Develop → Architecture** page draws the system from the registry and the models themselves; the Mermaid diagram on Home stays as the plain overview. Architecture, Registry, Monitoring and Retraining are signed-in only, grouped under a **Develop** menu.

- **What a model is made of.** `GET /v1/registry/{model}/architecture` builds the served version from its `arch_params` tag (#79) -- the same rebuild serving does -- runs one input of the shape training feeds it (a `SEQUENCE_LENGTH` fix history, the 41×41 storm-centred crop, that crop as an 11×11 lattice for the GNN), and records each module's type, output shape and parameters (`models.architecture`, cached per version). A version from before `arch_params` is described from the builder's defaults and says so.
- **The page.** A left-to-right graph of the pipeline: each model node is the pinned version, its stage, parameters, 48 h track error and basins (a version without `trained_basins` counts as Atlantic-only, as the registry does, decision 56); edges carry the real tensor shapes. Beams show data flow; selecting a model mutes every edge off its path, from the sources it really reads. Since decision 67 every registered source is drawn from `/v1/sources`' `used_by`. The layer view draws each module as a block sized by its output shape, containers opened into their members, identical runs merged as ×N; on large screens it's a popover over the graph sized to its contents, with a scrolling module list under a pinned header.
- **Access.** Each Develop page has a `-guard.ts` (`$lib/server/require-sign-in`) that sends a signed-out visitor to sign in and back. anemoi-api-real's Worker refuses the reads only those pages make without a user or API key (`requiresSignedInUser`); the reads the public storm page makes stay open. The architecture endpoint also builds models on the container, another reason not to leave it open.

**Enforced by** `tests/test_model_architecture.py` (every model described; a version's `arch_params` used; the GNN fed its real lattice), `docker/api/test/routing.test.ts` (which reads need a user, decoded paths included), `console/e2e/develop-pages.spec.ts` (redirects, the Develop menu, the system and layer views, muted beams; the registry and monitoring tests moved here, as those pages now need sign-in).

---

### 61. MLflow is optional: a down server stalled GPU training, and nothing it records lives only there (#233, #235) — *tracking, training*

**Found** on the first multi-basin GPU run (2026-11-12): MLflow answered 502, and after the LSTM's Stage A the run sat at 0% GPU and 1% CPU for 20+ minutes. Tracking never fails a run, but MLflow's client retries each call 7 times with a doubling backoff and a 120 s timeout, about four minutes per call, and each stage makes several calls. Across 13 stages that is hours of an idle GPU against Cloud Run's 12-hour GPU task limit.

- **Fail fast.** `mlflow_client_from_env()` defaults `MLFLOW_HTTP_REQUEST_MAX_RETRIES=2` and `MLFLOW_HTTP_REQUEST_TIMEOUT=20` (an explicit env value wins) and probes the server with one read-only call. Unreachable at startup means no client, so the run never calls it again.
- **Durable copy.** `log_curriculum_stages()` writes every stage's tags, metrics and params, plus the MLflow run id when there is one, to `runs/<model>/<timestamp>.json` through the registry's checkpoint store, MLflow or not. The registry itself was already mirrored to R2 on every write.
- **For that run.** The GPU job (`anemoi-train-gpu`, us-east4) had its `MLFLOW_TRACKING_URI` secret removed and was restarted; it predates this change.

**Enforced by** `tests/test_mlflow_client.py` (an unreachable server returns None in under 30 s; explicit retry settings win), `tests/test_experiment_tracking.py` (records written with no MLflow; a failing store never fails training).

---

### 62. Training reads its caches from memory, each sample decoded once: the first GPU run went from stalled to 3 h (#234, #236) — *training, performance*

**Found** on the first multi-basin GPU run (`anemoi-train-gpu`, one L4, us-east4). With MLflow out of the way (decision 61), the gridded models still left the GPU idle, for two reasons in turn:

- **The bucket mount.** Training streams each window's fields every epoch (`training.streaming.WindowDataset`), and `/cache` is gcsfuse, which keeps no file contents between opens: every sample was a cross-region round trip. The CNN sat at 0% GPU, 3% CPU. **Fix (#234):** the entrypoint copies the caches to `/tmp` (memory-backed) once with 64 parallel copies (`anemoi cache-localize`): 38,911 ERA5 files, 2.55 GB, in ~175 s; GDAS f006 in 17 s. On any failure, including a directory that can't be listed (#235), it trains from `/cache`.
- **Decoding.** From memory, the CNN still ran at ~9% GPU with the CPU saturated: each window decoded its `.npz` every epoch, ~97k decodes per Stage A epoch with `n_augment=3`. **Fix (#236):** with `ANEMOI_FIELDS_MEMO=1` (set by the training entrypoint, off elsewhere) `load_cached_fields` keeps each decoded sample, keyed by path, mtime and size, with read-only arrays. The main process decodes every training file in its statistics pass before the DataLoader forks, so the workers share them copy-on-write (~5 GB, memory steady at ~28% of 32 GiB). With 7 workers (`NUM_WORKERS=7`) the local profile went from 4,776 to 28,278 windows/s.

**Result** (2026-11-12, `anemoi-train-gpu-gk6cw`, image `c68519a`): all 8 tasks in 3 h 08 min: LSTM 6.6 min, CNN 27 min, transformer 91 min, GNN 32 min, PINN ~23 min, latents + diffusion + fusion ~4 min. GPU ~20–27% on the CNN (a small model at batch 32 is bound by per-step overhead), ~50% on the transformer, ~58% on the GNN.

**Also:** the GPU job runs in us-east4, the region the Cloud Run L4 quota was granted in (us-central1 was denied), reading the us-central1 bucket. A GPU task timeout over 1 h needs the beta launch stage (`gcloud beta run jobs`).

**Enforced by** `tests/test_cache_localize.py` (copies every file; reruns fill gaps; an unlistable directory fails the copy), `tests/test_gridded_cache.py` (memo off decodes each read; on decodes once with read-only arrays; a rewritten file is decoded again); the full suite also passes with the memo on.

---

### 63. The transformer gets warmup, cosine decay and clipping: it had never fitted, and was what kept EP out of distribution (#238) — *training, multi-basin*

**Found** after the first multi-basin run (decision 62): EP stayed out of distribution for every model, because the registry counts a basin only when every Group 1 champion is verified there, and the transformer's champion was still the Atlantic-only v5. The new v7 hadn't been staged: its AL 48 h error was 315 nm against v5's 282, beyond the 5% new-basin tolerance. The stage records (`runs/<model>/*.json` in R2, decision 61) showed why: its Stage A ended at a **training** loss of 1.63 on standardised targets, worse than predicting the mean (~1.0), while the CNN reached 0.02 and the GNN 0.25 on the same windows. Plain Adam at a constant 1e-3, with no warmup or clipping, over ~360k steps had never trained this pre-norm transformer.

**Decided:** the transformer alone uses AdamW (weight decay 0.01), each stage's learning rate capped at 3e-4 (Stage B's 1e-4 unchanged), linear warmup over 5% of the stage's steps, cosine decay to 10% of the peak on the last update, and gradient-norm clipping at 1.0 (`training/optim.py`, `configs/curriculum.yaml` `transformer`). The other models train fine on plain Adam and keep it.

**Result** (`anemoi-train-gpu-vhfz9`, transformer only, 95 min Stage A): Stage A training loss 1.63 → **0.017**; transformer v8 overall 48 h 211 nm (v7 265, v5 282), **AL 261** (beats v5 outright), EP 139, CP 118, beating persistence in all three. Staged, which made EP verified for every champion; the live API has served EP storms in distribution since. Diffusion and fusion were re-synced to the new champion set (v12, `--derived-from-champions`).

**Enforced by** `tests/test_optim.py` (warmup, the cosine floor on the last update, config validation, the clipped gradient norm on a real optimiser); `tests/test_config_sync.py` imports the module so its keys count as read.

---

### 64. A Pacific storm in the product: its own cone radii, a basin filter, a map that crosses 180, and CP waits for its storms (#239) — *inference, console, multi-basin*

Phase 1 of docs/multi_basin.md after its first training run (decision 57), tracked in #237.

- **Cone radii per basin.** NHC publishes one 2/3-probability column for the Eastern and Central North Pacific (2026: 25/37/48/56/78/106/138 nm, against the Atlantic's 25/39/49/62/95/134/200). `configs/inference.yaml` `ensemble.climatological_cone_nm_by_basin`; `run_cycle` reads the basin from the storm id, and the climatological fallback ensemble, the fallback cone and the underdispersion check use that basin's radii, as does the spread backtest per case. The demo cycle and demo API pass the basin too (review of #239). WP, IO and SH keep the Atlantic's until radii are chosen for them.
- **Console.** A basin filter on the storm list, kept in the URL (`?basin=EP`), shown when more than one basin has a storm. The map unwraps longitudes around the storm (`$lib/geo.unwrapLon`), so a Central Pacific track crossing 180 is drawn continuously. The badge reads **not verified**, not "untrained": `trained_basin` has meant *verified* since decision 56, and the models do train on EP.
- **CP waits for its storms.** A basin counts as trained from Stage B's training samples, and Stage B's training seasons (2021–2023) hold no CP-id storm: those ids go only to storms that form there (one in 2024, two in 2025), while the eleven EP storms that tracked into Central Pacific waters count as EP. Counting Stage A's 1,148 ERA5 CP fixes instead would verify CP on 36 validation windows. The boundaries roll with the newest final season, so CP is gated like any basin once the 2024 storm enters training.

**Enforced by** `tests/test_postprocess.py` and `tests/test_cycle.py` (Pacific radii for EP/CP, Atlantic for the rest; an EP fallback cone and ensemble tighter than an AL one), `console/e2e/basins.spec.ts` (unwrapping across 180; the filter, its URL state and the badge).

---

### 65. Diffusion and fusion are conditioned on the champions inference serves, not on whatever this run trained (#240) — *training, serving*

**Found** on the same runs as decision 63. Latents came from *this run's* Group 1 versions. In the full run, transformer v7 failed its gate but still conditioned diffusion/fusion v11, so they were desynced from the served v5 for three hours (live cycles refuse a derived model whose `latent_signature` doesn't match the champions). In the transformer-only run, latents failed outright, leaving diffusion/fusion stale until a separate `--derived-from-champions` re-sync.

**Decided:** `_run_latents` uses each Group 1 model's champion after this run's promotions: this run's version only if it was promoted, otherwise the champion loaded from the registry, as `seed_from_champions` does. A derived-only re-sync also skips copying the ERA5 cache, since latents read GDAS alone.

**Enforced by** `tests/test_real_orchestrator.py` (a subset run's latents use the other models' champions; a trained but unpromoted model is replaced by its champion; the recorded `group1_versions` are the champions).

---

### 66. Guidance is scored on the registry's own validation windows, with the decision rule fixed first — *evaluation*

**Question** (docs/skill_gap_plan.md, Phase 1): does the ML layer add skill over the guidance it could have read? The registry's 48 h numbers (fusion v12: AL 231, EP 136, CP 69 nm) are means over every validation window, against a noisy persistence, so they can't be set beside NHC's or GFS's.

**Decided:** `anemoi baseline-backtest` (`training.baseline_backtest`, `metrics.homogeneous`, `data.adeck_source`, `data.nhc_verification`) scores NHC's a-deck techniques on exactly the registry's 2024 validation windows. No model is trained, built or run by it.

- **Same cases.** The case list comes from `real_latents.joint_stage_windows`, the function training uses (seed 20260806, `n_augment=1`): 607 windows (AL 352, EP 219, CP 36). Its persistence reproduces the registry's 335 / 253 / 186 nm.
- **Three samples.** A is every window (what the registry reports). B is the windows every member has. C adds NHC's rule that the storm is tropical or subtropical at both times. Only C is commensurable with NHC's published errors and the 70 nm gate.
- **Members.** OFCL; AVNI, the GFS track a cycle has; AVNO-6, the raw GFS run whose fields the models read; AVNO, late guidance, context only; EMXI/EMX2, the ECMWF track available at the cycle (EMXI at 06/18Z, EMX2 at 00/12Z, so not NHC's EMXI); OCD5 (CLIPER5); XTRP. The registry's "persistence" is noisy linear extrapolation, not CLIPER: 330 nm against OCD5's 248 on AL B at 48 h.
- **Decision rule, fixed before any model was scored:** fusion minus AVNI, Atlantic 48 h, on B and C, with a storm-block bootstrap interval (10,000 resamples). An interval that excludes zero on both decides; an endpoint within resampling error of zero does not exclude it.
- **The a-decks are not a registry source.** A technique's row for cycle t is written after t, so it is verification only, never an input.
- **The join is checked against NHC.** OFCL reproduces NHC's own per-forecast 2024 errors case for case: Atlantic 48 h, 214 of 214 cases, 45.44 nm against NHC's 45.41 (the residual is the Earth radius).

**Result** (`docs/backtests/2026-11-13-homogeneous-baseline-val2024.json`): Atlantic 48 h on B (242 cases, 15 storms) OFCL 57, AVNI 66, AVNO 58, EMXI/EMX2 59, OCD5 248 nm. Fusion's registered mean already bounds the answer: to tie AVNI on AL B, the 13 windows B leaves out would need a mean error of 3,304 nm, where persistence scores 434. So fusion v12 is behind GFS's own track on Atlantic B, and very likely on C (752 nm needed on 65 windows; persistence 470). East Pacific B is unlikely (359 needed; persistence 283), EP C is open, CP is one storm. The pre-registered test itself waits for the per-case forecast file from `anemoi validation-forecasts`, an inference-only job on the training machine.

**Decided by the pre-registered test (2026-11-13,** `docs/backtests/2026-11-13-homogeneous-baseline-val2024-fusion-v12.json`**):** fusion v12 minus AVNI, Atlantic 48 h, is +154 nm on B (95% storm-block interval [112, 202]; 242 cases, 15 storms) and +122 nm on C ([89, 164]; 190 cases, 15 storms). Fusion beats AVNI on 12% of cases. Both intervals exclude zero on the positive side, so on the 2024 validation season the ML layer subtracts value against the GFS track a cycle could have read. East Pacific B agrees (+64 nm, [18, 119]; 102 cases, 9 storms); EP C has 7 storms, under the 8-storm threshold, so no interval. The forecasts come from an inference-only `validation-forecasts` run that reproduced all 115 registered metrics on all 607 windows.

**Enforced by** `tests/test_adeck.py`, `tests/test_nhc_verification.py`, `tests/test_homogeneous.py` (east-west distance against a hand value; the storm-block interval), `tests/test_baseline_backtest.py` (the windows are `joint_stage_windows`'; samples B and C; the break-even bound).

---

### 67. Who uses each source is served as data, and the console draws it instead of keeping a copy — *data, api, console*

**Found:** `Role.OPERATIONAL` means a source may be read in a live cycle, not that a model reads it. Eight of ten sources are operational and two feed a model, but the Sources page showed role as if it were status, and the system graph kept its own hand-written list of feeds.

**Decided:** `data/sources.py` holds the mapping next to the registry (`MODEL_INPUTS`, `LABEL_SOURCES`, `VERIFICATION_SOURCES`, `VERIFICATION_NOT_READ_YET`). `sources.used_by(key)` reads it, `GET /v1/sources` serves it as `used_by` (with `role` typed as the `Role` enum), and `anemoi sources` prints it.

- **Vocabulary.** The five Group 1 models in registry order, then `labels`, then `verification`. An empty list means no model, label or verification code reads the source. `verification` on dropsonde and NDBC is a designation: nothing reads them yet.
- **What it leaves out, on purpose.** Fusion's context vector from the working track, the calibration monitor's working-fix scoring, and an archive-storm cycle's `input:final_best_track` fallback. The docs list these.
- **Console.** The Sources page shows Role and Used by. The Architecture graph draws every registered source in three states that don't rely on colour: feeds a model (solid dot, solid edge), labels or verification only (open square, no edge into the pipeline), not used yet (dashed). Beams show a forecast cycle's data flow, so ERA5 (pretraining only) has a solid edge and no beam. An API without `used_by`, or an entry outside the vocabulary, draws the source as unknown and says why: the console claims neither model input nor reference.
- **Found along the way, left open:** the cycle planner's optional tier flags `missing:sst_ohc` and marks a cycle degraded although nothing reads `sst_ohc`; training crops are centred on the HURDAT2 final fix while live crops are centred on the working fix (`gridded_cache.cache_path` keys on storm and time only); `curriculum.yaml`'s Stage B `input_sources` lists `goes` and `sst_ohc`, which is permission, not use.

**Enforced by** `tests/test_sources.py` (an adapter imported outside its own file must be in `used_by`; each model's entry matches its training runner's and live builder's signature; `LABEL_SOURCES` matches the curriculum), `tests/test_api_smoke.py`, `tests/test_api_docs.py`, `console/e2e/develop-pages.spec.ts` (both pages fed a `used_by` rewired from today's, an unknown entry, a missing field).

---

### 68. Forecast-lead GFS steering becomes a model input, by the pre-registered exit rule — *training, data*

**Question** (docs/skill_gap_plan.md, Phase 1, step 2): the models see one GDAS f006 snapshot, so nothing tells them how the steering flow evolves over the next 48 h. Is that the missing input behind the 248 nm Atlantic 48 h error, or is it the models?

**Tested:** `anemoi steering-spike` (`training.steering_spike`, features from `data.steering`). One Stage A, then per seed two Stage B arms from the same weights, on the same windows, same window draw and batch order. The steering arm adds 54 features (f006–f054 of the t−6 GFS run: per lead, the deep-layer-mean wind and 850–200 hPa shear averaged over a 5° disc that follows a beta-advection track, and that track's cumulative east and north displacement from the starting fix, in nm) as constant channels through a zero-initialised conv beside the patch embedding, so both arms start as the same function. Nothing registered.

**Result** (`docs/backtests/2026-11-13-steering-spike-transformer.json`; seeds 20260806 and 20260807): Atlantic 48 h, 255 cases, 15 storms, steering minus baseline −77 nm [−106, −49] and −76 nm [−106, −46] (storm-block intervals), 248 → 171 nm; the two baselines differ by −0.7 nm [−3.0, 1.3]. East Pacific −8 and −12 nm, intervals spanning zero (138 cases, 10 storms). Central Pacific is one storm: not read.

**What it doesn't separate.** Stage B freezes everything outside the head in both arms, and the steering arm adds one trainable path, the steering conv. So the gain is the benefit of steering *plus* that added input path; the spike has no matched-capacity control (the same conv fed steering from other windows, or shuffled). It doesn't change the decision, since the input path ships with the input, but a later claim that the information alone is worth 77 nm needs that control.

**Decided:** the exit rule's first branch. Forecast-lead steering becomes a registry input, trained and served from the t−6 GFS cycle (train/serve parity: AWS `noaa-gfs-bdp-pds` holds 2021 onward). 171 nm is still 2.4 times the 70 nm gate and behind AVNI (66 nm on AL B), so this is a necessary input, not the whole fix.

**Built** (the input, not yet trained): `build_transformer(n_steering=...)` carries the spike's zero-initialised steering conv (`patch.extra`), so a version rebuilds from its `arch_params`; `run_transformer_curriculum(steering_cache_dir=...)` feeds zeros in Stage A and the cached features in Stage B, training the conv besides the head; the `steering_inputs` tag records `data.steering.steering_meta`. Serving fetches the t−6 run's f006–f054 per cycle and skips the Transformer, with a reason, when any lead is missing or the version's settings differ from the build's; there is no stale fallback, since training never saw one. Latent extraction (diffusion, fusion, backtests) reads the cache from `ANEMOI_STEERING_CACHE_DIR`. The settings are checked at every hand-off, not only `feature_version`: training refuses a cache whose `_meta.json` isn't this build's `steering_meta`, latent extraction refuses a version or cache whose settings differ from the build's, and the live cache sits under a directory named by the settings' digest. `anemoi train --register-only` keeps the trained version out of staging, which serves while no version is in production.

**Trained and tested** (2026-11-14): Transformer v9, the curriculum with the steering cache, registered with `--register-only`. On the 2024 validation windows against v8, Atlantic 48 h: −76 nm [−105, −46] on sample B, −72 nm [−100, −47] on C. Against AVNI it is still behind: +108 nm [79, 141] on B, +79 nm [58, 106] on C (fusion v12: +154, +122). The input holds, which by the plan carries it to CNN, GNN and PINN. Recommended, not yet decided: stage v9 with those and retrain fusion once on the resulting set, since staging a lone Group 1 version drops fusion to its consensus fallback. `docs/backtests/2026-11-14-homogeneous-baseline-val2024-transformer-v9.json`.

**Carried to CNN, GNN and PINN** (2026-11-14, after the paired test held): the same input through each model's own zero-initialised, bias-free layer beside the one that reads its input (`models.base.extra_input_conv`, `extra_input_linear`; `training.steering_input.STEERING_PARAMS`). The CNN takes constant channels through `blocks.0.conv1.extra` and `blocks.0.skip.extra`; the GNN takes the vector on every node through `embed.extra`; the PINN takes it after the environment vector through `trunk.0.extra` (its candidate LSTM doesn't read it). The curriculum, tags, serving gate and latents are shared with the Transformer's. Trained with `--register-only` like v9; staging the four together, with one fusion retrain, is the recommendation, not yet decided.

**Staged** (2026-11-17, the owner's decision): transformer v9, CNN v9, GNN v8 and PINN v8 staged together, then diffusion v14 and fusion v14 retrained once on that set (derived-only, dropout 0.1, as v13). Fusion v14 is +94 nm [67, 125] behind AVNI on Atlantic 48 h sample B and +66 [45, 95] on C, against v12's +154 and +122 (`docs/backtests/2026-11-17-homogeneous-baseline-val2024-fusion-v14.json`). Steering closes about 40% of the gap; the rest needs more than this input (`docs/skill_gap_plan.md`, Phase 1).

**The GFS track as a prior** (2026-11-17): the CNN, Transformer and GNN can be trained to predict a correction to GFS's own track instead of the whole track (`training.track_prior`, `train --gfs-track-dir`). The track comes from Anemoi's own tracker on the t−6 run's fields (`data.gfs_track`), the same in training and serving. The first form of this (2026-11-17, #256) read AVNI from the a-decks and broke Decision Log 66: those rows are written after the cycle. Its versions are refused by serving, latents and `registry-reconcile` (`track_prior.unservable_reason`), and its backtest numbers stand only as a measure of what the prior is worth. Enforced by `tests/test_gfs_track.py` and `tests/test_track_prior.py`.

**Enforced by** `tests/test_steering_input.py` (old checkpoints keep their layout, for all four models; a zero conv computes the plain model; Stage A leaves the conv at zero and Stage B trains it; the registry tag rebuilds the trained model; the live features equal the training ones and are shared across storms; the serving gate's skips; latents refuse a steering Transformer with no cache or other settings; a cache without meta or with other settings is refused), `tests/test_steering.py` (features against hand values; the advected track; the cache and its meta under concurrent writers), `tests/test_steering_spike.py` (both arms start as the same function; Stage B trains the steering conv and keeps the rest frozen; with zero steering the two arms are the same run, which fails without the reseed; arms validated on different windows are refused).

### 69. Ended storms of the current season are listed from the ATCF archive — *api, console, data*

**Reported from production** (2026-11-18): with no storm active, the home page was headed **Active storms** and showed five 2025 storms marked "final (archive)", and none of 2026's, though the deployment had run cycles on 2026 storms all season.

**Why.** The storm list had two sources. The HURDAT2 file supplied its newest five storms, and it ends with 2025, because NHC publishes a season's final best track the next spring. NHC's `CurrentStorms.json` supplied storms active right now. A storm left the second when it ended and couldn't be in the first until spring. The ATCF archive (decision on #213) had kept every 2026 storm's working b-deck in R2 the whole time, but only for noise calibration: nothing served read it.

**Decided.**
- `data.atcf_archive.archived_bdeck_tracks(store, season)` reads each storm's newest archived b-deck: WORKING quality, name from the b-deck's STORMNAME, invests (90–99) left out, an unreadable snapshot skipped.
- `RealState` lists these for every season after the HURDAT2 file's last, up to the current year, re-read hourly, best-effort (no store: none listed, no error). They are `active: false` whatever their last fix's age, since the cycle Workflow runs every active storm. A live storm wins over its archived copy; a storm in HURDAT2 is never read from the archive. Their stored cycles show as before.
- `StormSummary.track_source` (`live`, `season_archive`, `hurdat2`; `null` from the demo state) says which source a storm came from.
- A cycle run on such a storm records `provenance.fix_source: archived_bdeck`, not `tcvitals`: the archived b-deck may carry NHC's later corrections.
- A storm leaving the live feed keeps the cycle history it had there, and a December storm keeps its January fixes under its own id (`parse_bdeck` names tracks by each fix's year).
- Console: active storms under **Active storms**, with "No active storms right now." when there are none; ended storms below under **Recent storms**, newest first. An archived storm's badge reads "working (archived)". The back links read "← Storms".

**Left as is.** When `fetch_live_tracks` returns nothing, `RealState` keeps the live storms it had, since an empty answer and a failed fetch look the same; an ended storm can stay `active` until the 14-day window or a restart. It no longer disappears afterwards, which was the reported problem.

**Enforced by** `tests/test_atcf_archive.py` (newest b-deck per storm, name, invests and unreadable files skipped), `tests/test_api_real_state.py` (a dropped storm is listed from the archive as ended with its cycles, a live storm wins, HURDAT2 storms keep their source, no store means no error), `console/e2e/storm-list-sections.spec.ts` (the two sections, the archived badge, the empty state).

### 70. The container trusts only the Worker's token on internal routes — *api, security*

**Reported by a static scan** (Corgea, 2026-12-06): `/internal/*` and the monitoring and retraining routes had no authentication of their own in the container. They relied on the Worker in front never forwarding an internal path. One forwarding mistake would have exposed routes that write cycles and archive data.

**Decided.**
- The Worker starts the container with `ANEMOI_INTERNAL_TOKEN` set to its `INTERNAL_PROXY_SECRET`. It adds `X-Anemoi-Internal-Token` to everything it forwards, from the public fetch and from the cycle Workflow, after dropping any copy the caller sent (`containerAuth.ts`).
- `/internal/*` and the debug route accept only that token, and answer 404 without it. With the real state and no token configured, they refuse with 403 instead of staying open.
- The other `/v1` routes accept the token or `X-Anemoi-Api-Key` whenever either is configured. With neither configured, the real state refuses everything but `/v1/health` with 403, and the demo state (local development) answers only callers on the same machine, read from the connection's peer address; a demo server exposed on a public interface refuses everyone else with 401. A second scan of this branch found the real API still open when nothing was configured, cycle runs included.
- The Worker's `X-Anemoi-Run-Source` and `X-Anemoi-User-Id` are believed only on a request carrying its token. An API-key caller could otherwise claim to be the scheduler or an operator.
- `ANEMOI_API_DEBUG` no longer turns on Starlette's debug mode, which sent any unhandled exception's traceback to whoever made the request.
- `/v1/models`, `/v1/sources` and `/v1/schedule` need a credential like every other `/v1` read (an audit of every route found them unguarded; the Worker already made `/v1/sources` signed-in only). Only `/v1/health` stays open, for the Worker and the image smoke test.
- Demo mode runs from the API image: its scratch registry falls back to a temporary directory where the working directory isn't writable (`/app`), or goes where `ANEMOI_DEMO_ROOT` says.
- Every secret comparison is constant time: `hmac.compare_digest` in the container, an XOR loop in the Worker.

**RSS microwave over HTTPS, FTP kept as a deprecated backup.** The scan flagged the RSS login crossing the network in clear. FTPS was the first fix, but checked live (2026-12-06) `ftp.remss.com` refuses it (`502 Explicit TLS authentication not allowed`). RSS serves the same files at `https://data.remss.com` with no account; F18's newest file had the same name, size and timestamp on both servers. The fetch uses HTTPS, with certificate and hostname verified and redirects refused. FTP stays as a deprecated backup for a day HTTPS answers 404, and only with `RSS_FTP_*` credentials. Since RSS refuses FTPS, the backup needs `RSS_FTP_ALLOW_PLAINTEXT=1` to log in at all. No other HTTPS failure falls back: a broken connection must not be a way to push the fetch onto plain FTP.

**Left as is.** `/v1/monitoring/skew` stays public at the Worker, because the public storm page reads it. Drift, calibration and retraining still need a signed-in console user there (`routing.ts`).

**Also from the scan.** The MLflow image pins SQLAlchemy below 2.1. MLflow 2.x crashed at start under 2.1, which the new HEALTHCHECK found.

**Enforced by** `tests/test_api_auth.py`, `docker/api/test/containerAuth.test.ts`, and `.github/scripts/check-api-auth.sh` against the built image in CI.

### 71. The console moves to SvelteKit 3 — *console, deploy*

**Why.** Four SvelteKit advisories from the same scan (#70) are fixed only in SvelteKit 3. The release also removes APIs the console used.

**Decided.**
- SvelteKit 3.5, Svelte 5.60, adapter-cloudflare 9, TypeScript 6, runed 0.38 and sveltekit-superforms 3. better-auth, bits-ui and layerchart move to releases that accept SvelteKit 3.
- `$lib` becomes `#lib`, Node subpath imports declared in `package.json`, with explicit file extensions. `$app/environment` becomes `$app/env`. The analytics token is declared in `src/env.ts` and read from `$app/env/public`.
- `tsconfig.json` extends `$app/tsconfig`.
- Bindings come from `cloudflare:workers` (`src/lib/server/bindings.ts`), because the adapter no longer passes `event.platform`.
- The build writes its own deploy config (`.svelte-kit/cloudflare/worker/wrangler.json`). `wrangler.jsonc` drops `main` and `assets.directory`, and the deploy workflow ships `.svelte-kit/cloudflare` plus `.wrangler/deploy/config.json`.
- `goto` takes `replace`, `reset` and `refreshAll` in place of `replaceState`, `keepFocus`/`noScroll` and `invalidateAll`.

**Behavior change.** SvelteKit 3 checks the origin of body-less cross-site POSTs as well as form posts. The browser's own sign-out form is unaffected; the e2e request that posted to `/auth/logout` with no `Origin` now sends the page's origin.

**Left as is.** bits-ui still depends on runed 0.35, whose optional kit peer says ^2. runed only touches kit in a helper bits-ui doesn't use, so `pnpm-workspace.yaml` allows it. shadcn-svelte still writes `$lib` imports; the console README says to change them to `#lib`.

**Enforced by** `pnpm check`, `pnpm build`, a `wrangler deploy --dry-run`, and both Playwright suites (dev server, and the built Worker on workerd).

### 72. Model internals for signed-in users — *console, api, monitoring*

**Why.** Every cycle computed things nobody could see: each Skiron member (reduced to a cone and percentiles, then dropped), the weight fusion gave each model at each lead (averaged into one number), the environment vector (kept only for drift), and the gridded fields the models read (archived, never served). Without the members, the ensemble's calibration could only be judged by cone containment, which says whether a cone was right but not whether the ensemble was over-confident.

**Decided.**
- Keep them, without retraining anything. `DeterministicForecast.fusion_weights_by_lead`, `CycleOutput.members` and `CycleOutput.fields` carry what the cycle already computed. `RealState` stores a `CycleAnalysis` per cycle under `api/cycle-analysis/`, outside `api/cycles/` so the cycle listing never sees it; the fields are read back from the #214 input archive.
- Serve them on three reads beside the cycle: `/analysis`, `/fields` and `/satellite` (GOES IR or WV around the fix, fetched from NOAA on first read and stored). They are signed-in only: the API Worker's `requiresSignedInUser` refuses them, like the Develop pages' reads, and the console page has a sign-in guard.
- A **Model analysis** page per storm (`/storms/{id}/analysis`): member tracks coloured by peak category, a gridded field or GOES image under them, fusion weight by lead, and the environment vector. Placeholder inputs (GFS has no SST or ocean heat content) are labelled, not drawn as data.
- The calibration audit scores each due lead against the stored members (spread, error, rank) and `/monitoring/ensemble-calibration` aggregates them into spread / RMSE and rank histograms per lead, drawn on the Monitoring page.

**Not done.** Environment values aren't placed against their training distribution yet (drift has the reference; the page shows raw values). Cycles run before this have no analysis and no member scores; the page and the audit say so instead of guessing.

**Enforced by** `tests/test_api_smoke.py`, `tests/test_cycle_provenance.py` (served from memory and after a restart; a satellite image fetched once), `tests/test_calibration_audit.py` (member scores, aggregation), `tests/test_real_gridded.py` (grid coordinates line up with the crop), `docker/api/test/routing.test.ts`, and `console/e2e/analysis.spec.ts` plus `develop-pages.spec.ts` on workerd.

---

## Implementation → rebrand

### 14. Two product names for one platform — *naming*

**Defect.** "AEOLUS / MERIDIAN" named two engines and no platform. Every sentence had to carry both names or pick one and mislead; the package was `aeolus`, the project `aeolus-meridian`, and the ensemble generator was named after lines of longitude, which describes nothing it does. There was no word for the whole system.

**Fix.** The platform is **Anemoi** — the Greek wind gods, many winds producing one forecast. The engines become modules of it: `AEOLUS` → **Anemoi-Core**, `MERIDIAN` → **Anemoi-Spread**, the consensus layer → **Anemoi-Fusion**. Each model architecture is personified as one of the six wind gods, and that god name — not the architecture — is the identifier in MLflow experiments, run tags, status badges and API paths.

**Enforced by** `anemoi.branding` (the single god ↔ architecture mapping), `tests/test_branding.py`. Package renamed `aeolus` → `anemoi`; CLI `aeolus` → `anemoi`; MLflow experiments `aeolus_lstm/` → `boreas/`, `meridian_diffusion/` → `skiron/`, and so on.

**Why the mapping lives in code.** The god names are not decoration — they appear in experiment names that post-mortems search on. A naming convention that exists only in documentation drifts silently; `branding.god()` raises `KeyError` on an unknown name rather than guessing, so a typo fails at the point of use instead of producing an unfindable run.

**Migration note.** Anything importing `aeolus.*` or invoking the `aeolus` CLI breaks on upgrade. There is deliberately no compatibility shim: the rename happened before external consumers existed, and a shim would have kept both names alive in documentation indefinitely.

---

## Design decisions worth stating

Not corrections — choices made during implementation that a future reader might otherwise second-guess.

**Availability is a queryable model, not an assumption.** `AvailabilityOracle` is a protocol. Timing tests configure an oracle rather than mocking a clock, so an outage scenario is three lines and a real-season replay harness is a second implementation of the same interface.

**Degradation is always flagged.** Every fallback appends to `CycleOutput.flags` and surfaces in the payload. A forecaster who cannot distinguish a full-ensemble cycle from a climatological-fallback cycle will eventually treat both the same way.

**The fusion weight floor.** No model is ever fully zeroed. Mid-season there may be only a handful of verifying storms; a model discarded on three cases is unrecoverable for the season.

**Six checks for one policy.** Each guards a different entry point. Any one being bypassed still leaves the others.

**Torch is optional.** The policy logic must remain importable and testable without a GPU, because that is the layer most worth running in CI on every commit.

---

Related: [Branding and Naming](Branding) · [References](References) · [Train/Serve Consistency](Train-Serve-Consistency) · [Inference Cycle](Inference-Cycle) · [Roadmap](Roadmap)
