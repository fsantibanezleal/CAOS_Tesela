// Software rasterizers of the field views. Each paints the field into an RGBA buffer at the size of the stage (that is the
// decimation: a 180,000-point mesh costs one pass over its triangles and one write per pixel, never a draw call per
// triangle) and returns, beside the pixels, the index of the value under every pixel, so a click selects what it hits and
// the overlays (patch boundaries, shading by bits) read the same buffer. Pure functions on typed arrays, tested in node.
import { lutIndex, pack } from './colors';

export interface Extent {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

/** The viewport: the world point at the centre of the stage and the zoom (1 fits the extent in the stage). */
export interface View {
  cx: number;
  cy: number;
  zoom: number;
}

export interface Raster {
  width: number;
  height: number;
  pixels: Uint32Array;
  /** Index of the value under each pixel, -1 where the field is not drawn. */
  ids: Int32Array;
}

export const BACKGROUND = pack(0, 0, 0, 0);

export function fitView(extent: Extent): View {
  return { cx: (extent.minX + extent.maxX) / 2, cy: (extent.minY + extent.maxY) / 2, zoom: 1 };
}

/** Pixels per world unit: the extent fits the stage at zoom 1, the aspect kept. */
export function scaleOf(extent: Extent, view: View, width: number, height: number): number {
  const w = Math.max(extent.maxX - extent.minX, 1e-300);
  const h = Math.max(extent.maxY - extent.minY, 1e-300);
  return view.zoom * Math.min(width / w, height / h);
}

export const toWorld = (view: View, s: number, width: number, height: number, px: number, py: number): [number, number] => [view.cx + (px - width / 2) / s, view.cy - (py - height / 2) / s];
export const toPixel = (view: View, s: number, width: number, height: number, x: number, y: number): [number, number] => [width / 2 + (x - view.cx) * s, height / 2 - (y - view.cy) * s];

export interface Paint {
  values: ArrayLike<number>;
  lut: Uint32Array;
  lo: number;
  hi: number;
}

function blank(width: number, height: number): Raster {
  return { width, height, pixels: new Uint32Array(width * height).fill(BACKGROUND), ids: new Int32Array(width * height).fill(-1) };
}

/** Index of the entry of a monotone array (either direction) nearest to x. */
export function nearestIndex(axis: ArrayLike<number>, x: number): number {
  const n = axis.length;
  if (n === 1) return 0;
  const asc = axis[n - 1] >= axis[0];
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if ((axis[mid] <= x) === asc) lo = mid;
    else hi = mid;
  }
  return Math.abs(axis[lo] - x) <= Math.abs(axis[hi] - x) ? lo : hi;
}

/** The world extent of a grid drawn with row 0 at the top: x from the column axis, y from the negated row axis. */
export function gridExtent(rowAxis: ArrayLike<number>, colAxis: ArrayLike<number>): Extent {
  const half = (a: ArrayLike<number>) => (a.length > 1 ? Math.abs(a[a.length - 1] - a[0]) / (2 * (a.length - 1)) : 0.5);
  const hr = half(rowAxis);
  const hc = half(colAxis);
  const r0 = Math.min(rowAxis[0], rowAxis[rowAxis.length - 1]);
  const r1 = Math.max(rowAxis[0], rowAxis[rowAxis.length - 1]);
  const c0 = Math.min(colAxis[0], colAxis[colAxis.length - 1]);
  const c1 = Math.max(colAxis[0], colAxis[colAxis.length - 1]);
  return { minX: c0 - hc, maxX: c1 + hc, minY: -(r1 + hr), maxY: -(r0 - hr) };
}

/** A regular grid as an image at its physical aspect: each pixel takes the cell whose centre is nearest. */
export function rasterGrid(rowAxis: ArrayLike<number>, colAxis: ArrayLike<number>, paint: Paint, view: View, width: number, height: number): Raster {
  const out = blank(width, height);
  const ext = gridExtent(rowAxis, colAxis);
  const s = scaleOf(ext, view, width, height);
  const cols = new Int32Array(width).fill(-1);
  const rows = new Int32Array(height).fill(-1);
  for (let px = 0; px < width; px += 1) {
    const x = view.cx + (px + 0.5 - width / 2) / s;
    if (x >= ext.minX && x <= ext.maxX) cols[px] = nearestIndex(colAxis, x);
  }
  for (let py = 0; py < height; py += 1) {
    const y = view.cy - (py + 0.5 - height / 2) / s;
    if (y >= ext.minY && y <= ext.maxY) rows[py] = nearestIndex(rowAxis, -y);
  }
  const nCols = colAxis.length;
  for (let py = 0; py < height; py += 1) {
    const row = rows[py];
    if (row < 0) continue;
    for (let px = 0; px < width; px += 1) {
      const col = cols[px];
      if (col < 0) continue;
      const id = row * nCols + col;
      out.pixels[py * width + px] = paint.lut[lutIndex(paint.values[id], paint.lo, paint.hi)];
      out.ids[py * width + px] = id;
    }
  }
  return out;
}

/** The world extent of a set of points (x, y interleaved). */
export function pointsExtent(points: ArrayLike<number>): Extent {
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (let i = 0; i < points.length; i += 2) {
    const x = points[i];
    const y = points[i + 1];
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  return { minX, maxX, minY, maxY };
}

/** Triangles over value points, the value interpolated across each by barycentric weights; a triangle under a pixel still marks one. */
export function rasterMesh(points: ArrayLike<number>, cells: ArrayLike<number>, paint: Paint, extent: Extent, view: View, width: number, height: number): Raster {
  const out = blank(width, height);
  const s = scaleOf(extent, view, width, height);
  const ox = width / 2 - view.cx * s;
  const oy = height / 2 + view.cy * s;
  const { values, lut, lo, hi } = paint;
  for (let t = 0; t < cells.length; t += 3) {
    const a = cells[t];
    const b = cells[t + 1];
    const c = cells[t + 2];
    const ax = ox + points[2 * a] * s;
    const ay = oy - points[2 * a + 1] * s;
    const bx = ox + points[2 * b] * s;
    const by = oy - points[2 * b + 1] * s;
    const cx = ox + points[2 * c] * s;
    const cy = oy - points[2 * c + 1] * s;
    const x0 = Math.max(0, Math.floor(Math.min(ax, bx, cx)));
    const x1 = Math.min(width - 1, Math.ceil(Math.max(ax, bx, cx)));
    const y0 = Math.max(0, Math.floor(Math.min(ay, by, cy)));
    const y1 = Math.min(height - 1, Math.ceil(Math.max(ay, by, cy)));
    if (x1 < x0 || y1 < y0) continue;
    const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (Math.abs(det) < 1e-12) {
      // a sliver: mark the pixel of its first corner
      const px = Math.round(ax);
      const py = Math.round(ay);
      if (px >= 0 && px < width && py >= 0 && py < height) {
        out.pixels[py * width + px] = lut[lutIndex(values[a], lo, hi)];
        out.ids[py * width + px] = a;
      }
      continue;
    }
    const inv = 1 / det;
    let any = false;
    for (let py = y0; py <= y1; py += 1) {
      for (let px = x0; px <= x1; px += 1) {
        const qx = px + 0.5;
        const qy = py + 0.5;
        const w0 = ((by - cy) * (qx - cx) + (cx - bx) * (qy - cy)) * inv;
        const w1 = ((cy - ay) * (qx - cx) + (ax - cx) * (qy - cy)) * inv;
        const w2 = 1 - w0 - w1;
        if (w0 < -1e-9 || w1 < -1e-9 || w2 < -1e-9) continue;
        any = true;
        const v = w0 * values[a] + w1 * values[b] + w2 * values[c];
        const p = py * width + px;
        out.pixels[p] = lut[lutIndex(v, lo, hi)];
        out.ids[p] = w0 >= w1 && w0 >= w2 ? a : w1 >= w2 ? b : c;
      }
    }
    if (!any) {
      // a triangle smaller than a pixel that covers no pixel centre still marks the pixel of its centroid
      const px = Math.floor((ax + bx + cx) / 3);
      const py = Math.floor((ay + by + cy) / 3);
      if (px >= 0 && px < width && py >= 0 && py < height) {
        out.pixels[py * width + px] = lut[lutIndex(values[a], lo, hi)];
        out.ids[py * width + px] = a;
      }
    }
  }
  return out;
}

/** A point cloud: one square of `size` pixels per point; nearer-drawn points come later. */
export function rasterPoints(points: ArrayLike<number>, paint: Paint, extent: Extent, view: View, width: number, height: number, size = 3): Raster {
  const out = blank(width, height);
  const s = scaleOf(extent, view, width, height);
  const ox = width / 2 - view.cx * s;
  const oy = height / 2 + view.cy * s;
  const n = points.length / 2;
  for (let i = 0; i < n; i += 1) {
    const px = Math.round(ox + points[2 * i] * s - size / 2);
    const py = Math.round(oy - points[2 * i + 1] * s - size / 2);
    const color = paint.lut[lutIndex(paint.values[i], paint.lo, paint.hi)];
    for (let dy = 0; dy < size; dy += 1) {
      for (let dx = 0; dx < size; dx += 1) {
        const x = px + dx;
        const y = py + dy;
        if (x < 0 || x >= width || y < 0 || y >= height) continue;
        out.pixels[y * width + x] = color;
        out.ids[y * width + x] = i;
      }
    }
  }
  return out;
}

export interface Globe {
  /** Longitude and latitude of the point facing the viewer, degrees. */
  lon0: number;
  lat0: number;
  zoom: number;
}

const RAD = Math.PI / 180;

/** The sphere grid on an orthographic globe: each pixel of the disc takes the grid cell nearest to the point of the sphere it shows. */
export function rasterGlobe(lat: ArrayLike<number>, lon: ArrayLike<number>, paint: Paint, globe: Globe, width: number, height: number, background = BACKGROUND): Raster {
  const out = blank(width, height);
  const radius = (Math.min(width, height) / 2) * 0.94 * globe.zoom;
  const cx = width / 2;
  const cy = height / 2;
  const sinLat0 = Math.sin(globe.lat0 * RAD);
  const cosLat0 = Math.cos(globe.lat0 * RAD);
  const nLon = lon.length;
  const lonStart = lon[0];
  const lonStep = nLon > 1 ? (lon[nLon - 1] - lon[0]) / (nLon - 1) : 360;
  void background;
  for (let py = 0; py < height; py += 1) {
    const y = (cy - (py + 0.5)) / radius;
    for (let px = 0; px < width; px += 1) {
      const x = ((px + 0.5) - cx) / radius;
      const rho2 = x * x + y * y;
      if (rho2 > 1) continue;
      const z = Math.sqrt(1 - rho2);
      // inverse orthographic: the sphere point under the pixel, then its latitude and longitude
      const sinLat = z * sinLat0 + y * cosLat0;
      const latP = Math.asin(Math.max(-1, Math.min(1, sinLat))) / RAD;
      const lonP = globe.lon0 + Math.atan2(x, z * cosLat0 - y * sinLat0) / RAD;
      const row = nearestIndex(lat, latP);
      // wrap the longitude into the grid's own range, then take the nearest column
      let d = (lonP - lonStart) % 360;
      if (d < 0) d += 360;
      let col = Math.round(d / (lonStep > 0 ? lonStep : 360 / nLon));
      if (col >= nLon) col -= nLon;
      if (col < 0) col = 0;
      const id = row * nLon + col;
      const p = py * width + px;
      out.pixels[p] = paint.lut[lutIndex(paint.values[id], paint.lo, paint.hi)];
      out.ids[p] = id;
    }
  }
  return out;
}

/** The value index under the globe's pixel, or -1 outside the disc (shared by the click and the hover). */
export const idAt = (r: Raster, px: number, py: number): number => (px < 0 || py < 0 || px >= r.width || py >= r.height ? -1 : r.ids[Math.floor(py) * r.width + Math.floor(px)]);

/** The leaf of every cell of a grid from the `tess.rect` rows (row origin, column origin, rows, columns). */
export function leafKeyFromRects(rect: ArrayLike<number>, nRows: number, nCols: number): Int32Array {
  const key = new Int32Array(nRows * nCols).fill(-1);
  for (let k = 0; k < rect.length / 4; k += 1) {
    const r0 = rect[4 * k];
    const c0 = rect[4 * k + 1];
    const nr = rect[4 * k + 2];
    const nc = rect[4 * k + 3];
    for (let r = r0; r < Math.min(nRows, r0 + nr); r += 1) for (let c = c0; c < Math.min(nCols, c0 + nc); c += 1) key[r * nCols + c] = k;
  }
  return key;
}

/** Draws a one-pixel line wherever the key (a region or a leaf of each value) changes between neighbouring pixels. */
export function drawBoundaries(r: Raster, key: ArrayLike<number>, color: number): number {
  const { width, height, ids, pixels } = r;
  let drawn = 0;
  for (let py = 0; py < height - 1; py += 1) {
    for (let px = 0; px < width - 1; px += 1) {
      const p = py * width + px;
      const a = ids[p];
      if (a < 0) continue;
      const right = ids[p + 1];
      const down = ids[p + width];
      if ((right >= 0 && key[right] !== key[a]) || (down >= 0 && key[down] !== key[a])) {
        pixels[p] = color;
        drawn += 1;
      }
    }
  }
  return drawn;
}

/** Tints each pixel toward a per-key colour (the bits of the patch) by `alpha`, 0 to 1. */
export function tintByKey(r: Raster, key: ArrayLike<number>, perKey: ArrayLike<number>, lut: Uint32Array, lo: number, hi: number, alpha: number): void {
  const { ids, pixels } = r;
  const a = Math.round(alpha * 256);
  for (let p = 0; p < pixels.length; p += 1) {
    const id = ids[p];
    if (id < 0) continue;
    const k = key[id];
    if (k < 0) continue;
    const t = lut[lutIndex(perKey[k], lo, hi)];
    const base = pixels[p];
    const rr = ((base & 255) * (256 - a) + (t & 255) * a) >> 8;
    const gg = (((base >> 8) & 255) * (256 - a) + ((t >> 8) & 255) * a) >> 8;
    const bb = (((base >> 16) & 255) * (256 - a) + ((t >> 16) & 255) * a) >> 8;
    pixels[p] = pack(rr, gg, bb);
  }
}

/** Marks the pixels of one key (the selected patch) with a thick outline: the pixels of the key that touch another key or the border. */
export function outlineKey(r: Raster, key: ArrayLike<number>, which: number, color: number, thickness = 2): void {
  const { width, height, ids, pixels } = r;
  const inside = (x: number, y: number) => x >= 0 && y >= 0 && x < width && y < height && ids[y * width + x] >= 0 && key[ids[y * width + x]] === which;
  for (let py = 0; py < height; py += 1) {
    for (let px = 0; px < width; px += 1) {
      if (!inside(px, py)) continue;
      let edge = false;
      for (let d = 1; d <= thickness && !edge; d += 1) edge = !inside(px - d, py) || !inside(px + d, py) || !inside(px, py - d) || !inside(px, py + d);
      if (edge) pixels[py * width + px] = color;
    }
  }
}
