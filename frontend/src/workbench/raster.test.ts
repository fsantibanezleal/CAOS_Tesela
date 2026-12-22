// The rasterizers on small fields whose every pixel is known: ids, orientation, aspect, the globe's centre, boundaries.
import { describe, expect, it } from 'vitest';
import { BAKE, readBundle } from '../lib/bundle.disk';
import { VIRIDIS } from './colors';
import { drawBoundaries, fitView, gridExtent, leafKeyFromRects, nearestIndex, pointsExtent, rasterGlobe, rasterGrid, rasterMesh, rasterPoints, scaleOf, tintByKey } from './raster';

const paint = (values: ArrayLike<number>, lo = 0, hi = 1) => ({ values, lut: VIRIDIS, lo, hi });

describe('grid raster', () => {
  const rowAxis = [0, 1, 2];
  const colAxis = [0, 2, 4, 6];
  const values = Float64Array.from({ length: 12 }, (_, i) => i / 11);

  it('draws row 0 at the top and column 0 at the left, at the physical aspect', () => {
    const ext = gridExtent(rowAxis, colAxis);
    expect(ext.maxX - ext.minX).toBeCloseTo(8, 12); // four columns of width 2
    expect(ext.maxY - ext.minY).toBeCloseTo(3, 12); // three rows of height 1
    const r = rasterGrid(rowAxis, colAxis, paint(values), fitView(ext), 80, 30);
    // the image is 8:3, so 80 x 30 is filled exactly; the top-left pixel is cell (0, 0), the bottom-right cell (2, 3)
    expect(r.ids[0]).toBe(0);
    expect(r.ids[29 * 80 + 79]).toBe(11);
    expect(r.ids[0 * 80 + 79]).toBe(3);
    expect(r.ids[29 * 80]).toBe(8);
  });
  it('leaves the border of a stage wider than the image undrawn', () => {
    const r = rasterGrid(rowAxis, colAxis, paint(values), fitView(gridExtent(rowAxis, colAxis)), 200, 30);
    expect(r.ids[0]).toBe(-1);
    expect(r.ids[15 * 200 + 100]).toBeGreaterThanOrEqual(0);
  });
  it('zooms: at zoom 2 on the top-left corner the first pixel is still cell 0 and the last drawn pixel is inside the image', () => {
    const ext = gridExtent(rowAxis, colAxis);
    const r = rasterGrid(rowAxis, colAxis, paint(values), { cx: ext.minX + 2, cy: ext.maxY - 0.75, zoom: 4 }, 40, 30);
    expect(r.ids[0]).toBe(0);
    const ids = new Set(Array.from(r.ids).filter((x) => x >= 0));
    expect([...ids].sort((a, b) => a - b)).toEqual([0, 1, 4, 5]);
  });
  it('nearestIndex finds the nearest entry of an ascending or descending axis', () => {
    expect(nearestIndex([0, 2, 4, 6], 2.9)).toBe(1);
    expect(nearestIndex([0, 2, 4, 6], 3.1)).toBe(2);
    expect(nearestIndex([6, 4, 2, 0], 0.4)).toBe(3);
  });
});

describe('mesh raster', () => {
  const points = Float32Array.from([0, 0, 10, 0, 0, 10, 10, 10]);
  const cells = Uint32Array.from([0, 1, 2, 1, 3, 2]);
  it('fills both triangles, interpolates the value and tags the nearest vertex', () => {
    const ext = pointsExtent(points);
    const r = rasterMesh(points, cells, paint([0, 1, 1, 0]), ext, fitView(ext), 20, 20);
    const drawn = r.ids.filter((x) => x >= 0).length;
    expect(drawn).toBeGreaterThan(380);
    expect(r.ids[19 * 20 + 0]).toBe(0); // bottom-left pixel: world (0, 0) is vertex 0
    expect(r.ids[0 * 20 + 19]).toBe(3); // top-right: vertex 3
  });
  it('a triangle smaller than a pixel still marks a pixel', () => {
    const p = Float32Array.from([0, 0, 0.01, 0, 0, 0.01, 10, 10]);
    const ext = pointsExtent(p);
    const r = rasterMesh(p, Uint32Array.from([0, 1, 2]), paint([0, 1, 0.5, 0]), ext, fitView(ext), 20, 20);
    expect(r.ids.filter((x) => x >= 0).length).toBe(1);
  });
  it('the largest committed mesh (airfrans, about 175,000 points) rasterizes at 900 x 560 within a second', async () => {
    const { bundle, doc } = await readBundle({ label: 'airfrans/e1e-3', caseId: 'airfrans', tag: 'e1e-3', root: BAKE });
    const pts = bundle.raw('points');
    const ext = pointsExtent(pts);
    const t0 = performance.now();
    const r = rasterMesh(pts, bundle.raw('cells'), paint(bundle.values('truth'), doc.variable.min, doc.variable.max), ext, fitView(ext), 900, 560);
    const ms = performance.now() - t0;
    expect(r.ids.filter((x) => x >= 0).length).toBeGreaterThan(10000);
    expect(ms).toBeLessThan(1000);
  });
});

describe('point cloud and globe', () => {
  it('a point cloud marks a square per point', () => {
    const pts = Float32Array.from([0, 0, 10, 10]);
    const ext = pointsExtent(pts);
    const r = rasterPoints(pts, paint([0, 1]), ext, fitView(ext), 30, 30, 3);
    expect(r.ids.filter((x) => x === 0).length).toBeGreaterThanOrEqual(2);
    expect(r.ids.filter((x) => x === 1).length).toBeGreaterThanOrEqual(2);
  });
  it('the centre of the globe shows the grid cell at the centre longitude and latitude, and the corners are outside the disc', () => {
    const lat = Float64Array.from({ length: 19 }, (_, i) => -90 + i * 10);
    const lon = Float64Array.from({ length: 36 }, (_, i) => i * 10);
    const values = new Float64Array(19 * 36);
    const r = rasterGlobe(lat, lon, paint(values), { lon0: 90, lat0: 20, zoom: 1 }, 101, 101);
    const centre = r.ids[50 * 101 + 50];
    expect(Math.floor(centre / 36)).toBe(lat.indexOf(20));
    expect(centre % 36).toBe(9);
    expect(r.ids[0]).toBe(-1);
    // the north pole is visible at lat0 = 90
    const pole = rasterGlobe(lat, lon, paint(values), { lon0: 0, lat0: 90, zoom: 1 }, 101, 101);
    expect(Math.floor(pole.ids[50 * 101 + 50] / 36)).toBe(18);
  });
  it('wraps a longitude grid that starts below zero and a descending latitude axis', () => {
    const lat = Float64Array.from({ length: 5 }, (_, i) => 40 - i * 20);
    const lon = Float64Array.from({ length: 4 }, (_, i) => -180 + i * 90);
    const r = rasterGlobe(lat, lon, paint(new Float64Array(20)), { lon0: -90, lat0: 0, zoom: 1 }, 51, 51);
    const centre = r.ids[25 * 51 + 25];
    expect(centre % 4).toBe(1);
    expect(Math.floor(centre / 4)).toBe(2);
  });
});

describe('overlays', () => {
  it('boundaries are drawn where the key changes, and nowhere inside a patch', () => {
    const rowAxis = [0, 1, 2, 3];
    const colAxis = [0, 1, 2, 3];
    const key = leafKeyFromRects([0, 0, 4, 2, 0, 2, 4, 2], 4, 4);
    expect(Array.from(key.slice(0, 4))).toEqual([0, 0, 1, 1]);
    const r = rasterGrid(rowAxis, colAxis, paint(new Float64Array(16)), fitView(gridExtent(rowAxis, colAxis)), 40, 40);
    const marker = 0xff00ff00;
    const n = drawBoundaries(r, key, marker);
    expect(n).toBeGreaterThan(30);
    expect(n).toBeLessThan(60);
    expect(r.pixels[20 * 40 + 19] === marker || r.pixels[20 * 40 + 20] === marker).toBe(true);
    expect(r.pixels[20 * 40 + 5]).not.toBe(marker);
  });
  it('tinting by key changes the pixels of keys with different values differently', () => {
    const rowAxis = [0, 1];
    const colAxis = [0, 1];
    const r = rasterGrid(rowAxis, colAxis, paint(new Float64Array(4)), fitView(gridExtent(rowAxis, colAxis)), 10, 10);
    const before = r.pixels[0];
    tintByKey(r, Int32Array.from([0, 1, 0, 1]), Float64Array.from([0.5, 1]), VIRIDIS, 0, 1, 0.5);
    expect(r.pixels[0]).not.toBe(before);
    expect(r.pixels[9]).not.toBe(r.pixels[0]);
  });
  it('scaleOf fits the extent in the stage', () => {
    expect(scaleOf({ minX: 0, maxX: 8, minY: 0, maxY: 3 }, { cx: 4, cy: 1.5, zoom: 1 }, 80, 30)).toBe(10);
  });
});
