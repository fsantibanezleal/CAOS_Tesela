// The write-ups of the ten cases as a reader meets them: six sections in both languages, every number read from the manifest,
// the licence as the source manifest states it, the absent views named on a metrics-only case, the note on unit spacing on the
// four cases whose reader uses it, every citation resolving, and no internal tier word in the text.
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ContextView } from '../../workbench/ContextView';
import type { ReactNode } from 'react';
import { CitationsProvider, LinkedViewProvider } from '@fasl-work/caos-app-shell';
import { BAKE, readJson } from '../../lib/bundle.disk';
import type { CaseManifest, MethodMatrix } from '../../lib/contract.types';
import { CaseContext, type CaseState } from '../../workbench/case-state';
import { CITATIONS } from '../citations';
import { WRITEUPS, writeupOf } from './index';
import { SECTION_IDS, type Lang } from './types';

// The context view takes its language from the shell; the test sets it.
const shell = vi.hoisted(() => ({ lang: 'en' as 'en' | 'es' }));
vi.mock('@fasl-work/caos-app-shell', async (original) => ({ ...(await original<object>()), useShellLang: () => shell.lang }));

const IDS = ['trl2d', 'darcy', 'swe', 'diffreact', 'cavity', 'era5', 'airfrans', 'nyx', 'miranda', 'isabel'];
const METRICS_ONLY = ['nyx', 'miranda', 'isabel'];
const UNIT_SPACING = ['cavity', 'nyx', 'miranda', 'isabel'];
const manifest = (id: string) => readJson<CaseManifest>(BAKE, `manifests/${id}.json`);
const matrix = readJson<MethodMatrix>(BAKE, 'matrix.json');
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;');

const state = (matrixState: CaseState['matrix']): CaseState => ({ matrix: matrixState }) as unknown as CaseState;
const READY = state({ state: 'ready', data: matrix });

function section(id: string, sec: string, lang: Lang, m: CaseManifest = manifest(id), ctx: CaseState = READY): string {
  const s = writeupOf(id)!.sections.find((x) => x.id === sec)!;
  const node: ReactNode = (
    <CitationsProvider items={CITATIONS}>
      <CaseContext.Provider value={ctx}>{s.body(m, lang)}</CaseContext.Provider>
    </CitationsProvider>
  );
  return renderToStaticMarkup(node);
}
const whole = (id: string, lang: Lang, m?: CaseManifest, ctx?: CaseState) => SECTION_IDS.map((s) => section(id, s, lang, m, ctx)).join('\n');
const textOf = (markup: string) => markup.replace(/<[^>]+>/g, ' ');

describe('the registry', () => {
  it('holds the ten cases of the matrix, each with the six sections in order', () => {
    expect(Object.keys(WRITEUPS).sort()).toEqual([...IDS].sort());
    for (const id of IDS) expect(writeupOf(id)!.sections.map((s) => s.id)).toEqual(SECTION_IDS);
    expect(matrix.cases.map((c) => c.case_id).sort()).toEqual([...IDS].sort());
  });
});

describe.each(IDS)('the write-up of %s', (id) => {
  for (const lang of ['en', 'es'] as Lang[]) {
    it(`renders its six sections in ${lang}, each with prose`, () => {
      for (const sec of SECTION_IDS) {
        const out = section(id, sec, lang);
        expect(textOf(out).replace(/\s+/g, ' ').trim().length).toBeGreaterThan(200);
      }
    });
  }

  it('the two languages differ in every section', () => {
    for (const sec of SECTION_IDS) expect(textOf(section(id, sec, 'en'))).not.toEqual(textOf(section(id, sec, 'es')));
  });

  it('the formalization carries equations, each with a caption', () => {
    const out = section(id, 'formalization', 'en');
    const eqs = out.match(/<div class="equation">/g) ?? [];
    expect(eqs.length).toBeGreaterThanOrEqual(2);
    expect((out.match(/class="equation-caption"/g) ?? []).length).toBe(eqs.length);
  });

  it('quotes the licence and the attribution of the source manifest', () => {
    const m = manifest(id);
    const out = section(id, 'scope', 'en');
    expect(out).toContain(esc(m.source.licence_id));
    expect(out).toContain(esc(m.source.attribution));
  });

  it('shows the three bounds from the matrix and never a blank table', () => {
    const m = manifest(id);
    const out = section(id, 'variants', 'en');
    for (const b of m.bounds) expect(out).toContain(`data-bound="${b.tag}"`);
    expect(out).toContain('data-table="variants"');
  });

  it('no internal tier word reaches the text', () => {
    for (const lang of ['en', 'es'] as Lang[]) {
      const t = textOf(whole(id, lang));
      expect(t).not.toMatch(/classical|state of the art|state-of-the-art|beyond the|\bSOTA\b|\bBS-\d|cl[aá]sic[oa]|estado del arte|m[aá]s all[aá] del estado/i);
      expect(t).not.toMatch(/CAOS|(^|\s)[A-Za-z]:[\\/]|\.tsx|frontend\//);
    }
  });

  it('every citation id resolves in the list of the product', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    for (const lang of ['en', 'es'] as Lang[]) whole(id, lang);
    expect(spy.mock.calls.filter((c) => /unknown citation|without a caption/.test(String(c[0])))).toEqual([]);
    spy.mockRestore();
  });
});

describe('a metrics-only case', () => {
  it.each(METRICS_ONLY)('%s names the views that are absent and why', (id) => {
    const m = manifest(id);
    expect(m.publish?.mode).toBe('metrics');
    const en = section(id, 'reading', 'en');
    expect(en).toContain('data-views="metrics-only"');
    for (const v of ['Describe', 'Recover', 'Certify']) expect(en).toContain(v);
    expect(en).toContain(esc(m.publish!.reason![ 'en' ]));
    const es = section(id, 'reading', 'es');
    for (const v of ['Describir', 'Recuperar', 'Certificar']) expect(es).toContain(v);
  });

  it.each(IDS.filter((i) => !METRICS_ONLY.includes(i)))('%s, which publishes a bundle, says every view applies', (id) => {
    expect(section(id, 'reading', 'en')).toContain('data-views="all"');
  });
});

describe('the integrals in index units', () => {
  it.each(IDS)('%s carries the unit-spacing note exactly when its reader uses unit spacing', (id) => {
    const has = section(id, 'variables', 'en').includes('data-note="index-units"');
    expect(has).toBe(UNIT_SPACING.includes(id));
  });

  it.each(UNIT_SPACING)('%s never calls its integral a mass, an energy or a heat', (id) => {
    const t = textOf(whole(id, 'en')).toLowerCase();
    for (const bad of ['is the mass of', 'is the energy', 'heat content of']) expect(t).not.toContain(bad);
    expect(t).toContain('index units');
  });
});

describe('numbers are read, not typed', () => {
  it('changing the manifest changes the bounds, the range and the split of every write-up', () => {
    for (const id of IDS) {
      const m = manifest(id);
      const m2 = { ...m, bounds: m.bounds.map((b) => ({ ...b, eps: 987.654 })), variable: { ...m.variable, range: [-111.111, 222.222] as [number, number] }, split: { ...m.split, train: 123457 } } as CaseManifest;
      const t = textOf(whole(id, 'en', m2));
      expect(t).toContain('987.7');
      expect(t).toContain('-111.1');
      expect(t).toContain('123,457');
    }
  });

  it('the table of the bounds reads the measured cells of the matrix', () => {
    const cell = matrix.cells.find((c) => c.case_id === 'darcy' && c.method_id === 'certified' && c.bound === 'e1e-3' && c.status === 'measured')!;
    const out = section('darcy', 'variants', 'en');
    expect(textOf(out)).toContain(String(Number(cell.bpv!.median.toPrecision(4))));
  });

  it('a value over its limit is printed over it, in the table of the bounds', () => {
    const cells = matrix.cells.map((c) => (c.case_id === 'darcy' && c.method_id === 'certified' ? { ...c, max_err_over_eps: 1.00004, integral_err_over_tau: 1.000002 } : c));
    const over = state({ state: 'ready', data: { ...matrix, cells } });
    expect(section('darcy', 'variants', 'en', manifest('darcy'), over)).toContain('1.00004');
    expect(section('darcy', 'variants', 'en', manifest('darcy'), over)).toContain('1.000002');
    expect(section('darcy', 'variants', 'es', manifest('darcy'), over)).toContain('1,000002');
  });
});

describe('a case whose data is missing', () => {
  it.each(IDS)('%s with no matrix still renders its prose and says why the numbers are absent', (id) => {
    const out = section(id, 'variants', 'en', manifest(id), state({ state: 'unavailable', reason: { en: 'The matrix is not baked yet.', es: 'La tabla aún no está horneada.' } }));
    expect(out).toContain('data-state="unavailable"');
    expect(out).toContain('The matrix is not baked yet.');
    expect(textOf(whole(id, 'en', manifest(id), state({ state: 'loading' }))).length).toBeGreaterThan(2000);
    expect(section(id, 'variants', 'es', manifest(id), state({ state: 'unavailable', reason: { en: 'x', es: 'La tabla aún no está horneada.' } }))).toContain('La tabla aún no está horneada.');
  });
});

/** The texts of the elements a reader's translator, and the gate on decimal marks, leave as they are. */
const untranslated = (markup: string) => [...markup.matchAll(/<(?:span|strong|a)\b[^>]*translate="no"[^>]*>([^<]*)</g)].map((x) => x[1]);

describe.each(IDS)('the licence identifier of %s', (id) => {
  it.each(['en', 'es'] as Lang[])('is printed as the manifest states it in the scope section (%s)', (lang) => {
    expect(untranslated(section(id, 'scope', lang))).toContain(esc(manifest(id).source.licence_id));
  });

  it.each(['en', 'es'] as Lang[])('is printed as the manifest states it in the source line of the context view (%s)', (lang) => {
    shell.lang = lang;
    const m = manifest(id);
    const ctx = { caseId: id, manifest: { state: 'ready', data: m }, matrix: READY.matrix } as unknown as CaseState;
    const out = renderToStaticMarkup(
      <CitationsProvider items={CITATIONS}>
        <LinkedViewProvider>
          <CaseContext.Provider value={ctx}>
            <ContextView />
          </CaseContext.Provider>
        </LinkedViewProvider>
      </CitationsProvider>,
    );
    shell.lang = 'en';
    const source = out.slice(out.indexOf('data-section="source"'));
    expect(untranslated(source)).toContain(esc(m.source.licence_id));
  });
});
