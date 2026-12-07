<script lang="ts">
  import { onMount } from "svelte";
  import { listStorms, getSchedule, health } from "#lib/api/endpoints.ts";
  import { errorDetail, notifyError } from "#lib/notify.ts";
  import { toast } from "svelte-sonner";
  import type { StormSummary, CyclePlanOut } from "#lib/api/types.ts";
  import StormCard from "#lib/components/anemoi/StormCard.svelte";
  import CycleTimeline from "#lib/components/anemoi/CycleTimeline.svelte";
  import { cycleLabel } from "#lib/utils.ts";
  import { pollWhileVisible } from "#lib/poll.ts";
  import { setWaiterLoading } from "#lib/stores/waiter.ts";
  import { recall, remember } from "#lib/lastKnown.ts";
  import { Button } from "#lib/components/ui/button/index.ts";
  import { page } from "$app/state";
  import { goto } from "$app/navigation";

  const OUTAGE = "Could not reach Anemoi-API";

  let storms = $state<StormSummary[] | null>(null);
  let plans = $state<CyclePlanOut[] | null>(null);
  let error = $state<string | null>(null);
  // Defaults to the safe assumption (demo) until /v1/health actually
  // answers -- never claims "real" before confirming it.
  let stateMode = $state<"demo" | "real">("demo");
  // True while the page shows what this browser remembered from its last
  // visit and the fresh answer hasn't landed yet.
  let refreshing = $state(false);

  // Basin filter (docs/multi_basin.md phase 4): one chip per basin with an
  // active storm, kept in the URL (?basin=EP) so a filtered list can be
  // shared or reloaded. Shown only when there's more than one basin.
  const BASIN_NAMES: Record<string, string> = {
    AL: "Atlantic",
    EP: "Eastern Pacific",
    CP: "Central Pacific",
    WP: "Western Pacific",
    IO: "North Indian",
    SH: "Southern Hemisphere",
  };
  const basinFilter = $derived(page.url.searchParams.get("basin")?.toUpperCase() ?? null);
  const basinCounts = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const s of storms ?? []) counts.set(s.basin, (counts.get(s.basin) ?? 0) + 1);
    return [...counts.entries()].sort(([a], [b]) => a.localeCompare(b));
  });
  const shown = $derived(
    basinFilter ? (storms ?? []).filter((s) => s.basin === basinFilter) : (storms ?? []),
  );
  // Active storms first; ended ones (this season's from the ATCF archive,
  // earlier seasons' from HURDAT2) below under their own heading, newest
  // first, so an empty season never reads as "active".
  const byNewest = (a: StormSummary, b: StormSummary) =>
    b.latest_fix.valid_time.localeCompare(a.latest_fix.valid_time);
  const active = $derived(shown.filter((s) => s.active).sort(byNewest));
  const ended = $derived(shown.filter((s) => !s.active).sort(byNewest));
  function setBasin(basin: string | null) {
    const url = new URL(page.url.href);
    if (basin) url.searchParams.set("basin", basin);
    else url.searchParams.delete("basin");
    goto(url, { replace: true, reset: false });
  }

  interface Remembered {
    date: string;
    storms: StormSummary[];
    plans: CyclePlanOut[] | null;
    stateMode: "demo" | "real";
  }

  // Real storm/intensity data and "today" itself both go stale on a tab
  // left open -- neither was ever re-fetched before, only loaded once at
  // mount. `getSchedule`'s own plan_day is a pure function of the date
  // (no wall-clock dependency once a date is picked, confirmed against
  // its real implementation), so re-deriving `today` fresh on every poll
  // is what actually fixes day rollover -- not a timer that just re-asks
  // for the same stale date forever.
  // See the storm page's own `load` -- a background poll must refresh
  // silently rather than raise the full-page waiter every minute (#185).
  async function load({ background = false }: { background?: boolean } = {}) {
    if (!background) setWaiterLoading(true);
    try {
      const today = cycleLabel(new Date()).slice(0, 8); // YYYYMMDD
      const isoDate = `${today.slice(0, 4)}-${today.slice(4, 6)}-${today.slice(6, 8)}`;
      // Settled one by one: the storm list is the page, and a cold start or
      // a 5xx on the schedule or health used to replace a perfectly good
      // (KV-served) storm list with "Could not reach Anemoi-API" (#212).
      const [s, sched, h] = await Promise.allSettled([
        listStorms(),
        getSchedule(isoDate),
        health(),
      ]);
      if (s.status === "rejected") throw s.reason;
      storms = s.value;
      if (sched.status === "fulfilled") plans = sched.value.plans;
      if (h.status === "fulfilled") stateMode = h.value.state_mode;
      error = null; // a later successful poll clears an earlier outage
      toast.dismiss(OUTAGE);
      remember("home", { date: today, storms: s.value, plans, stateMode });
    } catch (e) {
      error = errorDetail(e);
      // One toast however many polls fail (its id is the title); the last
      // storm list loaded stays on the page underneath it.
      notifyError(OUTAGE, e, () => load());
    } finally {
      if (!background) setWaiterLoading(false);
    }
  }

  onMount(() => {
    // Draw the last visit's storms at once and refresh behind them, rather
    // than a blank page under the waiter while the API answers. The
    // schedule is only reused for the same UTC day.
    const last = recall<Remembered>("home");
    if (last) {
      storms = last.storms;
      stateMode = last.stateMode;
      if (last.date === cycleLabel(new Date()).slice(0, 8)) plans = last.plans;
      refreshing = true;
      load({ background: true }).finally(() => (refreshing = false));
    } else {
      load();
    }
    return pollWhileVisible(() => load({ background: true }), 60_000);
  });
</script>

<div class="mx-auto max-w-6xl px-6 py-8">
  <header class="mb-8">
    <h1 class="font-display text-2xl font-semibold text-text">
      Active storms
      {#if refreshing}
        <span class="ml-2 align-middle text-xs font-normal text-text-faint" data-testid="refreshing">Updating…</span>
      {/if}
    </h1>
    {#if stateMode === "real"}
      <p class="mt-1 text-sm text-text-muted">
        Live NHC feed, this season's archived storms and the HURDAT2 archive — anemoi.api.real_state.
      </p>
    {:else}
      <p class="mt-1 text-sm text-text-muted">
        Synthetic demo season — anemoi.data.synthetic.
      </p>
    {/if}
  </header>

  {#if error && storms === null}
    <p class="text-sm text-text-faint">The storm list isn't available right now.</p>
  {:else if storms === null}
    <p class="text-sm text-text-faint">Loading storms…</p>
  {:else if storms.length === 0}
    <p class="text-sm text-text-faint">
      {stateMode === "real"
        ? "No active storms, and none archived."
        : "No storms in the current demo season."}
    </p>
  {:else}
    {#if basinCounts.length > 1}
      <div class="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter storms by basin">
        <Button
          size="sm"
          variant={basinFilter ? "outline" : "secondary"}
          aria-pressed={!basinFilter}
          onclick={() => setBasin(null)}>All <span class="font-data text-text-faint">{storms.length}</span></Button
        >
        {#each basinCounts as [basin, n] (basin)}
          <Button
            size="sm"
            variant={basinFilter === basin ? "secondary" : "outline"}
            aria-pressed={basinFilter === basin}
            title={BASIN_NAMES[basin] ?? basin}
            onclick={() => setBasin(basinFilter === basin ? null : basin)}
            >{basin} <span class="font-data text-text-faint">{n}</span></Button
          >
        {/each}
      </div>
    {/if}
    {#if active.length === 0}
      <p class="text-sm text-text-faint" data-testid="no-active-storms">
        {#if basinFilter}
          No active storms in the {BASIN_NAMES[basinFilter] ?? basinFilter} basin.
          <button class="text-action hover:text-action-strong" onclick={() => setBasin(null)}>Show all</button>
        {:else}
          No active storms right now.
        {/if}
      </p>
    {:else}
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {#each active as storm (storm.storm_id)}
          <StormCard {storm} />
        {/each}
      </div>
    {/if}
    {#if ended.length > 0}
      <section class="mt-10" aria-labelledby="recent-storms">
        <h2 id="recent-storms" class="font-display text-lg font-semibold text-text">Recent storms</h2>
        <p class="mt-1 text-sm text-text-muted">
          {stateMode === "real"
            ? "Ended storms, newest first. This season's come from NHC's working best track, archived as each storm ran; NHC publishes a season's final best track (HURDAT2) the following spring."
            : "Ended storms, newest first."}
        </p>
        <div class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {#each ended as storm (storm.storm_id)}
            <StormCard {storm} />
          {/each}
        </div>
      </section>
    {/if}
  {/if}

  <section class="mt-10">
    <h2 class="font-display text-lg font-semibold text-text">
      Today's cycle schedule
    </h2>
    <p class="mt-1 text-sm text-text-muted">
      t+0:00 through the t+3:00 advisory, four synoptic cycles.
    </p>
    <div class="mt-4 space-y-5">
      {#if plans === null && !error}
        <p class="text-sm text-text-faint">Loading schedule…</p>
      {:else if plans}
        {#each plans as plan (plan.label)}
          <CycleTimeline {plan} />
        {/each}
      {/if}
    </div>
  </section>
</div>
