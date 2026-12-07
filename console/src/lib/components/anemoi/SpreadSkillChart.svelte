<script lang="ts">
  /**
   * Spread / RMSE by lead, for track and intensity. A calibrated ensemble
   * sits near 1 (dashed); below it the ensemble is more confident than its
   * errors justify, above it less. The shaded band is
   * `metrics.probabilistic.SpreadSkill`'s own 0.8-1.25 "calibrated" range.
   */
  import type { LeadEnsembleCalibrationOut } from "#lib/api/types.ts";

  interface Props {
    rows: LeadEnsembleCalibrationOut[];
  }
  let { rows }: Props = $props();

  const W = 560;
  const H = 220;
  const PAD = { left: 40, right: 12, top: 10, bottom: 28 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;

  const yMax = $derived(
    Math.max(
      1.5,
      ...rows.flatMap((r) => [r.track_ratio ?? 0, r.wind_ratio ?? 0]).map((v) => Math.ceil(v * 4) / 4),
    ),
  );
  const x = (i: number) => PAD.left + (rows.length > 1 ? (plotW * i) / (rows.length - 1) : plotW / 2);
  const y = (v: number) => PAD.top + plotH * (1 - v / yMax);

  function path(key: "track_ratio" | "wind_ratio"): string {
    let d = "";
    let pen = false;
    rows.forEach((r, i) => {
      const v = r[key];
      if (v === null) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(i)},${y(v)}`;
      pen = true;
    });
    return d;
  }

  const SERIES = [
    { key: "track_ratio" as const, label: "track", color: "var(--color-fusion)" },
    { key: "wind_ratio" as const, label: "intensity", color: "var(--color-action)" },
  ];
</script>

<svg viewBox={`0 0 ${W} ${H}`} class="w-full" role="img" aria-label="Spread-skill ratio by lead time">
  <rect x={PAD.left} width={plotW} y={y(1.25)} height={y(0.8) - y(1.25)} class="fill-fusion/5" />
  {#each [0, 0.5, 1, 1.5, 2, 2.5, 3].filter((t) => t <= yMax) as t (t)}
    <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} class="stroke-border" stroke-width="1"
      stroke-dasharray={t === 1 ? "4 4" : undefined} />
    <text x={PAD.left - 6} y={y(t) + 3} text-anchor="end" class="fill-text-faint text-[10px]">{t.toFixed(1)}</text>
  {/each}
  {#each SERIES as s (s.key)}
    <path d={path(s.key)} fill="none" stroke={s.color} stroke-width="2" />
    {#each rows as r, i (r.lead_hours)}
      {#if r[s.key] !== null}
        <circle cx={x(i)} cy={y(r[s.key]!)} r="3" fill={s.color}>
          <title>+{r.lead_hours}h {s.label}: spread/RMSE {r[s.key]!.toFixed(2)} ({r.n_cases} cases)</title>
        </circle>
      {/if}
    {/each}
  {/each}
  {#each rows as r, i (r.lead_hours)}
    <text x={x(i)} y={H - 10} text-anchor="middle" class="fill-text-faint text-[10px]">+{r.lead_hours}h</text>
  {/each}
</svg>
<div class="mt-1 flex gap-4 text-xs text-text-muted">
  {#each SERIES as s (s.key)}
    <span class="flex items-center gap-1.5">
      <span class="h-0.5 w-4" style={`background: ${s.color}`}></span>{s.label}
    </span>
  {/each}
</div>
