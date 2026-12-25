// The artifact layer (T3): every committed artifact is fetched from a root-absolute URL under the site's base, with
// ?v=VERSION so a new release never reads an old cached file, and must answer JSON: a static host answering a
// missing file with its HTML page would otherwise parse as an error far from the cause (failure classes 2, 9).
import { useEffect, useState } from 'react';
import { BundleError, parseBinary, type LoadedBundle } from '../lib/bundle';
import type { CaseBundle, CaseIndex, CaseManifest, MethodMatrix, RecoveryFixture, Text, ToleranceSweep } from '../lib/contract.types';
import { loadReadiness, unavailableRow } from '../readiness/readiness';

export class ArtifactError extends Error {}

/** The readiness document lists this artifact as absent: the view says not available yet, with the reason. */
export class ArtifactUnavailable extends Error {
  constructor(
    readonly path: string,
    readonly reason: Text,
  ) {
    super(`${path}: not available yet (${reason.en})`);
  }
}

/** Throws ArtifactUnavailable when the readiness document marks `path` absent; an unreadable document never does. */
async function requireAvailable(path: string): Promise<void> {
  const row = unavailableRow(await loadReadiness(), path);
  if (!row) return;
  const why = row.reason ?? { en: 'the pipeline did not write it', es: 'el pipeline no lo escribió' };
  throw new ArtifactUnavailable(path, {
    en: `${path} is not available yet: ${why.en}`,
    es: `${path} aún no está disponible: ${why.es}`,
  });
}

const DATA = `${import.meta.env.BASE_URL}data/`;

export async function getJSON<T>(rel: string, signal?: AbortSignal): Promise<T> {
  const url = `${DATA}${rel}?v=${encodeURIComponent(__APP_VERSION__)}`;
  const res = await fetch(url, { signal });
  if (!res.ok) throw new ArtifactError(`${rel}: HTTP ${res.status}`);
  const type = res.headers.get('content-type') ?? '';
  if (!type.includes('json')) throw new ArtifactError(`${rel}: answered ${type || 'no content type'}, not JSON`);
  return (await res.json()) as T;
}

const INDEX_PATH = 'manifests/index.json';
const MATRIX_PATH = 'matrix.json';
const TOLERANCE_PATH = 'tolerance.json';

export async function loadIndex(signal?: AbortSignal): Promise<CaseIndex> {
  await requireAvailable(INDEX_PATH);
  return getJSON<CaseIndex>(INDEX_PATH, signal);
}

export async function loadManifest(caseId: string, signal?: AbortSignal): Promise<CaseManifest> {
  const path = `manifests/${caseId}.json`;
  await requireAvailable(path);
  return getJSON<CaseManifest>(path, signal);
}

/** The method matrix of every case at every bound (catalog row method-matrix). */
export async function loadMatrix(signal?: AbortSignal): Promise<MethodMatrix> {
  await requireAvailable(MATRIX_PATH);
  return getJSON<MethodMatrix>(MATRIX_PATH, signal);
}

/** What each tolerance on the region integrals costs with each way of holding it (catalog row tolerance-sweep). */
export async function loadTolerance(signal?: AbortSignal): Promise<ToleranceSweep> {
  await requireAvailable(TOLERANCE_PATH);
  return getJSON<ToleranceSweep>(TOLERANCE_PATH, signal);
}

/** Why a case publishes metrics only, in both languages: the manifest's own reason, or the plain statement when it gives none. */
export function metricsReason(manifest: CaseManifest): Text {
  return manifest.publish?.reason ?? { en: 'This build publishes the measured metrics of this case only, never a field.', es: 'Esta versión publica solo las métricas medidas de este caso, nunca un campo.' };
}

export const isMetricsOnly = (manifest: CaseManifest): boolean => manifest.publish?.mode === 'metrics';

/** One case at one bound: the bundle document, its arrays, and the recovery fixture (null when the readiness document lists it absent). */
export interface BundleData {
  manifest: CaseManifest;
  tag: string;
  doc: CaseBundle;
  bundle: LoadedBundle;
  fixture: RecoveryFixture | null;
  /** Why the fixture is absent, when it is: the live lane then shows the precomputed recovered field, labelled as replayed. */
  fixtureReason: Text | null;
}

const bundles = new Map<string, BundleData>();
const KEEP = 3;

/** Empties the bundle cache (a test starts clean). */
export function resetBundles(): void {
  bundles.clear();
}

async function fetchBinary(file: string, signal?: AbortSignal): Promise<ArrayBuffer> {
  const res = await fetch(`${DATA}${file}?v=${encodeURIComponent(__APP_VERSION__)}`, { signal });
  if (!res.ok) throw new BundleError(file, 'fetch', `HTTP ${res.status}`);
  const type = res.headers.get('content-type') ?? '';
  if (type.includes('html')) throw new BundleError(file, 'fetch', `answered ${type}, not the binary file`);
  return res.arrayBuffer();
}

/**
 * The bundle of a case at a bound: bundle.json, then its binary file from the same folder, checked for size and SHA-256.
 * A metrics-only case never fetches anything; a file the readiness document lists as absent raises ArtifactUnavailable with
 * the reason before any fetch; an unreadable binary raises a BundleError naming the file.
 */
export async function loadBundle(manifest: CaseManifest, tag: string, signal?: AbortSignal): Promise<BundleData> {
  if (isMetricsOnly(manifest)) throw new ArtifactUnavailable(`${manifest.case_id}/${tag}/bundle.json`, metricsReason(manifest));
  const key = `${manifest.case_id}/${tag}`;
  const hit = bundles.get(key);
  if (hit) return hit;
  const docPath = `${key}/bundle.json`;
  const fixturePath = `${key}/recovery.json`;
  await requireAvailable(docPath);
  const doc = await getJSON<CaseBundle>(docPath, signal);
  await requireAvailable(doc.binary.path);
  let fixture: RecoveryFixture | null = null;
  let fixtureReason: Text | null = null;
  try {
    await requireAvailable(fixturePath);
    fixture = await getJSON<RecoveryFixture>(fixturePath, signal);
  } catch (e) {
    if (!(e instanceof ArtifactUnavailable)) throw e;
    fixtureReason = e.reason;
  }
  const buffer = await fetchBinary(doc.binary.path, signal);
  const bundle = await parseBinary(doc.binary.path, doc.binary, doc.arrays, buffer);
  const data: BundleData = { manifest, tag, doc, bundle, fixture, fixtureReason };
  bundles.set(key, data);
  while (bundles.size > KEEP) bundles.delete(bundles.keys().next().value as string);
  return data;
}


/** A loaded value with its declared state; views write `data-state` from it, and the gate waits on it. */
export type Loaded<T> =
  | { state: 'loading' }
  | { state: 'ready'; data: T }
  | { state: 'unavailable'; reason: Text }
  | { state: 'error'; error: string };

export function useArtifact<T>(load: (signal: AbortSignal) => Promise<T>, deps: unknown[]): Loaded<T> {
  const [value, setValue] = useState<Loaded<T>>({ state: 'loading' });
  useEffect(() => {
    const ctl = new AbortController();
    setValue({ state: 'loading' });
    load(ctl.signal).then(
      (data) => {
        if (!ctl.signal.aborted) setValue({ state: 'ready', data });
      },
      (e: unknown) => {
        if (ctl.signal.aborted) return;
        if (e instanceof ArtifactUnavailable) {
          setValue({ state: 'unavailable', reason: e.reason });
          return;
        }
        console.error(`[artifacts] ${String(e)}`);
        setValue({ state: 'error', error: String(e) });
      },
    );
    return () => ctl.abort();
    // the caller names the dependencies of its loader
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return value;
}
