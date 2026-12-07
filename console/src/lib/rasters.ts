/**
 * Turns the analysis page's gridded data into images MapLibre can lay on
 * the map (`ImageSource` takes a URL and four corner coordinates).
 *
 * Both are drawn in the browser rather than shipped as server-rendered PNGs,
 * so the colour scale, and the legend that explains it, live in one place.
 */
import type { CycleFields, FieldGridOut, SatelliteImage } from '#lib/api/types.ts';

type Rgb = [number, number, number];

/** Perceptually even sequential ramp (viridis stops). */
const SEQUENTIAL: Rgb[] = [
	[68, 1, 84],
	[59, 82, 139],
	[33, 145, 140],
	[94, 201, 98],
	[253, 231, 37]
];

/** Infrared enhancement: warm surfaces dark, cold cloud tops bright and then
 * coloured, so deep convection stands out the way forecasters expect. Takes
 * a temperature in kelvin. */
const IR_STOPS: { k: number; rgb: Rgb }[] = [
	{ k: 310, rgb: [10, 10, 10] },
	{ k: 260, rgb: [200, 200, 200] },
	{ k: 240, rgb: [0, 120, 255] },
	{ k: 225, rgb: [0, 220, 120] },
	{ k: 213, rgb: [255, 230, 0] },
	{ k: 203, rgb: [255, 60, 0] },
	{ k: 190, rgb: [255, 255, 255] }
];

function lerp(a: Rgb, b: Rgb, t: number): Rgb {
	return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

/** Colour at `t` in [0, 1] on the sequential ramp. */
export function sequentialColor(t: number): Rgb {
	const x = Math.min(Math.max(t, 0), 1) * (SEQUENTIAL.length - 1);
	const i = Math.min(Math.floor(x), SEQUENTIAL.length - 2);
	return lerp(SEQUENTIAL[i], SEQUENTIAL[i + 1], x - i);
}

/** Colour of a brightness temperature (K) on the IR enhancement. */
export function irColor(k: number): Rgb {
	if (k >= IR_STOPS[0].k) return IR_STOPS[0].rgb;
	for (let i = 1; i < IR_STOPS.length; i++) {
		const hi = IR_STOPS[i - 1];
		const lo = IR_STOPS[i];
		if (k >= lo.k) return lerp(hi.rgb, lo.rgb, (hi.k - k) / (hi.k - lo.k));
	}
	return IR_STOPS[IR_STOPS.length - 1].rgb;
}

/** CSS gradient for a legend bar, low to high. */
export function sequentialGradient(): string {
	const stops = SEQUENTIAL.map((c, i) => `rgb(${c.join(',')}) ${(i / (SEQUENTIAL.length - 1)) * 100}%`);
	return `linear-gradient(to right, ${stops.join(', ')})`;
}

/** CSS gradient for the IR legend between `minK` and `maxK`, warm to cold. */
export function irGradient(minK: number, maxK: number): string {
	const n = 12;
	const stops = Array.from({ length: n + 1 }, (_, i) => {
		const k = maxK - ((maxK - minK) * i) / n;
		return `rgb(${irColor(k).map(Math.round).join(',')}) ${(i / n) * 100}%`;
	});
	return `linear-gradient(to right, ${stops.join(', ')})`;
}

export type Corners = [[number, number], [number, number], [number, number], [number, number]];

export interface Raster {
	url: string;
	/** Top-left, top-right, bottom-right, bottom-left, as [lon, lat]. */
	coordinates: Corners;
}

function mercatorY(lat: number): number {
	const r = (lat * Math.PI) / 180;
	return Math.log(Math.tan(Math.PI / 4 + r / 2));
}

function inverseMercatorY(y: number): number {
	return ((2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180) / Math.PI;
}

/** A field as an image over its grid. Rows are resampled to even Mercator
 * spacing: MapLibre stretches an image linearly between its corners in the
 * map's own (Mercator) space, so a grid even in latitude would otherwise be
 * misplaced by up to a few kilometres across a 10-degree box. Longitudes are
 * shifted by `shiftLon` (whole turns) to stay on the storm's side of 180. */
export function fieldRaster(fields: CycleFields, field: FieldGridOut, shiftLon = 0): Raster | null {
	const { lats, lons } = fields;
	const nlat = lats.length;
	const nlon = lons.length;
	if (nlat < 2 || nlon < 2) return null;
	const dLat = Math.abs(lats[0] - lats[1]);
	const north = lats[0] + dLat / 2;
	const south = lats[nlat - 1] - dLat / 2;
	// Longitudes run west to east but may cross 180; unwrap them onto one line.
	const unwrapped = lons.map((lon, i) => (i > 0 && lon < lons[0] ? lon + 360 : lon));
	const dLon = Math.abs(unwrapped[1] - unwrapped[0]);
	const west = unwrapped[0] - dLon / 2 + shiftLon;
	const east = unwrapped[nlon - 1] + dLon / 2 + shiftLon;

	const height = nlat * 4;
	const canvas = document.createElement('canvas');
	canvas.width = nlon;
	canvas.height = height;
	const ctx = canvas.getContext('2d');
	if (!ctx) return null;
	const img = ctx.createImageData(nlon, height);
	const yTop = mercatorY(north);
	const yBottom = mercatorY(south);
	const span = field.max - field.min || 1;
	for (let r = 0; r < height; r++) {
		const lat = inverseMercatorY(yTop + ((yBottom - yTop) * (r + 0.5)) / height);
		const src = Math.min(nlat - 1, Math.max(0, Math.round((north - lat) / dLat - 0.5)));
		const row = field.values[src];
		for (let c = 0; c < nlon; c++) {
			const v = row[c];
			const o = (r * nlon + c) * 4;
			if (v === null) {
				img.data[o + 3] = 0;
				continue;
			}
			const [red, green, blue] = sequentialColor((v - field.min) / span);
			img.data[o] = red;
			img.data[o + 1] = green;
			img.data[o + 2] = blue;
			img.data[o + 3] = 255;
		}
	}
	ctx.putImageData(img, 0, 0);
	return {
		url: canvas.toDataURL('image/png'),
		coordinates: [
			[west, north],
			[east, north],
			[east, south],
			[west, south]
		]
	};
}

/** A GOES image, coloured on the IR enhancement, at the corners the server
 * computed from the scan's projection. Rejected pixels are transparent. */
export function satelliteRaster(image: SatelliteImage, shiftLon = 0): Raster | null {
	if (image.corners.length !== 4) return null;
	const bytes = Uint8Array.from(atob(image.data_b64), (ch) => ch.charCodeAt(0));
	const n = image.size;
	if (bytes.length !== n * n) return null;
	const canvas = document.createElement('canvas');
	canvas.width = n;
	canvas.height = n;
	const ctx = canvas.getContext('2d');
	if (!ctx) return null;
	const img = ctx.createImageData(n, n);
	const span = image.max_k - image.min_k;
	for (let i = 0; i < bytes.length; i++) {
		const b = bytes[i];
		const o = i * 4;
		if (b === 255) {
			img.data[o + 3] = 0;
			continue;
		}
		const [red, green, blue] = irColor(image.min_k + (b / 254) * span);
		img.data[o] = red;
		img.data[o + 1] = green;
		img.data[o + 2] = blue;
		img.data[o + 3] = 255;
	}
	ctx.putImageData(img, 0, 0);
	const c = image.corners.map(([lon, lat]) => [lon + shiftLon, lat]) as Corners;
	return { url: canvas.toDataURL('image/png'), coordinates: c };
}
