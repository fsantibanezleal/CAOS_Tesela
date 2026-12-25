// A small hand-built method matrix for the page tests: two cases (one publishing metrics only), three methods, two bounds, a
// not-applicable cell, a not-measured cell, a method with no cell on a case, a method measured at one bound only, one criterion
// met and one not met. The numbers are made up for the tests and are never rendered by the product.
import type { MatrixCell, MethodMatrix, ToleranceSweep } from '../lib/contract.types';

const iv = (m: number) => ({ median: m, ci_low: m * 0.9, ci_high: m * 1.1 });
const t = (en: string, es: string) => ({ en, es });

function cell(case_id: string, method_id: string, bound: string, over: Partial<MatrixCell> = {}): MatrixCell {
  return {
    case_id, method_id, bound, status: 'measured', reason: null, n: 4, n_runs: 4, bound_violations: 0,
    bpv: iv(1.5), max_err_over_eps: 0.97, integral_err_over_tau: 0.8, rel_l2: iv(0.01), rel_l2_weighted: iv(0.02), spectrum_kept: iv(0.875), psnr: iv(60), encode_ms: iv(10), decode_ms: iv(5),
    ...over,
  } as MatrixCell;
}

const missing = { bpv: null, max_err_over_eps: null, integral_err_over_tau: null, rel_l2: null, rel_l2_weighted: null, spectrum_kept: null, psnr: null, encode_ms: null, decode_ms: null, bound_violations: null, n: 0, n_runs: 0 };

export const FIXTURE_MATRIX = {
  schema: 'tesela.matrix/v1',
  engine_version: 'test',
  teselado_version: 'test',
  bounds: [{ tag: 'e1', bound_rel: 0.01 }, { tag: 'e2', bound_rel: 0.001 }],
  cases: [
    { case_id: 'alpha', title: t('Alpha field', 'Campo alfa'), domain_kind: 'grid2d', n_evaluate: 4, publish: 'fields' },
    { case_id: 'beta', title: t('Beta volume', 'Volumen beta'), domain_kind: 'grid3d', n_evaluate: 1, publish: 'metrics-only' },
  ],
  methods: [
    { method_id: 'base', name: t('Base codec', 'Códec base'), family: 'predictive', domains: ['grid'], conservation: false, model_bytes: 0, reference: { doi: null, text: 'Fixture' } },
    { method_id: 'proj', name: t('Projection', 'Proyección'), family: 'constraint', domains: ['grid'], conservation: true, model_bytes: 0, reference: { doi: null, text: 'Fixture' } },
    { method_id: 'tile', name: t('Tessellation', 'Teselación'), family: 'learned', domains: ['grid'], conservation: true, model_bytes: 0, reference: { doi: null, text: 'Fixture' } },
  ],
  cells: [
    cell('alpha', 'base', 'e1'), cell('alpha', 'base', 'e2', { bpv: iv(2.5) }),
    cell('alpha', 'proj', 'e1', { bpv: iv(1.2) }), cell('alpha', 'proj', 'e2', { bpv: iv(2.1), max_err_over_eps: 1.2, bound_violations: 2 }),
    cell('alpha', 'tile', 'e1', { bpv: iv(1.0) }),
    cell('beta', 'base', 'e1', { n: 1, n_runs: 1, bpv: { median: 3, ci_low: 3, ci_high: 3 } }), cell('beta', 'base', 'e2', { n: 1, n_runs: 1 }),
    cell('beta', 'proj', 'e1', { ...missing, status: 'not-applicable', reason: t('The method does not apply to volumes.', 'El método no aplica a volúmenes.') }),
    cell('beta', 'proj', 'e2', { ...missing, status: 'not-measured', reason: t('The bake did not reach this cell.', 'La compilación no llegó a esta celda.') }),
  ],
  comparisons: [
    { case_id: 'alpha', bound: 'e1', method_a: 'proj', method_b: 'base', n: 4, n_runs: 4, median_ratio: 0.8, wilcoxon_p: 0.005 },
    { case_id: 'beta', bound: 'e1', method_a: 'proj', method_b: 'base', n: 1, n_runs: 1, median_ratio: 0.9, wilcoxon_p: null, reason: 'one field' },
  ],
  criteria: [
    { id: 'c-met', method_id: 'proj', statement: t('The projection keeps the integrals.', 'La proyección conserva las integrales.'), measured: t('All kept.', 'Todas conservadas.'), met: true },
    { id: 'c-not', method_id: 'tile', statement: t('The tessellation beats the base.', 'La teselación supera a la base.'), measured: t('Not on every case.', 'No en todos los casos.'), met: false },
  ],
} as unknown as MethodMatrix;

/** The same matrix with one case only, for the single-case layout. */
export const SINGLE_CASE_MATRIX: MethodMatrix = {
  ...FIXTURE_MATRIX,
  cases: FIXTURE_MATRIX.cases.slice(0, 1),
  cells: FIXTURE_MATRIX.cells.filter((c) => c.case_id === 'alpha'),
  comparisons: FIXTURE_MATRIX.comparisons.filter((c) => c.case_id === 'alpha'),
};

type Point = ToleranceSweep['points'][number];
const point = (method_id: string, share: number | null, ratio: number | null, reason: Point['reason'] = null): Point => ({
  case_id: 'alpha', share, method_id, n: ratio === null ? 0 : 4, n_runs: ratio === null ? 0 : 4, status: ratio === null ? 'not-measured' : 'measured', reason,
  bpv: ratio === null ? null : iv(ratio * 2), ratio_vs_lorenzo: ratio, max_err_over_eps: ratio === null ? null : 0.99, integral_err_over_tau: ratio === null || share === null ? null : 0.7, offset_count: null,
});

/** A sweep of two methods at two shares on the fixture case, with one tolerance a codec refused. */
export const FIXTURE_SWEEP = {
  schema: 'tesela.tolerance/v1', engine_version: 'test', teselado_version: 'test', bound: 'e2', bound_rel: 0.001,
  shares: [0.3, 0.003], methods: ['proj', 'tile'], reference: 'base', cases: ['alpha'],
  points: [
    point('base', null, 1),
    point('proj', 0.3, 1.1), point('proj', 0.003, 1.6),
    point('tile', 0.3, 1.2), point('tile', 0.003, null, t('No count of offsets holds it.', 'Ningún número de desplazamientos la sostiene.')),
  ],
} as unknown as ToleranceSweep;
