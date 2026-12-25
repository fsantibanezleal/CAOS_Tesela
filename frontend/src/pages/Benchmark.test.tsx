import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToString } from 'react-dom/server';
import { setTestLang, shellWithLang } from '../test-lang';
import { BenchmarkPage } from './Benchmark';
import { CasesAndBounds, Coverage, ExperimentsPage, Hypotheses } from './Experiments';
import { FIXTURE_MATRIX, FIXTURE_SWEEP, SINGLE_CASE_MATRIX } from './matrix.fixture';
import { toleranceRows } from './matrix';

vi.mock('@fasl-work/caos-app-shell', async (orig) => shellWithLang(orig as never));
const ready = <T,>(data: T) => ({ state: 'ready', data }) as never;
const TIER = /\b(classical|state of the art|state-of-the-art|SOTA|BS-\d|estado del arte|cl[aá]sic[oa]s?)\b/i;
const strip = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&[a-z#0-9]+;/g, ' ');

describe.each(['en', 'es'] as const)('Benchmark and Experiments on a fixture matrix (%s)', (lang) => {
  beforeEach(() => setTestLang(lang));

  it('renders the methods by cases with the stated reason of a gap at the default bound', () => {
    const html = renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />);
    const text = strip(html);
    expect(text).toContain(lang === 'es' ? 'Campo alfa' : 'Alpha field');
    expect(text).toContain(lang === 'es' ? 'La compilación no llegó a esta celda.' : 'The bake did not reach this cell.');
    expect(html).toContain('data-control');
    expect(html).toContain('data-chart');
    expect(text).not.toMatch(TIER);
  });

  it('shows a criterion that is not met as not met', () => {
    const text = strip(renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />));
    expect(text).toContain(lang === 'es' ? 'No en todos los casos.' : 'Not on every case.');
    expect(text).toContain(lang === 'es' ? 'La teselación supera a la base.' : 'The tessellation beats the base.');
  });

  it('says that the intervals resample independent runs', () => {
    const text = strip(renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />));
    expect(text).toContain(lang === 'es' ? 'remuestrea corridas independientes' : 'resamples independent runs');
  });

  it('renders a single-case matrix without a gap', () => {
    const html = renderToString(<BenchmarkPage matrix={ready(SINGLE_CASE_MATRIX)} manifests={ready([])} />);
    expect(strip(html)).toContain(lang === 'es' ? 'Campo alfa' : 'Alpha field');
    expect(strip(html)).not.toContain(lang === 'es' ? 'Volumen beta' : 'Beta volume');
  });

  it('shows the pending state, never a blank page, when the matrix is absent', () => {
    const html = renderToString(<BenchmarkPage matrix={{ state: 'unavailable', reason: { en: 'No matrix baked yet.', es: 'Aún no hay matriz.' } } as never} manifests={{ state: 'loading' } as never} />);
    expect(strip(html)).toContain(lang === 'es' ? 'Aún no hay matriz.' : 'No matrix baked yet.');
  });

  it('shows the two new measures under each cell of the table', () => {
    const text = strip(renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />));
    expect(text).toContain(lang === 'es' ? 'L2 ponderado 0,02' : 'weighted L2 0.02');
    expect(text).toContain(lang === 'es' ? 'espectro 0,875' : 'spectrum 0.875');
  });

  it('draws what a tighter integral costs, with the same numbers in a table and the reason of a gap', () => {
    const html = renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} tolerance={ready(FIXTURE_SWEEP)} />);
    const text = strip(html);
    expect(text).toContain(lang === 'es' ? 'La tolerancia de cada integral de región es una fracción' : 'The tolerance on every region integral is a share');
    expect(html).toContain('data-chart="tolerance"');
    expect(html).toContain('data-sweep-case="alpha"');
    expect(text).toContain(lang === 'es' ? 'Ningún número de desplazamientos la sostiene.' : 'No count of offsets holds it.');
    expect(text).toContain(lang === 'es' ? '1,6' : '1.6');
    expect(text).toContain(lang === 'es' ? 'Proyección' : 'Projection');
    expect(text).not.toMatch(TIER);
  });

  it('a sweep that is absent shows the readiness reason, not an empty figure', () => {
    const html = renderToString(<BenchmarkPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} tolerance={{ state: 'unavailable', reason: { en: 'tolerance.json is not available yet.', es: 'tolerance.json aún no está disponible.' } } as never} />);
    expect(strip(html)).toContain(lang === 'es' ? 'tolerance.json aún no está disponible.' : 'tolerance.json is not available yet.');
  });

  it('a gap stays a gap in the series of the figure', () => {
    const rows = toleranceRows(FIXTURE_SWEEP, 'alpha');
    expect(rows.shares).toEqual([0.003, 0.3]);
    expect(rows.series.map((s) => [s.method_id, s.ratio])).toEqual([['proj', [1.6, 1.1]], ['tile', [null, 1.2]]]);
  });

  it('renders the experiment sections from the fixture', () => {
    const parts = [
      renderToString(<CasesAndBounds matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />),
      renderToString(<Hypotheses matrix={ready(FIXTURE_MATRIX)} />),
      renderToString(<Coverage matrix={ready(FIXTURE_MATRIX)} />),
    ].join(' ');
    expect(parts).toContain('<table');
    const text = strip(parts);
    expect(text).toContain(lang === 'es' ? 'La compilación no llegó a esta celda.' : 'The bake did not reach this cell.');
    expect(text).not.toMatch(TIER);
    expect(renderToString(<ExperimentsPage matrix={ready(FIXTURE_MATRIX)} manifests={ready([])} />).length).toBeGreaterThan(500);
  });
});
