// The rules behind the views, pure and tested: which arrays a view needs and which it lacks, the selection of a patch, the
// numbers of each layer of a patch (V2), the measured error of each prefix (V4), the rate-distortion curves (V3), the
// decision table and its recommendation (V6), the spectrum ratios and the pruning record. Every number returned is read from
// an array of the bundle or a cell of the matrix, or computed from them here; none is a constant.
import type { BundleData } from '../api/artifacts';
import { groupByRegion } from '../engine/recovery';
import type { CaseBundle, MatrixCell, MatrixMethod, MethodMatrix, Text } from '../lib/contract.types';

// ---------------------------------------------------------------------------------------------------------------- selection

/** A patch the reader picked in V1: a leaf of the tessellation (`l12`) or an integral region (`r3`). */
export interface Selection {
  kind: 'leaf' | 'region';
  id: number;
}

export const formatSelection = (s: Selection): string => `${s.kind === 'leaf' ? 'l' : 'r'}${s.id}`;

export function parseSelection(text: string | null | undefined): Selection | null {
  const m = /^([lr])(\d+)$/.exec(text ?? '');
  return m ? { kind: m[1] === 'l' ? 'leaf' : 'region', id: Number(m[2]) } : null;
}

// --------------------------------------------------------------------------------------------------------------- availability

export type ViewNeed = 'prefixes' | 'tessellation' | 'pruning' | 'spectrum' | 'geometry' | 'patch';

/** The names of the arrays a view needs that the bundle lacks; `ok` when it lacks none. */
export function availability(view: ViewNeed, data: BundleData): { ok: boolean; missing: string[] } {
  const { doc, bundle } = data;
  let need: string[];
  switch (view) {
    case 'prefixes':
      // no prefix in the description: the arrays the export writes are named prefix.<q>
      if (doc.prefixes.length === 0) return { ok: false, missing: ['prefix.<q>'] };
      need = doc.prefixes.map((p) => p.array);
      break;
    case 'tessellation':
      need = [doc.domain.kind === 'grid' || doc.domain.kind === 'latlon' ? 'tess.rect' : 'tess.leaf', 'tess.bits'];
      break;
    case 'pruning':
      need = ['prune.parent', 'prune.depth', 'prune.j_leaf', 'prune.j_split', 'prune.leaf'];
      break;
    case 'spectrum':
      need = ['spectrum.k', 'spectrum.truth', `spectrum.${doc.description.codec_id}`];
      break;
    case 'geometry':
      need = { grid: (doc.domain.shape ?? []).map((_, d) => `axis.${d}`), latlon: ['lat', 'lon'], mesh2d: ['points', 'cells'], pointcloud: ['points'] }[doc.domain.kind];
      break;
    case 'patch':
      need = ['truth', 'recovered', 'labels', 'v0', 'box', 'weights', 'targets'];
      break;
  }
  const missing = bundle.missing(need);
  return { ok: missing.length === 0, missing };
}

// ---------------------------------------------------------------------------------------------------------------- patches

/** The indices of the values of a patch: the values of a leaf (tess.leaf) or of an integral region (labels). */
export function regionStats(data: BundleData, sel: Selection): { count: number; indices: Uint32Array } {
  const { bundle } = data;
  const key = sel.kind === 'leaf' ? (bundle.has('tess.leaf') ? bundle.raw('tess.leaf') : null) : bundle.raw('labels');
  if (!key) return { count: 0, indices: new Uint32Array(0) };
  let count = 0;
  for (let i = 0; i < key.length; i += 1) if (key[i] === sel.id) count += 1;
  const indices = new Uint32Array(count);
  let j = 0;
  for (let i = 0; i < key.length; i += 1) if (key[i] === sel.id) indices[j++] = i;
  return { count, indices };
}

export interface LayerNumber {
  id: string;
  label: Text;
  value: number | null;
  unit?: string;
}

export interface Layer {
  id: 'gain' | 'prefixes' | 'residual' | 'base' | 'projected' | 'integral';
  title: Text;
  /** The arrays this layer reads that the bundle lacks, by name; empty when it can be shown. */
  missing: string[];
  /** A note when the layer needs the selection to be of the other kind (a leaf for the gain). */
  needs?: 'leaf';
  numbers: LayerNumber[];
}

const t = (en: string, es: string): Text => ({ en, es });

function maxAbs(a: ArrayLike<number>, b: ArrayLike<number>, idx: Uint32Array): number {
  let m = 0;
  for (let j = 0; j < idx.length; j += 1) m = Math.max(m, Math.abs(a[idx[j]] - b[idx[j]]));
  return m;
}

/** The layers of one patch, in the order of the recovery, each with the numbers of the patch. `live` is the live lane's recovered field. */
export function patchLayers(data: BundleData, sel: Selection, live: Float64Array | null): Layer[] {
  const { bundle, doc } = data;
  const { indices } = regionStats(data, sel);
  const truth = bundle.values('truth');
  const unit = doc.variable.unit;
  const layers: Layer[] = [];

  const gainMissing = bundle.missing(['tess.mean', 'tess.gain']);
  const gain: Layer = { id: 'gain', title: t('Mean and gain', 'Media y ganancia'), missing: gainMissing, numbers: [] };
  if (gainMissing.length === 0) {
    if (sel.kind === 'leaf') {
      gain.numbers = [
        { id: 'mean', label: t('Decoded mean', 'Media decodificada'), value: bundle.values('tess.mean')[sel.id] ?? null, unit },
        { id: 'gain', label: t('Decoded gain', 'Ganancia decodificada'), value: bundle.values('tess.gain')[sel.id] ?? null, unit },
      ];
      if (bundle.has('tess.levels')) gain.numbers.push({ id: 'levels', label: t('Quantizer levels', 'Niveles del cuantizador'), value: bundle.raw('tess.levels')[sel.id] ?? null });
      if (bundle.has('tess.bits')) gain.numbers.push({ id: 'bits', label: t('Bits of the patch', 'Bits del parche'), value: bundle.values('tess.bits')[sel.id] ?? null, unit: 'bit' });
    } else gain.needs = 'leaf';
  }
  layers.push(gain);

  const pm = availability('prefixes', data);
  layers.push({
    id: 'prefixes',
    title: t('Prefix decodes', 'Decodificaciones por prefijo'),
    missing: pm.missing,
    numbers: pm.ok
      ? doc.prefixes.map((p, q) => ({ id: `prefix.${q}`, label: t(`Max error after level ${p.level}`, `Error máximo tras el nivel ${p.level}`), value: maxAbs(bundle.values(p.array), truth, indices), unit }))
      : [],
  });

  const rm = bundle.missing(['residual.codes']);
  const codes = rm.length === 0 ? bundle.raw('residual.codes') : null;
  let nonzero = 0;
  let top = 0;
  if (codes) for (const i of indices) {
    if (codes[i] !== 0) nonzero += 1;
    top = Math.max(top, Math.abs(codes[i]));
  }
  layers.push({
    id: 'residual',
    title: t('Residual codes', 'Códigos del residuo'),
    missing: rm,
    numbers: codes
      ? [
          { id: 'nonzero', label: t('Nonzero codes', 'Códigos no nulos'), value: nonzero },
          { id: 'top', label: t('Largest code magnitude', 'Mayor magnitud de código'), value: top },
        ]
      : [],
  });

  const v0 = bundle.values('v0');
  const box = bundle.values('box');
  let boxTop = 0;
  let v0Sum = 0;
  for (const i of indices) {
    boxTop = Math.max(boxTop, box[i]);
    v0Sum += v0[i];
  }
  layers.push({
    id: 'base',
    title: t('Base decode and its box', 'Decodificación base y su caja'),
    missing: [],
    numbers: [
      { id: 'v0mean', label: t('Mean of the base decode', 'Media de la decodificación base'), value: indices.length ? v0Sum / indices.length : null, unit },
      { id: 'v0err', label: t('Max error of the base decode', 'Error máximo de la decodificación base'), value: maxAbs(v0, truth, indices), unit },
      { id: 'box', label: t('Box half-width', 'Semiancho de la caja'), value: boxTop, unit },
    ],
  });

  const recovered = live ?? bundle.values('recovered');
  layers.push({
    id: 'projected',
    title: t('Projected value', 'Valor proyectado'),
    missing: [],
    numbers: [
      { id: 'err', label: t('Max error of the projected value', 'Error máximo del valor proyectado'), value: maxAbs(recovered, truth, indices), unit },
      { id: 'shift', label: t('Largest shift from the base decode', 'Mayor desplazamiento desde la base'), value: maxAbs(recovered, v0, indices), unit },
    ],
  });

  // the region that holds the patch: its target integral against the achieved one
  const labels = bundle.raw('labels');
  const region = sel.kind === 'region' ? sel.id : indices.length ? labels[indices[0]] : null;
  const integral: Layer = { id: 'integral', title: t('Region integral', 'Integral de la región'), missing: [], numbers: [] };
  if (region !== null) {
    const w = bundle.values('weights');
    let achieved = 0;
    for (let i = 0; i < labels.length; i += 1) if (labels[i] === region) achieved += w[i] * recovered[i];
    integral.numbers = [
      { id: 'target', label: t(`Target integral of region ${region}`, `Integral objetivo de la región ${region}`), value: bundle.values('targets')[region] ?? null, unit },
      { id: 'achieved', label: t('Achieved integral', 'Integral alcanzada'), value: achieved, unit },
    ];
  }
  layers.push(integral);
  return layers;
}

// ----------------------------------------------------------------------------------------------------------------- prefixes

export interface PrefixRow {
  level: number;
  bits: number;
  bitsPerValue: number;
  /** The certified bound of the field at this prefix (the description's). */
  bound: number;
  /** The max |prefix decode - truth| over the field, or over the patch when one is given; computed here from the arrays. */
  measured: number;
  array: string;
}

export function prefixMeasured(data: BundleData, sel: Selection | null = null): PrefixRow[] {
  const { doc, bundle } = data;
  if (!availability('prefixes', data).ok) return [];
  const truth = bundle.values('truth');
  const idx = sel ? regionStats(data, sel).indices : null;
  return doc.prefixes.map((p) => {
    const arr = bundle.values(p.array);
    let m = 0;
    if (idx) m = maxAbs(arr, truth, idx);
    else for (let i = 0; i < arr.length; i += 1) m = Math.max(m, Math.abs(arr[i] - truth[i]));
    return { level: p.level, bits: p.bits, bitsPerValue: p.bits / doc.domain.n_values, bound: p.bound, measured: m, array: p.array };
  });
}

/** The certified bound at each prefix: the field's, or the selected leaf's row of tess.bounds. */
export function prefixBand(data: BundleData, leaf: number | null): number[] {
  const { doc, bundle } = data;
  if (leaf === null || !bundle.has('tess.bounds')) return doc.prefixes.map((p) => p.bound);
  const q = bundle.decl('tess.bounds').shape[1];
  const all = bundle.values('tess.bounds');
  return Array.from({ length: q }, (_, j) => all[leaf * q + j]);
}

// --------------------------------------------------------------------------------------------------------------- spectrum, pruning

export function spectrumRatios(data: BundleData): { k: number[]; series: { method_id: string; ratio: (number | null)[] }[] } | null {
  const { bundle, doc } = data;
  if (bundle.missing(['spectrum.k', 'spectrum.truth']).length) return null;
  const truth = bundle.values('spectrum.truth');
  const series = doc.methods
    .filter((m) => bundle.has(`spectrum.${m.method_id}`))
    .map((m) => {
      const a = bundle.values(`spectrum.${m.method_id}`);
      return { method_id: m.method_id, ratio: Array.from(a, (x, i) => (truth[i] > 0 ? x / truth[i] : null)) };
    });
  return series.length ? { k: Array.from(bundle.values('spectrum.k')), series } : null;
}

export interface PruneNode {
  id: number;
  parent: number;
  depth: number;
  jLeaf: number;
  jSplit: number;
  /** True when the node was kept as a leaf. */
  leaf: boolean;
  rect: [number, number, number, number] | null;
}

export function pruneNodes(data: BundleData): PruneNode[] | null {
  if (!availability('pruning', data).ok) return null;
  const { bundle } = data;
  const parent = bundle.raw('prune.parent');
  const depth = bundle.raw('prune.depth');
  const jl = bundle.values('prune.j_leaf');
  const js = bundle.values('prune.j_split');
  const leaf = bundle.raw('prune.leaf');
  const rect = bundle.has('prune.rect') ? bundle.raw('prune.rect') : null;
  return Array.from({ length: parent.length }, (_, id) => ({
    id,
    parent: parent[id],
    depth: depth[id],
    jLeaf: jl[id],
    jSplit: js[id],
    leaf: leaf[id] === 1,
    rect: rect ? [rect[id * 4], rect[id * 4 + 1], rect[id * 4 + 2], rect[id * 4 + 3]] : null,
  }));
}

export interface StreamBits {
  name: string;
  role: string;
  bits: number;
  bitsPerValue: number;
}

export function streamBreakdown(doc: CaseBundle): StreamBits[] {
  return doc.description.streams.map((s) => ({ ...s, bitsPerValue: s.bits / doc.domain.n_values }));
}

// -------------------------------------------------------------------------------------------------------- V3 and V6, the matrix

export type DistortionMetric = 'max-err' | 'rel-l2';

export interface CurvePoint {
  tag: string;
  x: number;
  y: number;
  ciLow: number;
  ciHigh: number;
}

export interface Curve {
  method_id: string;
  name: Text;
  family: MatrixMethod['family'];
  points: CurvePoint[];
}

/** One curve per method with measured cells in the case: bits per value against the distortion, loosest bound first. */
export function rdCurves(matrix: MethodMatrix, caseId: string, metric: DistortionMetric): Curve[] {
  const order = new Map(matrix.bounds.map((b, i) => [b.tag, i]));
  return matrix.methods.flatMap((method) => {
    const points = matrix.cells
      .filter((c) => c.case_id === caseId && c.method_id === method.method_id && c.status === 'measured' && c.bpv !== null)
      .sort((a, b) => (order.get(a.bound) ?? 0) - (order.get(b.bound) ?? 0))
      .flatMap((c): CurvePoint[] => {
        const y = metric === 'max-err' ? c.max_err_over_eps : (c.rel_l2?.median ?? null);
        return y === null || c.bpv === null ? [] : [{ tag: c.bound, x: c.bpv.median, y, ciLow: c.bpv.ci_low, ciHigh: c.bpv.ci_high }];
      });
    return points.length ? [{ method_id: method.method_id, name: method.name, family: method.family, points }] : [];
  });
}

export type Requirement = 'bound' | 'integrals' | 'prefixes';

export interface DecisionRow {
  method_id: string;
  name: Text;
  family: MatrixMethod['family'];
  bpv: { median: number; ci_low: number; ci_high: number };
  maxErrOverEps: number;
  integralErrOverTau: number | null;
  meets: boolean;
}

/**
 * Whether a measured cell meets a requirement. Bound only: the largest error is at most eps. Bound and integrals: also every
 * region integral within tau. Prefix bounds: the bound holds and the method's description carries certified prefixes, which the
 * matrix declares through the family `tessellation`.
 */
export function meets(req: Requirement, method: MatrixMethod, cell: MatrixCell): boolean {
  const bound = cell.max_err_over_eps !== null && cell.max_err_over_eps <= 1;
  if (req === 'bound') return bound;
  if (req === 'integrals') return bound && cell.integral_err_over_tau !== null && cell.integral_err_over_tau <= 1;
  return bound && method.family === 'tessellation';
}

export function decisionRows(matrix: MethodMatrix, caseId: string, bound: string, req: Requirement): { rows: DecisionRow[]; recommended: string | null } {
  const rows: DecisionRow[] = matrix.methods.flatMap((method) => {
    const cell = matrix.cells.find((c) => c.case_id === caseId && c.method_id === method.method_id && c.bound === bound);
    if (!cell || cell.status !== 'measured' || cell.bpv === null || cell.max_err_over_eps === null) return [];
    return [{ method_id: method.method_id, name: method.name, family: method.family, bpv: cell.bpv, maxErrOverEps: cell.max_err_over_eps, integralErrOverTau: cell.integral_err_over_tau, meets: meets(req, method, cell) }];
  });
  let best: DecisionRow | null = null;
  for (const r of rows) if (r.meets && (best === null || r.bpv.median < best.bpv.median)) best = r;
  return { rows, recommended: best?.method_id ?? null };
}

export function sortRows(rows: DecisionRow[], by: 'bits' | 'name', lang: 'en' | 'es'): DecisionRow[] {
  const out = [...rows];
  if (by === 'bits') out.sort((a, b) => a.bpv.median - b.bpv.median);
  else out.sort((a, b) => a.name[lang].localeCompare(b.name[lang], lang));
  return out;
}

/** The regions of a bundle grouped, for the views that walk them. */
export const regionsOf = (data: BundleData) => groupByRegion(data.bundle.raw('labels'), data.bundle.decl('targets').shape[0]);

/** The integral region that holds a selection: itself for a region, the region of the leaf's first value for a leaf. */
export function regionOf(data: BundleData, sel: Selection): number | null {
  if (sel.kind === 'region') return sel.id;
  const { indices } = regionStats(data, sel);
  return indices.length ? data.bundle.raw('labels')[indices[0]] : null;
}
