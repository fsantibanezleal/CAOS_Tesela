// The views as a reader meets them, rendered on the synthetic bundle (every array of 1.1.0) and on the committed trl2d bundle
// (which lacks the arrays U7 writes later): each declares loading, unavailable with its reason and the arrays it lacks, or ready;
// a metrics-only case never fetches; the Context slot of a case without a write-up says so. No jsdom: static markup.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { LinkedViewProvider } from '@fasl-work/caos-app-shell';
import type { ReactNode } from 'react';
import type { BundleData } from '../api/artifacts';
import { computeLive, CaseContext, type CaseState } from './case-state';
import { ContextView } from './ContextView';
import { DecisionView } from './DecisionView';
import { FieldView } from './FieldView';
import { PatchView } from './PatchView';
import { PrefixView } from './PrefixView';
import { ProjectionView } from './ProjectionView';
import { RateDistortionView } from './RateDistortionView';
import { writeupOf } from '../content/cases';
import { SECTION_IDS } from '../content/cases/types';
import { BAKE, readBundle as readDisk, readJson } from '../lib/bundle.disk';
import { syntheticBundle } from './synthetic';
import type { Loaded } from '../api/artifacts';
import type { CaseManifest, MethodMatrix } from '../lib/contract.types';
import { setTestLang } from '../test-lang';

vi.mock('@fasl-work/caos-app-shell', async (orig) => (await import('../test-lang')).shellWithLang(orig as never));

/** The committed bundle of a case as the views get it from the loader. */
async function readBundle(caseId: string, tag: string): Promise<BundleData> {
  const { doc, fixture, bundle } = await readDisk({ label: `${caseId}/${tag}`, caseId, tag, root: BAKE });
  return { manifest: readJson<CaseManifest>(BAKE, `manifests/${caseId}.json`), tag, doc, bundle, fixture, fixtureReason: null };
}

const ready = <T,>(data: T): Loaded<T> => ({ state: 'ready', data });

function stateOf(data: BundleData | Loaded<BundleData>, matrix: MethodMatrix | Loaded<MethodMatrix>, over: Partial<CaseState> = {}): CaseState {
  const d: Loaded<BundleData> = 'state' in data ? data : ready(data);
  const mx: Loaded<MethodMatrix> = 'state' in matrix ? matrix : ready(matrix);
  const bd = d.state === 'ready' ? d.data : null;
  const live = bd ? computeLive(bd, 1) : null;
  return {
    caseId: bd?.manifest.case_id ?? 'a',
    tag: bd?.tag ?? 'e1e-2',
    manifest: bd ? ready(bd.manifest) : { state: 'loading' },
    data: d,
    matrix: mx,
    share: 1,
    prefix: 1,
    setPrefix: () => undefined,
    playing: false,
    setPlaying: () => undefined,
    selection: bd ? { kind: 'region', id: 0 } : null,
    select: () => undefined,
    live,
    ...over,
  };
}
const html = (node: ReactNode, state: CaseState) => renderToStaticMarkup(<LinkedViewProvider><CaseContext.Provider value={state}>{node}</CaseContext.Provider></LinkedViewProvider>);
const states = (markup: string) => [...markup.matchAll(/data-state="([a-z]+)"/g)].map((m) => m[1]);

describe('every view declares its state, never an empty drawing', () => {
  it('loading: each view says it is loading', async () => {
    const { matrix } = await syntheticBundle();
    const s = stateOf({ state: 'loading' }, matrix);
    for (const v of [<FieldView />, <PatchView />, <PrefixView />, <ProjectionView />]) expect(states(html(v, s))).toContain('loading');
  });

  it('a failed load shows its reason in the reader language, not an error', async () => {
    const { matrix } = await syntheticBundle();
    const s = stateOf({ state: 'unavailable', reason: { en: 'This case publishes metrics only.', es: 'Este caso publica solo métricas.' } }, matrix);
    const out = html(<FieldView />, s);
    expect(out).toContain('data-state="unavailable"');
    expect(out).toContain('This case publishes metrics only.');
  });

  it('ready on the synthetic bundle: the five views that read arrays are ready', async () => {
    const { data, matrix } = await syntheticBundle();
    const s = stateOf(data, matrix, { selection: { kind: 'leaf', id: 0 } });
    for (const v of [<FieldView />, <PatchView />, <PrefixView />, <ProjectionView />]) {
      const out = html(v, s);
      expect(states(out)).toContain('ready');
      expect(out).not.toContain('data-state="unavailable"');
    }
  });

  it('the committed trl2d bundle lacks prefixes and the pruning record: V4 and V5 name the missing arrays, V1 stays ready', async () => {
    const trl = await readBundle('trl2d', 'e1e-3');
    const { matrix } = await syntheticBundle();
    const s = stateOf(trl, matrix);
    const prefix = html(<PrefixView />, s);
    expect(prefix).toContain('data-state="unavailable"');
    expect(prefix).toContain('prefix.&lt;q&gt;');
    const proj = html(<ProjectionView />, s);
    expect(proj).toContain('data-state="ready"');
    expect(proj).toContain('prune.parent');
    expect(proj).toContain('Missing from the bundle');
    expect(states(html(<FieldView />, s))).toContain('ready');
  });

  it('a bundle without a leaf of the tessellation says the overlay is the integral regions', async () => {
    const trl = await readBundle('trl2d', 'e1e-3');
    const { matrix } = await syntheticBundle();
    expect(html(<FieldView />, stateOf(trl, matrix))).toMatch(/integral regions/i);
  });
});

describe('V3 and V6 work from the matrix alone', () => {
  it('V3 draws a curve per method for a case with measured cells and names the missing spectra', async () => {
    const { data, matrix } = await syntheticBundle({ without: ['spectrum.k', 'spectrum.truth', 'spectrum.certified'] });
    const out = html(<RateDistortionView />, stateOf(data, matrix, { caseId: 'a' }));
    expect(out).toContain('data-chart="rate-distortion"');
    expect(out).toContain('data-method="certified"');
    expect(out).toContain('spectrum.k');
  });

  it('V3 on a metrics-only case draws the curves the matrix holds while the spectrum states there is no bundle', async () => {
    const { matrix } = await syntheticBundle();
    const s = stateOf({ state: 'unavailable', reason: { en: 'No bundle is published for this case.', es: 'No se publica un paquete de este caso.' } }, matrix, { caseId: 'm' });
    const out = html(<RateDistortionView />, s);
    expect(out).toContain('data-chart="rate-distortion"');
    expect(out).toContain('No bundle is published for this case.');
    expect(html(<RateDistortionView />, { ...s, caseId: 'nope' })).toContain('The matrix has no measured cell for this case.');
  });

  it('V6 marks the recommended method and lists every case of the matrix', async () => {
    const { data, matrix } = await syntheticBundle();
    const out = html(<DecisionView />, stateOf(data, matrix, { caseId: 'a' }));
    expect((out.match(/data-case="/g) ?? []).length).toBe(matrix.cases.length);
    expect(out).toContain('data-recommended="true"');
    expect(out).toContain('data-table="criteria"');
    expect(out).toContain('data-table="comparisons"');
  });
});

describe.each(['en', 'es'] as const)('the run rule in the workbench (%s)', (lang) => {
  afterEach(() => setTestLang('en'));

  it('V6 shows the runs behind the fields of each comparison, and just the number when every field is its own run', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const pair = { case_id: 'a', bound: 'e1e-2', median_ratio: 0.8, wilcoxon_p: 0.005 };
    const m: MethodMatrix = { ...matrix, comparisons: [
      { ...pair, method_a: 'certified', method_b: 'lorenzo', n: 36, n_runs: 9 },
      { ...pair, method_a: 'tess', method_b: 'lorenzo', n: 36, n_runs: 36 },
    ] };
    const out = html(<DecisionView />, stateOf(data, m, { caseId: 'a', tag: 'e1e-2' }));
    expect(out).toContain(lang === 'es' ? '<td>36 (9 corridas)</td>' : '<td>36 (9 runs)</td>');
    expect(out).toContain('<td>36</td>');
    expect(out).toContain(lang === 'es' ? '<th scope="col">n (corridas)</th>' : '<th scope="col">n (runs)</th>');
  });

  it('the notes of V3 and V6 say that the intervals resample independent runs', () => {
    // the card picks the note's language from the shell's own store, which the mock does not reach: read the note of the source
    for (const name of ['DecisionView', 'RateDistortionView']) {
      const note = /note=\{\{ en: '([^']*)', es: '([^']*)' \}\}/.exec(readFileSync(resolve(__dirname, `${name}.tsx`), 'utf8'))!;
      expect(note[lang === 'es' ? 2 : 1]).toContain(lang === 'es' ? 'corridas independientes' : 'independent runs');
    }
  });
});

describe('the Context slot', () => {
  it('trl2d has a write-up with the six sections and its source, from the manifest', async () => {
    const trl = await readBundle('trl2d', 'e1e-3');
    const w = writeupOf('trl2d')!;
    expect(w.sections.map((x) => x.id)).toEqual(SECTION_IDS);
    const { matrix } = await syntheticBundle();
    const out = html(<ContextView />, stateOf(trl, matrix, { caseId: 'trl2d' }));
    for (const id of SECTION_IDS) expect(out).toContain(`data-section="${id}"`);
    expect(out).toContain(trl.manifest.source.citation.slice(0, 40).replace(/&/g, '&amp;'));
    expect(out).toContain('data-section="source"');
  });

  it('a case without a write-up declares itself unavailable and names the module', async () => {
    const { data, matrix } = await syntheticBundle();
    const out = html(<ContextView />, stateOf(data, matrix, { caseId: 'unregistered' }));
    expect(out).toContain('data-state="unavailable"');
    expect(out).toContain('src/content/cases/unregistered.tsx');
  });
});

describe('a metrics-only case never fetches a bundle', () => {
  it('loadBundle refuses before any request', async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const { loadBundle } = await import('../api/artifacts');
    const trl = await readBundle('trl2d', 'e1e-3');
    const m = { ...trl.manifest, publish: { mode: 'metrics', reason: { en: 'Too large.', es: 'Demasiado grande.' } } } as CaseManifest;
    await expect(loadBundle(m, 'e1e-3')).rejects.toThrow();
    expect(fetchSpy).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe('no number is a constant of the code', () => {
  it('changing the manifest eps changes what the Context formalization quotes', async () => {
    const trl = await readBundle('trl2d', 'e1e-3');
    const m2 = { ...trl.manifest, bounds: trl.manifest.bounds.map((b) => ({ ...b, eps: 123.456 })) } as CaseManifest;
    const { matrix } = await syntheticBundle();
    const a = html(<ContextView />, stateOf({ ...trl, manifest: m2 }, matrix, { caseId: 'trl2d', manifest: ready(m2) }));
    expect(a).toContain('123.5');
  });
});

describe('Spanish text of the matrix shows the decimal comma', () => {
  it('rewrites digit.digit in Spanish and leaves English alone', async () => {
    const { localDecimals } = await import('./DecisionView');
    expect(localDecimals('Mayor error 0.9999 eps en 903 pares', 'es')).toBe('Mayor error 0,9999 eps en 903 pares');
    expect(localDecimals('Largest error 0.9999 eps', 'en')).toBe('Largest error 0.9999 eps');
  });
});
