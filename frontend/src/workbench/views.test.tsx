// The views as a reader meets them, rendered on the synthetic bundle (every array of case-bundle 2.0.0), on the provider
// tree's fixture (which lacks prefixes and the pruning record) and on the committed trl2d bundle: each declares loading, unavailable with its reason and the arrays it lacks, or ready;
// a metrics-only case never fetches; the Context slot of a case without a write-up says so. No jsdom: static markup.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { LinkedViewProvider } from '@fasl-work/caos-app-shell';
import type { ReactNode } from 'react';
import type { BundleData } from '../api/artifacts';
import { computeLive, CaseContext, PUBLISHED_SHARE, type CaseState } from './case-state';
import { EngineNote, ToleranceControl, toleranceOptions } from './Workbench';
import { patchLayers } from './logic';
import { ContextView } from './ContextView';
import { DecisionView } from './DecisionView';
import { FieldView, channelValues } from './FieldView';
import { PatchView } from './PatchView';
import { PrefixView } from './PrefixView';
import { OffsetView } from './OffsetView';
import { RateDistortionView } from './RateDistortionView';
import { writeupOf } from '../content/cases';
import { SECTION_IDS } from '../content/cases/types';
import { BAKE, PROVIDER, readBundle as readDisk, readJson } from '../lib/bundle.disk';
import { GUARD, syntheticBundle } from './synthetic';
import { formatNumber } from '@fasl-work/caos-app-shell';
import { classesOf } from './logic';
import type { Loaded } from '../api/artifacts';
import type { CaseManifest, MethodMatrix } from '../lib/contract.types';
import { setTestLang } from '../test-lang';

vi.mock('@fasl-work/caos-app-shell', async (orig) => (await import('../test-lang')).shellWithLang(orig as never));

/** The committed bundle of a case as the views get it from the loader. */
async function readBundle(caseId: string, tag: string): Promise<BundleData> {
  const { doc, fixture, bundle } = await readDisk({ label: `${caseId}/${tag}`, caseId, tag, root: BAKE });
  return { manifest: readJson<CaseManifest>(BAKE, `manifests/${caseId}.json`), tag, doc, bundle, fixture, fixtureReason: null };
}

/** The provider tree's offset bundle, as the views get it from the loader. */
async function readProvider(): Promise<BundleData> {
  const { doc, fixture, bundle } = await readDisk({ label: 'fx-grid/e1e-3', caseId: 'fx-grid', tag: 'e1e-3', root: PROVIDER });
  return { manifest: readJson<CaseManifest>(PROVIDER, 'manifests/fx-grid.json'), tag: 'e1e-3', doc, bundle, fixture, fixtureReason: null };
}

const ready = <T,>(data: T): Loaded<T> => ({ state: 'ready', data });

function stateOf(data: BundleData | Loaded<BundleData>, matrix: MethodMatrix | Loaded<MethodMatrix>, over: Partial<CaseState> = {}): CaseState {
  const d: Loaded<BundleData> = 'state' in data ? data : ready(data);
  const mx: Loaded<MethodMatrix> = 'state' in matrix ? matrix : ready(matrix);
  const bd = d.state === 'ready' ? d.data : null;
  const live = bd ? computeLive(bd, over.share ?? PUBLISHED_SHARE) : null;
  return {
    caseId: bd?.manifest.case_id ?? 'a',
    tag: bd?.tag ?? 'e1e-2',
    manifest: bd ? ready(bd.manifest) : { state: 'loading' },
    data: d,
    matrix: mx,
    share: PUBLISHED_SHARE,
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
    for (const v of [<FieldView />, <PatchView />, <PrefixView />, <OffsetView />]) expect(states(html(v, s))).toContain('loading');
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
    for (const v of [<FieldView />, <PatchView />, <PrefixView />, <OffsetView />]) {
      const out = html(v, s);
      expect(states(out)).toContain('ready');
      expect(out).not.toContain('data-state="unavailable"');
    }
  });

  it('the provider bundle lacks prefixes and the pruning record: V4 and V5 name the missing arrays, V1 stays ready', async () => {
    const fx = await readProvider();
    const { matrix } = await syntheticBundle();
    const s = stateOf(fx, matrix);
    const prefix = html(<PrefixView />, s);
    expect(prefix).toContain('data-state="unavailable"');
    expect(prefix).toContain('prefix.&lt;q&gt;');
    const offsets = html(<OffsetView />, s);
    expect(offsets).toContain('data-state="ready"');
    expect(offsets).toContain('prune.parent');
    expect(offsets).toContain('Missing from the bundle');
    expect(states(html(<FieldView />, s))).toContain('ready');
  });

  it('a bundle without a leaf of the tessellation says the overlay is the integral regions', async () => {
    const trl = await readBundle('trl2d', 'e1e-3');
    const { matrix } = await syntheticBundle();
    expect(html(<FieldView />, stateOf(trl, matrix))).toMatch(/integral regions/i);
  });
});

describe.each(['en', 'es'] as const)('V5 on the offsets (%s)', (lang) => {
  afterEach(() => setTestLang('en'));

  it('asks its question and reads the region, K, the offset taken and why one always exists', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const out = html(<OffsetView />, stateOf(data, matrix));
    const live = computeLive(data, PUBLISHED_SHARE);
    expect(out).toContain('data-state="ready"');
    expect(out).toContain('data-region="0"');
    expect(out).not.toContain('data-no-offset');
    expect(out).toContain(`K = ${live.k}`);
    expect(out).toContain(`j = ${live.offsets![0]}`);
    expect(out).toContain(lang === 'es' ? 'Por qué siempre existe uno' : 'Why one always exists');
    expect(out).toContain(lang === 'es' ? 'Recorrer los desplazamientos' : 'Play the offsets');
    expect(out).not.toContain('data-note="not-cheapest"');
    expect(out).toContain('guard-candidates'); // the synthetic bundle's guard kept a fixed tree
  });

  it('at another tolerance says that the browser choice is not the cheapest one', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const out = html(<OffsetView />, stateOf(data, matrix, { share: 0.003 }));
    expect(out).toContain('data-note="not-cheapest"');
    expect(out).toContain(lang === 'es' ? 'no es la elección más barata' : 'not the cheapest');
  });

  it('flags a region that no offset conserves, in words and in a data attribute', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const planted = { ...computeLive(data, PUBLISHED_SHARE), failed: [0] };
    const out = html(<OffsetView />, stateOf(data, matrix, { live: planted }));
    expect(out).toContain('data-no-offset="true"');
    expect(out).toContain('data-flag="no-offset"');
    expect(out).toContain(lang === 'es' ? 'Sin desplazamiento que conserve' : 'No offset conserves this region');
  });

  it('a region of one value and K = 1 draw without error', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const live = computeLive(data, PUBLISHED_SHARE);
    const one = { ...live, k: 1, offsets: new Int32Array(4), errors: new Float64Array(4) };
    expect(states(html(<OffsetView />, stateOf(data, matrix, { live: one })))).toContain('ready');
  });

  it('without the recovery fixture names it, and the view is a replay', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const out = html(<OffsetView />, stateOf({ ...data, fixture: null }, matrix));
    expect(out).toContain('data-state="unavailable"');
    expect(out).toContain('recovery.json');
  });

  it('the rail offers the five tolerances with the published one marked, and says what the live answer is', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const control = html(<ToleranceControl value={PUBLISHED_SHARE} onChange={() => undefined} disabled={false} />, stateOf(data, matrix));
    expect((control.match(/role="radio"/g) ?? []).length).toBe(5);
    // the shell's chip group takes its language from the shell's own store, which the mock does not reach: read the labels
    expect(toleranceOptions().map((o) => o.label[lang])).toEqual(lang === 'es' ? ['0,3', '0,1', '0,03', '0,01 (publicada)', '0,003'] : ['0.3', '0.1', '0.03', '0.01 (published)', '0.003']);
    expect(readFileSync(resolve(__dirname, 'Workbench.tsx'), 'utf8')).toContain('Tolerancia en cada integral de región, fracción de eps por el peso de la región');
    const same = html(<EngineNote />, stateOf(data, matrix));
    expect(same).toContain('data-engine="reproduced"');
    const other = html(<EngineNote />, stateOf(data, matrix, { share: 0.3 }));
    expect(other).toContain('data-engine="browser-choice"');
    expect(other).toContain(lang === 'es' ? 'no es la más barata' : 'not the cheapest');
    expect(html(<EngineNote />, stateOf({ ...data, fixture: null }, matrix))).toContain('data-engine="replay"');
  });
});

describe('V2 on the offsets', () => {
  it('a Lorenzo base has no prediction to draw and says why', async () => {
    const { data, matrix } = await syntheticBundle();
    const zero = data.bundle.values('prediction').fill(0);
    expect(zero.length).toBeGreaterThan(0);
    const layers = patchLayers(data, { kind: 'region', id: 0 }, null);
    expect(layers.find((l) => l.id === 'prediction')!.note!.en).toMatch(/Lorenzo/);
    const out = html(<PatchView />, stateOf(data, matrix));
    expect(out).toContain('data-layer-note="prediction"');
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

describe.each(['en', 'es'] as const)('V5: the tree the guard kept (%s)', (lang) => {
  afterEach(() => setTestLang('en'));
  const bits = (v: number) => formatNumber(v, lang, { decimals: 0 });
  const render = async (guard: typeof GUARD | null) => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle({ guard });
    return html(<OffsetView />, stateOf(data, matrix));
  };
  const fixedSentence = lang === 'es' ? 'eligió el árbol fijo de parche de lado 4' : 'kept the fixed tree of patch side 4';

  it('kept pruned: draws the tree and, under it, the candidates with the kept bar marked', async () => {
    const out = await render({ kept: 'pruned', patch: null, candidates: GUARD.candidates });
    expect(out).toContain('data-chart="prune-tree"');
    expect(out).toContain('data-chart="guard-candidates"');
    expect(out.indexOf('data-chart="prune-tree"')).toBeLessThan(out.indexOf('data-chart="guard-candidates"'));
    expect(out.match(/data-kept="true"/g)).toHaveLength(1);
  });

  it('kept fixed with candidates: the chart and the sentence, with their figures read from the bundle, and no tree', async () => {
    const out = await render(GUARD);
    expect(out).not.toContain('data-chart="prune-tree"');
    expect(out).toContain('data-chart="guard-candidates"');
    expect(out).toContain(fixedSentence);
    const pruned = Math.min(...GUARD.candidates!.filter((c) => c.tree === 'pruned').map((c) => c.payload_bits));
    const kept = Math.min(...GUARD.candidates!.filter((c) => c.tree === 'fixed' && c.patch === 4).map((c) => c.payload_bits));
    expect(out).toContain(lang === 'es' ? `${bits(kept)} bits, frente a ${bits(pruned)} del árbol podado` : `${bits(kept)} bits, against ${bits(pruned)} for the pruned tree`);
    expect(out).toContain(lang === 'es' ? 'elegido' : 'kept');
    expect(out).toContain(lang === 'es' ? 'fijo 8' : 'fixed 8');
  });

  it('a changed candidate changes its tooltip: no figure is typed in the view', async () => {
    const changed = { ...GUARD, candidates: GUARD.candidates!.map((c, i) => (i === 0 ? { ...c, payload_bits: 987654 } : c)) };
    const before = await render(GUARD);
    const after = await render(changed);
    expect(before).not.toContain(bits(987654));
    expect(after).toMatch(new RegExp(`title="[^"]*${bits(987654).replace('.', '\\.')}`));
  });

  it('on a mesh the number of a fixed tree is the most values a leaf holds, not a side', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle({ guard: { ...GUARD, patch: 4 } });
    data.doc.tessellation.kind = 'kdtree';
    const out = html(<OffsetView />, stateOf(data, matrix));
    expect(out).toContain(lang === 'es' ? 'el árbol fijo de hojas de hasta 4 valores' : 'the fixed tree of leaves of at most 4 values');
    expect(out).not.toContain(fixedSentence);
  });

  it('kept fixed without candidates: the sentence with the patch and why the others are absent', async () => {
    const out = await render({ kept: 'fixed', patch: 4, candidates: null });
    expect(out).not.toContain('data-chart="guard-candidates"');
    expect(out).not.toContain('data-chart="prune-tree"');
    expect(out).toContain(fixedSentence);
    expect(out).toContain(lang === 'es' ? 'no se reproduce solo a partir del campo' : 'is not reproduced from the field alone');
  });

  it('no guard key: the tree as before, or the declared absent state', async () => {
    const tree = await render(null);
    expect(tree).toContain('data-chart="prune-tree"');
    expect(tree).not.toContain('guard-candidates');
    const { data, matrix } = await syntheticBundle({ guard: null, without: ['prune.*'] });
    const absent = html(<OffsetView />, stateOf(data, matrix));
    expect(absent).toContain('data-state="unavailable"');
    expect(absent).toContain('prune.parent');
  });
});

describe.each(['en', 'es'] as const)('V1: the classes of the residual (%s)', (lang) => {
  afterEach(() => setTestLang('en'));
  const layer = () => <FieldView initialChannel="classes" />;

  it('colours every value by its class, with a legend entry a class whose counts are those of the array', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const out = html(layer(), stateOf(data, matrix));
    const array = data.bundle.raw('residual.class');
    expect(out).toContain('data-channel="classes"');
    expect(out).toContain(lang === 'es' ? 'Clases del residuo' : 'Classes of the residual');
    const entries = [...out.matchAll(/data-class="(\d+)" data-values="(\d+)"/g)];
    expect(entries).toHaveLength(data.doc.classes!.n_classes);
    for (const [, k, n] of entries) expect(Number(n)).toBe(Array.from(array).filter((v) => v === Number(k)).length);
    const shown = channelValues('classes', data, data.bundle.values('recovered'), null);
    expect(Array.from(shown.values)).toEqual(Array.from(array));
    expect(new Set(Array.from(shown.values, (v) => shown.lut[v])).size).toBe(data.doc.classes!.n_classes);
  });

  it('the stacked bar adds up to the bits of the residual and the sentence reads the share of the map', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle();
    const out = html(layer(), stateOf(data, matrix));
    const parts = [...out.matchAll(/data-part="[^"]+" data-bits="(\d+)"/g)].map((m) => Number(m[1]));
    const residual = data.doc.description.streams.find((s) => s.role === 'residual')!.bits;
    expect(parts).toHaveLength(data.doc.classes!.n_classes + 1);
    expect(parts.reduce((a, b) => a + b, 0)).toBe(residual);
    const share = formatNumber((100 * data.doc.classes!.map_bits) / residual, lang, { digits: 3 });
    expect(out).toContain(lang === 'es' ? `${data.doc.classes!.n_classes} tablas en vez de una: el mapa que las ubica cuesta ${share} % del residuo.` : `${data.doc.classes!.n_classes} tables instead of one: the map that places them costs ${share} % of the residual.`);
  });

  it('without the block the layer is offered and says why there is no map', async () => {
    setTestLang(lang);
    const { data, matrix } = await syntheticBundle({ without: ['residual.class'] });
    expect(data.doc.classes).toBeUndefined();
    expect(classesOf(data)).toBeNull();
    const out = html(layer(), stateOf(data, matrix));
    expect(out).toContain(lang === 'es' ? 'Una sola tabla sirve a todo el campo: aquí ningún mapa de clases ahorró más de lo que cuesta.' : 'One table serves the whole field: here no map of classes saved more than it costs.');
    expect(out).toContain(lang === 'es' ? 'Clases del residuo' : 'Classes of the residual');
    expect(out).not.toContain('data-part=');
  });
});
