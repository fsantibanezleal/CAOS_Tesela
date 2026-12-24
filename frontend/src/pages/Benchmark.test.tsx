import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToString } from 'react-dom/server';
import { setTestLang, shellWithLang } from '../test-lang';
import { BenchmarkPage } from './Benchmark';
import { CasesAndBounds, Coverage, ExperimentsPage, Hypotheses } from './Experiments';
import { FIXTURE_MATRIX, SINGLE_CASE_MATRIX } from './matrix.fixture';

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
