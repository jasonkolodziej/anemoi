<script lang="ts">
  import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
  } from "#lib/components/ui/card/index.ts";
  import { Badge } from "#lib/components/ui/badge/index.ts";
  import { formatLatLon, formatUtc } from "#lib/utils.ts";
  import type { StormSummary } from "#lib/api/types.ts";

  interface Props {
    storm: StormSummary;
  }
  let { storm }: Props = $props();

  const qualityLabel: Record<string, string> = {
    working: "working fix",
    final: "final (archive)",
    emulated: "emulated",
    estimated: "extrapolated",
  };
  // An ended storm of a season HURDAT2 doesn't cover yet: NHC's working
  // best track, kept from the archive, not a live fix.
  const label = $derived(
    storm.track_source === "season_archive"
      ? "working (archived)"
      : (qualityLabel[storm.latest_fix.quality] ?? storm.latest_fix.quality),
  );
</script>

<a href={`/storms/${storm.storm_id}`} class="hover-lift block">
  <Card class="h-full hover:border-border-strong">
    <CardHeader>
      <CardTitle class="font-mono">
        {storm.storm_id}
        {#if storm.name}
          <span class="font-display font-normal text-text-muted"
            >{storm.name}</span
          >
        {/if}
      </CardTitle>
      <span class="font-data text-xs text-text-faint">{storm.season}</span>
    </CardHeader>
    <CardContent class="space-y-2">
      <div class="flex items-baseline gap-2">
        <span class="font-data text-2xl font-medium text-text"
          >{storm.latest_fix.max_wind_kt}</span
        >
        <span class="text-xs text-text-muted"
          >kt · peak {storm.peak_wind_kt}kt</span
        >
      </div>
      <div class="font-data text-xs text-text-muted">
        {formatLatLon(storm.latest_fix.lat, storm.latest_fix.lon)}
      </div>
      <div class="flex items-center justify-between pt-1">
        <Badge variant="outline">{label}</Badge>
        <span class="font-data text-[11px] text-text-faint"
          >{formatUtc(storm.latest_fix.valid_time)}</span
        >
      </div>
      {#if !storm.trained_basin}
        <Badge
          variant="outline"
          class="border-status-degraded/40 text-status-degraded"
          title="Not every served model has shown skill in the {storm.basin} basin yet (beaten persistence there), so this forecast is out of distribution"
        >
          {storm.basin} basin -- not verified
        </Badge>
      {/if}
      {#if storm.last_cycle}
        <div class="text-xs text-text-faint">
          last cycle <span class="font-data text-text-muted"
            >{storm.last_cycle}</span
          >
        </div>
      {/if}
    </CardContent>
  </Card>
</a>
