<script lang="ts">
	import { onMount } from 'svelte';
	import { listRegistry, getActivePin } from '#lib/api/endpoints.ts';
	import { errorDetail, notifyError } from '#lib/notify.ts';
	import type { RegistryEntry, ActivePin } from '#lib/api/types.ts';
	import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '#lib/components/ui/table/index.ts';
	import { Badge } from '#lib/components/ui/badge/index.ts';
	import { Card, CardContent, CardHeader, CardTitle } from '#lib/components/ui/card/index.ts';
	import { colorFor } from '#lib/branding.ts';
	import { formatUtc } from '#lib/utils.ts';

	let entries = $state<RegistryEntry[] | null>(null);
	let pin = $state<ActivePin | null>(null);
	let error = $state<string | null>(null);

	async function load() {
		error = null;
		try {
			[entries, pin] = await Promise.all([listRegistry(), getActivePin()]);
		} catch (e) {
			error = errorDetail(e);
			notifyError('Could not load the registry', e, load);
		}
	}

	onMount(load);
</script>

<div class="mx-auto max-w-5xl px-6 py-8">
	<header class="mb-6">
		<h1 class="font-display text-2xl font-semibold text-text">Model registry</h1>
		<p class="mt-1 text-sm text-text-muted">Versions, stages, and the active model-set pin (§5.7).</p>
	</header>

	{#if error}
		<p class="text-sm text-text-faint">The registry isn't available right now.</p>
	{:else}
		{#if pin}
			<Card class="mb-6">
				<CardHeader><CardTitle>Active pin — {pin.label}</CardTitle></CardHeader>
				<CardContent>
					<p class="mb-3 font-data text-xs text-text-faint">latent signature: {pin.latent_signature}</p>
					<div class="flex flex-wrap gap-2">
						{#each Object.entries(pin.members) as [model, version] (model)}
							<Badge variant="outline">
								<span class="h-1.5 w-1.5 rounded-full" style={`background: ${colorFor(model)}`}></span>
								{model} v{version}
							</Badge>
						{/each}
					</div>
				</CardContent>
			</Card>
		{/if}

		{#if entries === null}
			<p class="text-sm text-text-faint">Loading…</p>
		{:else}
			<Table>
				<TableHeader>
					<TableRow>
						<TableHead>Model</TableHead>
						<TableHead>Latest</TableHead>
						<TableHead>Production</TableHead>
						<TableHead>Metrics</TableHead>
						<TableHead>Provenance</TableHead>
						<TableHead>Registered</TableHead>
					</TableRow>
				</TableHeader>
				<TableBody>
					{#each entries as e (e.model)}
						<TableRow>
							<TableCell>
								<span class="flex items-center gap-2">
									<span class="h-2 w-2 rounded-full" style={`background: ${colorFor(e.model)}`}></span>
									<span class="font-data">{e.model}</span>
								</span>
							</TableCell>
							<TableCell class="font-data">v{e.latest?.version ?? '—'}</TableCell>
							<TableCell>
								{#if e.production}
									<Badge variant="outline">v{e.production.version} production</Badge>
								{:else}
									<span class="text-text-faint">not promoted</span>
								{/if}
							</TableCell>
							<TableCell class="font-data text-xs text-text-muted">
								{#if e.latest}
									<!-- The overall metrics only: each basin's own (`AL/…`, since
									     docs/multi_basin.md) would triple this cell. Which basins
									     the version covers is the badge beside its checkpoint. -->
									{Object.entries(e.latest.metrics)
										.filter(([k]) => !k.includes('/'))
										.map(([k, v]) => `${k}=${v.toFixed(2)}`)
										.join(', ')}
								{/if}
							</TableCell>
							<TableCell class="font-data text-xs text-text-faint">
								{#if e.latest}
									<div class="flex flex-wrap items-center gap-1.5">
										{#if e.latest.checkpoint_uri}
											<span class="max-w-56 truncate" title={e.latest.checkpoint_uri}>
												{e.latest.checkpoint_uri}
											</span>
										{:else}
											<span class="text-text-faint">no checkpoint_uri</span>
										{/if}
										{#if e.latest.tags?.arch_params}
											<Badge variant="outline" title={e.latest.tags.arch_params}>arch_params</Badge>
										{/if}
										{#if e.latest.tags?.verified_basins !== undefined}
											<Badge
												variant="outline"
												data-testid="verified-basins"
												title={`Trained on ${e.latest.tags.trained_basins || 'no basin'}; better than persistence in ${e.latest.tags.verified_basins || 'none'}`}
											>
												{e.latest.tags.verified_basins || 'no basin'} verified
											</Badge>
										{/if}
									</div>
									{#if e.latest.tags?.git_commit || e.latest.tags?.storm_split || e.latest.tags?.gpu_type}
										<div class="mt-1 text-text-faint">
											{[
												e.latest.tags.git_commit ? e.latest.tags.git_commit.slice(0, 7) : null,
												e.latest.tags.storm_split,
												e.latest.tags.gpu_type
											]
												.filter(Boolean)
												.join(' · ')}
										</div>
									{/if}
								{:else}
									—
								{/if}
							</TableCell>
							<TableCell class="font-data text-xs text-text-faint">
								{e.latest ? formatUtc(e.latest.created_at) : '—'}
							</TableCell>
						</TableRow>
					{/each}
				</TableBody>
			</Table>
		{/if}
	{/if}
</div>
