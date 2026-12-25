// Test support: an in-memory bundle with EVERY array of case-bundle 2.0.0, for the views' tests (the fixtures of the provider
// tree lack the arrays the export stage writes on larger cases: prefixes, tessellation, pruning, spectra). Its recovery is the
// offsets mechanism of the engine, by the same formulas (K = floor(eps_q w_max / tau') + 1, codes = rint((u - p - o) / s)). A 16 x 16 grid in four
// regions of 8 x 8, a uniform tessellation of 16 patches of 4 x 4, three prefixes whose measured errors are 0.3, 0.1 and
// 0.03 by construction, a pruning record of five nodes, and two methods. The binary is packed here and read back through
// the same loader the site uses (size and SHA-256 included).
import { createHash } from 'node:crypto';
import type { BundleData } from '../api/artifacts';
import { parseBinary } from '../lib/bundle';
import type { ArrayDecl, CaseBundle, CaseManifest, MethodMatrix, RecoveryFixture } from '../lib/contract.types';
import { decodeOffsets, offsetCount, quantizeOffsets, regionErrors, tauPrime } from '../engine/offsets';

export const N = 16;
export const PREFIX_ERRORS = [0.3, 0.1, 0.03];

/** The guard block of the synthetic bundle: the fixed tree of patch side 4 kept, each tree priced twice or once. The pruning
 * arrays stay in the bundle so the other states of the pruning view can be drawn from the same arrays; a view follows ``kept``. */
export const GUARD: NonNullable<CaseBundle['tessellation']['guard']> = {
  kept: 'fixed',
  patch: 4,
  candidates: [
    { tree: 'pruned', patch: null, priced_on: 'codes', payload_bits: 3000 },
    { tree: 'pruned', patch: null, priced_on: 'differences', payload_bits: 2900 },
    { tree: 'fixed', patch: 4, priced_on: 'codes', payload_bits: 2728 },
    { tree: 'fixed', patch: 4, priced_on: 'differences', payload_bits: 2800 },
    { tree: 'fixed', patch: 8, priced_on: 'codes', payload_bits: 3100 },
  ],
};

/** The bits of the symbols of each class of the synthetic residual and of its map: together the 700 bits of the residual stream. */
const CLASS_BITS = [200, 160, 240];
const CLASS_MAP_BITS = 100;

type Typed = Float64Array | Float32Array | Int32Array | Uint32Array | Uint16Array | Uint8Array;
interface Spec {
  name: string;
  data: Typed;
  shape: number[];
  scale?: number;
  origin?: number;
}

const DTYPE = (a: Typed): ArrayDecl['dtype'] =>
  a instanceof Float64Array ? 'float64' : a instanceof Float32Array ? 'float32' : a instanceof Int32Array ? 'int32' : a instanceof Uint32Array ? 'uint32' : a instanceof Uint16Array ? 'uint16' : 'uint8';

function pack(specs: Spec[]): { buffer: ArrayBuffer; arrays: ArrayDecl[] } {
  let offset = 0;
  const arrays: ArrayDecl[] = [];
  for (const s of specs) {
    arrays.push({ name: s.name, dtype: DTYPE(s.data), shape: s.shape, offset, bytes: s.data.byteLength, scale: s.scale ?? null, origin: s.origin ?? (s.scale === undefined ? null : 0) });
    offset += Math.ceil(s.data.byteLength / 8) * 8;
  }
  const buffer = new ArrayBuffer(offset);
  specs.forEach((s, i) => new Uint8Array(buffer, arrays[i].offset, s.data.byteLength).set(new Uint8Array(s.data.buffer, s.data.byteOffset, s.data.byteLength)));
  return { buffer, arrays };
}

export interface Synthetic {
  data: BundleData;
  matrix: MethodMatrix;
  /** The truth, the prefix arrays and the patch of each value, for hand-computed expectations. */
  truth: Float32Array;
  patchOf: Int32Array;
}

export async function syntheticBundle(overrides: { without?: string[]; guard?: CaseBundle['tessellation']['guard'] | null } = {}): Promise<Synthetic> {
  const n = N * N;
  const truth = new Float32Array(n);
  const labels = new Uint16Array(n);
  const patchOf = new Int32Array(n);
  const pattern = new Float64Array(n);
  for (let r = 0; r < N; r += 1) {
    for (let c = 0; c < N; c += 1) {
      const i = r * N + c;
      truth[i] = 10 + 3 * Math.sin(r / 3) + 2 * Math.cos(c / 4);
      labels[i] = Math.floor(r / 8) * 2 + Math.floor(c / 8);
      patchOf[i] = Math.floor(r / 4) * 4 + Math.floor(c / 4);
      pattern[i] = (r + c) % 2 === 0 ? 1 : -1;
    }
  }
  const weights = new Float64Array(n).fill(1 / n);
  const eps = 0.2;
  const delta = 1e-6;
  const wMax = 0.25;
  // one hundredth of what eps allows over a full region, the published tolerance
  const tau = 0.01 * eps * wMax;
  const epsQ = eps - delta - 1e-12;
  const step = 2 * epsQ;
  const prediction = Float64Array.from(truth, (t, i) => t - 0.3 * Math.sin(1.7 * i) - 0.13 * Math.cos(0.9 * i));
  const tauP = tauPrime({ tau, delta, eps, vmin: 5, vmax: 15, nMax: 64, wMax });
  const count = offsetCount(epsQ, wMax, tauP);
  // the encoder's offset of each region: one that holds the integral, the last of the conserving ones
  const offsets = Uint16Array.from({ length: 4 }, (_, region) => {
    const indices = Array.from(labels.keys()).filter((i) => labels[i] === region);
    const e = regionErrors({ truth, prediction, weights, indices }, step, count);
    for (let j = count - 1; j >= 0; j -= 1) if (Math.abs(e[j]) <= tauP) return j;
    throw new Error(`region ${region} has no conserving offset`);
  });
  const codes = quantizeOffsets({ truth, prediction, offsets, step, offsetCount: count, labels });
  const v = decodeOffsets({ prediction, codes, offsets, step, offsetCount: count, labels });
  const specs: Spec[] = [
    { name: 'truth', data: truth, shape: [N, N] },
    { name: 'recovered', data: Float32Array.from(v), shape: [N, N] },
    { name: 'labels', data: labels, shape: [N, N] },
    { name: 'axis.0', data: Float64Array.from({ length: N }, (_, i) => i * 0.5), shape: [N] },
    { name: 'axis.1', data: Float64Array.from({ length: N }, (_, i) => i * 0.25), shape: [N] },
    { name: 'error.certified', data: Uint8Array.from(v, (x, i) => Math.round((255 * Math.abs(x - truth[i])) / eps)), shape: [N, N], scale: eps / 255, origin: 0 },
    { name: 'error.lorenzo', data: Uint8Array.from(truth, (_, i) => Math.round((255 * 0.9 * (1 + pattern[i]) * 0.5) )), shape: [N, N], scale: eps / 255, origin: 0 },
    { name: 'prediction', data: prediction, shape: [N, N] },
    { name: 'residual.codes', data: codes, shape: [N, N] },
    { name: 'offsets', data: offsets, shape: [4] },
    { name: 'weights', data: weights, shape: [N, N] },
    { name: 'expected_v', data: v, shape: [N, N] },
    { name: 'residual.class', data: Uint8Array.from({ length: n }, (_, i) => (i < 4 * N ? 0 : i < 10 * N ? 1 : 2)), shape: [N, N] },
  ];
  PREFIX_ERRORS.forEach((e, q) => specs.push({ name: `prefix.${q}`, data: Float32Array.from(truth, (t, i) => t + e * pattern[i]), shape: [n] }));
  const leaves = 16;
  const Q = PREFIX_ERRORS.length;
  specs.push(
    { name: 'tess.leaf', data: Int32Array.from(patchOf), shape: [n] },
    { name: 'tess.levels', data: Uint8Array.from({ length: leaves }, (_, k) => 1 + (k % 3)), shape: [leaves] },
    { name: 'tess.mean', data: Float64Array.from({ length: leaves }, (_, k) => 10 + k * 0.1), shape: [leaves] },
    { name: 'tess.gain', data: Float64Array.from({ length: leaves }, (_, k) => 0.5 + k * 0.01), shape: [leaves] },
    { name: 'tess.bits', data: Float32Array.from({ length: leaves }, (_, k) => 20 + 4 * k), shape: [leaves] },
    { name: 'tess.bounds', data: Float64Array.from({ length: leaves * Q }, (_, i) => PREFIX_ERRORS[i % Q] * 1.2), shape: [leaves, Q] },
    { name: 'tess.rect', data: Int32Array.from({ length: leaves * 4 }, (_, i) => { const k = Math.floor(i / 4); return [Math.floor(k / 4) * 4, (k % 4) * 4, 4, 4][i % 4]; }), shape: [leaves, 4] },
    { name: 'prune.parent', data: Int32Array.from([-1, 0, 0, 0, 0]), shape: [5] },
    { name: 'prune.depth', data: Uint8Array.from([0, 1, 1, 1, 1]), shape: [5] },
    { name: 'prune.j_leaf', data: Float32Array.from([900, 200, 220, 240, 260]), shape: [5] },
    { name: 'prune.j_split', data: Float32Array.from([880, 300, 190, 300, 310]), shape: [5] },
    { name: 'prune.leaf', data: Uint8Array.from([0, 1, 0, 1, 1]), shape: [5] },
    { name: 'prune.rect', data: Int32Array.from([0, 0, 16, 16, 0, 0, 8, 8, 0, 8, 8, 8, 8, 0, 8, 8, 8, 8, 8, 8]), shape: [5, 4] },
  );
  const K = 8;
  const k = Float64Array.from({ length: K }, (_, i) => i + 1);
  specs.push(
    { name: 'spectrum.k', data: k, shape: [K] },
    { name: 'spectrum.truth', data: Float64Array.from(k, (x) => 100 / (x * x)), shape: [K] },
    { name: 'spectrum.certified', data: Float64Array.from(k, (x) => (100 / (x * x)) * (x < 6 ? 1.01 : 1.5)), shape: [K] },
    { name: 'spectrum.lorenzo', data: Float64Array.from(k, (x) => (100 / (x * x)) * (x < 4 ? 0.99 : 0.5)), shape: [K] },
  );
  const kept = specs.filter((s) => !(overrides.without ?? []).some((w) => s.name === w || (w.endsWith('*') && s.name.startsWith(w.slice(0, -1)))));
  const { buffer, arrays } = pack(kept);
  const sha = createHash('sha256').update(new Uint8Array(buffer)).digest('hex');
  const hasPrefixes = kept.some((s) => s.name === 'prefix.0');
  const guard = overrides.guard === undefined ? GUARD : overrides.guard;
  const classes = kept.some((s) => s.name === 'residual.class') ? { n_classes: 3, differences: true, n_leaves: 4, map_bits: CLASS_MAP_BITS, symbol_bits: CLASS_BITS.reduce((a, b) => a + b, 0), bits: CLASS_BITS } : undefined;
  const doc: CaseBundle = {
    schema: 'tesela.bundle/v1',
    case_id: 'synth',
    sample_id: 'synthetic-0',
    bound: { tag: 'e1e-2', bound_rel: 0.01, eps, eps_q: epsQ, tau, delta },
    domain: { kind: 'grid', shape: [N, N], n_values: n, sha256: 'x'.repeat(64) },
    variable: { name: 'density', unit: 'code units', min: 5, max: 15 },
    binary: { path: 'synth/e1e-2/bundle.bin', bytes: buffer.byteLength, sha256: sha },
    arrays,
    tessellation: { kind: 'quadtree', n_leaves: leaves, leaves: 'tess.leaf', ...(guard ? { guard } : {}) },
    ...(classes ? { classes } : {}),
    prefixes: hasPrefixes ? PREFIX_ERRORS.map((e, q) => ({ level: q + 1, bits: 400 * (q + 1) * (q + 1), bound: e * 1.2, array: `prefix.${q}` })) : [],
    methods: [
      { method_id: 'lorenzo', payload_bits: 900, bpv: 3.5, max_err_over_eps: 0.98, error_array: 'error.lorenzo' },
      { method_id: 'certified', payload_bits: 1100, bpv: 4.3, max_err_over_eps: 0.95, error_array: 'error.certified' },
    ],
    description: {
      codec_id: 'certified',
      payload_bits: 1100,
      streams: [
        { name: 'base.residual', role: 'residual', bits: 700 },
        { name: 'offsets', role: 'side', bits: 100 },
        { name: 'base.anchor', role: 'side', bits: 300 },
      ],
    },
  };
  const fixture: RecoveryFixture = {
    schema: 'tesela.recovery/v1',
    mechanism: 'offset',
    case_id: 'synth',
    sample_id: 'synthetic-0',
    bound: { tag: 'e1e-2', eps, eps_q: epsQ, delta, tau },
    n_values: n,
    n_regions: 4,
    functionals: 1,
    step,
    offset_count: count,
    binary: doc.binary,
    arrays: arrays.filter((a) => ['labels', 'prediction', 'residual.codes', 'offsets', 'weights', 'expected_v'].includes(a.name)),
    expected: { max_err_over_eps: 0.99, integral_err_over_tau: 0.9 },
    tolerance: 0,
  };
  const manifest = {
    schema: 'tesela.manifest/v1',
    case_id: 'synth',
    title: { en: 'Synthetic case', es: 'Caso sintético' },
    category: { en: 'Test', es: 'Prueba' },
    real_or_synthetic: 'synthetic',
    domain: { kind: 'grid', shape: [N, N], n_values: n, sha256: 'x'.repeat(64), weights: 'cell-volume', per_sample: false },
    variable: { name: 'density', unit: 'code units', range: [5, 15] },
    bounds: [{ tag: 'e1e-2', bound_rel: 0.01, eps, tau }],
    default_bound: 'e1e-2',
    publish: { mode: 'bundle' },
    metrics: {},
  } as unknown as CaseManifest;
  const bundle = await parseBinary(doc.binary.path, doc.binary, doc.arrays, buffer);
  const matrix = syntheticMatrix();
  return { data: { manifest, tag: 'e1e-2', doc, bundle, fixture, fixtureReason: null }, matrix, truth, patchOf };
}

const iv = (median: number, spread = 0.1) => ({ median, ci_low: median - spread, ci_high: median + spread });

/** A matrix of two cases, one of them metrics-only, four methods, at one bound: the numbers are chosen so each requirement recommends a different method. */
export function syntheticMatrix(): MethodMatrix {
  const t = (en: string) => ({ en, es: `${en} (es)` });
  const cell = (case_id: string, method_id: string, bpv: number, maxErr: number, integ: number, status: 'measured' | 'not-applicable' = 'measured') => ({
    case_id,
    method_id,
    bound: 'e1e-2',
    status,
    reason: status === 'measured' ? null : t('not applicable'),
    n: 36,
    n_runs: 36,
    bpv: status === 'measured' ? iv(bpv) : null,
    max_err_over_eps: status === 'measured' ? maxErr : null,
    rel_l2: status === 'measured' ? iv(0.01 * bpv, 0.001) : null,
    rel_l2_weighted: status === 'measured' ? iv(0.01 * bpv, 0.001) : null,
    spectrum_kept: null,
    psnr: null,
    integral_err_over_tau: status === 'measured' ? integ : null,
    conservation: null,
    bound_violations: 0,
    encode_ms: null,
    decode_ms: null,
  });
  const methods = [
    ['lorenzo', 'Lorenzo predictor', 'predictive', false],
    ['lsq-projection', 'Least-squares projection', 'constraint', true],
    ['certified', 'Certified recovery', 'certified', true],
    ['tess', 'Tessellation with prefixes', 'tessellation', true],
  ] as const;
  return {
    schema: 'tesela.matrix/v1',
    engine_version: __APP_VERSION__,
    teselado_version: '0.1.0',
    bounds: [{ tag: 'e1e-2', bound_rel: 0.01 }],
    methods: methods.map(([method_id, name, family, conservation]) => ({ method_id, name: t(name), family, domains: ['grid'], conservation, model_bytes: 0, reference: { text: 'ref', doi: null, url: null } })),
    cases: [
      { case_id: 'a', title: t('Case A'), domain_kind: 'grid', n_evaluate: 36, publish: 'fields' },
      { case_id: 'm', title: t('Metrics case'), domain_kind: 'grid', n_evaluate: 8, publish: 'metrics-only' },
    ],
    cells: [
      // case a: lorenzo is cheapest and meets the bound only; lsq-projection meets the integrals but misses the bound; certified meets both; tess meets both and carries prefixes
      cell('a', 'lorenzo', 1.0, 0.99, 50),
      cell('a', 'lsq-projection', 0.8, 1.6, 0.9),
      cell('a', 'certified', 1.5, 0.98, 0.9),
      cell('a', 'tess', 1.4, 0.97, 0.95),
      cell('m', 'lorenzo', 2.0, 0.99, 20),
      cell('m', 'lsq-projection', 1.8, 1.2, 0.8),
      cell('m', 'certified', 2.5, 0.99, 0.9),
      cell('m', 'tess', 0, 0, 0, 'not-applicable'),
    ],
    comparisons: [],
    criteria: [
      { id: 'certified-bound-cpu', method_id: 'certified', statement: t('Every value within the bound on the CPU decoder.'), measured: t('Largest error 0.99 eps.'), met: true },
      { id: 'certified-bound-browser', method_id: 'certified', statement: t('Every value within the bound in the browser decoder.'), measured: t('Not yet measured.'), met: false },
    ],
  };
}
