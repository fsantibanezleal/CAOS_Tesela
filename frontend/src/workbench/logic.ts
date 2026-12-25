// The rules behind the views, pure and tested: which arrays a view needs and which it lacks, the selection of a patch, the
// numbers of each layer of a patch (V2), the measured error of each prefix (V4), the rate-distortion curves (V3), the
// decision table and its recommendation (V6), the spectrum ratios and the pruning record. Every number returned is read from
// an array of the bundle or a cell of the matrix, or computed from them here; none is a constant.
import type { BundleData } from '../api/artifacts';
import { offsetTable } from '../engine/offsets';
import { groupByRegion } from '../engine/recovery';
import type { Live } from './case-state';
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
      need = ['truth', 'recovered', 'labels', 'prediction', 'weights', 'residual.codes', 'offsets'];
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
  id: 'gain' | 'prefixes' | 'prediction' | 'codes' | 'recovered' | 'integral';
  title: Text;
  /** The arrays this layer reads that the bundle lacks, by name; empty when it can be shown. */
  missing: string[];
  /** A note when the layer needs the selection to be of the other kind (a leaf for the gain). */
  needs?: 'leaf';
  /** A sentence the layer says instead of, or besides, a drawn line (the Lorenzo base has no prediction). */
  note?: Text;
  numbers: LayerNumber[];
}

const t = (en: string, es: string): Text => ({ en, es });

function maxAbs(a: ArrayLike<number>, b: ArrayLike<number>, idx: Uint32Array): number {
  let m = 0;
  for (let j = 0; j < idx.length; j += 1) m = Math.max(m, Math.abs(a[idx[j]] - b[idx[j]]));
  return m;
}

/** True when the prediction is zero everywhere: a base that predicts its codes from their neighbours (Lorenzo). */
export function noPrediction(data: BundleData): boolean {
  return data.bundle.has('prediction') && data.bundle.values('prediction').every((v) => v === 0);
}

/** The layers of one patch, in the order of the recovery, each with the numbers of the patch. `live` is the live lane's answer. */
export function patchLayers(data: BundleData, sel: Selection, live: Live | null): Layer[] {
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

  const predictionMissing = bundle.missing(['prediction']);
  const prediction: Layer = { id: 'prediction', title: t('Prediction', 'Predicción'), missing: predictionMissing, numbers: [] };
  if (predictionMissing.length === 0) {
    if (noPrediction(data)) {
      prediction.note = t(
        'The Lorenzo base predicts each code from the codes of its neighbours, so there is no prediction of the values to draw.',
        'La base de Lorenzo predice cada código desde los códigos de sus vecinos, así que no hay predicción de los valores que dibujar.',
      );
    } else prediction.numbers = [{ id: 'prediction-error', label: t('Max error of the prediction', 'Error máximo de la predicción'), value: maxAbs(bundle.values('prediction'), truth, indices), unit }];
  }
  layers.push(prediction);

  // the region that holds the patch
  const labels = bundle.raw('labels');
  const region = sel.kind === 'region' ? sel.id : indices.length ? labels[indices[0]] : null;

  const liveCodes = live?.codes ?? null;
  const codeMissing = liveCodes ? [] : bundle.missing(['residual.codes', 'offsets']);
  const codes = codeMissing.length ? null : (liveCodes ?? bundle.raw('residual.codes'));
  const codesLayer: Layer = { id: 'codes', title: t('Codes and offset', 'Códigos y desplazamiento'), missing: codeMissing, numbers: [] };
  if (codes) {
    let zero = 0;
    for (const i of indices) if (codes[i] === 0) zero += 1;
    codesLayer.numbers = [{ id: 'zero', label: t('Codes that are zero', 'Códigos que son cero'), value: zero }];
    if (live?.k && live.step !== null && live.offsets && region !== null) {
      const j = live.offsets[region];
      codesLayer.numbers.push(
        { id: 'offset', label: t(`Offset of region ${region}`, `Desplazamiento de la región ${region}`), value: offsetTable(live.step, live.k)[j], unit },
        { id: 'offset-index', label: t(`Offset index j, of K = ${live.k}`, `Índice j del desplazamiento, de K = ${live.k}`), value: j },
      );
    }
  }
  layers.push(codesLayer);

  const recovered = live?.v ?? bundle.values('recovered');
  layers.push({
    id: 'recovered',
    title: t('Recovered value', 'Valor recuperado'),
    missing: [],
    numbers: [{ id: 'err', label: t('Max error of the recovered value', 'Error máximo del valor recuperado'), value: maxAbs(recovered, truth, indices), unit }],
  });

  // the integral of the region: of the source, of the recovery, and their difference over tau
  const integral: Layer = { id: 'integral', title: t('Region integral', 'Integral de la región'), missing: [], numbers: [] };
  if (region !== null) {
    const w = bundle.values('weights');
    let source = 0;
    let achieved = 0;
    for (let i = 0; i < labels.length; i += 1) if (labels[i] === region) {
      source += w[i] * truth[i];
      achieved += w[i] * recovered[i];
    }
    const tau = live?.tau ?? doc.bound.tau;
    integral.numbers = [
      { id: 'source', label: t(`Integral of the source, region ${region}`, `Integral de la fuente, región ${region}`), value: source, unit },
      { id: 'recovery', label: t('Integral of the recovery', 'Integral de la recuperación'), value: achieved, unit },
      { id: 'difference', label: t('Difference over tau', 'Diferencia sobre tau'), value: tau > 0 ? (achieved - source) / tau : 0 },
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

/** The tree the guard kept and its candidates as written, or null for a bundle that records no guard. */
export function guardOf(data: BundleData): NonNullable<CaseBundle['tessellation']['guard']> | null {
  return data.doc.tessellation.guard ?? null;
}

export interface ClassRow {
  k: number;
  /** The values of the class, counted in residual.class. */
  values: number;
  bits: number;
  bitsPerValue: number;
}

export interface Classes {
  rows: ClassRow[];
  mapBits: number;
  /** The bits of the residual: the symbols of every class and the map. */
  total: number;
  /** The map's share of the residual, 0 to 1. */
  mapShare: number;
}

/** The classes of the residual of the main description, or null when one table serves the whole field. */
export function classesOf(data: BundleData): Classes | null {
  const block = data.doc.classes;
  if (!block || !data.bundle.has('residual.class')) return null;
  const count = new Array<number>(block.n_classes).fill(0);
  const array = data.bundle.raw('residual.class');
  for (let i = 0; i < array.length; i += 1) count[array[i]] += 1;
  const rows = count.map((values, k) => ({ k, values, bits: block.bits[k], bitsPerValue: values > 0 ? block.bits[k] / values : 0 }));
  const total = block.map_bits + rows.reduce((s, r) => s + r.bits, 0);
  return { rows, mapBits: block.map_bits, total, mapShare: total > 0 ? block.map_bits / total : 0 };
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

export type DistortionMetric = 'max-err' | 'rel-l2' | 'spectrum';

export interface CurvePoint {
  tag: string;
  x: number;
  y: number;
  ciLow: number;
  ciHigh: number;
  /** The relative L2 errors of the cell, weighted by the quadrature and plain, for the hover line. */
  relL2Weighted: number | null;
  relL2: number | null;
}

export interface Curve {
  method_id: string;
  name: Text;
  family: MatrixMethod['family'];
  points: CurvePoint[];
}

/** The distortion of a cell on one measure; the L2 measure is the one with the quadrature weights (the plain one counts values, not area). */
function distortion(c: MatrixCell, metric: DistortionMetric): number | null {
  if (metric === 'max-err') return c.max_err_over_eps;
  if (metric === 'rel-l2') return c.rel_l2_weighted?.median ?? null;
  return c.spectrum_kept?.median ?? null;
}

/** One curve per method with measured cells in the case: bits per value against the distortion, loosest bound first. */
export function rdCurves(matrix: MethodMatrix, caseId: string, metric: DistortionMetric): Curve[] {
  const order = new Map(matrix.bounds.map((b, i) => [b.tag, i]));
  return matrix.methods.flatMap((method) => {
    const points = matrix.cells
      .filter((c) => c.case_id === caseId && c.method_id === method.method_id && c.status === 'measured' && c.bpv !== null)
      .sort((a, b) => (order.get(a.bound) ?? 0) - (order.get(b.bound) ?? 0))
      .flatMap((c): CurvePoint[] => {
        const y = distortion(c, metric);
        return y === null || c.bpv === null ? [] : [{ tag: c.bound, x: c.bpv.median, y, ciLow: c.bpv.ci_low, ciHigh: c.bpv.ci_high, relL2Weighted: c.rel_l2_weighted?.median ?? null, relL2: c.rel_l2?.median ?? null }];
      });
    return points.length ? [{ method_id: method.method_id, name: method.name, family: method.family, points }] : [];
  });
}

/** The band of the spectrum measure: a wavenumber is kept while the recovery's power is within this share of the source's (the pipeline's SPECTRUM_LIMIT). */
export const SPECTRUM_BAND = 0.01;

/** The last wavenumber up to which the recovery of a method keeps the source's power within the band, or null when the first already departs. */
export function lastWavenumberKept(data: BundleData, methodId: string): number | null {
  const { bundle } = data;
  if (bundle.missing(['spectrum.k', 'spectrum.truth', `spectrum.${methodId}`]).length) return null;
  const k = bundle.values('spectrum.k');
  const truth = bundle.values('spectrum.truth');
  const own = bundle.values(`spectrum.${methodId}`);
  let last: number | null = null;
  for (let i = 0; i < k.length; i += 1) {
    if (Math.abs(own[i] - truth[i]) > SPECTRUM_BAND * truth[i]) break;
    last = k[i];
  }
  return last;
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

/** The number of integral regions of a bundle: one offset (or target) per region, or what the fixture says, or the labels. */
export function nRegionsOf(data: BundleData): number {
  const { bundle, fixture } = data;
  if (bundle.has('offsets')) return bundle.decl('offsets').shape[0];
  if (bundle.has('targets')) return bundle.decl('targets').shape[0];
  if (fixture) return fixture.n_regions;
  return Array.from(bundle.raw('labels')).reduce((m, x) => Math.max(m, x), 0) + 1;
}

/** The regions of a bundle grouped, for the views that walk them. */
export const regionsOf = (data: BundleData) => groupByRegion(data.bundle.raw('labels'), nRegionsOf(data));

/** The integral region that holds a selection: itself for a region, the region of the leaf's first value for a leaf. */
export function regionOf(data: BundleData, sel: Selection): number | null {
  if (sel.kind === 'region') return sel.id;
  const { indices } = regionStats(data, sel);
  return indices.length ? data.bundle.raw('labels')[indices[0]] : null;
}
