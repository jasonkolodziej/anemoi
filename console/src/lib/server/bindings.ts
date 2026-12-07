/**
 * The Worker's bindings, from `cloudflare:workers`.
 *
 * SvelteKit 3's adapter-cloudflare no longer hands them to each request as
 * `event.platform.env`/`ctx`. The module's `env` is the same object, scoped
 * to the current request; under `vite dev` the adapter serves it from
 * wrangler's local platform proxy (local D1, simulated email), as before.
 *
 * Callers must not read it while prerendering -- the adapter throws there
 * (hooks.server.ts returns early when `building`).
 */
import { env, waitUntil } from 'cloudflare:workers';

export function workerEnv(): Partial<Cloudflare.Env> {
	return env;
}

/** Keeps the Worker alive until `promise` settles (`ctx.waitUntil`). */
export function keepAlive(promise: Promise<unknown>): void {
	waitUntil(promise);
}
