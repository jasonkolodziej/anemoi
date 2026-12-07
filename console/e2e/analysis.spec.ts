import { readFileSync } from 'node:fs';
import { test, expect, type Page } from '@playwright/test';
import { signUpViaMagicLink } from './helpers/auth';

// The storm analysis page (/storms/{id}/analysis) is signed-in only, like the
// Develop pages, so it runs in the workerd suite for its local D1 sign-in.
//
// Every /api/v1/* call is answered in the browser from
// fixtures/analysis-api.json: the demo API's storm, cycle, analysis and
// ensemble calibration; a synthetic vortex standing in for a real cycle's
// gridded fields (demo cycles read none); and one real GOES-19 infrared crop
// fetched at the demo storm's position.

const FIXTURE = JSON.parse(readFileSync(new URL('./fixtures/analysis-api.json', import.meta.url), 'utf8')) as {
	storm_id: string;
	cycle: string;
	responses: Record<string, unknown>;
};
const { storm_id: STORM, cycle: CYCLE } = FIXTURE;
const PATH = `/storms/${STORM}/analysis?cycle=${CYCLE}`;

async function serveApi(page: Page, overrides: Record<string, { status: number; json: unknown }> = {}) {
	await page.route('**/api/v1/**', (route) => {
		const path = new URL(route.request().url()).pathname.replace(/^\/api/, '');
		if (path in overrides) return route.fulfill(overrides[path]);
		return path in FIXTURE.responses
			? route.fulfill({ json: FIXTURE.responses[path] })
			: route.fulfill({ status: 404, json: { detail: `not in analysis-api.json: ${path}` } });
	});
}

test('the analysis page sends a signed-out visitor to sign in, then back', async ({ page }) => {
	await page.goto(PATH);
	await expect(page).toHaveURL(/\/auth\/login\?next=/);
	expect(decodeURIComponent(new URL(page.url()).searchParams.get('next')!)).toBe(PATH);
});

test.describe('signed in', () => {
	test.beforeEach(async ({ page }) => {
		await serveApi(page);
		await signUpViaMagicLink(page, `analysis-${test.info().testId}-${Date.now()}@example.com`);
	});

	test('draws members, fusion weights and the environment', async ({ page }) => {
		const pageErrors: string[] = [];
		page.on('pageerror', (err) => pageErrors.push(err.message));
		await page.goto(PATH);
		await expect(page.getByRole('heading', { name: 'Model analysis' })).toBeVisible();
		await expect(page.getByText(/30 members/)).toBeVisible();
		await expect(page.locator('.maplibregl-canvas')).toBeVisible();
		// One column per lead in the fusion chart, and a legend entry per model.
		const chart = page.locator('svg[aria-label="Fusion weight per model at each lead time"]');
		await expect(chart).toContainText('+120h');
		await expect(page.getByRole('button', { name: /Notus/ })).toBeVisible();
		// The environment table labels its placeholders.
		await expect(page.getByRole('cell', { name: /Deep-layer shear/ })).toBeVisible();
		await expect(page.getByRole('cell', { name: /Ocean heat content/ })).toContainText('placeholder');
		expect(pageErrors).toEqual([]);
	});

	test('overlays a gridded field and GOES imagery, each with its scale', async ({ page }) => {
		const pageErrors: string[] = [];
		page.on('pageerror', (err) => pageErrors.push(err.message));
		await page.goto(PATH);
		const overlay = page.getByRole('combobox').filter({ hasText: 'None' });
		await expect(overlay).toBeVisible();

		await overlay.selectOption('mslp');
		await expect(page.getByText(/Sea-level pressure \(hPa\)/)).toBeVisible();
		// The derived fields appear once the grid has loaded.
		await overlay.selectOption('shear');
		await expect(page.getByText(/Vertical wind shear, 200-850 hPa \(kt\)/)).toBeVisible();
		// A constant field says it's a placeholder instead of drawing a scale.
		await overlay.selectOption('sst');
		await expect(page.getByText(/A fixed placeholder/)).toBeVisible();

		await overlay.selectOption('sat:ir');
		await expect(page.getByText(/GOES-19 band 14/)).toBeVisible();
		await expect(page.getByText(/No model reads GOES yet/)).toBeVisible();
		expect(pageErrors).toEqual([]);
	});

	test('a cycle from before the analysis was kept says so', async ({ page }) => {
		await serveApi(page, {
			[`/v1/storms/${STORM}/cycles/${CYCLE}/analysis`]: {
				status: 404,
				json: { detail: `${STORM} ${CYCLE} was run before its analysis was kept` }
			}
		});
		await page.goto(PATH);
		await expect(page.getByText(/run before its analysis was kept/)).toBeVisible();
	});
});
