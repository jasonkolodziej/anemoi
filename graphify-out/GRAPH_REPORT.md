# Graph Report - anemoi  (2026-12-07)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 7207 nodes · 18469 edges · 264 communities (233 shown, 31 thin omitted)
- Extraction: 85% EXTRACTED · 15% INFERRED · 0% AMBIGUOUS · INFERRED: 2679 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5db36159`
- The stamp normally lags `HEAD`: CI commits the graph only when code structure changes. It is stale only if code changed since this commit (see AGENTS.md).
- Run `GRAPHIFY_VERSION=0.9.97 .github/scripts/build-graph.sh` after code changes (no API cost; not `graphify update .`, see AGENTS.md).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43
- Community 44
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 55
- Community 56
- Community 57
- Community 58
- Community 59
- Community 60
- Community 61
- Community 62
- Community 63
- Community 64
- Community 65
- Community 66
- Community 67
- Community 68
- Community 69
- Community 70
- Community 71
- Community 72
- Community 73
- Community 74
- Community 75
- Community 76
- Community 77
- Community 78
- Community 79
- Community 80
- Community 81
- Community 82
- Community 83
- Community 84
- Community 85
- Community 86
- Community 87
- Community 88
- Community 89
- Community 90
- Community 91
- Community 92
- Community 93
- Community 94
- Community 95
- Community 96
- Community 97
- Community 98
- Community 99
- Community 100
- Community 101
- Community 102
- Community 103
- Community 104
- Community 105
- Community 106
- Community 107
- Community 108
- Community 109
- Community 110
- Community 111
- Community 112
- Community 113
- Community 114
- Community 115
- Community 116
- Community 117
- Community 118
- Community 119
- Community 120
- Community 121
- Community 122
- Community 123
- Community 124
- Community 125
- Community 126
- Community 127
- Community 128
- Community 129
- Community 130
- Community 131
- Community 132
- Community 133
- Community 134
- Community 135
- Community 136
- Community 137
- Community 138
- Community 139
- Community 140
- Community 141
- Community 142
- Community 143
- Community 144
- Community 145
- Community 146
- Community 147
- Community 148
- Community 149
- Community 150
- Community 151
- Community 152
- Community 153
- Community 154
- Community 155
- Community 156
- Community 157
- Community 158
- Community 159
- Community 160
- Community 161
- Community 162
- Community 163
- Community 164
- Community 165
- Community 166
- Community 167
- Community 168
- Community 169
- Community 170
- Community 171
- Community 172
- Community 173
- Community 174
- Community 175
- Community 176
- Community 177
- Community 178
- Community 179
- Community 180
- Community 181
- Community 182
- Community 183
- Community 184
- Community 185
- Community 186
- Community 187
- Community 188
- Community 189
- Community 190
- Community 191
- Community 192
- Community 193
- Community 194
- Community 195
- Community 196
- Community 197
- Community 198
- Community 199
- Community 200
- Community 201
- Community 202
- Community 203
- Community 204
- Community 205
- Community 206
- Community 207
- Community 208
- Community 209
- Community 210
- Community 211
- Community 212
- Community 213
- Community 214
- Community 215
- Community 216
- Community 217
- Community 219
- Community 220
- Community 221
- Community 222
- Community 223
- Community 224
- Community 225
- Community 226
- Community 227
- Community 228
- Community 229
- Community 230
- Community 231
- Community 232
- Community 233
- Community 234
- Community 235
- Community 236
- Community 237
- Community 238
- Community 239
- Community 241
- Community 242
- Community 243
- Community 244
- Community 245
- Community 246
- Community 248
- Community 249
- Community 250
- Community 251
- Community 252
- Community 253
- Community 254
- Community 255
- Community 256
- Community 257
- Community 258
- Community 259
- Community 260
- Community 262
- Community 263

## God Nodes (most connected - your core abstractions)
1. `Flavor` - 296 edges
2. `Track` - 205 edges
3. `Fix` - 155 edges
4. `ModelRegistry` - 137 edges
5. `CheckpointStore` - 136 edges
6. `TrackQuality` - 112 edges
7. `require_torch()` - 101 edges
8. `MetricSet` - 81 edges
9. `FetchTask` - 71 edges
10. `LatencyOracle` - 68 edges

## Surprising Connections (you probably didn't know these)
- `test_cache_round_trip_and_vector()` --uses--> `FetchTask`  [INFERRED]
  tests/test_steering.py → src/anemoi/data/gridded_cache.py
- `test_a_missing_day_says_not_published()` --uses--> `MicrowaveFetchError`  [INFERRED]
  tests/test_real_microwave.py → src/anemoi/data/real_microwave.py
- `test_a_redirect_is_refused_not_followed()` --uses--> `MicrowaveFetchError`  [INFERRED]
  tests/test_real_microwave.py → src/anemoi/data/real_microwave.py
- `test_ftps_refused_stops_before_login_unless_plaintext_is_allowed()` --uses--> `MicrowaveFetchError`  [INFERRED]
  tests/test_real_microwave.py → src/anemoi/data/real_microwave.py
- `test_without_credentials_a_404_stays_an_error()` --uses--> `MicrowaveNotPublished`  [INFERRED]
  tests/test_real_microwave.py → src/anemoi/data/real_microwave.py

## Import Cycles
- None detected.

## Communities (264 total, 31 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.03
Nodes (93): sanitize_field_pixels(), archive_key(), cache_path(), _decode_cached_fields(), FetchTask, load_cached_fields(), with_basin_channels(), StageSpec (+85 more)

### Community 1 - "Community 1"
Cohesion: 0.03
Nodes (87): cmd_baseline_backtest(), Adeck, OfficialErrors, calibrate_season(), basin_key(), HomogeneousRow, _aligned(), assemble_validation_forecasts() (+79 more)

### Community 2 - "Community 2"
Cohesion: 0.04
Nodes (52): cmd_adeck_fetch(), cmd_gfs_track_cache(), cmd_steering_cache(), augment_track(), emulate_working_track(), Track, WorkingTrackNoise, _memo_enabled() (+44 more)

### Community 3 - "Community 3"
Cohesion: 0.03
Nodes (57): extra_input_conv(), ModelSpec, require_torch(), torch_available(), build_consistency_model(), consistency_fn(), __init__(), sample() (+49 more)

### Community 4 - "Community 4"
Cohesion: 0.03
Nodes (43): AdeckPoint, storm_basin(), basins_of(), select_basins(), haversine_nm(), absolute_pairs(), is_basin_key(), key_basin() (+35 more)

### Community 5 - "Community 5"
Cohesion: 0.03
Nodes (74): at(), calendarValue, hour, hourAllowed, inRange(), maxValue, minValue, onDateChange() (+66 more)

### Community 6 - "Community 6"
Cohesion: 0.05
Nodes (46): build_kwargs(), basin_inputs(), steering_inputs(), _builder(), _build_live_context(), _item_stat(), _live_steering_for(), _real_fusion_forecast() (+38 more)

### Community 7 - "Community 7"
Cohesion: 0.04
Nodes (51): apply_cold_wake(), area_mean(), assert_flavor(), cold_wake_sst_depression_c(), compare_potential_intensity_estimates(), compute_environment_features(), deep_layer_shear(), emanuel_potential_intensity() (+43 more)

### Community 8 - "Community 8"
Cohesion: 0.04
Nodes (17): calibration_out(), cycle_payload_out(), skew_report_out(), cycle_inputs_prefix(), CycleHistory, _get_text(), list_cycle_labels(), load_cycle_result() (+9 more)

### Community 9 - "Community 9"
Cohesion: 0.05
Nodes (48): _put_text(), cmd_ablation(), cmd_atcf_archive(), cmd_cache_localize(), cmd_consistency_distill(), cmd_cycle(), cmd_drift_reference_fit(), cmd_era5_cache() (+40 more)

### Community 10 - "Community 10"
Cohesion: 0.04
Nodes (48): Props, Section, SectionPage, { sections }, height, motionClass, Props, {
    size = 28,
    spinning = false,
    class: className,
    ...restProps
  } (+40 more)

### Community 11 - "Community 11"
Cohesion: 0.04
Nodes (42): cmd_train(), _localize_caches(), _stage_b_frozen(), latest_final_season(), basin_value(), trained_basins(), verified_basins(), config_digest() (+34 more)

### Community 12 - "Community 12"
Cohesion: 0.05
Nodes (43): cycle_key(), save_cycle_result(), audit_cycle(), audit_due(), audit_storm(), _audited_key(), calibrate_products(), CalibrationSample (+35 more)

### Community 13 - "Community 13"
Cohesion: 0.05
Nodes (63): ApiError, apiFetch(), getActivePin(), getArchitecture(), getCalibration(), getCycle(), getDrift(), getDriftAll() (+55 more)

### Community 14 - "Community 14"
Cohesion: 0.05
Nodes (40): fusion_weights(), audit_one(), audit_run(), _AuditPlan, _fix_from_dict(), _fix_to_dict(), list_operational_records(), _load_audited_cycles() (+32 more)

### Community 15 - "Community 15"
Cohesion: 0.04
Nodes (45): @lucide/svelte@^1.71.0, svelte-sonner@^1.2.3, sveltekit-superforms@^3.1.0, authClient, { form }, Props, { form }, Props (+37 more)

### Community 16 - "Community 16"
Cohesion: 0.05
Nodes (44): _baseline_inputs(), _empty_report(), _fake_checkpoint_store(), _hurdat2_storm(), make_args(), make_track(), _retrain_check_args(), _save_real_shaped_gdas_sample() (+36 more)

### Community 17 - "Community 17"
Cohesion: 0.08
Nodes (35): Flavor, ModelRegistry, ModelVersion, RegistryError, Stage, _champions(), test_a_basin_is_served_once_every_champion_is_verified_in_it(), _reconcile_args() (+27 more)

### Community 18 - "Community 18"
Cohesion: 0.04
Nodes (63): layerchart@^2.16.0, ConeSegmentOut, CyclePayload, CycleProducts, CycleResult, DriftReportOut, FeatureDriftOut, FixOut (+55 more)

### Community 19 - "Community 19"
Cohesion: 0.07
Nodes (35): require_meta(), steering_meta(), assert_deployable(), Curriculum, CurriculumError, CurriculumRun, StageResult, run_cnn_curriculum() (+27 more)

### Community 20 - "Community 20"
Cohesion: 0.06
Nodes (51): AppAuth, buildAuth(), getAuth(), verifyApiKey(), INTERNAL_TOKEN_HEADER, timingSafeEqual(), withInternalToken(), CYCLE_STEP (+43 more)

### Community 21 - "Community 21"
Cohesion: 0.06
Nodes (36): cmd_train_schedule(), build_derived_schedule(), build_schedule(), _latent_task(), Mode, OrchestrationResult, ResourceProfile, run_schedule() (+28 more)

### Community 22 - "Community 22"
Cohesion: 0.05
Nodes (34): _crop_variable(), fetch_real_satellite_crop(), _find_real_scan(), GoesFetchError, _lazy_open(), _list_scan_keys(), _nearest_scan_key(), _parse_scan_start() (+26 more)

### Community 23 - "Community 23"
Cohesion: 0.06
Nodes (41): brier_score(), crps_ensemble(), _crps_rows(), crps_series(), ensemble_percentiles(), rank_histogram(), reliability(), spread_skill() (+33 more)

### Community 24 - "Community 24"
Cohesion: 0.04
Nodes (27): experiment_name(), stage_a(), stage_b(), test_both_stages_label_from_final_besttrack(), test_curriculum_must_end_on_the_operational_flavor(), test_final_besttrack_cannot_be_a_stage_input(), test_stage_a_uses_era5_and_stage_b_uses_gdas(), test_stage_b_cannot_read_a_pretrain_only_source() (+19 more)

### Community 25 - "Community 25"
Cohesion: 0.06
Nodes (35): archive_atcf(), archived_bdeck_tracks(), ArchiveReport, _bdeck_name(), currentstorms_key(), _digest(), _get_text(), _load_recent() (+27 more)

### Community 26 - "Community 26"
Cohesion: 0.06
Nodes (36): build_cone(), build_products(), climatological_cone_nm(), cone_radius_from_spread(), ConeSegment, deterministic_center(), EnsembleMember, intensity_pdf() (+28 more)

### Community 27 - "Community 27"
Cohesion: 0.06
Nodes (34): adeck_name(), adeck_path(), adeck_urls(), AdeckFetchReport, CachedAdecks, _check_adeck(), fetch_adecks(), _fetch_one() (+26 more)

### Community 28 - "Community 28"
Cohesion: 0.07
Nodes (32): retrain_job_out(), pending_triggers(), invalidated_by(), evaluate_all(), expand_jobs(), nightly_latent(), on_data_volume(), on_drift() (+24 more)

### Community 29 - "Community 29"
Cohesion: 0.06
Nodes (29): check_run(), CycleConflict, _existing_source(), InFlight, operator_ids(), RunRequest, stored_source(), RunInfo (+21 more)

### Community 30 - "Community 30"
Cohesion: 0.06
Nodes (30): bearing_deg(), bearings_deg(), cross_along_track_nm(), cross_along_track_nms(), km_to_nm(), nm_to_km(), offset_position(), offset_positions() (+22 more)

### Community 31 - "Community 31"
Cohesion: 0.07
Nodes (37): svelte-guard@^1.1.1, variables, authHandle(), guards, handle, Auth, _authByRequest, buildAuth() (+29 more)

### Community 32 - "Community 32"
Cohesion: 0.06
Nodes (44): SourceOut, byUse(), hasUnknownEntry(), MODEL_NAMES, MODELS, ORDER, readersOf(), SOURCE_NAMES (+36 more)

### Community 33 - "Community 33"
Cohesion: 0.08
Nodes (34): ExecutionMode, Task, MetricSet, _fake_curriculum_run(), fake_load_run_artifacts(), _FakeJointLatents, _register_group1_versions(), runner() (+26 more)

### Community 34 - "Community 34"
Cohesion: 0.05
Nodes (27): client(), _get_real_state(), hurdat2_file(), _stage_group1_and_derived(), test_a_live_storm_keeps_its_cycles_across_a_feed_refresh(), test_a_stale_refresh_in_flight_serves_known_storms_without_waiting(), test_calibration_report_is_honest_empty_with_no_samples(), test_calibration_report_reflects_persisted_samples() (+19 more)

### Community 35 - "Community 35"
Cohesion: 0.07
Nodes (34): cycle_products_out(), cycle_result_out(), provenance_out(), get_model_architecture(), ActivePin, ArchitectureOut, ConeSegmentOut, CyclePayload (+26 more)

### Community 36 - "Community 36"
Cohesion: 0.08
Nodes (28): evaluate_promotion(), PromotionError, TestSetBudget, _FakeStore, test_a_legacy_single_file_ledger_still_counts(), test_an_earlier_key_landing_late_cannot_take_a_slot_already_spent(), early_key(), test_the_test_set_budget_outlives_one_job_and_runs_out() (+20 more)

### Community 37 - "Community 37"
Cohesion: 0.08
Nodes (31): build_fetch_tasks(), filter_tracks_by_min_valid_time(), _work(), save_cached_fields(), shard_tracks(), sync_cache_to_archive(), SyncReport, FakeArchive (+23 more)

### Community 38 - "Community 38"
Cohesion: 0.08
Nodes (11): get_state(), from_worker(), _internal_token(), _is_local(), _matches(), require_api_key(), require_internal_caller(), state_dependency() (+3 more)

### Community 39 - "Community 39"
Cohesion: 0.07
Nodes (24): fetch_current_storm_ids(), fetch_current_storms(), fetch_live_track(), fetch_live_tracks(), fetch_one(), _get(), LiveAtcfError, _download() (+16 more)

### Community 40 - "Community 40"
Cohesion: 0.08
Nodes (25): advisory_time(), cycle_label(), floor_synoptic(), is_synoptic(), next_synoptic(), NWPUnavailableError, require_synoptic(), _require_utc() (+17 more)

### Community 41 - "Community 41"
Cohesion: 0.08
Nodes (28): scored_basins(), by_basin(), complete_run(), _forecasts(), metric_set(), test_a_basin_is_verified_when_the_model_beats_persistence_there(), test_a_basin_validated_but_never_trained_on_is_not_verified(), test_a_candidate_that_loses_a_verified_basin_is_refused() (+20 more)

### Community 42 - "Community 42"
Cohesion: 0.12
Nodes (28): climatological_ensemble(), run_cycle(), deterministic_fn(), good_ensemble(), make_fix(), test_a_pacific_climatological_ensemble_is_drawn_from_pacific_radii(), test_absent_opportunistic_feeds_do_not_flag_the_cycle(), test_an_eastern_pacific_cycle_falls_back_to_nhcs_pacific_radii() (+20 more)

### Community 43 - "Community 43"
Cohesion: 0.08
Nodes (29): Fix, build_live_lstm_x(), build_live_pinn_x(), _current_fields(), _current_window(), live_cache_path(), track(), cache_current_fix() (+21 more)

### Community 44 - "Community 44"
Cohesion: 0.08
Nodes (19): AvailabilityOracle, CycleInputs, earliest_ready_time(), InputStatus, resolve_cycle_inputs(), _valid_time_for(), test_all_nwp_missing_marks_the_required_input_unavailable(), test_cycle_is_not_ready_before_vitals_arrive() (+11 more)

### Community 45 - "Community 45"
Cohesion: 0.07
Nodes (41): dependencies, arktype@^2.2.7, better-auth@^1.7.29, @better-auth/passkey@^1.7.29, bits-ui@^2.24.0, clsx@^2.1.1, d3-polygon@^3.0.1, d3-scale@^4.0.2 (+33 more)

### Community 46 - "Community 46"
Cohesion: 0.10
Nodes (22): _box_mean(), cached_track(), _centroid(), fetch_lead_field(), GfsTrackCacheReport, lead_field(), LeadField, load_track() (+14 more)

### Community 47 - "Community 47"
Cohesion: 0.05
Nodes (40): devDependencies, cn@^0.3.3, @fontsource-variable/geist@^5.3.0, @fontsource-variable/geist-mono@^5.3.0, @fontsource-variable/inter@^5.3.0, formsnap@^2.1.0, mode-watcher@^1.1.0, @playwright/test@^1.63.0 (+32 more)

### Community 48 - "Community 48"
Cohesion: 0.10
Nodes (10): cycle_plan_out(), schedule(), CyclePlan, derive_vitals_timeout(), plan_day(), _schedule_stages(), ScheduledStage, Stage (+2 more)

### Community 49 - "Community 49"
Cohesion: 0.09
Nodes (19): initial_fix(), TrackQuality, assert_operational_flavor(), CycleError, extrapolate_fix(), _MemoryS3, s3(), test_an_archive_storm_says_its_fix_is_the_final_best_track() (+11 more)

### Community 50 - "Community 50"
Cohesion: 0.08
Nodes (18): gfs_track_meta_digest(), steering_meta_digest(), build_live_cnn_x(), build_live_gnn_x(), build_live_transformer_x(), era5t_fields(), fields(), fetch_live_steering() (+10 more)

### Community 51 - "Community 51"
Cohesion: 0.09
Nodes (27): _builders(), cache_all_fixes(), cache_steering(), _curriculum_tracks(), _forward(), make_track(), test_a_zero_steering_conv_computes_the_plain_model(), test_a_zero_steering_path_computes_the_plain_model() (+19 more)

### Community 52 - "Community 52"
Cohesion: 0.11
Nodes (26): deterministic(), LatencyOracle, CycleAbandoned, plan_cycle(), total_budget(), test_a_cycle_started_at_the_timeout_still_clears_the_margin(), test_all_four_daily_cycles_plan_and_meet_their_deadlines(), test_core_is_ready_before_spread() (+18 more)

### Community 53 - "Community 53"
Cohesion: 0.12
Nodes (21): build_cnn(), encode(), forward(), __init__(), cache_all_fixes(), _FakeS3Client, make_fields(), make_track() (+13 more)

### Community 54 - "Community 54"
Cohesion: 0.08
Nodes (28): bounds, colors, coneFeatures, coneHull, currentFix, forecastLine, forecastPoints, geoCircle() (+20 more)

### Community 55 - "Community 55"
Cohesion: 0.08
Nodes (32): ArchitectureOut, LayerOut, {
		arch,
		onclose,
		class: className = ''
	}, Box, boxFor(), clamp(), color, focus (+24 more)

### Community 56 - "Community 56"
Cohesion: 0.09
Nodes (17): _bilinear(), _check_basin(), _created_date(), _declared_length(), decode_ohc(), detect_format(), expected_coordinates(), _grid_values() (+9 more)

### Community 57 - "Community 57"
Cohesion: 0.10
Nodes (16): _attributes(), _called(), _calls(), _function(), _imported(), _modules(), _names_adapter(), _parameters() (+8 more)

### Community 58 - "Community 58"
Cohesion: 0.06
Nodes (35): context, dockerfile, postgres, AWS_ACCESS_KEY_ID, AWS_DEFAULT_REGION, AWS_SECRET_ACCESS_KEY, MLFLOW_S3_ENDPOINT_URL, POSTGRES_DB (+27 more)

### Community 59 - "Community 59"
Cohesion: 0.09
Nodes (20): creation_day(), cycle_date(), fetch_ohc_file(), name_day_for_creation(), ohc_url(), select_file(), sshae_baseline(), target_creation_day() (+12 more)

### Community 60 - "Community 60"
Cohesion: 0.11
Nodes (24): place(), _decode(), files(), local(), _ohc(), _row_col(), server(), test_a_blank_file_is_rejected() (+16 more)

### Community 61 - "Community 61"
Cohesion: 0.11
Nodes (18): disc_mean(), fetch_lead_flow(), group_by_time(), lead_flow(), LeadFlow, load_steering(), run_steering_cache(), fetch() (+10 more)

### Community 62 - "Community 62"
Cohesion: 0.13
Nodes (15): audit_due(), SkewMonitor, SkewReport, sample(), test_audit_becomes_due_once_era5t_lands(), test_audit_is_not_due_immediately_after_the_cycle(), test_intensity_delta_is_signed_toward_the_operational_run(), test_intensity_skew_alone_can_raise_an_alert() (+7 more)

### Community 63 - "Community 63"
Cohesion: 0.10
Nodes (17): ensemble(), _synthetic_fallback_deterministic(), deterministic(), DeterministicForecast, build_real_ensemble_fn(), cache_current_fix(), _FakeS3Client, make_track() (+9 more)

### Community 64 - "Community 64"
Cohesion: 0.11
Nodes (17): detect_feature_drift(), DriftError, FeatureDrift, ReferenceDistribution, ValidationLossMonitor, reference(), test_a_recovery_resets_the_consecutive_count(), test_collapsed_variance_is_detected() (+9 more)

### Community 65 - "Community 65"
Cohesion: 0.07
Nodes (25): CyclePlanOut, deadline, { plan }, Props, stageLabel, t0, totalMs, recall() (+17 more)

### Community 66 - "Community 66"
Cohesion: 0.11
Nodes (21): Hurdat2Error, _parse_data_row(), _parse_header(), parse_hurdat2(), parse_hurdat2_statuses(), _parse_latlon(), _storm_rows(), test_entry_count_mismatch_raises() (+13 more)

### Community 67 - "Community 67"
Cohesion: 0.08
Nodes (20): _crop_box(), crop(), crop_levels(), gdas_to_gridded_fields(), crop(), _global_grid_with_marker(), _synthetic_era5_dataset(), _synthetic_gdas_fields() (+12 more)

### Community 68 - "Community 68"
Cohesion: 0.12
Nodes (21): build_gnn(), encode(), forward(), cache_all_fixes(), _FakeS3Client, make_fields(), make_track(), _task_for() (+13 more)

### Community 69 - "Community 69"
Cohesion: 0.13
Nodes (20): AblationCell, AblationReport, build_samples(), run_capacity_ablation(), _cell(), make_track(), test_at_fraction_filters_and_sorts_by_hidden_dim(), test_build_samples_augmentation_multiplies_sample_count() (+12 more)

### Community 70 - "Community 70"
Cohesion: 0.11
Nodes (17): cache_all_fixes(), _FakeS3Client, make_fields(), make_track(), _task_for(), test_build_pinn_samples_empty_when_nothing_cached(), test_build_pinn_samples_environment_width_matches_feature_names(), test_build_pinn_samples_skips_fixes_with_no_cached_file() (+9 more)

### Community 71 - "Community 71"
Cohesion: 0.06
Nodes (28): AsyncReturnType, Expand, ExtractGenericViewableContent, GenericItem, GenericSelectorOption, GenericSnippetProps, GenericViewableContent, InheritedSnippetProps (+20 more)

### Community 72 - "Community 72"
Cohesion: 0.11
Nodes (26): assert_input_safe(), emulate_working_fix(), _latlon(), make_fix(), make_track(), test_assert_input_safe_allows_working_quality(), test_assert_input_safe_blocks_final_quality(), test_augment_track_rejects_non_final_input() (+18 more)

### Community 73 - "Community 73"
Cohesion: 0.06
Nodes (31): data, basins, stage_a, epochs, flavor, input_sources, label_source, learning_rate (+23 more)

### Community 74 - "Community 74"
Cohesion: 0.09
Nodes (18): QUICK, API, DEVELOP, PHONE, SourceRow, SOURCES, SOURCES_BEFORE_USED_BY, SOURCES_REWIRED (+10 more)

### Community 75 - "Community 75"
Cohesion: 0.12
Nodes (21): run_fetch_cache(), make_fields(), make_track(), test_default_fetch_fn_wires_a_shared_session(), fake_fetch_gdas_grib2_fields(), fake_gdas_to_gridded_fields(), test_fetch_one_fetches_exactly_one_real_sample(), fake_gdas_to_gridded_fields() (+13 more)

### Community 76 - "Community 76"
Cohesion: 0.12
Nodes (13): Fetcher, FetchError, ingest_cycle_inputs(), ingest_one(), IngestionOutcome, IngestionRecord, LakeTier, LakeWriter (+5 more)

### Community 77 - "Community 77"
Cohesion: 0.09
Nodes (15): era5_deps_available(), fetch_gdas_grib2_fields(), fetch_grib2_messages(), _get_grib2(), gridded_deps_available(), require_era5_deps(), require_gdas_deps(), _require_grib2_host() (+7 more)

### Community 78 - "Community 78"
Cohesion: 0.12
Nodes (19): latent_signature(), _champions_tagged(), full_set(), register_group1(), _stage_all(), test_a_basin_counts_only_when_every_champion_trained_on_it(), test_a_champion_without_the_tag_counts_as_atlantic_only(), test_desynced_derived_models_detects_a_real_champion_change() (+11 more)

### Community 79 - "Community 79"
Cohesion: 0.08
Nodes (30): @better-auth/api-key@^1.7.29, @types/node@^26.6.4, typescript@^6.0.3, wrangler@^4.171.0, @better-auth/api-key, @types/node, typescript, wrangler (+22 more)

### Community 80 - "Community 80"
Cohesion: 0.09
Nodes (12): color_for(), god(), Module, WindGod, test_every_god_color_is_distinct(), test_experiment_name_handles_fusion_without_raising(), test_experiment_names_are_the_god_slugs(), test_lookup_by_slug_and_by_architecture_agree() (+4 more)

### Community 81 - "Community 81"
Cohesion: 0.06
Nodes (30): concurrency, cancel-in-progress, group, env, GH_TOKEN, GRAPHIFY_VERSION, permissions, runs-on (+22 more)

### Community 82 - "Community 82"
Cohesion: 0.09
Nodes (17): decode_ssmis_bytemap(), backup(), _https_fails_with(), local_server(), _make_bytemap(), _Server, test_a_missing_day_says_not_published(), test_a_redirect_is_refused_not_followed() (+9 more)

### Community 83 - "Community 83"
Cohesion: 0.08
Nodes (15): _expected_meta(), test_a_failed_time_is_reported_and_the_others_still_written(), fetch(), test_a_lost_race_with_no_file_appearing_raises_the_write_error(), test_cache_round_trip_and_vector(), test_disc_mean_is_symmetric_for_a_field_linear_in_longitude(), test_features_advect_with_the_flow_plus_beta_drift(), test_features_raise_where_there_is_no_flow() (+7 more)

### Community 84 - "Community 84"
Cohesion: 0.07
Nodes (23): rehype-slug@^6.0.0, rehype-stringify@^10.0.1, remark-gfm@^4.0.1, remark-parse@^11.0.0, remark-rehype@^11.1.2, unified@^11.0.5, unist-util-visit@^5.1.0, CONSOLE_ROOT (+15 more)

### Community 85 - "Community 85"
Cohesion: 0.07
Nodes (29): WithElementRef, ButtonClickEvent, PrimitiveAnchorAttributes, PrimitiveButtonAttributes, PrimitiveCanvasAttributes, PrimitiveDivAttributes, PrimitiveElementAttributes, PrimitiveFigureAttributes (+21 more)

### Community 86 - "Community 86"
Cohesion: 0.11
Nodes (23): field_with(), _moving(), test_a_cycle_whose_fields_cannot_be_fetched_is_reported_not_cached(), test_a_moving_vortex_is_followed_through_every_lead(), test_a_storm_that_stalls_is_still_found(), test_a_working_fix_seeds_the_same_track_as_the_best_track_fix(), test_locate_finds_the_centre_between_grid_points(), test_locate_is_none_in_a_resting_field_and_outside_the_radius() (+15 more)

### Community 87 - "Community 87"
Cohesion: 0.10
Nodes (10): _budget_entries(), reference_value(), Threshold, _thresholds(), extract_joint_latents(), JointLatentBundle, _require_group1(), DiffusionArtifacts (+2 more)

### Community 88 - "Community 88"
Cohesion: 0.07
Nodes (28): inputArgs, jobs, projectId, region, results, timeoutSeconds, assign, return (+20 more)

### Community 89 - "Community 89"
Cohesion: 0.07
Nodes (4): client(), test_more_members_than_the_ensemble_runs_is_refused_not_silently_capped(), test_sources_say_who_uses_each_one(), test_the_demo_starts_where_the_working_directory_is_read_only()

### Community 90 - "Community 90"
Cohesion: 0.11
Nodes (5): drift_report_out(), _demo_root(), DemoState, StormState, DriftReport

### Community 91 - "Community 91"
Cohesion: 0.09
Nodes (12): cache_nwp_lead_hours(), CacheLeadMismatch, _claim_cache_dir(), _default_fetch_fn(), fetch(), fetch_one(), FetchCacheReport, run_fetch_cache() (+4 more)

### Community 92 - "Community 92"
Cohesion: 0.12
Nodes (12): _standardize(), _standardize_y(), train_diffusion_stage(), _FakeS3Client, _make_samples(), test_a_longer_epoch_budget_never_returns_a_worse_val_loss(), test_early_stopping_halts_before_the_epoch_cap_on_a_real_overfitting_run(), test_run_diffusion_curriculum_uploads_a_checkpoint_and_registers_stage_b() (+4 more)

### Community 93 - "Community 93"
Cohesion: 0.09
Nodes (14): displacements_to_latlon(), _train_candidate_lstm_streaming(), build_x(), _standardize_x(), _standardize_y(), track_input(), train_lstm_stage(), build_x() (+6 more)

### Community 94 - "Community 94"
Cohesion: 0.16
Nodes (13): cache_current_fix(), _FakeS3Client, make_track(), _register_real_version(), _store(), test_build_real_deterministic_fn_combines_all_four_real_models(), test_build_real_deterministic_fn_raises_with_no_registered_models(), test_build_real_deterministic_fn_uses_the_real_learned_fusion_with_all_five() (+5 more)

### Community 95 - "Community 95"
Cohesion: 0.10
Nodes (16): http_get(), OhcFetchError, OhcNotPublished, OhcUnavailable, Archive, test_a_cut_off_reply_is_a_fetch_failure(), test_a_cut_off_transfer_raises_rather_than_reading_an_older_file(), test_a_fetch_failure_that_is_not_a_404_is_not_stepped_over() (+8 more)

### Community 96 - "Community 96"
Cohesion: 0.12
Nodes (13): load_reference(), reference_from_json(), reference_to_json(), save_reference(), _FakeClient, _make_reference(), test_durable_round_trip_via_a_shared_checkpoint_store(), test_json_round_trips_a_real_reference_exactly() (+5 more)

### Community 97 - "Community 97"
Cohesion: 0.16
Nodes (13): cache_all_fixes(), _FakeS3Client, make_fields(), make_track(), _task_for(), test_build_transformer_samples_empty_when_nothing_cached(), test_build_transformer_samples_rejects_a_cache_smaller_than_grid_size(), test_build_transformer_samples_trims_the_real_41x41_crop_to_grid_size() (+5 more)

### Community 98 - "Community 98"
Cohesion: 0.08
Nodes (9): _FakeMlflowModelVersion, _mlflow_client_that_registers_and_transitions(), create_model_version(), test_mlflow_mirror_skips_create_registered_model_if_it_already_exists(), create_model_version(), test_mlflow_transition_also_mirrors_the_archived_incumbent(), create_model_version(), test_register_persists_locally_and_durably_before_touching_mlflow() (+1 more)

### Community 99 - "Community 99"
Cohesion: 0.08
Nodes (24): concurrency, cancel-in-progress, group, GH_TOKEN, IMPORTED_FROM, SOURCE_SHA, jobs, publish (+16 more)

### Community 100 - "Community 100"
Cohesion: 0.12
Nodes (12): _cron_run_offset_minutes(), _leaves(), _load(), test_a_config_change_redeploys_the_api(), test_both_images_copy_the_configs(), test_every_config_key_is_read_by_the_code(), test_every_config_parses_and_has_no_duplicate_keys(), test_every_image_build_is_smoke_tested_before_it_ships() (+4 more)

### Community 101 - "Community 101"
Cohesion: 0.11
Nodes (14): generate_season(), generate_track(), make_storm_spec(), StormSpec, wrap_longitude(), test_archive_spans_the_requested_seasons(), test_fields_have_matching_shapes_and_carry_a_flavor(), test_fixes_are_six_hourly_and_synoptic() (+6 more)

### Community 102 - "Community 102"
Cohesion: 0.14
Nodes (14): fetch_and_parse_ndbc(), fetch_ndbc_realtime2(), _get(), NdbcFetchError, NdbcObservation, parse_ndbc_realtime2(), test_a_row_with_the_wrong_column_count_is_skipped_not_fatal(), test_a_station_missing_wave_columns_still_parses() (+6 more)

### Community 103 - "Community 103"
Cohesion: 0.12
Nodes (10): App, Cloudflare, Env, Locals, DEFAULT_EXTRA, ExtraPreferences, PackageManager, UserContext (+2 more)

### Community 104 - "Community 104"
Cohesion: 0.09
Nodes (7): _FakeS3Config, test_checkpoint_store_push_failure_degrades_to_local_only(), test_checkpoint_store_push_mirrors_registry_json_after_every_save(), test_pull_failure_degrades_to_an_empty_registry(), test_pull_from_checkpoint_store_hydrates_a_missing_local_registry(), test_pull_is_a_noop_when_the_key_does_not_exist_remotely_yet(), test_pull_reconciles_with_durable_storage_even_when_local_already_exists()

### Community 105 - "Community 105"
Cohesion: 0.15
Nodes (16): NWPCycleSelection, fetch_live_nwp(), _fields(), _run(), test_a_cache_dir_holds_one_lead(), test_a_missing_t_minus_6_cycle_falls_back_to_t_minus_12(), fetch_one(), test_cached_fields_keep_their_lead_and_source() (+8 more)

### Community 106 - "Community 106"
Cohesion: 0.13
Nodes (14): expand_patch_channels(), track_errors_nm(), cache_all_fixes(), _cache_steering(), make_track(), test_compare_refuses_arms_on_different_windows_and_pairs_the_rest(), test_expanded_patch_channels_start_as_the_same_function(), test_stage_b_trains_the_steering_conv_and_keeps_the_rest_frozen() (+6 more)

### Community 107 - "Community 107"
Cohesion: 0.12
Nodes (14): client(), _demo_from(), test_an_empty_token_counts_as_unset(), test_behind_the_worker_only_its_token_or_the_key_gets_in(), test_internal_routes_fail_closed_with_the_real_state(), test_internal_routes_take_only_the_token(), test_is_local_reads_the_peer_address_not_a_header(), test_the_api_key_is_required_once_set() (+6 more)

### Community 108 - "Community 108"
Cohesion: 0.17
Nodes (7): freeCycleLabel(), label(), runFreshCycle(), signIn(), cases, Storm, @playwright/test

### Community 109 - "Community 109"
Cohesion: 0.15
Nodes (12): _all_tensors(), Architecture, _builder(), describe(), describe_cached(), _describe_cached(), _example_inputs(), _lattice() (+4 more)

### Community 110 - "Community 110"
Cohesion: 0.16
Nodes (11): _decode_one_sonde(), DropsondeFetchError, DropsondeProfile, fetch_and_parse_dropsonde_mission(), fetch_dropsonde_mission_tarball(), _ftp_connect(), list_dropsonde_missions(), _mission_dir() (+3 more)

### Community 111 - "Community 111"
Cohesion: 0.17
Nodes (16): _lon_close(), _members(), ref_bearing(), ref_displacement(), ref_haversine(), ref_offset(), rng(), test_array_geodesy_matches_the_per_point_formulas() (+8 more)

### Community 112 - "Community 112"
Cohesion: 0.17
Nodes (12): accessed(), _check_type(), config_dir(), ConfigError, fixed(), get(), get_list(), _load() (+4 more)

### Community 113 - "Community 113"
Cohesion: 0.13
Nodes (10): _default_fetch_fn(), fetch(), era5_to_gridded_fields(), fetch_era5t_one(), open_era5(), open_era5_store(), _era5t_fetcher(), fetch() (+2 more)

### Community 114 - "Community 114"
Cohesion: 0.11
Nodes (14): latest_name(), test_an_archive_that_cannot_be_downloaded_leaves_the_file_as_it_was(), test_an_unreadable_listing_falls_back_to_the_pinned_file_and_says_so(), fetch(), test_no_file_at_all_raises(), test_the_archive_a_run_was_given_is_not_what_it_trained_on(), test_the_as_issued_bulletin_is_paired_with_the_final_fix(), test_the_internal_route_runs_a_bounded_pass() (+6 more)

### Community 115 - "Community 115"
Cohesion: 0.15
Nodes (10): fetch_gefs_ensemble_grib2_fields(), fetch_gefs_member_grib2_fields(), _gefs_member_url(), _parse_grib2_index(), test_control_member_zero_uses_gec00_not_gep00(), test_fetch_gefs_ensemble_reads_multiple_real_distinct_members(), test_fetch_gefs_member_reads_the_real_noaa_archive(), test_member_out_of_range_raises() (+2 more)

### Community 116 - "Community 116"
Cohesion: 0.15
Nodes (14): _fake_checkpoint_store(), make_track(), test_a_run_on_two_basins_scores_each_on_its_own(), test_build_stage_samples_drops_a_track_too_short_for_any_lead(), test_build_stage_samples_full_length_track_covers_every_lead(), test_build_stage_samples_masked_entries_are_recoverable_positions(), test_build_stage_samples_masks_leads_beyond_a_short_track(), test_displacement_to_latlon_is_a_noop_for_zero_displacement() (+6 more)

### Community 117 - "Community 117"
Cohesion: 0.15
Nodes (11): _files(), localize_cache(), LocalizeReport, _raise(), _cache(), test_a_directory_that_cant_be_listed_fails_the_copy(), test_a_missing_source_raises(), test_a_rerun_only_fills_gaps() (+3 more)

### Community 118 - "Community 118"
Cohesion: 0.14
Nodes (14): _adeck_position(), AtcfError, parse_bdeck(), _parse_latlon(), parse_tcvitals(), TcVitalsError, test_bdeck_malformed_line_raises(), test_bdeck_parses_best_track_rows_only() (+6 more)

### Community 119 - "Community 119"
Cohesion: 0.14
Nodes (10): lr_factor(), transformer_optim(), TransformerOptim, TransformerOptimizer, test_a_short_stage_still_ends_on_the_floor(), test_config_values_are_validated(), test_cosine_decays_to_the_floor_on_the_last_update(), test_no_warmup_starts_at_the_peak() (+2 more)

### Community 120 - "Community 120"
Cohesion: 0.16
Nodes (12): _cache(), _persistence(), _positions(), test_a_lead_gfs_has_lost_the_storm_by_falls_back_to_persistence(), test_latents_refuse_an_adeck_prior_and_need_the_cache(), test_live_prior_is_the_training_prior_and_is_cached(), test_no_prior_without_a_position_at_the_cycle_or_the_first_lead(), test_prior_is_the_displacement_to_where_gfs_has_the_storm() (+4 more)

### Community 121 - "Community 121"
Cohesion: 0.10
Nodes (20): PROJECT_NUMBER, PROJECT_PAT, types, jobs, sync, name, on, issues (+12 more)

### Community 122 - "Community 122"
Cohesion: 0.18
Nodes (15): run_fetch_cache(), make_fields(), make_track(), test_build_fetch_tasks_covers_every_fix_across_tracks(), test_load_cached_fields_rejects_a_missing_file(), test_run_fetch_cache_actually_runs_fetches_concurrently(), slow_fetch(), test_run_fetch_cache_can_force_refetch_with_skip_existing_false() (+7 more)

### Community 123 - "Community 123"
Cohesion: 0.16
Nodes (17): answerRuns(), chip(), context(), cycleFor(), dateButton(), expectForm(), expectShowing(), fixture (+9 more)

### Community 124 - "Community 124"
Cohesion: 0.10
Nodes (7): client(), test_docs_route_is_unaffected(), test_sources_role_is_the_role_enum_in_the_openapi_schema(), test_sources_used_by_is_documented_in_the_openapi_schema(), test_theme_http_method_colors_are_distinct(), test_theme_never_uses_a_god_color(), _walk()

### Community 125 - "Community 125"
Cohesion: 0.14
Nodes (9): gfs_track_meta(), require_meta(), _prior_source(), _steering_source(), n_steering_of(), prior_arch_params(), prior_name(), unservable_reason() (+1 more)

### Community 126 - "Community 126"
Cohesion: 0.15
Nodes (12): _bytemap_path(), bytemap_url(), fetch_and_decode_ssmis_daily(), _fetch_ftp(), _fetch_https(), fetch_ssmis_daily_bytemap(), RSSFtpCredentials, test_bytemap_path_matches_the_real_verified_layout() (+4 more)

### Community 127 - "Community 127"
Cohesion: 0.11
Nodes (8): _candidate_and_true_absolute(), _disp_to_abs_batch(), _freeze_pinn_trunk(), PinnStageSamples, _PinnWindowDataset, train_pinn_stage(), train_pinn_stage_streaming(), forward_batch()

### Community 128 - "Community 128"
Cohesion: 0.19
Nodes (6): DEFAULT_AFTER_LOGIN, loginHref(), safeNext(), requireSignIn(), requireSignInLoad(), guard()

### Community 129 - "Community 129"
Cohesion: 0.26
Nodes (13): storm_relative_sequence(), test_displacement_to_latlon_round_trips_with_displacement_nm(), make_fix(), test_displacement_direction_matches_bearing(), test_displacement_magnitude_matches_haversine_distance(), test_displacement_nm_matches_storm_relative_sequence(), test_eastward_motion_is_positive_dx_with_a_small_northward_component(), test_mixed_storm_ids_raises() (+5 more)

### Community 130 - "Community 130"
Cohesion: 0.16
Nodes (11): Archive, archives_for(), describe(), fetch_latest_hurdat2(), last_season(), manifest_path(), test_a_listing_without_one_archive_falls_back_for_that_archive_only(), test_fetch_writes_the_file_and_a_manifest() (+3 more)

### Community 131 - "Community 131"
Cohesion: 0.16
Nodes (9): _fresh_real_state(), _memory_store(), _MemoryS3Client, test_a_failed_cycle_write_never_fails_the_cycle(), test_an_unrestored_drift_window_is_never_written_back(), test_audit_calibration_due_persists_and_is_idempotent_across_a_restart(), test_cycles_survive_a_container_restart(), test_drift_samples_survive_a_container_restart() (+1 more)

### Community 132 - "Community 132"
Cohesion: 0.17
Nodes (7): mlflow_client_from_env(), test_an_unreachable_server_is_skipped_fast(), test_builds_a_real_client_when_tracking_uri_is_set(), test_fail_fast_settings_never_override_explicit_ones(), test_mlflow_client_from_env_can_actually_reach_the_configured_server(), test_returns_none_when_tracking_uri_is_unset(), test_returns_none_without_mlflow_installed()

### Community 133 - "Community 133"
Cohesion: 0.11
Nodes (17): assignees, description, label, options, placeholder, value, body, attributes (+9 more)

### Community 134 - "Community 134"
Cohesion: 0.11
Nodes (17): assignees, description, label, options, placeholder, value, body, attributes (+9 more)

### Community 135 - "Community 135"
Cohesion: 0.15
Nodes (6): CloudflareAccessRequestHeaderProvider, test_headers_are_actually_applied_by_mlflows_own_resolution(), test_in_context_false_when_neither_var_set(), test_in_context_false_when_only_client_id_set(), test_in_context_true_and_correct_headers_when_both_set(), test_registered_as_a_real_mlflow_plugin_via_entry_points()

### Community 136 - "Community 136"
Cohesion: 0.14
Nodes (9): config_copy(), edit(), _image_layout(), _run(), test_a_missing_config_dir_is_refused(), test_an_image_without_configs_fails_at_import_and_says_why(), test_an_invalid_config_is_refused_with_a_clear_message(), test_edited_values_take_effect_at_runtime() (+1 more)

### Community 137 - "Community 137"
Cohesion: 0.12
Nodes (4): _Boto3Client, require_boto3(), _StorageClient, test_boto3_adapter_configures_the_client_for_the_given_endpoint()

### Community 138 - "Community 138"
Cohesion: 0.12
Nodes (6): _bdeck_line(), _FrozenYear, _MemoryS3, replace_storm(), test_a_storm_leaving_the_live_feed_keeps_its_cycle_history(), test_a_storm_that_left_the_live_feed_is_listed_from_the_season_archive()

### Community 139 - "Community 139"
Cohesion: 0.12
Nodes (16): aliases, components, hooks, lib, ui, utils, iconLibrary, menuAccent (+8 more)

### Community 140 - "Community 140"
Cohesion: 0.12
Nodes (3): { data }, prerender, ssr

### Community 141 - "Community 141"
Cohesion: 0.12
Nodes (16): compilerOptions, allowJs, allowSyntheticDefaultImports, checkJs, forceConsistentCasingInFileNames, isolatedModules, lib, module (+8 more)

### Community 142 - "Community 142"
Cohesion: 0.12
Nodes (16): permissions, runs-on, steps, jobs, copilot-setup-steps, name, on, pull_request (+8 more)

### Community 143 - "Community 143"
Cohesion: 0.18
Nodes (7): get_cycle(), get_storm(), list_storms(), _overrides(), run_cycle(), _served_basins(), _storm_summary()

### Community 144 - "Community 144"
Cohesion: 0.15
Nodes (10): _check_official_errors(), OfficialErrorsError, parse_official_errors(), _signed(), test_a_cached_error_file_that_is_not_nhcs_is_named_with_the_way_out(), test_parse_official_errors_reads_columns_by_name_and_skips_missing_leads(), test_parse_official_errors_reads_the_stated_initial_position_domain(), test_parse_official_errors_rejects_a_file_without_the_column_header() (+2 more)

### Community 145 - "Community 145"
Cohesion: 0.18
Nodes (10): ohc_at(), ohc_global(), OhcField, test_a_blank_run_longer_than_the_window_leaves_na_unavailable(), test_a_degraded_basin_flags_the_field(), test_an_unknown_basin_leaves_the_field_unknown_unless_another_is_degraded(), test_bilinear_is_exact_at_a_node_on_every_source(), test_bilinear_wraps_at_greenwich_on_the_lattice() (+2 more)

### Community 146 - "Community 146"
Cohesion: 0.12
Nodes (16): with, build-args, cache-from, cache-to, context, file, load, password (+8 more)

### Community 147 - "Community 147"
Cohesion: 0.12
Nodes (15): jobs, lint-and-validate, name, permissions, runs-on, steps, name, on (+7 more)

### Community 148 - "Community 148"
Cohesion: 0.28
Nodes (8): NoiseSensitivityReport, _result(), test_is_load_bearing_above_threshold(), test_is_not_load_bearing_below_threshold(), test_relative_change_is_zero_when_losses_match(), test_relative_change_rejects_nonpositive_default_loss(), test_relative_change_sign_matches_direction_of_the_move(), test_run_noise_sensitivity_raises_without_val_storms()

### Community 149 - "Community 149"
Cohesion: 0.17
Nodes (10): _live_prior_for(), _cache_truth(), test_a_version_trained_on_the_adecks_is_never_served(), test_a_version_with_a_prior_is_described(), test_curriculum_with_a_prior_scores_prior_plus_correction(), test_one_prior_fetch_is_shared_by_every_model_in_a_forecast(), test_served_forecast_is_the_prior_plus_the_correction(), test_serving_gate_only_applies_to_a_version_trained_with_a_prior() (+2 more)

### Community 150 - "Community 150"
Cohesion: 0.21
Nodes (10): recommend_extra_conditioning(), _fake_val(), _lc(), patched(), fake_extract(), test_intensity_underdispersion_alone_does_not_trigger_it(), test_long_lead_track_underdispersion_warrants_extra_conditioning(), test_no_long_lead_evidence_is_reported_as_such_not_as_a_verdict() (+2 more)

### Community 151 - "Community 151"
Cohesion: 0.28
Nodes (13): _many_storms(), _offset(), _row(), test_a_member_absent_from_one_basin_is_named_and_does_not_empty_it(), test_a_track_only_member_does_not_shrink_the_intensity_sample(), test_an_east_west_error_is_the_great_circle_distance_across_the_dateline_too(), test_below_the_storm_floor_a_row_keeps_its_means_and_infers_nothing(), test_score_homogeneous_rejects_duplicate_names_and_misshapen_forecasts() (+5 more)

### Community 152 - "Community 152"
Cohesion: 0.19
Nodes (6): _FakeS3Client, _make_samples(), test_run_fusion_curriculum_uploads_a_checkpoint_and_registers_stage_b(), test_train_fusion_stage_reduces_loss_and_produces_val_metrics(), test_train_fusion_stage_rejects_a_val_set_built_with_a_different_model_count(), test_train_fusion_stage_rejects_empty_samples()

### Community 153 - "Community 153"
Cohesion: 0.13
Nodes (15): scripts, build, cf:deploy, check, check:errors, check:warnings, check:watch, dev (+7 more)

### Community 154 - "Community 154"
Cohesion: 0.19
Nodes (12): loading, onInput(), open, query, results, bodyById, buildIndex(), excerptAround() (+4 more)

### Community 155 - "Community 155"
Cohesion: 0.17
Nodes (8): _mask_missing(), test_fetch_and_parse_reads_a_real_mission_end_to_end(), test_hardcoded_missing_sentinels_match_the_real_eccodes_constants(), test_list_dropsonde_missions_reads_the_real_archive(), test_mask_missing_leaves_real_values_untouched(), test_mask_missing_turns_the_double_sentinel_into_nan(), test_mask_missing_turns_the_long_sentinel_into_nan(), test_mission_dir_matches_the_real_verified_layout()

### Community 156 - "Community 156"
Cohesion: 0.13
Nodes (15): env, environment, if, name, needs, permissions, runs-on, timeout-minutes (+7 more)

### Community 157 - "Community 157"
Cohesion: 0.14
Nodes (6): get_custom_redoc_html(), create_app(), redoc_html(), _lifespan(), test_debug_mode_never_returns_a_traceback(), test_debug_last_deterministic_error_route_reports_the_real_reason()

### Community 158 - "Community 158"
Cohesion: 0.14
Nodes (10): source_out(), DataSource, pretrain_only_sources(), used_by(), test_cmd_sources_prints_who_uses_each_source(), test_a_verification_source_not_read_yet_is_verification_and_nothing_else(), test_every_required_cycle_input_has_a_model_consumer(), test_used_by_follows_the_contract_order_for_every_source() (+2 more)

### Community 159 - "Community 159"
Cohesion: 0.14
Nodes (6): _connect(), _http_get(), MicrowaveFetchError, MicrowaveNotPublished, test_an_untrusted_certificate_is_refused(), test_no_other_https_failure_falls_back_to_ftp()

### Community 160 - "Community 160"
Cohesion: 0.16
Nodes (10): get(), Role, test_a_model_input_is_never_a_labels_only_source(), test_era5_is_pretrain_only(), test_era5_latency_is_days_not_hours(), test_every_model_reads_a_source_it_can_be_served_from(), test_final_besttrack_is_labels_only(), test_gdas_latency_exceeds_the_v2_forty_five_minute_assumption() (+2 more)

### Community 161 - "Community 161"
Cohesion: 0.24
Nodes (11): validate(), make_tags(), test_malformed_dvc_version_is_rejected(), test_malformed_git_commit_is_rejected(), test_malformed_nwp_cycle_lag_is_rejected(), test_none_values_are_dropped_from_the_dict(), test_pretrain_flavor_tags_are_not_operational(), test_v2_1_adds_input_flavor_and_nwp_cycle_lag() (+3 more)

### Community 162 - "Community 162"
Cohesion: 0.17
Nodes (7): al_2021_2022(), compare(), open_ocean(), parse_ships(), sample_days(), ShipsCase, test_sohc_equals_bilinear_ohc_on_the_file_named_for_the_day_before()

### Community 163 - "Community 163"
Cohesion: 0.14
Nodes (13): images, options, diskSizeGb, machineType, steps, args, entrypoint, env (+5 more)

### Community 164 - "Community 164"
Cohesion: 0.15
Nodes (3): _NoRedirect, SSMISDaily, _tls_context()

### Community 165 - "Community 165"
Cohesion: 0.14
Nodes (14): default, description, type, default, description, type, api, console (+6 more)

### Community 166 - "Community 166"
Cohesion: 0.20
Nodes (10): build_lstm(), encode(), forward(), __init__(), candidate_model(), test_train_lstm_stage_reduces_loss_over_epochs(), test_train_lstm_stage_streaming_batch_size_does_not_change_final_metrics_much(), test_train_lstm_stage_streaming_reduces_loss_and_produces_val_metrics() (+2 more)

### Community 167 - "Community 167"
Cohesion: 0.21
Nodes (9): _FakeCycleOutput, _make_deterministic_forecast(), _make_storm_state(), test_drift_report_detects_real_drift_once_enough_samples_are_collected(), test_drift_report_is_honest_zero_for_a_model_that_never_contributed(), test_env_features_none_is_not_recorded_as_a_sample(), test_live_env_features_window_is_capped(), test_record_skew_sample_is_a_noop_for_the_synthetic_fallback() (+1 more)

### Community 168 - "Community 168"
Cohesion: 0.17
Nodes (12): IdTokenClaims, JwtClaims, OidcAddressClaim, OidcStandardClaims, UserProfile, Mandatory, RFC-3966, RFC-4627 (+4 more)

### Community 169 - "Community 169"
Cohesion: 0.19
Nodes (8): client(), test_a_registered_versions_arch_params_are_used(), test_a_version_that_reads_steering_is_described(), test_a_version_without_arch_params_is_described_from_defaults(), test_a_versions_arch_params_change_what_is_described(), test_every_model_runs_its_example_input_and_reports_its_layers(), test_the_gnn_is_fed_the_real_lattice(), test_unknown_models_and_versions_are_404()

### Community 170 - "Community 170"
Cohesion: 0.15
Nodes (12): name, runs-on, timeout-minutes, concurrency, cancel-in-progress, group, jobs, build (+4 more)

### Community 171 - "Community 171"
Cohesion: 0.15
Nodes (5): god_out(), model_catalog(), health(), models(), sources()

### Community 172 - "Community 172"
Cohesion: 0.21
Nodes (4): calibration(), drift(), drift_all(), skew()

### Community 173 - "Community 173"
Cohesion: 0.15
Nodes (6): distill_consistency_model(), step_loss(), _pseudo_huber(), test_distillation_rejects_a_non_positive_epochs_or_patience(), test_distillation_restores_the_teachers_device_and_mode_even_if_training_raises(), test_distillation_trains_a_student_without_mutating_the_teachers_device()

### Community 174 - "Community 174"
Cohesion: 0.23
Nodes (11): max, target, budgets, reduced, standard, max, target, assembly (+3 more)

### Community 175 - "Community 175"
Cohesion: 0.17
Nodes (4): local, notes, problems, remote

### Community 176 - "Community 176"
Cohesion: 0.17
Nodes (11): concurrency, cancel-in-progress, group, jobs, test-api, name, if, name (+3 more)

### Community 177 - "Community 177"
Cohesion: 0.17
Nodes (12): with, cache, cache-dependency-path, enable-cache, fetch-depth, if-no-files-found, include-hidden-files, name (+4 more)

### Community 178 - "Community 178"
Cohesion: 0.18
Nodes (6): season_boundaries(), boundaries_for_flavor(), test_boundaries_for_flavor_picks_default_for_era5_pretrain(), test_boundaries_for_flavor_picks_stage_b_for_gdas_finetune(), test_boundaries_move_with_the_archive(), test_stage_bs_validation_season_is_never_seen_by_stage_a()

### Community 179 - "Community 179"
Cohesion: 0.18
Nodes (11): cycle, advisory_margin_minutes, advisory_offset_minutes, allow_estimated_vitals, allow_load_shedding, max_nwp_lag_hours, nominal_vitals_offset_minutes, nwp_lag_hours (+3 more)

### Community 180 - "Community 180"
Cohesion: 0.27
Nodes (6): sst_at(), _small_grid(), test_fetch_oisst_sst_reads_real_recent_data(), test_sst_at_finds_the_nearest_cell(), test_sst_at_normalises_negative_longitude_to_0_360(), test_sst_at_returns_nan_over_a_real_missing_cell()

### Community 181 - "Community 181"
Cohesion: 0.20
Nodes (4): pair_by_valid_time(), recalibrate_from_pairs(), as_issued(), test_recalibration_from_real_parsed_pairs_measures_nonzero_error()

### Community 182 - "Community 182"
Cohesion: 0.22
Nodes (7): assert_not_operational(), operational_sources(), _operational_substitute(), OperationalUseError, test_operational_sources_pass_the_guard(), test_reading_era5_in_the_inference_path_is_refused(), test_reading_final_besttrack_in_the_inference_path_is_refused()

### Community 183 - "Community 183"
Cohesion: 0.22
Nodes (8): __init__(), extra_input_linear(), __init__(), __init__(), build_pinn(), encode(), forward(), __init__()

### Community 184 - "Community 184"
Cohesion: 0.31
Nodes (7): _fake_samples(), _lc(), _report(), _stats(), teacher_and_data(), test_a_collapsed_student_is_not_warranted(), test_a_student_close_to_teacher_calibration_is_warranted()

### Community 185 - "Community 185"
Cohesion: 0.18
Nodes (3): _FakeFTP, _FakePlain, _FakeTLS

### Community 186 - "Community 186"
Cohesion: 0.22
Nodes (6): first_record_of_year(), ships_al_url(), _ships_get(), ships_record_year(), ships_size(), ships_window()

### Community 187 - "Community 187"
Cohesion: 0.20
Nodes (10): limit, lower_is_better, limit, lower_is_better, thresholds, intensity_error_48h_kt, intensity_error_72h_kt, track_error_72h_nm (+2 more)

### Community 188 - "Community 188"
Cohesion: 0.20
Nodes (9): allowBuilds, esbuild, workerd, runed>@sveltejs/kit, minimumReleaseAgeExclude, overrides, postcss-selector-parser@<6.1.5, peerDependencyRules (+1 more)

### Community 189 - "Community 189"
Cohesion: 0.20
Nodes (10): steps, EXPECT_GIT_SHA, GCP_CI_SERVICE_ACCOUNT, GCP_WIF_PROVIDER, env, id, if, name (+2 more)

### Community 190 - "Community 190"
Cohesion: 0.20
Nodes (10): name, outputs, runs-on, timeout-minutes, changes, deploy_api, deploy_console, plan (+2 more)

### Community 191 - "Community 191"
Cohesion: 0.40
Nodes (10): steps, steps, id, if, name, run, uses, working-directory (+2 more)

### Community 192 - "Community 192"
Cohesion: 0.27
Nodes (3): BasinChoice, test_a_cycle_reads_the_file_made_two_days_before(), test_the_flag_on_real_files()

### Community 193 - "Community 193"
Cohesion: 0.31
Nodes (5): model_version_out(), get_active_pin(), get_model_registry(), list_registry(), RegistryEntry

### Community 194 - "Community 194"
Cohesion: 0.22
Nodes (9): run, test-console, working-directory, defaults, if, name, needs, runs-on (+1 more)

### Community 195 - "Community 195"
Cohesion: 0.22
Nodes (9): BASE_SHA, BEFORE_SHA, DISPATCH_API, DISPATCH_CONSOLE, EVENT, EXPECT_GIT_SHA, HEAD_SHA, REF (+1 more)

### Community 196 - "Community 196"
Cohesion: 0.28
Nodes (4): ChecksumCheck, FetchResult, NonEmptyCheck, QCFinding

### Community 198 - "Community 198"
Cohesion: 0.22
Nodes (4): test_mlflow_mirror_is_skipped_without_a_checkpoint_uri(), __getattr__(), test_mlflow_mirror_registers_model_then_version_with_a_real_source_uri(), create_model_version()

### Community 199 - "Community 199"
Cohesion: 0.28
Nodes (6): SpreadBacktestError, _store(), test_diffusion_version_override_measures_that_version_not_the_champion(), test_diffusion_version_override_raises_cleanly_for_an_unknown_version(), test_diffusion_version_override_still_enforces_the_real_latent_signature(), test_refuses_a_diffusion_desynced_from_the_live_champions()

### Community 200 - "Community 200"
Cohesion: 0.28
Nodes (4): oracle(), pytest_collection_modifyitems(), target_time(), worst_case_oracle()

### Community 201 - "Community 201"
Cohesion: 0.25
Nodes (6): _fake_fields(), fetch(), test_a_corrected_previous_fix_is_tracked_again_not_read_from_the_cache(), test_an_unwritable_cache_still_returns_the_track(), test_the_field_memo_fetches_each_lead_once_under_concurrent_cycles(), cycle()

### Community 202 - "Community 202"
Cohesion: 0.25
Nodes (8): 12, 120, 24, 36, 48, 72, 96, climatological_cone_nm

### Community 203 - "Community 203"
Cohesion: 0.25
Nodes (8): CP, 12, 120, 24, 36, 48, 72, 96

### Community 204 - "Community 204"
Cohesion: 0.25
Nodes (8): EP, 12, 120, 24, 36, 48, 72, 96

### Community 205 - "Community 205"
Cohesion: 0.25
Nodes (7): calibration_audit, cone_nominal_rate, intensity_nominal_rate, min_cases, verdict_margin, test_set_budget, max_evaluations_per_season

### Community 206 - "Community 206"
Cohesion: 0.25
Nodes (8): drift, min_samples, reference_flavor, shift_sigma, validation_loss, variance_ratio_limit, consecutive_required, threshold_fraction

### Community 207 - "Community 207"
Cohesion: 0.25
Nodes (8): promotion, flavor, new_basin_tolerance, primary_metric, reference_basin, require_manual_gate, split, basins()

### Community 208 - "Community 208"
Cohesion: 0.25
Nodes (7): compilerOptions, sourceMap, strict, exclude, extends, include, $app/tsconfig

### Community 210 - "Community 210"
Cohesion: 0.25
Nodes (5): _Resp, test_grib2_redirect_loops_stop(), get(), test_grib2_redirects_are_followed_only_to_allowed_hosts(), get()

### Community 211 - "Community 211"
Cohesion: 0.29
Nodes (7): products, cone_percentile, landfall_threshold_nm, lead_hours, ri_alert_probability, ri_threshold_kt, ri_window_hours

### Community 212 - "Community 212"
Cohesion: 0.29
Nodes (7): skew_audit, alert_intensity_delta_kt, alert_track_delta_nm, audit_delay_days, lead_hours, min_samples, window_days

### Community 214 - "Community 214"
Cohesion: 0.57
Nodes (5): deploy-plan.sh script, touches(), touches_component(), touches_console(), why

### Community 215 - "Community 215"
Cohesion: 0.29
Nodes (7): env, IMAGE, JOB, PROJECT_ID, PUBLISH, REGION, REGISTRY

### Community 216 - "Community 216"
Cohesion: 0.29
Nodes (3): archive_atcf(), calibration_audit(), skew_audit()

### Community 217 - "Community 217"
Cohesion: 0.38
Nodes (3): build_info(), _build_info_path(), git_sha()

### Community 222 - "Community 222"
Cohesion: 0.29
Nodes (5): _model_sources(), test_a_label_or_verification_source_is_never_a_model_input(), test_each_curriculum_stage_lists_what_its_models_read(), test_every_source_named_in_the_usage_tables_is_registered(), test_the_optional_cycle_inputs_are_read_by_no_model()

### Community 223 - "Community 223"
Cohesion: 0.33
Nodes (6): ensemble, climatological_cone_nm_by_basin, members, min_members_for_ensemble_cone, reduced_members, underdispersion_fraction

### Community 224 - "Community 224"
Cohesion: 0.33
Nodes (6): triggers, data_volume_threshold, nightly_latent_hour_utc, preseason_date, scheduled_monthly_day, suppress_nightly_latent_during_active_storms

### Community 226 - "Community 226"
Cohesion: 0.33
Nodes (6): update_job, workflow_dispatch, default, description, type, inputs

### Community 227 - "Community 227"
Cohesion: 0.33
Nodes (6): on, pull_request, push, paths, branches, paths

### Community 233 - "Community 233"
Cohesion: 0.40
Nodes (3): WORLD_GEOJSON, WorldData, WorldFeatureProperties

### Community 234 - "Community 234"
Cohesion: 0.40
Nodes (4): allowBuilds, esbuild, workerd, minimumReleaseAgeExclude

### Community 235 - "Community 235"
Cohesion: 0.40
Nodes (4): ANEMOI_FIELDS_MEMO, ANEMOI_GFS_TRACK_DIR, ANEMOI_STEERING_CACHE_DIR, entrypoint.sh script

### Community 236 - "Community 236"
Cohesion: 0.70
Nodes (4): code(), expect(), check-api-auth.sh script, start()

### Community 241 - "Community 241"
Cohesion: 0.67
Nodes (4): max, target, diffusion, diffusion

### Community 242 - "Community 242"
Cohesion: 0.67
Nodes (4): max, target, fusion, fusion

### Community 243 - "Community 243"
Cohesion: 0.67
Nodes (4): max, target, postprocess, postprocess

### Community 244 - "Community 244"
Cohesion: 0.67
Nodes (4): max, target, preprocess, preprocess

### Community 245 - "Community 245"
Cohesion: 0.83
Nodes (3): graphify(), normalise_graph(), build-graph.sh script

### Community 246 - "Community 246"
Cohesion: 0.50
Nodes (3): uvx, graphify, graphify-mcp

### Community 249 - "Community 249"
Cohesion: 0.67
Nodes (3): limit, lower_is_better, nhc_consensus_beat_rate_48h

### Community 250 - "Community 250"
Cohesion: 0.67
Nodes (3): track_error_120h_nm, limit, lower_is_better

### Community 251 - "Community 251"
Cohesion: 0.67
Nodes (3): track_error_48h_nm, limit, lower_is_better

## Knowledge Gaps
- **14 isolated node(s):** `RFC-3966`, `RFC-4627`, `RFC-5322`, `RFC-5646`, `RFC-6711` (+9 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 2993 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **31 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Flavor` connect `Community 17` to `Community 0`, `Community 1`, `Community 2`, `Community 3`, `Community 4`, `Community 6`, `Community 7`, `Community 8`, `Community 9`, `Community 11`, `Community 16`, `Community 19`, `Community 21`, `Community 149`, `Community 24`, `Community 152`, `Community 160`, `Community 161`, `Community 33`, `Community 34`, `Community 36`, `Community 37`, `Community 166`, `Community 167`, `Community 41`, `Community 169`, `Community 43`, `Community 172`, `Community 49`, `Community 178`, `Community 51`, `Community 53`, `Community 62`, `Community 63`, `Community 64`, `Community 67`, `Community 68`, `Community 70`, `Community 198`, `Community 75`, `Community 77`, `Community 78`, `Community 80`, `Community 87`, `Community 90`, `Community 218`, `Community 92`, `Community 93`, `Community 94`, `Community 96`, `Community 97`, `Community 98`, `Community 101`, `Community 104`, `Community 105`, `Community 106`, `Community 238`, `Community 239`, `Community 112`, `Community 113`, `Community 114`, `Community 116`, `Community 120`, `Community 122`, `Community 125`, `Community 255`?**
  _High betweenness centrality (0.043) - this node is a cross-community bridge._
- **Are the 259 inferred relationships involving `Flavor` (e.g. with `DemoState` and `drift()`) actually correct?**
  _`Flavor` has 259 INFERRED edges - model-reasoned connections that need verification._
- **What connects `RFC-3966`, `RFC-4627`, `RFC-5322` to the rest of the system?**
  _14 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.02532714225411566 - nodes in this community are weakly interconnected._
- **Why does `Track` connect `Community 2` to `Community 0`, `Community 1`, `Community 255`, `Community 4`, `Community 131`, `Community 6`, `Community 8`, `Community 9`, `Community 138`, `Community 11`, `Community 14`, `Community 16`, `Community 17`, `Community 19`, `Community 148`, `Community 149`, `Community 25`, `Community 34`, `Community 37`, `Community 39`, `Community 167`, `Community 40`, `Community 43`, `Community 46`, `Community 49`, `Community 50`, `Community 51`, `Community 181`, `Community 53`, `Community 62`, `Community 63`, `Community 66`, `Community 68`, `Community 69`, `Community 70`, `Community 72`, `Community 201`, `Community 75`, `Community 86`, `Community 87`, `Community 90`, `Community 91`, `Community 93`, `Community 94`, `Community 97`, `Community 101`, `Community 105`, `Community 106`, `Community 113`, `Community 114`, `Community 116`, `Community 118`, `Community 122`, `Community 127`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Are the 151 inferred relationships involving `Track` (e.g. with `save_cycle_inputs()` and `StormState`) actually correct?**
  _`Track` has 151 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.025744735490498202 - nodes in this community are weakly interconnected._