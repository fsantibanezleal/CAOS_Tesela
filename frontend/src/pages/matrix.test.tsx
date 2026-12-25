import { describe, expect, it, vi } from 'vitest';
import { renderToString } from 'react-dom/server';
import { setTestLang, shellWithLang } from '../test-lang';
import type { CaseManifest, MatrixCell, MethodMatrix } from '../lib/contract.types';
import { limitText } from '../lib/limit-text';
import { MethodsByCases, RateAgainstBound, RateCard, ratioToReference } from './matrix';

vi.mock('@fasl-work/caos-app-shell', async (orig) => shellWithLang(orig as never));
const strip = (html: string) => html.replace(/<!-- -->/g, '').replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/&[a-z#0-9]+;/g, ' ');
const t = (s: string) => ({ en: s, es: s });
const iv = (m: number) => ({ median: m, ci_low: m, ci_high: m });

function cell(case_id: string, method_id: string, bpv: number, over: Partial<MatrixCell> = {}): MatrixCell {
  return { case_id, method_id, bound: 'e2', status: 'measured', reason: null, n: 1, n_runs: 1, bound_violations: 0, bpv: iv(bpv), max_err_over_eps: 0.9, integral_err_over_tau: 0.8, rel_l2_weighted: iv(0.02), spectrum_kept: iv(0.9), ...over } as MatrixCell;
}
const method = (method_id: string, name: string) => ({ method_id, name: t(name), family: 'predictive', domains: ['grid'], conservation: false, model_bytes: 0, reference: { doi: null, text: 'Fixture' } });

/** A method measured on the cheap case only, and one on a case with no reference at all. */
const MATRIX = {
  bounds: [{ tag: 'e2', bound_rel: 0.01 }],
  cases: ['cheap', 'costly', 'lone'].map((id) => ({ case_id: id, title: t(id), domain_kind: 'grid', n_evaluate: 1, publish: 'fields' })),
  methods: [method('lorenzo', 'Predictor'), method('sz', 'Library'), method('mine', 'Cheap only'), method('apart', 'Elsewhere')],
  cells: [
    cell('cheap', 'lorenzo', 1.0, { header_bytes: 200 }), cell('cheap', 'sz', 0.9), cell('cheap', 'mine', 1.2),
    cell('costly', 'lorenzo', 6.0), cell('costly', 'sz', 6.0),
    cell('lone', 'apart', 3.0),
  ],
} as unknown as MethodMatrix;

describe('the rate against the bound', () => {
  it('the ratio of a method measured on one cheap case only is its ratio on that case', () => {
    expect(ratioToReference(MATRIX, 'mine', 'e2')).toEqual({ value: 1.2, cases: 1 });
    expect(ratioToReference(MATRIX, 'lorenzo', 'e2')).toEqual({ value: 1, cases: 2 });
    expect(ratioToReference(MATRIX, 'sz', 'e2')).toEqual({ value: 0.95, cases: 2 });
    expect(ratioToReference(MATRIX, 'apart', 'e2')).toBeNull();
  });

  it('the all-cases view draws ratios, labels the number of cases and names the method with no case in common', () => {
    setTestLang('en');
    const html = renderToString(<RateAgainstBound matrix={MATRIX} view="all" />);
    expect(html).toContain('data-view="all"');
    expect(html).toContain('Cheap only, e2: 1.2 times the rate of Predictor over 1 case');
    expect(strip(html)).toContain('Median ratio of the rate to the Predictor');
    expect(html).not.toContain('data-method="apart"');
    expect(strip(html)).toContain('Elsewhere');
    expect(strip(html)).toContain('no case in common');
  });

  it('a case view draws the absolute rates of that case only', () => {
    setTestLang('en');
    const html = renderToString(<RateAgainstBound matrix={MATRIX} view="costly" />);
    expect(html).toContain('data-view="costly"');
    expect(html).toContain('Library, e2: 6 bits per value');
    expect(html).not.toContain('data-method="mine"');
  });

  it('opens on the default case of the index, else the first case, with one option per case and one for all', () => {
    setTestLang('en');
    const html = renderToString(<RateCard matrix={MATRIX} defaultCase="costly" />);
    expect(html).toContain('data-view="costly"');
    for (const label of ['cheap', 'costly', 'lone', 'All cases']) expect(strip(html)).toContain(label);
    expect(renderToString(<RateCard matrix={MATRIX} defaultCase="gone" />)).toContain('data-view="cheap"');
    expect(renderToString(<RateCard matrix={MATRIX} />)).toContain('data-view="cheap"');
  });

  it('without the reference it draws a case and says that the ratio view has no reference', () => {
    setTestLang('es');
    const bare = { ...MATRIX, cells: MATRIX.cells.filter((c) => c.method_id !== 'lorenzo') } as MethodMatrix;
    const html = renderToString(<RateAgainstBound matrix={bare} view="all" />);
    expect(html).toContain('data-view="cheap"');
    expect(strip(html)).toContain('no tiene referencia');
  });
});

describe('the cells of the table', () => {
  const manifests = [{ case_id: 'cheap', domain: { n_values: 1600, per_sample: false } }] as unknown as CaseManifest[];

  it('give the size of the header in bits per value beside the rate', () => {
    setTestLang('en');
    const text = strip(renderToString(<MethodsByCases matrix={MATRIX} bound="e2" manifests={manifests} />));
    expect(text).toContain('header 1');
    expect(strip(renderToString(<MethodsByCases matrix={MATRIX} bound="e2" />))).toContain('header 200 B');
  });

  it('print a ratio above the limit with enough digits to be seen above it', () => {
    expect(limitText(1.0004, 'en')).toBe('1.0004');
    expect(limitText(1.0004, 'es')).toBe('1,0004');
    expect(limitText(1.000000001, 'en')).toBe('1.000000001');
    expect(limitText(0.99998, 'en')).toBe('1');
    expect(limitText(1.2, 'en')).toBe('1.2');
    const over = { ...MATRIX, cells: [cell('cheap', 'lorenzo', 1, { max_err_over_eps: 1.0004, integral_err_over_tau: 1.0002 })] } as MethodMatrix;
    const text = strip(renderToString(<MethodsByCases matrix={over} bound="e2" />));
    expect(text).toContain('1.0004');
    expect(text).toContain('1.0002');
  });
});
