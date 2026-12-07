import { defineConfig, devices } from '@playwright/test';

// The auth suite again, but against the *built* Worker under `wrangler
// dev` (workerd) instead of `vite dev` (Node). The sign-out/passkey hang
// fixed in src/lib/server/auth.ts's getAuth only exists on the Workers
// runtime -- Node happily resumes a request's leftover background query
// after the response is sent, workerd never does -- so the default
// config's suite passed the whole time production was hanging.
//
// Needs a prior `pnpm build`. `--local-upstream` keeps the request host
// `localhost` (wrangler dev otherwise rewrites it to wrangler.jsonc's
// route, anemoi.systems) so baseURL/rpId/WebAuthn's secure-context check
// all line up with the browser's origin. `/api/v1/*` 500s in the server
// log are expected: the anemoi-api-real service binding isn't running.
//
// The Develop pages' suite (develop-pages.spec.ts) runs here too: those
// pages are signed-in only, and sign-in needs this suite's local D1. It
// serves their API calls in the browser from fixtures/develop-api.json.
//
// The storm analysis page (analysis.spec.ts) is signed-in only too, and
// serves its API calls from fixtures/analysis-api.json the same way.
//
// The storm page's state-sync suite runs here too: it mocks every API call
// in the browser (no demo API, which CI doesn't start), so it needs nothing
// but the built Worker -- and sign-in, for its run-a-cycle case.
export default defineConfig({
	testDir: './e2e',
	testMatch: ['auth.spec.ts', 'storm-state-sync.spec.ts', 'develop-pages.spec.ts', 'analysis.spec.ts'],
	reporter: 'list',
	globalSetup: './e2e/global-setup.ts',
	globalTeardown: './e2e/global-teardown.ts',
	use: {
		baseURL: 'http://localhost:8787',
		trace: 'retain-on-failure',
		// The cookie banner already answered (see playwright.config.ts).
		storageState: './e2e/fixtures/consent-decided.json',
	},
	// `@registration-closed` closes sign-up for the whole local D1, which
	// would fail every other spec's sign-in running alongside it -- so it
	// runs alone, once the rest have finished.
	projects: [
		{
			name: 'chromium',
			use: { ...devices['Desktop Chrome'] },
			grepInvert: /@registration-closed/,
		},
		{
			name: 'registration-closed',
			use: { ...devices['Desktop Chrome'] },
			grep: /@registration-closed/,
			dependencies: ['chromium'],
		},
	],
	webServer: {
		command:
			'pnpm exec wrangler dev --port 8787 --local-upstream localhost:8787' +
			' --var BETTER_AUTH_BASE_URL:http://localhost:8787' +
			' --var BETTER_AUTH_SECRET:e2e-only-not-a-real-secret-0123456789' +
			' --var OPEN_REGISTRATION:true' +
			// better-auth's own schema check against the local D1 that
			// global-setup.ts builds from migrations/ -- off in
			// production (see auth.ts), on here so schema drift fails.
			' --var BETTER_AUTH_VALIDATE_SCHEMA:true',
		// A static asset, not /api/auth/ok: with the schema check on, a
		// drifted schema 500s every auth route, and that should fail the
		// schema test with better-auth's own message -- not surface as an
		// opaque webServer startup timeout.
		url: 'http://localhost:8787/favicon.svg',
		reuseExistingServer: false,
		timeout: 60_000,
	},
});
