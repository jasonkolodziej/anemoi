import { test } from 'node:test';
import assert from 'node:assert/strict';
import { INTERNAL_TOKEN_HEADER, timingSafeEqual, withInternalToken } from '../src/containerAuth.ts';

test('the internal token replaces any caller-sent copy', () => {
	const req = new Request('https://internal/v1/internal/archive-atcf', {
		method: 'POST',
		headers: { [INTERNAL_TOKEN_HEADER]: 'forged', 'X-Other': 'kept' },
	});
	const out = withInternalToken(req, 's3cret');
	assert.equal(out.headers.get(INTERNAL_TOKEN_HEADER), 's3cret');
	assert.equal(out.headers.get('X-Other'), 'kept');
	assert.equal(out.method, 'POST');
	// The original request is left alone.
	assert.equal(req.headers.get(INTERNAL_TOKEN_HEADER), 'forged');
});

test('with no token configured the header is dropped, not forwarded', () => {
	const req = new Request('https://internal/v1/storms', { headers: { [INTERNAL_TOKEN_HEADER]: 'forged' } });
	assert.equal(withInternalToken(req, '').headers.get(INTERNAL_TOKEN_HEADER), null);
});

test('timingSafeEqual compares whole strings', () => {
	assert.equal(timingSafeEqual('abc', 'abc'), true);
	assert.equal(timingSafeEqual('abc', 'abd'), false);
	assert.equal(timingSafeEqual('abc', 'abcd'), false);
	assert.equal(timingSafeEqual('', ''), true);
	assert.equal(timingSafeEqual('é', 'e'), false);
});
