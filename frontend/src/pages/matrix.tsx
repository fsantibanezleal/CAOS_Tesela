// The tables and the plot the Experiments and Benchmark pages share, all rendered from the method matrix and the case manifests
// the pipeline committed: no number of an artifact is typed in a page. Every component takes its data as props and works on
// whatever the matrix carries (one case or ten, four methods or twenty, a method with no cell on a case, a cell that is not
// applicable or not measured, a method measured at one bound only), so the pages are the same before and after a full bake.
import { ChipGroup, PlotCard, formatNumber, pick, useShellLang } from '@fasl-work/caos-app-shell';
import { UPlotChart, type ChartSeries } from '@fasl-work/caos-app-shell/chart';
import { useState } from 'react';
import { loadIndex, loadManifest, loadMatrix, useArtifact, type Loaded } from '../api/artifacts';
import { P, useT } from '../content/bi';
import type { CaseIndex, CaseManifest, MatrixCell, MatrixMethod, MethodMatrix, Text, ToleranceSweep } from '../lib/contract.types';
import { Axis, Marker, METHOD_TOKENS, axisTicks, makeScale, paddedDomain } from '../workbench/svgplot';

export type Lang = 'en' | 'es';

/** The matrix and the manifests of every case it lists, each with its own declared state. */
export function useMatrixData(): { matrix: Loaded<MethodMatrix>; manifests: Loaded<CaseManifest[]>; index: Loaded<CaseIndex> } {
  const matrix = useArtifact((s) => loadMatrix(s), []);
  const index = useArtifact((s) => loadIndex(s), []);
  const manifests = useArtifact(async (s) => {
    const index = await loadIndex(s);
    return Promise.all(index.cases.map((c) => loadManifest(c.case_id, s)));
  }, []);
  return { matrix, manifests, index };
}

/** An artifact sentence in the page language: the pipeline writes the Spanish text of a measured sentence with decimal points, and a Spanish page writes decimals with a comma (G11). */
export const spanish = (text: string, lang: Lang): string => (lang === 'es' ? text.replace(/(?<![\w.,/:@#])(\d+)\.(\d+)(?![\w/@]|\.\d)/g, '$1,$2') : text);

export const STATUS_LABEL: Record<MatrixCell['status'], Text> = {
  measured: { en: 'measured', es: 'medido' },
  'not-applicable': { en: 'not applicable', es: 'no aplicable' },
  'not-measured': { en: 'not measured', es: 'no medido' },
  failed: { en: 'failed', es: 'falló' },
};

const NO_CELL: Text = { en: 'The matrix holds no cell for this method on this case.', es: 'La matriz no tiene ninguna celda de este método en este caso.' };

export const cellOf = (matrix: MethodMatrix, caseId: string, methodId: string, bound: string): MatrixCell | undefined =>
  matrix.cells.find((c) => c.case_id === caseId && c.method_id === methodId && c.bound === bound);

/** The pointwise bound held on every value of the cell: the largest error is at most eps and no value is reported violated. */
export const boundHeld = (c: MatrixCell): boolean => c.status === 'measured' && c.max_err_over_eps !== null && c.max_err_over_eps <= 1 && (c.bound_violations ?? 0) === 0;
/** Every region integral of the cell is within tau. */
export const integralsHeld = (c: MatrixCell): boolean => c.status === 'measured' && c.integral_err_over_tau !== null && c.integral_err_over_tau <= 1;

const median = (xs: number[]): number | null => {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

/** The method whose rate on the same case and bound the all-cases view divides by. */
export const REFERENCE = 'lorenzo';

const rateOn = (matrix: MethodMatrix, caseId: string, methodId: string, bound: string): number | null => {
  const c = cellOf(matrix, caseId, methodId, bound);
  return c && c.status === 'measured' && c.bpv ? c.bpv.median : null;
};

/** The median over the cases of the ratio of a method's median rate to the reference's on the same case and bound, and the number of cases it rests on: rates of different cases are never mixed. */
export function ratioToReference(matrix: MethodMatrix, methodId: string, bound: string): { value: number; cases: number } | null {
  const xs = matrix.cases.flatMap((c) => {
    const own = rateOn(matrix, c.case_id, methodId, bound);
    const base = rateOn(matrix, c.case_id, REFERENCE, bound);
    return own !== null && base !== null ? [own / base] : [];
  });
  const m = median(xs);
  return m === null ? null : { value: m, cases: xs.length };
}

/** A ratio to a limit of one, to three digits, or to as many as it takes for a value above the limit to print above it. */
export function limitText(v: number, lang: Lang): string {
  const at = (digits: number) => formatNumber(v, lang, { digits });
  if (v <= 1) return at(3);
  const one = formatNumber(1, lang, { digits: 3 });
  let digits = 3;
  while (digits < 17 && at(digits) === one) digits += 1;
  return at(digits);
}

export function Pending({ state, wait }: { state: Loaded<unknown>; wait?: string }) {
  const lang = useShellLang();
  const t = useT();
  if (state.state === 'unavailable') return <p className="caos-pending" data-state="unavailable">{state.reason[lang]}</p>;
  if (state.state === 'error') return <p className="caos-pending" data-state="error">{state.error}</p>;
  return <p className="caos-pending" data-state="loading">{wait ?? t('Loading the committed artifacts of this build.', 'Cargando los artefactos versionados de esta versión.')}</p>;
}

const Scroll = ({ children, label }: { children: React.ReactNode; label: string }) => (
  <div className="caos-table-scroll" role="region" aria-label={label} tabIndex={0} style={{ overflowX: 'auto', maxWidth: '100%' }}>
    {children}
  </div>
);

/** Methods by cases at one bound: the median bits per value, the header's size beside it, the bound and the integrals of each cell, then the guarantees held per method. */
export function MethodsByCases({ matrix, bound, manifests }: { matrix: MethodMatrix; bound: string; manifests?: CaseManifest[] | null }) {
  const lang = useShellLang();
  const t = useT();
  const f = (v: number) => formatNumber(v, lang, { digits: 3 });
  const nValues = new Map((manifests ?? []).map((m) => [m.case_id, m.domain.n_values]));
  const header = (c: MatrixCell, caseId: string) => {
    if (c.header_bytes === undefined) return null;
    const n = nValues.get(caseId);
    return n ? `${t('header', 'encabezado')} ${f((8 * c.header_bytes) / n)} ${t('bits per value', 'bits por valor')}` : `${t('header', 'encabezado')} ${f(c.header_bytes)} B`;
  };
  if (!matrix.methods.length || !matrix.cases.length) {
    return <p className="caos-pending" data-state="unavailable">{t('The matrix lists no method or no case yet.', 'La matriz aún no lista ningún método o ningún caso.')}</p>;
  }
  return (
    <Scroll label={t('Median bits per value by method and case', 'Mediana de bits por valor por método y caso')}>
      <table className="caos-table" data-state="ready" data-bound={bound}>
        <thead>
          <tr>
            <th>{t('Method', 'Método')}</th>
            {matrix.cases.map((c) => (
              <th key={c.case_id} className="caos-col-text">{pick(c.title, lang)}</th>
            ))}
            <th className="caos-col-text">{t('Guarantees held', 'Garantías cumplidas')}</th>
          </tr>
        </thead>
        <tbody>
          {matrix.methods.map((m) => {
            const own = matrix.cases.map((c) => cellOf(matrix, c.case_id, m.method_id, bound));
            const measured = own.filter((c): c is MatrixCell => !!c && c.status === 'measured');
            return (
              <tr key={m.method_id} data-method={m.method_id}>
                <td>{pick(m.name, lang)}</td>
                {own.map((c, i) => (
                  <td key={matrix.cases[i].case_id} className="caos-col-text" data-status={c?.status ?? 'absent'}>
                    {c && c.status === 'measured' && c.bpv ? (
                      <>
                        <strong>{f(c.bpv.median)}</strong>
                        {c.header_bytes !== undefined && <small> ({header(c, matrix.cases[i].case_id)})</small>}
                        <br />
                        <small>
                          {c.max_err_over_eps !== null ? `ε ${limitText(c.max_err_over_eps, lang)}` : 'ε -'}
                          {' · '}
                          {c.integral_err_over_tau !== null ? `τ ${limitText(c.integral_err_over_tau, lang)}` : 'τ -'}
                        </small>
                        <br />
                        <small>
                          {`${t('weighted L2', 'L2 ponderado')} ${c.rel_l2_weighted ? f(c.rel_l2_weighted.median) : '-'} · ${t('spectrum', 'espectro')} ${c.spectrum_kept ? f(c.spectrum_kept.median) : '-'}`}
                        </small>
                      </>
                    ) : (
                      <>
                        <em>{c ? STATUS_LABEL[c.status][lang] : t('no cell', 'sin celda')}</em>
                        <br />
                        <small>{c?.reason ? spanish(pick(c.reason, lang), lang) : pick(NO_CELL, lang)}</small>
                      </>
                    )}
                  </td>
                ))}
                <td className="caos-col-text">
                  {measured.length ? (
                    <>
                      {t('bound', 'cota')}: {measured.filter(boundHeld).length}/{measured.length}
                      <br />
                      {t('integrals', 'integrales')}: {measured.filter(integralsHeld).length}/{measured.length}
                      {!m.conservation && <small><br />{t('integrals not guaranteed by this method', 'integrales no garantizadas por este método')}</small>}
                    </>
                  ) : (
                    <small>{t('no measured cell at this bound', 'ninguna celda medida con esta cota')}</small>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

/** The criteria of the matrix, each with its statement, the measured sentence and the verdict as the matrix states it: met or not met, never softened. */
export function CriteriaTable({ matrix }: { matrix: MethodMatrix }) {
  const lang = useShellLang();
  const t = useT();
  if (!matrix.criteria.length) return <p className="caos-pending" data-state="unavailable">{t('The matrix declares no criterion yet.', 'La matriz aún no declara ningún criterio.')}</p>;
  const names = new Map(matrix.methods.map((m) => [m.method_id, pick(m.name, lang)]));
  return (
    <Scroll label={t('Criteria and their measured values', 'Criterios y sus valores medidos')}>
      <table className="caos-table" data-state="ready" data-criteria="">
        <thead>
          <tr>
            <th className="caos-col-text">{t('Criterion', 'Criterio')}</th>
            <th className="caos-col-text">{t('Method', 'Método')}</th>
            <th className="caos-col-text">{t('Measured', 'Medido')}</th>
            <th className="caos-col-text">{t('Verdict', 'Veredicto')}</th>
          </tr>
        </thead>
        <tbody>
          {matrix.criteria.map((c) => (
            <tr key={c.id} data-criterion={c.id} data-met={c.met ? 'true' : 'false'}>
              <td className="caos-col-text">{spanish(pick(c.statement, lang), lang)}</td>
              <td className="caos-col-text">{names.get(c.method_id) ?? c.method_id}</td>
              <td className="caos-col-text">{spanish(pick(c.measured, lang), lang)}</td>
              <td className="caos-col-text">
                <strong style={{ color: c.met ? 'var(--color-good)' : 'var(--color-bad)' }}>{c.met ? t('Met', 'Cumplido') : t('Not met', 'No cumplido')}</strong>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Scroll>
  );
}

/** The paired comparisons at a bound, collapsed over the cases: the median of the median ratios of bits and how many cases the Wilcoxon p is below 0.01. */
export function ComparisonsTable({ matrix, bound }: { matrix: MethodMatrix; bound: string }) {
  const lang = useShellLang();
  const t = useT();
  const rows = matrix.comparisons.filter((c) => c.bound === bound);
  if (!rows.length) return <p className="caos-pending" data-state="unavailable">{t('The matrix holds no paired comparison at this bound.', 'La matriz no tiene ninguna comparación pareada con esta cota.')}</p>;
  const names = new Map(matrix.methods.map((m) => [m.method_id, pick(m.name, lang)]));
  const pairs = new Map<string, typeof rows>();
  for (const r of rows) pairs.set(`${r.method_a}|${r.method_b}`, [...(pairs.get(`${r.method_a}|${r.method_b}`) ?? []), r]);
  const f = (v: number) => formatNumber(v, lang, { digits: 3 });
  return (
    <Scroll label={t('Paired comparisons of bits per value', 'Comparaciones pareadas de bits por valor')}>
      <table className="caos-table" data-state="ready" data-comparisons="">
        <thead>
          <tr>
            <th className="caos-col-text">{t('Method', 'Método')}</th>
            <th className="caos-col-text">{t('Against', 'Frente a')}</th>
            <th>{t('Cases', 'Casos')}</th>
            <th>{t('Median ratio of bits', 'Razón mediana de bits')}</th>
            <th>{t('Cases with p below 0.01', 'Casos con p menor que 0,01')}</th>
          </tr>
        </thead>
        <tbody>
          {[...pairs.entries()].map(([key, rs]) => {
            const ratio = median(rs.map((r) => r.median_ratio));
            const sig = rs.filter((r) => r.wilcoxon_p !== null && r.wilcoxon_p < 0.01).length;
            return (
              <tr key={key}>
                <td className="caos-col-text">{names.get(rs[0].method_a) ?? rs[0].method_a}</td>
                <td className="caos-col-text">{names.get(rs[0].method_b) ?? rs[0].method_b}</td>
                <td>{rs.length}</td>
                <td>{ratio === null ? '-' : f(ratio)}</td>
                <td>{sig}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

const W = 640;
const H = 320;
const M = { l: 62, r: 16, t: 14, b: 44 };

/** Rate against the bound, one curve per method, for one case (the median bits per value of every method measured on it) or for all the cases (`view` is `all`: the median over the cases of the ratio of a method's median rate to the reference's on the same case and bound). A method measured at one bound is one marker. */
export function RateAgainstBound({ matrix, view }: { matrix: MethodMatrix; view: string }) {
  const lang = useShellLang();
  const t = useT();
  const referenced = matrix.cells.some((c) => c.method_id === REFERENCE && c.status === 'measured' && c.bpv);
  const all = view === 'all' && referenced;
  const caseId = view === 'all' ? (matrix.cases[0]?.case_id ?? '') : view;
  const shown = all ? 'all' : caseId;
  const reference = matrix.methods.find((m) => m.method_id === REFERENCE);
  const referenceName = reference ? pick(reference.name, lang) : REFERENCE;
  const bounds = [...matrix.bounds].sort((a, b) => b.bound_rel - a.bound_rel);
  const series = matrix.methods.flatMap((m, order) => {
    const points = bounds.flatMap((b) => {
      if (all) {
        const r = ratioToReference(matrix, m.method_id, b.tag);
        return r ? [{ tag: b.tag, x: b.bound_rel, y: r.value, cases: r.cases }] : [];
      }
      const rate = rateOn(matrix, caseId, m.method_id, b.tag);
      return rate === null ? [] : [{ tag: b.tag, x: b.bound_rel, y: rate, cases: 1 }];
    });
    return points.length ? [{ method: m, order, points }] : [];
  });
  const without = all ? matrix.methods.filter((m) => !series.some((s) => s.method.method_id === m.method_id) && matrix.cells.some((c) => c.method_id === m.method_id && c.status === 'measured')) : [];
  if (!series.length) {
    return <p className="caos-pending" data-state="unavailable">{t('No method has a measured cell to draw here.', 'Ningún método tiene una celda medida que dibujar aquí.')}</p>;
  }
  const every = series.flatMap((s) => s.points);
  const x = makeScale(paddedDomain(every.map((p) => p.x), true), [M.l, W - M.r], true);
  const y = makeScale(paddedDomain(every.map((p) => p.y), true), [H - M.b, M.t], true);
  const f = (v: number) => formatNumber(v, lang, { digits: 3 });
  const xticks = axisTicks(x.domain, W - M.l - M.r, true);
  const yTitle = all ? t(`Median ratio of the rate to the ${referenceName}`, `Razón mediana de la tasa sobre ${referenceName}`) : t('Median bits per value', 'Mediana de bits por valor');
  const unit = (n: number) =>
    all ? `${t(`times the rate of ${referenceName} over`, `veces la tasa de ${referenceName} en`)} ${n} ${n === 1 ? t('case', 'caso') : t('cases', 'casos')}` : t('bits per value', 'bits por valor');
  const note = all
    ? t(
        `All cases: the median over the cases of the ratio of each method's median rate to the rate of ${referenceName} on the same case and bound.`,
        `Todos los casos: la mediana sobre los casos de la razón entre la tasa mediana de cada método y la de ${referenceName} en el mismo caso y cota.`,
      ) + (without.length ? ` ${t('Not drawn, with no case in common:', 'Sin dibujar, sin ningún caso en común:')} ${without.map((m) => pick(m.name, lang)).join(', ')}.` : '')
    : t(`Case ${caseId}: the median over its held-out fields of the bits per value of every method measured on it.`, `Caso ${caseId}: la mediana sobre sus campos retenidos de los bits por valor de cada método medido en él.`) +
      (view === 'all' ? ` ${t('The ratio over all the cases has no reference: the matrix holds no measured cell of it.', 'La razón sobre todos los casos no tiene referencia: la matriz no tiene ninguna celda medida de ella.')}` : '');
  return (
    <div data-state="ready" data-view={shown}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Rate against the relative bound, one curve per method', 'Tasa contra la cota relativa, una curva por método')} data-chart="rate-against-bound" style={{ width: '100%', height: 'auto' }}>
        <Axis scale={x} ticks={xticks} lang={lang} orient="x" at={H - M.b} from={M.l} to={W - M.r} far={M.t} title={t('Relative bound, as a share of the value range', 'Cota relativa, como fracción del rango de valores')} />
        <Axis scale={y} ticks={axisTicks(y.domain, H - M.t - M.b, true)} lang={lang} orient="y" at={M.l} from={M.t} to={H - M.b} far={W - M.r} title={yTitle} />
        {series.map((s) => {
          const color = `var(${METHOD_TOKENS[s.order % METHOD_TOKENS.length]})`;
          return (
            <g key={s.method.method_id} data-method={s.method.method_id}>
              {s.points.length > 1 && <polyline fill="none" stroke={color} strokeWidth={1.6} points={s.points.map((p) => `${x(p.x)},${y(p.y)}`).join(' ')} />}
              {s.points.map((p) => (
                <g key={p.tag} role="img" aria-label={`${pick(s.method.name, lang)}, ${p.tag}: ${f(p.y)} ${unit(p.cases)}`}>
                  <Marker x={x(p.x)} y={y(p.y)} shape={s.order} size={4} color={color} />
                </g>
              ))}
            </g>
          );
        })}
      </svg>
      <ul className="caos-key" style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem 1.2rem', listStyle: 'none', padding: 0, margin: '0.6rem 0 0' }} aria-label={t('Key of the curves', 'Clave de las curvas')}>
        {series.map((s) => (
          <li key={s.method.method_id} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', fontSize: 'var(--text-sm)' }}>
            <span aria-hidden style={{ width: 12, height: 12, background: `var(${METHOD_TOKENS[s.order % METHOD_TOKENS.length]})`, display: 'inline-block', borderRadius: 2 }} />
            {pick(s.method.name, lang)}
          </li>
        ))}
      </ul>
      <p data-rate-note="" style={{ fontSize: 'var(--text-sm)' }}>{note}</p>
    </div>
  );
}

/** The plot in its card, with one option per case and one for all of them; it opens on `defaultCase` when the matrix holds it, else on the first case. */
export function RateCard({ matrix, defaultCase }: { matrix: MethodMatrix; defaultCase?: string }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const fallback = matrix.cases.find((c) => c.case_id === defaultCase)?.case_id ?? matrix.cases[0]?.case_id ?? 'all';
  const view = chosen ?? fallback;
  return (
    <PlotCard title={{ en: 'Rate against the bound', es: 'Tasa contra la cota' }} lane="replay" provenance="real">
      <ChipGroup
        id="rate-case"
        label={{ en: 'Case', es: 'Caso' }}
        options={[...matrix.cases.map((c) => ({ id: c.case_id, label: { en: c.case_id, es: c.case_id } })), { id: 'all', label: { en: 'All cases', es: 'Todos los casos' } }]}
        value={view}
        onChange={setChosen}
      />
      <RateAgainstBound matrix={matrix} view={view} />
    </PlotCard>
  );
}

/** The coverage of the matrix: every case by every method at the chosen bound, each cell as its state, with the reason where it is not measured. */
export function CoverageMatrix({ matrix, bound }: { matrix: MethodMatrix; bound: string }) {
  const lang = useShellLang();
  const t = useT();
  if (!matrix.methods.length || !matrix.cases.length) return <p className="caos-pending" data-state="unavailable">{t('The matrix lists no method or no case yet.', 'La matriz aún no lista ningún método o ningún caso.')}</p>;
  const counts = new Map<string, number>();
  for (const c of matrix.cells.filter((x) => x.bound === bound)) counts.set(c.status, (counts.get(c.status) ?? 0) + 1);
  const total = matrix.methods.length * matrix.cases.length;
  const absent = total - [...counts.values()].reduce((a, b) => a + b, 0);
  return (
    <>
      <P
        en={`At the bound ${bound}, the matrix lists ${matrix.methods.length} methods on ${matrix.cases.length} cases, ${total} cells in all: ${counts.get('measured') ?? 0} measured, ${counts.get('not-applicable') ?? 0} not applicable, ${counts.get('not-measured') ?? 0} not measured, ${counts.get('failed') ?? 0} failed and ${absent} with no cell. Each cell below names its state, and a cell that is not measured says why.`}
        es={`Con la cota ${bound}, la matriz lista ${matrix.methods.length} métodos en ${matrix.cases.length} casos, ${total} celdas en total: ${counts.get('measured') ?? 0} medidas, ${counts.get('not-applicable') ?? 0} no aplicables, ${counts.get('not-measured') ?? 0} no medidas, ${counts.get('failed') ?? 0} fallidas y ${absent} sin celda. Cada celda de abajo nombra su estado, y una celda no medida dice por qué.`}
      />
      <Scroll label={t('Coverage of the matrix', 'Cobertura de la matriz')}>
        <table className="caos-table" data-state="ready" data-coverage={bound}>
          <thead>
            <tr>
              <th>{t('Method', 'Método')}</th>
              {matrix.cases.map((c) => (
                <th key={c.case_id} className="caos-col-text">{c.case_id}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.methods.map((m: MatrixMethod) => (
              <tr key={m.method_id}>
                <td>{pick(m.name, lang)}</td>
                {matrix.cases.map((c) => {
                  const cell = cellOf(matrix, c.case_id, m.method_id, bound);
                  return (
                    <td key={c.case_id} className="caos-col-text" data-status={cell?.status ?? 'absent'}>
                      {cell ? STATUS_LABEL[cell.status][lang] : t('no cell', 'sin celda')}
                      {cell && cell.status !== 'measured' && cell.reason && (
                        <>
                          <br />
                          <small>{spanish(pick(cell.reason, lang), lang)}</small>
                        </>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Scroll>
    </>
  );
}

/** The cases of the build with the domain, the held-out count, the split policy and the source with its licence, from the manifests (the matrix alone when they are absent). */
export function CasesTable({ matrix, manifests }: { matrix: MethodMatrix; manifests: CaseManifest[] | null }) {
  const lang = useShellLang();
  const t = useT();
  if (!matrix.cases.length) return <p className="caos-pending" data-state="unavailable">{t('The matrix lists no case yet.', 'La matriz aún no lista ningún caso.')}</p>;
  const mf = new Map((manifests ?? []).map((m) => [m.case_id, m]));
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  return (
    <Scroll label={t('The cases of the build', 'Los casos de la versión')}>
      <table className="caos-table" data-state="ready" data-cases="">
        <thead>
          <tr>
            <th className="caos-col-text">{t('Case', 'Caso')}</th>
            <th className="caos-col-text">{t('Domain', 'Dominio')}</th>
            <th>{t('Held-out fields', 'Campos retenidos')}</th>
            <th className="caos-col-text">{t('Split', 'Partición')}</th>
            <th className="caos-col-text">{t('Source and licence', 'Fuente y licencia')}</th>
            <th className="caos-col-text">{t('Published as', 'Publicado como')}</th>
          </tr>
        </thead>
        <tbody>
          {matrix.cases.map((c) => {
            const m = mf.get(c.case_id);
            return (
              <tr key={c.case_id} data-case={c.case_id}>
                <td className="caos-col-text">{pick(c.title, lang)}</td>
                <td className="caos-col-text">
                  {c.domain_kind}
                  {m?.domain.shape ? ` ${m.domain.shape.join(' × ')}` : ''}
                  {m ? <small><br />{m.variable.name}</small> : null}
                </td>
                <td>{f(c.n_evaluate)}</td>
                <td className="caos-col-text">{m ? `${m.split.policy}: ${f(m.split.train)} / ${f(m.split.val)} / ${f(m.split.test)}` : t('manifest not available', 'manifiesto no disponible')}</td>
                <td className="caos-col-text">
                  {m ? (
                    <>
                      {spanish(pick(m.source.title, lang), lang)}
                      <small><br /><span translate="no">{m.source.licence_id}</span>{m.source.share_alike ? ` (${t('share-alike', 'compartir igual')})` : ''}</small>
                    </>
                  ) : (
                    t('manifest not available', 'manifiesto no disponible')
                  )}
                </td>
                <td className="caos-col-text">{c.publish === 'fields' ? t('fields and metrics', 'campos y métricas') : t('metrics only', 'sólo métricas')}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

/** The methods of a sweep on one case: the shares ascending and, per method, the ratio of its bits to the reference's (null: not measured). */
export function toleranceRows(sweep: ToleranceSweep, caseId: string) {
  const shares = [...sweep.shares].sort((a, b) => a - b);
  const at = (method: string, share: number) => sweep.points.find((p) => p.case_id === caseId && p.method_id === method && p.share === share) ?? null;
  const series = sweep.methods.map((method_id) => ({
    method_id,
    points: shares.map((s) => at(method_id, s)),
    ratio: shares.map((s) => at(method_id, s)?.ratio_vs_lorenzo ?? null),
  }));
  return { shares, series };
}

const NOT_MEASURED: Text = { en: 'not measured', es: 'no medido' };

/** What a tighter integral costs: for the chosen case, the bits of every method over Lorenzo's against the tolerance share, and the same numbers in a table. */
export function ToleranceCard({ sweep, matrix }: { sweep: ToleranceSweep; matrix: MethodMatrix | null }) {
  const lang = useShellLang();
  const t = useT();
  const [chosen, setChosen] = useState<string | null>(null);
  const caseId = chosen ?? sweep.cases[0] ?? '';
  const names = new Map((matrix?.methods ?? []).map((m) => [m.method_id, pick(m.name, lang)]));
  const title = new Map((matrix?.cases ?? []).map((c) => [c.case_id, c.title]));
  const name = (id: string) => names.get(id) ?? id;
  const f = (v: number) => formatNumber(v, lang, { digits: 3 });
  const share = (v: number) => formatNumber(v, lang, { digits: 3 });
  if (!sweep.cases.length) return <p className="caos-pending" data-state="unavailable">{t('The sweep lists no case yet.', 'El barrido aún no lista ningún caso.')}</p>;
  const { shares, series } = toleranceRows(sweep, caseId);
  const chart: ChartSeries[] = series.map((s) => ({ id: s.method_id, label: { en: name(s.method_id), es: name(s.method_id) }, values: s.ratio, dots: true }));
  const readout = (i: number) =>
    `${t('share', 'fracción')} ${share(shares[i])}: ` +
    series
      .map((s) => {
        const p = s.points[i];
        return p && p.status === 'measured' && p.bpv && p.ratio_vs_lorenzo !== null
          ? `${name(s.method_id)} ${f(p.ratio_vs_lorenzo)} (${f(p.bpv.median)} [${f(p.bpv.ci_low)}, ${f(p.bpv.ci_high)}] ${t('bits per value', 'bits por valor')})`
          : `${name(s.method_id)} ${NOT_MEASURED[lang]}`;
      })
      .join('; ');
  return (
    <div data-state="ready" data-sweep-case={caseId}>
      <ChipGroup
        id="tolerance-case"
        label={{ en: 'Case', es: 'Caso' }}
        options={sweep.cases.map((id) => ({ id, label: title.get(id) ?? { en: id, es: id } }))}
        value={caseId}
        onChange={setChosen}
      />
      <PlotCard title={{ en: 'What a tighter integral costs', es: 'Lo que cuesta una integral más estricta' }} lane="replay" provenance="real" note={{ en: 'Median over fields of the bits of each method over those of the Lorenzo predictor, which holds no integral; a tolerance is a share of eps times the weight of a full region, so a smaller share is tighter.', es: 'Mediana sobre los campos de los bits de cada método sobre los del predictor de Lorenzo, que no conserva ninguna integral; una tolerancia es una fracción de eps por el peso de una región completa, así que una fracción menor es más estricta.' }}>
        <div data-chart="tolerance">
          <UPlotChart
            title={{ en: 'Bits over Lorenzo against the tolerance share', es: 'Bits sobre Lorenzo contra la fracción de tolerancia' }}
            height={320}
            x={{ values: shares, log: true, label: { en: 'Tolerance share of eps times the region weight', es: 'Fracción de tolerancia de eps por el peso de la región' }, ticks: shares.map((s) => ({ value: s, label: { en: formatNumber(s, 'en', { digits: 3 }), es: formatNumber(s, 'es', { digits: 3 }) } })) }}
            y={{ label: { en: 'Bits over Lorenzo', es: 'Bits sobre Lorenzo' } }}
            series={chart}
            yMarks={[{ y: 1, label: { en: 'Lorenzo', es: 'Lorenzo' }, tone: 'neutral' }]}
            readout={readout}
          />
        </div>
      </PlotCard>
      <Scroll label={t('Bits over Lorenzo by tolerance share and method', 'Bits sobre Lorenzo por fracción de tolerancia y método')}>
        <table className="caos-table" data-state="ready" data-tolerance="">
          <thead>
            <tr>
              <th>{t('Tolerance share', 'Fracción de tolerancia')}</th>
              {series.map((s) => (
                <th key={s.method_id} className="caos-col-text">{name(s.method_id)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shares.map((sh, i) => (
              <tr key={sh} data-share={sh}>
                <td>{share(sh)}</td>
                {series.map((s) => {
                  const p = s.points[i];
                  return (
                    <td key={s.method_id} className="caos-col-text" data-status={p?.status ?? 'absent'}>
                      {p && p.status === 'measured' && p.bpv && p.ratio_vs_lorenzo !== null ? (
                        <>
                          <strong>{f(p.ratio_vs_lorenzo)}</strong>
                          <br />
                          <small>{f(p.bpv.median)} [{f(p.bpv.ci_low)}, {f(p.bpv.ci_high)}] {t('bits per value', 'bits por valor')}</small>
                        </>
                      ) : (
                        <>
                          <em>{NOT_MEASURED[lang]}</em>
                          {p?.reason ? <><br /><small>{spanish(pick(p.reason, lang), lang)}</small></> : null}
                        </>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </Scroll>
    </div>
  );
}
