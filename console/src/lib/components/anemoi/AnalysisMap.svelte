<script lang="ts">
  /**
   * The signed-in analysis map: every ensemble member's track under the
   * fused forecast, with one optional overlay underneath -- a gridded field
   * the models read, or GOES imagery around the fix. Same basemap and
   * colour tokens as ConeMap; the public storm page's map stays as it is.
   */
  import "svelte-maplibre-gl/vite";
  import { onMount } from "svelte";
  import type { Map as MaplibreMap, ExpressionSpecification } from "maplibre-gl";
  import {
    MapLibre,
    GeoJSONSource,
    LineLayer,
    CircleLayer,
    ImageSource,
    RasterLayer,
    AttributionControl,
  } from "svelte-maplibre-gl";
  import type { EnsembleMemberOut, FixOut, TrackPointOut } from "#lib/api/types.ts";
  import type { Raster } from "#lib/rasters.ts";
  import { unwrapLon } from "#lib/geo.ts";
  import { SAFFIR_SIMPSON } from "#lib/utils.ts";

  interface Props {
    history: FixOut[];
    fusedTrack: TrackPointOut[];
    members: EnsembleMemberOut[];
    showMembers?: boolean;
    /** Drawn under the tracks; `null` for none. */
    overlay?: Raster | null;
    overlayOpacity?: number;
    /** Changes when the cycle shown changes, to re-fit the view. */
    fitKey?: string | null;
  }
  let {
    history,
    fusedTrack,
    members,
    showMembers = true,
    overlay = null,
    overlayOpacity = 0.75,
    fitKey = null,
  }: Props = $props();

  const DARK_STYLE = "https://tiles.openfreemap.org/styles/dark";

  let map = $state<MaplibreMap | undefined>();
  let fusionColor = $state("#f8fafc");
  let faint = $state("#64748b");

  function resolveColor(varName: string): string {
    const el = document.createElement("span");
    el.style.color = `var(${varName})`;
    document.body.appendChild(el);
    const rgb = getComputedStyle(el).color;
    el.remove();
    return rgb;
  }

  onMount(() => {
    fusionColor = resolveColor("--color-fusion");
    faint = resolveColor("--color-text-faint");
  });

  const refLon = $derived(
    history.length > 0 ? history[history.length - 1].lon : (fusedTrack[0]?.lon ?? 0),
  );
  const u = (lon: number) => unwrapLon(lon, refLon);

  const peakColorExpr: ExpressionSpecification = (() => {
    const ascending = [...SAFFIR_SIMPSON].sort((a, b) => a.min - b.min);
    const expr: unknown[] = ["step", ["get", "peak_kt"], ascending[0].color];
    for (let i = 1; i < ascending.length; i++) expr.push(ascending[i].min, ascending[i].color);
    return expr as ExpressionSpecification;
  })();

  // Each member starts at the current fix, like the fused track does.
  const start = $derived(history.length > 0 ? history[history.length - 1] : null);

  const memberLines = $derived({
    type: "FeatureCollection" as const,
    features: members.map((m) => ({
      type: "Feature" as const,
      properties: {
        member_id: m.member_id,
        peak_kt: Math.max(...m.track.map((p) => p.wind_kt)),
      },
      geometry: {
        type: "LineString" as const,
        coordinates: [
          ...(start ? [[u(start.lon), start.lat]] : []),
          ...m.track.map((p) => [u(p.lon), p.lat]),
        ],
      },
    })),
  });

  const historyLine = $derived({
    type: "Feature" as const,
    properties: {},
    geometry: {
      type: "LineString" as const,
      coordinates: history.map((f) => [u(f.lon), f.lat]),
    },
  });

  const fusedLine = $derived({
    type: "Feature" as const,
    properties: {},
    geometry: {
      type: "LineString" as const,
      coordinates: [
        ...(start ? [[u(start.lon), start.lat]] : []),
        ...fusedTrack.map((p) => [u(p.lon), p.lat]),
      ],
    },
  });

  const fusedPoints = $derived({
    type: "FeatureCollection" as const,
    features: fusedTrack.map((p) => ({
      type: "Feature" as const,
      properties: {},
      geometry: { type: "Point" as const, coordinates: [u(p.lon), p.lat] },
    })),
  });

  // Fit once per cycle, to everything drawn -- not on every poll.
  let fittedFor: string | null = null;
  $effect(() => {
    if (!map || fitKey === fittedFor) return;
    const coords: number[][] = [
      ...memberLines.features.flatMap((f) => f.geometry.coordinates),
      ...fusedLine.geometry.coordinates,
      ...(start ? [[u(start.lon), start.lat]] : []),
    ];
    if (coords.length === 0) return;
    const lons = coords.map((c) => c[0]);
    const lats = coords.map((c) => c[1]);
    map.fitBounds(
      [
        [Math.min(...lons), Math.min(...lats)],
        [Math.max(...lons), Math.max(...lats)],
      ],
      { padding: 40, duration: 0, maxZoom: 6 },
    );
    fittedFor = fitKey;
  });
</script>

<MapLibre
  bind:map
  class="h-[460px] w-full rounded-md border border-border"
  style={DARK_STYLE}
  attributionControl={false}
  dragPan={{ maxSpeed: 0 }}
>
  <AttributionControl compact position="top-right" />

  {#if overlay}
    {#key overlay.url}
      <ImageSource url={overlay.url} coordinates={overlay.coordinates}>
        <RasterLayer
          paint={{ "raster-opacity": overlayOpacity, "raster-resampling": "nearest", "raster-fade-duration": 0 }}
        />
      </ImageSource>
    {/key}
  {/if}

  <GeoJSONSource data={memberLines}>
    <LineLayer
      layout={{ visibility: showMembers ? "visible" : "none", "line-cap": "round" }}
      paint={{ "line-color": peakColorExpr, "line-width": 1, "line-opacity": 0.55 }}
    />
  </GeoJSONSource>

  <GeoJSONSource data={historyLine}>
    <LineLayer paint={{ "line-color": faint, "line-width": 2, "line-dasharray": [2, 2] }} />
  </GeoJSONSource>

  <GeoJSONSource data={fusedLine}>
    <LineLayer paint={{ "line-color": fusionColor, "line-width": 2.5 }} />
  </GeoJSONSource>
  <GeoJSONSource data={fusedPoints}>
    <CircleLayer paint={{ "circle-radius": 3, "circle-color": fusionColor }} />
  </GeoJSONSource>
</MapLibre>
