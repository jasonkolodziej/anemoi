<script lang="ts">
  /**
   * The weight fusion gave each model at each lead, as stacked columns:
   * which model the forecast leans on at 12 h against 120 h. Learned
   * fusion weights each lead separately; the inverse-error fallback uses
   * one weight throughout, so its columns are all the same.
   */
  import { colorFor, god } from "#lib/branding.ts";

  interface Props {
    leadHours: number[];
    weights: Record<string, number[]>;
  }
  let { leadHours, weights }: Props = $props();

  const W = 560;
  const H = 220;
  const PAD = { left: 40, right: 8, top: 8, bottom: 28 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;

  const models = $derived(Object.keys(weights).sort());
  const col = $derived(plotW / Math.max(leadHours.length, 1));

  const stacks = $derived(
    leadHours.map((lead, i) => {
      let y = 0;
      return {
        lead,
        x: PAD.left + i * col + col * 0.15,
        segments: models.map((m) => {
          const w = weights[m][i] ?? 0;
          const seg = { model: m, w, y0: y };
          y += w;
          return seg;
        }),
      };
    }),
  );

  let hovered = $state<string | null>(null);
  const label = (slug: string) => god(slug)?.name ?? slug;
</script>

<svg viewBox={`0 0 ${W} ${H}`} class="w-full" role="img" aria-label="Fusion weight per model at each lead time">
  {#each [0, 0.25, 0.5, 0.75, 1] as t (t)}
    <line
      x1={PAD.left} x2={W - PAD.right}
      y1={PAD.top + plotH * (1 - t)} y2={PAD.top + plotH * (1 - t)}
      class="stroke-border" stroke-width="1"
    />
    <text x={PAD.left - 6} y={PAD.top + plotH * (1 - t) + 3} text-anchor="end" class="fill-text-faint text-[10px]">
      {Math.round(t * 100)}%
    </text>
  {/each}
  {#each stacks as s (s.lead)}
    {#each s.segments as seg (seg.model)}
      <rect
        x={s.x}
        y={PAD.top + plotH * (1 - seg.y0 - seg.w)}
        width={col * 0.7}
        height={Math.max(plotH * seg.w - 1, 0)}
        fill={colorFor(seg.model)}
        opacity={hovered === null || hovered === seg.model ? 0.9 : 0.25}
        role="presentation"
        onmouseenter={() => (hovered = seg.model)}
        onmouseleave={() => (hovered = null)}
      >
        <title>{label(seg.model)} at +{s.lead}h: {(seg.w * 100).toFixed(1)}%</title>
      </rect>
    {/each}
    <text x={s.x + col * 0.35} y={H - 10} text-anchor="middle" class="fill-text-faint text-[10px]">+{s.lead}h</text>
  {/each}
</svg>
<div class="mt-2 flex flex-wrap gap-3 text-xs">
  {#each models as m (m)}
    <button
      type="button"
      class="flex items-center gap-1.5 text-text-muted hover:text-text"
      onmouseenter={() => (hovered = m)}
      onmouseleave={() => (hovered = null)}
    >
      <span class="h-2.5 w-2.5 rounded-sm" style={`background: ${colorFor(m)}`}></span>
      {label(m)}
      <span class="font-data text-text-faint">
        {(weights[m].reduce((a, b) => a + b, 0) / weights[m].length * 100).toFixed(0)}% mean
      </span>
    </button>
  {/each}
</div>
