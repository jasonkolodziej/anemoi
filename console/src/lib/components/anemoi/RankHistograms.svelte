<script lang="ts">
  /**
   * Where the observed intensity fell among the ensemble members, one small
   * histogram per lead. Flat (the dashed line) is consistent with
   * calibration; a U -- truth often outside every member -- with an
   * over-confident ensemble, though bias and observation error make a U too
   * (Hamill 2001), so read it beside the spread-skill ratio.
   */
  import type { LeadEnsembleCalibrationOut } from "#lib/api/types.ts";

  interface Props {
    rows: LeadEnsembleCalibrationOut[];
  }
  let { rows }: Props = $props();

  const W = 150;
  const H = 70;
  const PAD = { top: 4, bottom: 14 };
</script>

<div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
  {#each rows as r (r.lead_hours)}
    {@const total = r.wind_rank_histogram.reduce((a, b) => a + b, 0)}
    {@const bins = r.wind_rank_histogram.length}
    {@const peak = Math.max(...r.wind_rank_histogram, total / bins, 1)}
    {@const plotH = H - PAD.top - PAD.bottom}
    <figure class="rounded-md border border-border p-2">
      <svg viewBox={`0 0 ${W} ${H}`} class="w-full" role="img"
        aria-label={`Intensity rank histogram at +${r.lead_hours}h`}>
        {#each r.wind_rank_histogram as count, i (i)}
          <rect
            x={(W / bins) * i + 1}
            y={PAD.top + plotH * (1 - count / peak)}
            width={W / bins - 2}
            height={(plotH * count) / peak}
            class="fill-action/70"
          >
            <title>{count} of {total} cases</title>
          </rect>
        {/each}
        {#if total > 0}
          <line x1="0" x2={W} y1={PAD.top + plotH * (1 - total / bins / peak)}
            y2={PAD.top + plotH * (1 - total / bins / peak)}
            class="stroke-text-faint" stroke-width="1" stroke-dasharray="3 3" />
        {/if}
        <text x="2" y={H - 2} class="fill-text-faint text-[9px]">below all</text>
        <text x={W - 2} y={H - 2} text-anchor="end" class="fill-text-faint text-[9px]">above all</text>
      </svg>
      <figcaption class="mt-1 flex justify-between text-[11px] text-text-muted">
        <span>+{r.lead_hours}h</span><span class="font-data">{total} cases</span>
      </figcaption>
    </figure>
  {/each}
</div>
