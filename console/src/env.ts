import { defineEnvVars } from '@sveltejs/kit/env';

/**
 * Environment variables the app reads through `$app/env/*` (SvelteKit 3
 * replaced `$env/*` with these explicit declarations).
 *
 * PUBLIC_CF_WEB_ANALYTICS_TOKEN: Cloudflare Web Analytics token, set as a
 * Worker var in wrangler.jsonc. Read at runtime (not inlined at build) and
 * optional: with no token the beacon doesn't load
 * (#lib/components/site/cloudflare-analytics.svelte).
 */
export const variables = defineEnvVars({
	PUBLIC_CF_WEB_ANALYTICS_TOKEN: {
		public: true,
		schema: (input: string | undefined) => input
	}
});
