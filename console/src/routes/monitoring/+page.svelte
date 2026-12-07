<script lang="ts">
  import { onMount } from "svelte";
  import {
    getDriftAll,
    getSkew,
    getCalibration,
    getEnsembleCalibration,
  } from "#lib/api/endpoints.ts";
  import { errorDetail, notifyError } from "#lib/notify.ts";
  import type {
    DriftReportOut,
    SkewReportOut,
    LeadCalibrationOut,
    LeadEnsembleCalibrationOut,
  } from "#lib/api/types.ts";
  import SpreadSkillChart from "#lib/components/anemoi/SpreadSkillChart.svelte";
  import RankHistograms from "#lib/components/anemoi/RankHistograms.svelte";
  import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
  } from "#lib/components/ui/card/index.ts";
  import { Badge } from "#lib/components/ui/badge/index.ts";
  import { colorFor } from "#lib/branding.ts";
  import { AnnotationLine, Area, AreaChart, BarChart } from "layerchart";
  import * as Chart from "#lib/components/ui/chart/index.ts";
  import type { ChartConfig } from "#lib/components/ui/chart/index.ts";

  let drift = $state<DriftReportOut[] | null>(null);
  let skew = $state<SkewReportOut | null>(null);
  let calibration = $state<LeadCalibrationOut[] | null>(null);
  let ensembleCalibration = $state<LeadEnsembleCalibrationOut[] | null>(null);
  let error = $state<string | null>(null);

  async function load() {
    error = null;
    try {
      // Loaded on its own: an API from before it existed (the console and
      // the API deploy separately) leaves this chart empty, not the page.
      getEnsembleCalibration().then(
        (rows) => (ensembleCalibration = rows),
        () => (ensembleCalibration = []),
      );
      [drift, skew, calibration] = await Promise.all([
        getDriftAll(),
        getSkew(),
        getCalibration(),
      ]);
    } catch (e) {
      error = errorDetail(e);
      notifyError("Could not load monitoring", e, load);
    }
  }

  onMount(load);

  // Real per-feature drift is already computed server-side
  // (`FeatureDriftOut.standardized_shift`) -- it was only ever rendered
  // as a scrolling list of numbers, and only for the alerting subset.
  // This charts every feature the model tracks, not just the drifted
  // ones, so "how close is this to alerting" is visible before it
  // alerts. There is no historical snapshot to chart a trend *over
  // time* against (`DriftReportOut` is a live snapshot, not a series --
  // see `cycle_store.save_drift_live`), so this deliberately stays a
  // per-feature magnitude chart rather than fabricating a time axis
  // with only one real point on it.
  const shiftConfig: ChartConfig = {
    shift: { label: "standardized shift (σ)", color: "var(--color-fusion)" },
  };

  // Real per-(lead, product) served-cone/intensity-band containment
  // (#166's live-monitoring follow-up) -- pivoted from the API's flat
  // {lead_hours, quantity, containment_rate} rows into one row per real
  // lead hour with both series, so a single chart can share one x-axis.
  // The API's `containment_rate` is `null` only when zero real samples
  // have resolved for that lead yet (see
  // monitoring.calibration_audit.MIN_CASES) -- below that sample floor
  // it's still a real numeric rate (with `verdict: "not enough data"`),
  // which this pivot passes through as-is, never coerced to 0 (which
  // would read as "always misses").
  const calibrationByLead = $derived.by(() => {
    if (!calibration) return [];
    const rows = new Map<
      number,
      { lead_hours: number; cone: number | null; intensity: number | null }
    >();
    for (const entry of calibration) {
      const row = rows.get(entry.lead_hours) ?? {
        lead_hours: entry.lead_hours,
        cone: null,
        intensity: null,
      };
      row[entry.quantity] = entry.containment_rate;
      rows.set(entry.lead_hours, row);
    }
    return [...rows.values()].sort((a, b) => a.lead_hours - b.lead_hours);
  });
  const coneNominal = $derived(
    calibration?.find((c) => c.quantity === "cone")?.nominal_rate ?? null,
  );
  const intensityNominal = $derived(
    calibration?.find((c) => c.quantity === "intensity")?.nominal_rate ?? null,
  );
  const hasCalibrationData = $derived(
    calibration !== null &&
      calibration.some((c) => c.containment_rate !== null),
  );

  const calibrationConfig: ChartConfig = {
    cone: { label: "cone containment", color: "var(--color-fusion)" },
    intensity: {
      label: "intensity band containment",
      color: "var(--color-action)",
    },
  };

  // The first lead sits exactly on the axis origin, so its centred tick
  // label ("12h") ran underneath the y-axis's own "0%". Chart padding
  // can't separate them -- it moves the plot and the y labels together --
  // so the domain itself carries a small pad, derived from the real lead
  // range rather than a magic constant.
  const calibrationXDomain = $derived.by(() => {
    if (calibrationByLead.length === 0) return undefined;
    const leads = calibrationByLead.map((d) => d.lead_hours);
    const lo = Math.min(...leads);
    const hi = Math.max(...leads);
    const pad = Math.max((hi - lo) * 0.04, 1);
    return [lo - pad, hi + pad] as [number, number];
  });
</script>

<div class="mx-auto max-w-5xl px-6 py-8">
  <header class="mb-6">
    <h1 class="font-display text-2xl font-semibold text-text">Monitoring</h1>
    <p class="mt-1 text-sm text-text-muted">
      Train/serve drift and the ERA5T-vs-operational skew audit (§4.6.3).
    </p>
  </header>

  {#if error}
    <p class="text-sm text-text-faint">Monitoring isn't available right now.</p>
  {:else}
    {#if skew}
      <Card class="mb-6">
        <CardHeader>
          <CardTitle>Skew audit — {skew.lead_hours}h lead</CardTitle>
          <Badge variant={skew.alert ? "default" : "outline"}
            >{skew.alert ? "alert" : "nominal"}</Badge
          >
        </CardHeader>
        <CardContent class="grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div>
            <p class="text-text-faint">mean track delta</p>
            <p class="font-data mt-1 text-text">
              {skew.mean_track_delta_nm.toFixed(1)} nm
            </p>
          </div>
          <div>
            <p class="text-text-faint">mean |intensity delta|</p>
            <p class="font-data mt-1 text-text">
              {skew.mean_abs_intensity_delta_kt.toFixed(1)} kt
            </p>
          </div>
          <div>
            <p class="text-text-faint">samples</p>
            <p class="font-data mt-1 text-text">{skew.n}</p>
          </div>
          {#each skew.reasons as reason (reason)}
            <p class="text-text-muted sm:col-span-3">{reason}</p>
          {/each}
        </CardContent>
      </Card>
    {/if}

    <Card class="mb-6">
      <CardHeader>
        <CardTitle>Calibration — served product containment by lead</CardTitle>
      </CardHeader>
      <CardContent>
        {#if calibration === null}
          <p class="text-sm text-text-faint">Loading calibration…</p>
        {:else if !hasCalibrationData}
          <p class="text-xs text-text-faint">
            No real cycles have been audited yet -- a served cycle's calibration
            is only known once its storm's real subsequent track confirms or
            contradicts it.
          </p>
        {:else}
          <Chart.Container config={calibrationConfig} class="h-60 w-full">
            <AreaChart
              data={calibrationByLead}
              x="lead_hours"
              yDomain={[0, 1]}
              xDomain={calibrationXDomain}
              seriesLayout="overlap"
              padding={{ left: 56, right: 20, top: 8, bottom: 32 }}
              series={[
                {
                  key: "cone",
                  value: (d: (typeof calibrationByLead)[number]) => d.cone,
                  color: "var(--color-fusion)",
                  props: {
                    fillOpacity: 0,
                    line: { class: "stroke-2" },
                    defined: (d: (typeof calibrationByLead)[number]) =>
                      d.cone !== null,
                  },
                },
                {
                  key: "intensity",
                  value: (d: (typeof calibrationByLead)[number]) => d.intensity,
                  color: "var(--color-action)",
                  props: {
                    fillOpacity: 0,
                    line: { class: "stroke-2" },
                    defined: (d: (typeof calibrationByLead)[number]) =>
                      d.intensity !== null,
                  },
                },
              ]}
              props={{
                xAxis: {
                  format: (v: number) => `${v}h`,
                  ticks: calibrationByLead.map((d) => d.lead_hours),
                },
                yAxis: { format: (v: number) => `${Math.round(v * 100)}%` },
              }}
            >
              {#snippet marks({ context }: { context: any })}
                {#each context.series.visibleSeries as s (s.key)}
                  <Area seriesKey={s.key} {...s.props} />
                {/each}
                {#if coneNominal !== null}
                  <AnnotationLine
                    y={coneNominal}
                    label={`cone nominal ${Math.round(coneNominal * 100)}%`}
                    class="stroke-fusion/40"
                    props={{
                      line: { "stroke-dasharray": "2 6" },
                      label: { class: "fill-text-faint text-[9px]" },
                    }}
                  />
                {/if}
                {#if intensityNominal !== null}
                  <AnnotationLine
                    y={intensityNominal}
                    label={`intensity nominal ${Math.round(intensityNominal * 100)}%`}
                    class="stroke-action/40"
                    props={{
                      line: { "stroke-dasharray": "2 6" },
                      label: { class: "fill-text-faint text-[9px]" },
                    }}
                  />
                {/if}
              {/snippet}
              {#snippet tooltip()}
                <Chart.Tooltip
                  labelKey="lead_hours"
                  labelFormatter={(v: number) => `+${v}h`}
                />
              {/snippet}
            </AreaChart>
          </Chart.Container>
          <p class="mt-1 text-[11px] text-text-faint">
            Real fraction of served cycles whose cone / intensity band actually
            contained the truth, once known -- dashed lines are each product's
            own nominal rate.
          </p>
        {/if}
      </CardContent>
    </Card>

    <Card class="mb-6">
      <CardHeader>
        <CardTitle>Ensemble calibration — spread-skill and rank histograms</CardTitle>
      </CardHeader>
      <CardContent>
        {#if ensembleCalibration === null}
          <p class="text-sm text-text-faint">Loading ensemble calibration…</p>
        {:else if ensembleCalibration.length === 0}
          <p class="text-xs text-text-faint">
            Nothing yet: these need a cycle's raw ensemble members, which are
            kept for cycles run since the analysis view shipped, and that
            cycle's leads to have verified against the storm's track.
          </p>
        {:else}
          <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div>
              <h3 class="mb-1 text-sm font-medium">Spread / RMSE by lead</h3>
              <SpreadSkillChart rows={ensembleCalibration} />
              <p class="mt-1 text-[11px] text-text-faint">
                Members' spread against the ensemble mean's error. Near 1 (the
                shaded 0.8–1.25 band) is consistent with calibration; below it
                the ensemble is more confident than its errors justify.
              </p>
            </div>
            <div>
              <h3 class="mb-1 text-sm font-medium">Intensity rank histograms</h3>
              <RankHistograms rows={ensembleCalibration} />
              <p class="mt-1 text-[11px] text-text-faint">
                Where the observed intensity fell among the members. Flat (the
                dashed line) is consistent with calibration; a U is consistent
                with an over-confident ensemble, but bias and observation error
                make one too (Hamill 2001), so read it beside the ratio.
              </p>
            </div>
          </div>
        {/if}
      </CardContent>
    </Card>

    {#if drift === null}
      <p class="text-sm text-text-faint">Loading drift reports…</p>
    {:else}
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {#each drift as report (report.model)}
          <Card>
            <CardHeader>
              <CardTitle>
                <span class="flex items-center gap-2">
                  <span
                    class="h-2 w-2 rounded-full"
                    style={`background: ${colorFor(report.model)}`}
                  ></span>
                  {report.model}
                </span>
              </CardTitle>
              <Badge variant={report.alert ? "default" : "outline"}
                >{report.alert ? "drifted" : "stable"}</Badge
              >
            </CardHeader>
            <CardContent>
              <p class="text-xs text-text-muted">{report.summary}</p>
              {#if report.features.length > 0}
                <Chart.Container
                  config={shiftConfig}
                  class="mt-3 w-full"
                  style={`height:${Math.max(140, report.features.length * 26)}px`}
                >
                  <!-- 84px reserved for the y-axis left the longest real
                       feature names clipped against the card edge
                       ("shear_magnitude_kt" rendered as "ar_magnitude_kt",
                       "potential_intensity_kt" as "ntial_intensity_kt").
                       Sized against the longest name the drift monitor
                       actually reports, and the other three sides give the
                       bars and tick labels room off the card border. -->
                  <BarChart
                    data={report.features}
                    orientation="horizontal"
                    y="name"
                    padding={{ left: 152, right: 16, top: 4, bottom: 24 }}
                    c={(f: (typeof report.features)[number]) =>
                      f.drifted ? "drifted" : "stable"}
                    cDomain={["stable", "drifted"]}
                    cRange={[
                      "var(--color-fusion)",
                      "var(--color-status-degraded)",
                    ]}
                    series={[
                      {
                        key: "shift",
                        value: (f: (typeof report.features)[number]) =>
                          f.standardized_shift,
                      },
                    ]}
                  >
                    {#snippet tooltip()}
                      <Chart.Tooltip labelKey="name" />
                    {/snippet}
                  </BarChart>
                </Chart.Container>
              {/if}
            </CardContent>
          </Card>
        {/each}
      </div>
    {/if}
  {/if}
</div>
