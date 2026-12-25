// The state every view of a case reads: the manifest, the bundle of the selected bound, the method matrix, the live
// recovery at the tolerance of the rail, the prefix the reader is on and the patch they picked. The workbench and the
// story provide it; each view declares its own data-state from it (loading, unavailable with its reason, or the arrays it
// lacks), never an empty drawing.
import { pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { ArtifactUnavailable, isMetricsOnly, loadBundle, loadManifest, loadMatrix, useArtifact, type BundleData, type Loaded } from '../api/artifacts';
import { decodeOffsets, nearestConserving, offsetCount, offsetTable, quantizeOffsets, regionErrors, tauPrime } from '../engine/offsets';
import { checkRecovery, groupByRegion, type RecoveryCheck } from '../engine/recovery';
import type { CaseManifest, MethodMatrix, Text } from '../lib/contract.types';
import { nRegionsOf, parseSelection, type Selection } from './logic';

/** The tolerances on the region integrals the reader can set, as shares of eps times the weight of a full region. */
export const TOLERANCE_SHARES = [0.3, 0.1, 0.03, 0.01, 0.003];
/** The share every bundle is published at. */
export const PUBLISHED_SHARE = 0.01;

/** The share a `?tol=` names; anything else is the published one. */
export function parseTolerance(text: string | null | undefined): number {
  const value = TOLERANCE_SHARES.find((s) => String(s) === text);
  return value ?? PUBLISHED_SHARE;
}

export interface LiveInputs {
  truth: Float64Array;
  prediction: Float64Array;
  weights: Float64Array;
  labels: ArrayLike<number>;
}

export interface Live {
  share: number;
  /** The tolerance on every region integral at this share, and the tolerance less the engine's margins the choice holds. */
  tau: number;
  tauP: number | null;
  /** The recovered field: the live one, or the committed one when the recovery fixture is absent. */
  v: Float64Array;
  /** K, the step, the offset index of every region and the codes; null on a replay. */
  k: number | null;
  step: number | null;
  offsets: Int32Array | null;
  codes: ArrayLike<number> | null;
  /** The integral of the recovery less that of the source, per region. */
  errors: Float64Array;
  /** The regions that no offset conserves (none, by the theorem). */
  failed: number[];
  check: RecoveryCheck;
  /** At the published share: whether the values equal the engine's, with no difference. Null elsewhere. */
  engine: boolean | null;
  /** True when the field is the precomputed one (no recovery fixture): the lane is the replay. */
  replayed: boolean;
  ms: number;
  inputs: LiveInputs | null;
}

export interface CaseState {
  caseId: string;
  tag: string;
  manifest: Loaded<CaseManifest>;
  data: Loaded<BundleData>;
  matrix: Loaded<MethodMatrix>;
  /** The tolerance share of the rail. */
  share: number;
  /** The prefix the reader is on, an index into the description's prefixes. */
  prefix: number;
  setPrefix: (i: number) => void;
  /** True while the arrival of the levels plays (V4); any input pauses it. */
  playing: boolean;
  setPlaying: (on: boolean) => void;
  selection: Selection | null;
  select: (sel: Selection | null) => void;
  live: Live | null;
  /** Picks another case (a small multiple of V6 offers it); absent in the story. */
  selectCase?: (id: string) => void;
}

export const CaseContext = createContext<CaseState | null>(null);

export function useCase(): CaseState {
  const state = useContext(CaseContext);
  if (!state) throw new Error('a view of a case is rendered outside its CaseContext');
  return state;
}

function regionErrorsOf(v: ArrayLike<number>, truth: ArrayLike<number>, weights: ArrayLike<number>, labels: ArrayLike<number>, nRegions: number): Float64Array {
  const sum = new Float64Array(nRegions);
  const source = new Float64Array(nRegions);
  for (let i = 0; i < v.length; i += 1) {
    sum[labels[i]] += weights[i] * v[i];
    source[labels[i]] += weights[i] * truth[i];
  }
  return sum.map((x, r) => x - source[r]);
}

/**
 * The live lane at one tolerance share. At the published share the encoder's own offsets decode, and the values are compared
 * with the engine's. At another share K follows from the tolerance and, in each region, the conserving offset nearest in value to
 * the encoder's own is taken (the choice is not the cheapest one). Without the offsets of a recovery fixture it is a replay.
 */
export function computeLive(data: BundleData, share: number): Live {
  const { bundle, fixture, doc } = data;
  const truth = bundle.values('truth');
  const weights = bundle.values('weights');
  const labels = bundle.raw('labels');
  const nRegions = nRegionsOf(data);
  const usable = fixture && fixture.mechanism === 'offset' && fixture.step !== undefined && fixture.offset_count !== undefined && bundle.missing(['prediction', 'residual.codes', 'offsets', 'expected_v']).length === 0;
  if (!usable) {
    const v = bundle.values('recovered');
    const tau = doc.bound.tau;
    return {
      share: PUBLISHED_SHARE, tau, tauP: null, v, k: null, step: null, offsets: null, codes: null,
      errors: regionErrorsOf(v, truth, weights, labels, nRegions), failed: [],
      check: checkRecovery(v, truth, doc.bound.eps, weights, labels, nRegions, tau), engine: null, replayed: true, ms: 0, inputs: null,
    };
  }
  const step = fixture.step!;
  const own = bundle.raw('offsets');
  const prediction = bundle.values('prediction');
  const inputs: LiveInputs = { truth, prediction, weights, labels };
  const published = share === PUBLISHED_SHARE;
  const tau = published ? doc.bound.tau : (doc.bound.tau * share) / PUBLISHED_SHARE;
  const t0 = performance.now();
  const { order, starts } = groupByRegion(labels, nRegions);
  let wMax = 0;
  let nMax = 0;
  for (let r = 0; r < nRegions; r += 1) {
    let w = 0;
    for (let n = starts[r]; n < starts[r + 1]; n += 1) w += weights[order[n]];
    wMax = Math.max(wMax, w);
    nMax = Math.max(nMax, starts[r + 1] - starts[r]);
  }
  const tauP = tauPrime({ tau, delta: doc.bound.delta, eps: doc.bound.eps, vmin: doc.variable.min, vmax: doc.variable.max, nMax, wMax });
  let k = fixture.offset_count!;
  let offsets = Int32Array.from(own);
  let codes: ArrayLike<number> = bundle.raw('residual.codes');
  const failed: number[] = [];
  if (!published) {
    const ownTable = offsetTable(step, k);
    k = offsetCount(doc.bound.eps_q, wMax, tauP);
    offsets = new Int32Array(nRegions);
    for (let r = 0; r < nRegions; r += 1) {
      const choice = nearestConserving({ truth, prediction, weights, indices: order.subarray(starts[r], starts[r + 1]) }, step, k, tauP, ownTable[own[r]]);
      offsets[r] = choice.j;
      if (!choice.found) failed.push(r);
    }
    codes = quantizeOffsets({ truth, prediction, offsets, step, offsetCount: k, labels });
  }
  const v = decodeOffsets({ prediction, codes, offsets, step, offsetCount: k, labels });
  const ms = performance.now() - t0;
  const errors = regionErrorsOf(v, truth, weights, labels, nRegions);
  if (published) errors.forEach((e, r) => { if (Math.abs(e) > tau) failed.push(r); });
  let engine: boolean | null = null;
  if (published) {
    const expected = bundle.values('expected_v');
    engine = v.every((x, i) => x === expected[i]);
  }
  return {
    share, tau, tauP, v, k, step, offsets, codes, errors, failed,
    check: checkRecovery(v, truth, doc.bound.eps, weights, labels, nRegions, tau), engine, replayed: false, ms, inputs,
  };
}

const conserving = new WeakMap<Live, number[]>();

/** How many of the K offsets conserve each region (all of them evaluated once per answer); null on a replay. */
export function conservingCounts(live: Live): number[] | null {
  const { inputs, k, step, tauP } = live;
  if (!inputs || k === null || step === null || tauP === null) return null;
  const hit = conserving.get(live);
  if (hit) return hit;
  const { order, starts } = groupByRegion(inputs.labels, live.errors.length);
  const counts = Array.from({ length: live.errors.length }, (_, r) => {
    const e = regionErrors({ ...inputs, indices: order.subarray(starts[r], starts[r + 1]) }, step, k);
    let n = 0;
    for (const x of e) if (Math.abs(x) <= tauP) n += 1;
    return n;
  });
  conserving.set(live, counts);
  return counts;
}

export function useLive(data: BundleData | null, share: number): Live | null {
  return useMemo(() => (data ? computeLive(data, share) : null), [data, share]);
}

export interface CaseInput {
  caseId: string | null;
  tag: string | null;
}

/** Loads the manifest, the bundle at the bound and the matrix of a case; the live recovery is computed by the caller from `data`. */
export function useCaseData({ caseId, tag }: CaseInput): { manifest: Loaded<CaseManifest>; data: Loaded<BundleData>; matrix: Loaded<MethodMatrix> } {
  const matrix = useArtifact((s) => loadMatrix(s), []);
  const manifest = useArtifact((s) => (caseId ? loadManifest(caseId, s) : new Promise<CaseManifest>(() => undefined)), [caseId]);
  const m = manifest.state === 'ready' && manifest.data.case_id === caseId ? manifest.data : null;
  const bound = m && tag && m.bounds.some((b) => b.tag === tag) ? tag : m?.default_bound ?? null;
  // a metrics-only case never fetches a bundle: loadBundle refuses it before any request
  const data = useArtifact((s) => (m && bound ? loadBundle(m, bound, s) : new Promise<BundleData>(() => undefined)), [m, bound]);
  return { manifest, data, matrix };
}

/** The selection a deep link names, or the first leaf (tessellation present) or region of the bundle. */
export function defaultSelection(data: BundleData, wanted: string | null): Selection {
  const parsed = parseSelection(wanted);
  const nLeaves = data.bundle.has('tess.leaf') ? data.doc.tessellation.n_leaves : 0;
  const nRegions = nRegionsOf(data);
  if (parsed && parsed.kind === 'leaf' && parsed.id < nLeaves) return parsed;
  if (parsed && parsed.kind === 'region' && parsed.id < nRegions) return parsed;
  return nLeaves ? { kind: 'leaf', id: 0 } : { kind: 'region', id: 0 };
}

// ----------------------------------------------------------------------------------------------------- declared states

/** The declared state of a view while its data loads. */
export function Loading({ what }: { what?: BiText }) {
  const lang = useShellLang();
  return (
    <p className="caos-pending" data-state="loading" role="status">
      {pick(what ?? { en: 'Loading the case artifacts', es: 'Cargando los artefactos del caso' }, lang)}
    </p>
  );
}

/** Not available yet, with the reason in the reader's language, optionally naming the arrays the bundle lacks. */
export function Unavailable({ reason, missing }: { reason: Text | string; missing?: string[] }) {
  const lang = useShellLang();
  const text = typeof reason === 'string' ? reason : reason[lang];
  const names = missing && missing.length ? ` ${lang === 'es' ? 'Faltan en el paquete' : 'Missing from the bundle'}: ${missing.join(', ')}.` : '';
  return (
    <p className="caos-pending wb-unavailable" data-state="unavailable" data-missing={missing?.join(' ') || undefined}>
      <strong>{lang === 'es' ? 'Aún no disponible' : 'Not available yet'}.</strong> {text}
      {names}
    </p>
  );
}

/** Declared state for a failed load: an ArtifactUnavailable reason is not an error; anything else names the file. */
export function LoadFailure({ state }: { state: Loaded<unknown> }) {
  if (state.state === 'unavailable') return <Unavailable reason={state.reason} />;
  if (state.state === 'error') return <p className="caos-pending" data-state="error" role="alert">{state.error}</p>;
  return <Loading />;
}

/** The text of a metrics-only case, from its manifest. */
export function metricsNote(manifest: CaseManifest | null): Text | null {
  return manifest && isMetricsOnly(manifest) ? (manifest.publish?.reason ?? null) : null;
}

export { ArtifactUnavailable };

/** Wraps children in a provider for tests and the story. */
export function CaseProvider({ value, children }: { value: CaseState; children: ReactNode }) {
  return <CaseContext.Provider value={value}>{children}</CaseContext.Provider>;
}
