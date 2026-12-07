<script lang="ts">
	/**
	 * The site-wide nav's off-canvas drawer for small screens -- migrated
	 * from anemoi/MobileNav.svelte, same component, new home alongside the
	 * rest of the site chrome (site-header.svelte, which renders this
	 * inside its own `md:hidden` slot; below `md`, the desktop
	 * navigation-menu bar doesn't render at all, a fixed 224px rail or a
	 * horizontal bar neither have room on a phone viewport). bits-ui's
	 * Dialog gives focus trap/Escape/outside-click/scroll-lock for free --
	 * this is a styled Dialog, not a hand-rolled one.
	 */
	import { Dialog } from "bits-ui";
	import { page } from "$app/state";
	import { cn } from "#lib/utils.ts";
	import HurricaneIcon from "#lib/components/anemoi/HurricaneIcon.svelte";
	import Github from "#lib/icons/github.svelte";
	import { consent } from "#lib/consent.svelte.ts";
	import type { NavEntry } from "#lib/components/navigation/navigation-menu.svelte";

	interface Props {
		nav: NavEntry[];
		/** Real /v1/health.anemoi_version, fetched once by +layout.svelte --
		 * null until that resolves. Not fetched here too; one shared value
		 * for both the desktop bar and this drawer. */
		anemoiVersion?: string | null;
	}
	let { nav, anemoiVersion = null }: Props = $props();
	let open = $state(false);

	function isActive(href: string): boolean {
		if (href === "/") return page.url.pathname === "/";
		return page.url.pathname.startsWith(href);
	}
	let version = $derived(anemoiVersion);
</script>

<Dialog.Root bind:open>
	<Dialog.Trigger
		aria-label="Open navigation"
		class="flex h-9 w-9 items-center justify-center rounded-md text-text-muted hover:bg-surface-raised hover:text-text"
	>
		<svg
			width="20"
			height="20"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="2"
			stroke-linecap="round"
			aria-hidden="true"
		>
			<line x1="3" y1="6" x2="21" y2="6" />
			<line x1="3" y1="12" x2="21" y2="12" />
			<line x1="3" y1="18" x2="21" y2="18" />
		</svg>
	</Dialog.Trigger>
	<Dialog.Portal>
		<Dialog.Overlay class="fixed inset-0 z-40 bg-bg/70" />
		<Dialog.Content
			class="fixed inset-y-0 left-0 z-50 flex w-72 max-w-[80vw] flex-col border-r border-border bg-surface pt-[env(safe-area-inset-top)] outline-none"
		>
			<Dialog.Title class="sr-only">Navigation</Dialog.Title>
			<div
				class="flex items-center justify-between gap-2.5 border-b border-border px-4 py-4"
			>
				<a
					href="/"
					onclick={() => (open = false)}
					class="flex items-center gap-2.5"
				>
					<HurricaneIcon size={26} />
					<div>
						<p
							class="font-display text-sm font-semibold leading-none text-text"
						>
							Anemoi
						</p>
						<p class="mt-1 text-[10px] leading-none text-text-faint">
							Many winds. One forecast.
						</p>
					</div>
				</a>
				<Dialog.Close
					aria-label="Close navigation"
					class="flex h-8 w-8 items-center justify-center rounded-md text-text-muted hover:bg-surface-raised hover:text-text"
				>
					<svg
						width="16"
						height="16"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						stroke-linecap="round"
						aria-hidden="true"
					>
						<line x1="18" y1="6" x2="6" y2="18" />
						<line x1="6" y1="6" x2="18" y2="18" />
					</svg>
				</Dialog.Close>
			</div>
			<nav class="flex-1 space-y-0.5 overflow-y-auto p-2">
				{#snippet link(href: string, label: string, nested = false)}
					<a
						{href}
						onclick={() => (open = false)}
						class={cn(
							"block rounded-md py-2 text-sm font-medium transition-colors",
							nested ? "pl-6 pr-3" : "px-3",
							isActive(href)
								? "bg-surface-raised text-text"
								: "text-text-muted hover:bg-surface-raised/60 hover:text-text",
						)}
					>
						{label}
					</a>
				{/snippet}
				{#each nav as entry (entry.type === "dropdown" ? entry.label : entry.href)}
					{#if entry.type === "dropdown"}
						<p class="px-3 pt-3 pb-1 text-[11px] font-semibold tracking-wide text-text-faint uppercase">
							{entry.label}
						</p>
						{#each entry.items as item (item.href)}
							{@render link(item.href, item.title, true)}
						{/each}
					{:else}
						{@render link(entry.href, entry.label)}
					{/if}
				{/each}
			</nav>
			<div
				class="border-t border-border p-3 text-[10px] text-text-faint space-between items-stretch"
			>
				<p>{version ? `v${version} · ` : ""}</p>

				<div class="justify-end items-center gap-1">
					<Github class="inline-block size-2.5 text-text-faint mr-1" />
					<a
						href="https://github.com/jasonkolodziej/anemoi"
						class="text-text-faint hover:text-text"
						target="_blank"
						rel="noopener noreferrer">jasonkolodziej/anemoi</a
					>
				</div>
				<button
					type="button"
					class="mt-1 text-text-faint hover:text-text"
					onclick={() => {
						open = false;
						consent.openSettings();
					}}>Cookie settings</button
				>
			</div>
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>
