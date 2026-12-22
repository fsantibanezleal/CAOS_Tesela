// The state every view of a case reads: the manifest, the bundle of the selected bound, the method matrix, the live
// recovery at the box share of the rail, the prefix the reader is on and the patch they picked. The workbench and the
// story provide it; each view declares its own data-state from it (loading, unavailable with its reason, or the arrays it
// lacks), never an empty drawing.
import { pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { ArtifactUnavailable, isMetricsOnly, loadBundle, loadManifest, loadMatrix, useArtifact, type BundleData, type Loaded } from '../api/artifacts';
import { checkRecovery, infeasibleRegions, projectK1, recoveryInputs, type RecoveryCheck, type RecoveryInputs } from '../engine/recovery';
import type { CaseManifest, MethodMatrix, Text } from '../lib/contract.types';
import { parseSelection, type Selection } from './logic';

export interface Live {
  share: number;
  /** The recovered field: the live projection, or the committed one when the recovery fixture is absent. */
  v: Float64Array;
  lambda: Float64Array | null;
  infeasible: number[];
  check: RecoveryCheck;
  /** True when the field is the precomputed one (no recovery fixture): the lane is the replay. */
  replayed: boolean;
  ms: number;
  inputs: RecoveryInputs | null;
}

export interface CaseState {
  caseId: string;
  tag: string;
  manifest: Loaded<CaseManifest>;
  data: Loaded<BundleData>;
  matrix: Loaded<MethodMatrix>;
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

/** The live lane at one box share: the engine's projection re-run in the browser, and the checks of its result. */
export function computeLive(data: BundleData, share: number): Live {
  const { bundle, fixture, doc } = data;
  const truth = bundle.values('truth');
  const nRegions = bundle.decl('targets').shape[0];
  const inputs = recoveryInputs(bundle, nRegions);
  const t0 = performance.now();
  if (!fixture) {
    const v = bundle.values('recovered');
    const check = checkRecovery(v, truth, doc.bound.eps, inputs.weights, inputs.labels, inputs.targets, doc.bound.tau);
    return { share: 1, v, lambda: null, infeasible: [], check, replayed: true, ms: 0, inputs };
  }
  const { v, lambda } = projectK1(inputs, share);
  const ms = performance.now() - t0;
  const check = checkRecovery(v, truth, doc.bound.eps, inputs.weights, inputs.labels, inputs.targets, doc.bound.tau);
  return { share, v, lambda, infeasible: infeasibleRegions(inputs, share), check, replayed: false, ms, inputs };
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
  const nRegions = data.bundle.decl('targets').shape[0];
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
