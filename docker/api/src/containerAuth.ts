/**
 * How this Worker proves itself to the container, and how it checks the
 * console's proxy secret.
 *
 * The container trusts only requests carrying `INTERNAL_TOKEN_HEADER` with
 * the value it was started with (`ANEMOI_INTERNAL_TOKEN`, set from
 * `INTERNAL_PROXY_SECRET` in `AnemoiRealApi`'s envVars; Python side:
 * `anemoi.api.deps`). Every call this Worker makes to the container goes
 * through `withInternalToken`, so `/v1/internal/*` is refused to anything
 * else even if the container became reachable another way.
 */

export const INTERNAL_TOKEN_HEADER = 'X-Anemoi-Internal-Token';

/** A copy of `request` carrying the internal token, with any caller-sent
 * copy of the header replaced. */
export function withInternalToken(request: Request, token: string): Request {
	const out = new Request(request, { headers: new Headers(request.headers) });
	out.headers.delete(INTERNAL_TOKEN_HEADER);
	if (token) out.headers.set(INTERNAL_TOKEN_HEADER, token);
	return out;
}

/** Constant-time string equality: how long the check takes says nothing
 * about how much of a guessed secret was right. Different lengths return
 * false at once; the length of the secret isn't what's being protected. */
export function timingSafeEqual(a: string, b: string): boolean {
	const enc = new TextEncoder();
	const x = enc.encode(a);
	const y = enc.encode(b);
	if (x.byteLength !== y.byteLength) return false;
	let diff = 0;
	for (let i = 0; i < x.byteLength; i++) diff |= x[i] ^ y[i];
	return diff === 0;
}
