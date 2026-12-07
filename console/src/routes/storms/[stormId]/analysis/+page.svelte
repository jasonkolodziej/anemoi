<script lang="ts">
  /**
   * Model internals for one cycle, for signed-in users: every ensemble
   * member, the weight fusion gave each model at each lead, the environment
   * vector the cycle computed, the gridded fields the models read, and GOES
   * imagery around the fix. Nothing here is computed for the page; each is
   * an output the cycle already produced (see `api.schemas.CycleAnalysis`).
   */
  import { page } from "$app/state";
  import { goto } from "$app/navigation";
  import {
    getCycle,
    getCycleAnalysis,
    getCycleFields,
    getCycleSatellite,
    getStorm,
  } from "#lib/api/endpoints.ts";
  import { ApiError } from "#lib/api/client.ts";
  import type {
    CycleAnalysis,
    CycleFields,
    CycleResult,
    FieldGridOut,
    SatelliteImage,
    StormDetail,
  } from "#lib/api/types.ts";
  import { errorDetail } from "#lib/notify.ts";
  import { Badge } from "#lib/components/ui/badge/index.ts";
  import { Card, CardContent, CardHeader, CardTitle } from "#lib/components/ui/card/index.ts";
  import AnalysisMap from "#lib/components/anemoi/AnalysisMap.svelte";
  import FusionWeightsChart from "#lib/components/anemoi/FusionWeightsChart.svelte";
  import {
    fieldRaster,
    irGradient,
    satelliteRaster,
    sequentialGradient,
    type Raster,
  } from "#lib/rasters.ts";
  import { unwrapLon } from "#lib/geo.ts";
  import { formatUtc, SAFFIR_SIMPSON, saffirSimpson } from "#lib/utils.ts";

  const stormId = $derived(page.params.stormId!);
  const requestedCycle = $derived(page.url.searchParams.get("cycle"));

  let storm = $state<StormDetail | null>(null);
  let cycle = $state<CycleResult | null>(null);
  let analysis = $state<CycleAnalysis | null>(null);
  let error = $state<string | null>(null);

  let fields = $state<CycleFields | null>(null);
  let fieldsError = $state<string | null>(null);
  let satellite = $state<Record<string, SatelliteImage>>({});
  let satelliteError = $state<string | null>(null);
  let satelliteLoading = $state(false);

  /** `none`, a field name, or `sat:ir` / `sat:wv`. */
  let overlayChoice = $state("none");
  let showMembers = $state(true);

  const label = $derived(
    requestedCycle ?? (storm && storm.cycles.length > 0 ? [...storm.cycles].sort().at(-1)! : null),
  );

  // Storm first (for its cycles), then the cycle and its analysis.
  $effect(() => {
    const id = stormId;
    storm = null;
    error = null;
    getStorm(id).then(
      (s) => (storm = s),
      (e) => (error = errorDetail(e)),
    );
  });

  $effect(() => {
    const id = stormId;
    const l = label;
    cycle = null;
    analysis = null;
    fields = null;
    fieldsError = null;
    satellite = {};
    satelliteError = null;
    if (!l) return;
    Promise.all([getCycle(id, l), getCycleAnalysis(id, l)]).then(
      ([c, a]) => {
        cycle = c;
        analysis = a;
      },
      (e) => {
        error =
          e instanceof ApiError && e.status === 404
            ? `No analysis for ${l}: ${e.message}`
            : errorDetail(e);
      },
    );
  });

  // Fields and imagery load only when asked for: the fields are ~100 kB,
  // and the first read of an image fetches it from NOAA.
  $effect(() => {
    const choice = overlayChoice;
    const id = stormId;
    const l = label;
    if (!l || !analysis) return;
    if (choice !== "none" && !choice.startsWith("sat:") && fields === null && analysis.has_fields) {
      getCycleFields(id, l).then(
        (f) => (fields = f),
        (e) => (fieldsError = errorDetail(e)),
      );
    }
    if (choice.startsWith("sat:")) {
      const channel = choice.slice(4) as "ir" | "wv";
      if (!satellite[channel]) {
        satelliteLoading = true;
        satelliteError = null;
        getCycleSatellite(id, l, channel).then(
          (img) => (satellite = { ...satellite, [channel]: img }),
          (e) => (satelliteError = errorDetail(e)),
        ).finally(() => (satelliteLoading = false));
      }
    }
  });

  const MS_TO_KT = 1.943844;

  /** The stored fields plus three the models' features are built from:
   * wind speed at 850 and 200 hPa and the 200-850 hPa vertical shear. */
  const allFields = $derived.by((): FieldGridOut[] => {
    if (!fields) return [];
    const by = Object.fromEntries(fields.fields.map((f) => [f.name, f]));
    const derived = (name: string, units: string, fn: (i: number, j: number) => number | null) => {
      const values = fields!.lats.map((_, i) => fields!.lons.map((__, j) => fn(i, j)));
      const flat = values.flat().filter((v): v is number => v !== null);
      const min = Math.min(...flat);
      const max = Math.max(...flat);
      return { name, units, values, min, max, constant: min === max };
    };
    const speed = (u: FieldGridOut, v: FieldGridOut) => (i: number, j: number) => {
      const a = u.values[i][j];
      const b = v.values[i][j];
      return a === null || b === null ? null : Math.hypot(a, b) * MS_TO_KT;
    };
    const extra: FieldGridOut[] = [];
    if (by.u850 && by.v850) extra.push(derived("wind850", "kt", speed(by.u850, by.v850)));
    if (by.u200 && by.v200) extra.push(derived("wind200", "kt", speed(by.u200, by.v200)));
    if (by.u850 && by.v850 && by.u200 && by.v200) {
      extra.push(
        derived("shear", "kt", (i, j) => {
          const vals = [by.u200, by.v200, by.u850, by.v850].map((f) => f.values[i][j]);
          if (vals.some((v) => v === null)) return null;
          const [u2, v2, u8, v8] = vals as number[];
          return Math.hypot(u2 - u8, v2 - v8) * MS_TO_KT;
        }),
      );
    }
    return [...extra, ...fields.fields];
  });

  const FIELD_LABELS: Record<string, string> = {
    shear: "Vertical wind shear, 200-850 hPa",
    wind850: "Wind speed, 850 hPa",
    wind200: "Wind speed, 200 hPa",
    mslp: "Sea-level pressure",
    z500: "500 hPa height",
    u850: "Zonal wind, 850 hPa",
    v850: "Meridional wind, 850 hPa",
    u200: "Zonal wind, 200 hPa",
    v200: "Meridional wind, 200 hPa",
    rh700: "Relative humidity, 700 hPa",
    t700: "Temperature, 700 hPa",
    sst: "Sea surface temperature",
    ohc: "Ocean heat content",
  };
  const fieldLabel = (name: string) => FIELD_LABELS[name] ?? name;

  const refLon = $derived(storm?.history.at(-1)?.lon ?? 0);

  const selectedField = $derived(
    overlayChoice.startsWith("sat:") || overlayChoice === "none"
      ? null
      : (allFields.find((f) => f.name === overlayChoice) ?? null),
  );
  const selectedImage = $derived(
    overlayChoice.startsWith("sat:") ? (satellite[overlayChoice.slice(4)] ?? null) : null,
  );

  const overlay = $derived.by((): Raster | null => {
    if (selectedField && fields) {
      const centre = fields.lons[Math.floor(fields.lons.length / 2)];
      return fieldRaster(fields, selectedField, unwrapLon(centre, refLon) - centre);
    }
    if (selectedImage) {
      return satelliteRaster(selectedImage, unwrapLon(selectedImage.center_lon, refLon) - selectedImage.center_lon);
    }
    return null;
  });

  const ENV_LABELS: Record<string, [string, string]> = {
    shear_magnitude_kt: ["Deep-layer shear", "kt"],
    shear_direction_deg: ["Shear direction", "°"],
    steering_u_kt: ["Steering flow, east", "kt"],
    steering_v_kt: ["Steering flow, north", "kt"],
    sst_c: ["Sea surface temperature", "°C"],
    ohc_kj_cm2: ["Ocean heat content", "kJ/cm²"],
    rh700_pct: ["Mid-level humidity (700 hPa)", "%"],
    vorticity850_1e5s: ["Low-level vorticity (850 hPa)", "10⁻⁵ s⁻¹"],
    potential_intensity_kt: ["Potential intensity", "kt"],
    ivt_kg_ms: ["Integrated vapour transport", "kg m⁻¹ s⁻¹"],
    rh700_inner_core_pct: ["Inner-core humidity (700 hPa)", "%"],
  };

  // Placeholder inputs the live GFS path can't measure (`data.real_gridded`).
  const PLACEHOLDER_FEATURES = new Set(["sst_c", "ohc_kj_cm2"]);

  const FUSION_NOTE: Record<string, string> = {
    learned:
      "Learned fusion (ConsensusFusion) weighted each lead separately from the synoptic context.",
    inverse_error:
      "Fewer than five models ran, so fusion fell back to weighting each by its validation error: one weight for every lead.",
    demo: "Demo weights: this storm is synthetic.",
  };

  function selectCycle(next: string) {
    const url = new URL(page.url.href);
    url.searchParams.set("cycle", next);
    goto(url, { replace: true, reset: false });
  }

  const memberPeaks = $derived(
    analysis ? analysis.members.map((m) => Math.max(...m.track.map((p) => p.wind_kt))) : [],
  );
</script>

<svelte:head>
  <title>{stormId} analysis · Anemoi</title>
</svelte:head>

<div class="mx-auto flex max-w-6xl flex-col gap-4 p-4">
  <div class="flex flex-wrap items-end justify-between gap-3">
    <div>
      <a href={`/storms/${stormId}`} class="text-xs text-text-faint hover:text-text">&larr; {storm?.name ?? stormId} forecast</a>
      <h1 class="text-xl font-semibold">Model analysis</h1>
      <p class="text-sm text-text-muted">
        What the models produced for one cycle, beyond the published products. Signed-in users only.
      </p>
    </div>
    {#if storm && storm.cycles.length > 0}
      <label class="flex items-center gap-2 text-sm">
        <span class="text-text-muted">Cycle</span>
        <select
          class="rounded-md border border-border bg-bg px-2 py-1 font-data text-sm"
          value={label}
          onchange={(e) => selectCycle((e.currentTarget as HTMLSelectElement).value)}
        >
          {#each [...storm.cycles].sort().reverse() as c (c)}
            <option value={c}>{c}</option>
          {/each}
        </select>
      </label>
    {/if}
  </div>

  {#if error}
    <p class="rounded-md border border-status-degraded/40 p-3 text-sm text-status-degraded">{error}</p>
  {:else if storm && storm.cycles.length === 0}
    <p class="text-sm text-text-faint">No cycle has been run for this storm yet.</p>
  {:else if !analysis || !cycle || !storm}
    <p class="text-sm text-text-faint">Loading…</p>
  {:else}
    <Card>
      <CardHeader>
        <CardTitle>Ensemble members</CardTitle>
        <Badge variant="outline">
          {analysis.members.length} members ·
          {analysis.ensemble_basis === "diffusion" ? "Skiron (diffusion)" : "climatological fallback"}
        </Badge>
      </CardHeader>
      <CardContent>
        <div class="mb-3 flex flex-wrap items-center gap-4 text-sm">
          <label class="flex items-center gap-2">
            <input type="checkbox" bind:checked={showMembers} />
            <span class="text-text-muted">Members</span>
          </label>
          <label class="flex items-center gap-2">
            <span class="text-text-muted">Overlay</span>
            <select bind:value={overlayChoice} class="rounded-md border border-border bg-bg px-2 py-1 text-sm">
              <option value="none">None</option>
              <optgroup label="Model input fields">
                {#if analysis.has_fields}
                  {#each fields ? allFields : [{ name: "shear" }, { name: "mslp" }, { name: "z500" }, { name: "rh700" }] as f (f.name)}
                    <option value={f.name}>{fieldLabel(f.name)}</option>
                  {/each}
                {:else}
                  <option disabled>None recorded for this cycle</option>
                {/if}
              </optgroup>
              <optgroup label="GOES imagery (not a model input)">
                <option value="sat:ir">Infrared, 11.2 µm</option>
                <option value="sat:wv">Water vapour, 6.9 µm</option>
              </optgroup>
            </select>
          </label>
        </div>

        <AnalysisMap
          history={storm.history}
          fusedTrack={cycle.products.deterministic_track}
          members={analysis.members}
          {showMembers}
          {overlay}
          fitKey={analysis.cycle}
        />

        <div class="mt-3 grid gap-3 text-xs text-text-muted sm:grid-cols-2">
          <div>
            <p class="mb-1">Member colour: its peak intensity.</p>
            <div class="flex flex-wrap gap-2">
              {#each [...SAFFIR_SIMPSON].sort((a, b) => a.min - b.min) as cat (cat.label)}
                {@const n = memberPeaks.filter((p) => saffirSimpson(p).label === cat.label).length}
                <span class="flex items-center gap-1">
                  <span class="h-0.5 w-3" style={`background:${cat.color}`}></span>{cat.label}
                  <span class="font-data text-text-faint">{n}</span>
                </span>
              {/each}
            </div>
          </div>
          <div>
            {#if selectedField}
              <p class="mb-1">
                {fieldLabel(selectedField.name)} ({selectedField.units}),
                {fields?.source ? `${fields.source.split("/").at(-1)}, ` : ""}f{String(fields?.nwp_lead_hours ?? 0).padStart(3, "0")}
              </p>
              {#if selectedField.constant}
                <p class="text-status-degraded">
                  A fixed placeholder ({selectedField.min} {selectedField.units}), not a measurement:
                  GFS doesn't carry it.
                </p>
              {:else}
                <div class="h-2 rounded-sm" style={`background:${sequentialGradient()}`}></div>
                <div class="mt-0.5 flex justify-between font-data">
                  <span>{selectedField.min.toFixed(1)}</span><span>{selectedField.max.toFixed(1)}</span>
                </div>
              {/if}
            {:else if overlayChoice.startsWith("sat:")}
              {#if satelliteLoading}
                <p>Fetching the scan from NOAA's archive…</p>
              {:else if satelliteError}
                <p class="text-status-degraded">{satelliteError}</p>
              {:else if selectedImage}
                <p class="mb-1">
                  {selectedImage.satellite.replace("G", "GOES-")} band {selectedImage.band}
                  ({selectedImage.wavelength_um} µm), scan {formatUtc(selectedImage.scan_start)}.
                  Brightness temperature, K. No model reads GOES yet.
                </p>
                <div class="h-2 rounded-sm" style={`background:${irGradient(selectedImage.min_k, selectedImage.max_k)}`}></div>
                <div class="mt-0.5 flex justify-between font-data">
                  <span>{selectedImage.max_k.toFixed(0)} K</span><span>{selectedImage.min_k.toFixed(0)} K</span>
                </div>
              {/if}
            {:else if fieldsError}
              <p class="text-status-degraded">{fieldsError}</p>
            {/if}
          </div>
        </div>
      </CardContent>
    </Card>

    <div class="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Fusion weight by lead</CardTitle>
          <Badge variant="outline">{analysis.fusion}</Badge>
        </CardHeader>
        <CardContent>
          {#if Object.keys(analysis.fusion_weights_by_lead).length > 0}
            <FusionWeightsChart leadHours={analysis.lead_hours} weights={analysis.fusion_weights_by_lead} />
            <p class="mt-2 text-xs text-text-faint">{FUSION_NOTE[analysis.fusion] ?? ""}</p>
          {:else}
            <p class="text-sm text-text-faint">
              No model ran for this cycle (synthetic fallback), so there were no weights to record.
            </p>
          {/if}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Environment</CardTitle>
        </CardHeader>
        <CardContent>
          {#if analysis.env_features.length > 0}
            <table class="w-full text-sm">
              <tbody>
                {#each analysis.env_features as f (f.name)}
                  {@const [name, units] = ENV_LABELS[f.name] ?? [f.name, ""]}
                  <tr class="border-b border-border/50 last:border-0">
                    <td class="py-1.5 text-text-muted">
                      {name}
                      {#if PLACEHOLDER_FEATURES.has(f.name)}
                        <span class="ml-1 text-[10px] text-status-degraded uppercase">placeholder</span>
                      {/if}
                    </td>
                    <td class="py-1.5 text-right font-data">{f.value.toFixed(1)} <span class="text-text-faint">{units}</span></td>
                  </tr>
                {/each}
              </tbody>
            </table>
            <p class="mt-2 text-xs text-text-faint">
              Computed once per cycle from the gridded fields; the same vector drift monitoring samples.
            </p>
          {:else}
            <p class="text-sm text-text-faint">No gridded fields were available for this cycle.</p>
          {/if}
        </CardContent>
      </Card>
    </div>
  {/if}
</div>
