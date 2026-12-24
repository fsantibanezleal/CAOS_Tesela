// V6: which method to use for a case, at the bound the reader chose. One small multiple per case of the matrix on a shared
// bits axis (the selected case is marked and a click opens it), each method as a median with its bootstrap interval; a
// requirement picker (the bound only, also the region integrals, also certified prefixes) decides which methods qualify and
// the cheapest qualifying one is marked recommended; below, the criteria the proposed methods declared with their measured
// result and the paired comparisons (median bits ratio and Wilcoxon p), all from the matrix.
import { PlotCard, formatNumber, pick, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { useMemo, useState } from 'react';
import type { MethodMatrix } from '../lib/contract.types';
import { LoadFailure, Loading, useCase } from './case-state';
import { decisionRows, sortRows, type Requirement } from './logic';
import { Axis, Marker, METHOD_TOKENS, axisTicks, makeScale, paddedDomain } from './svgplot';

/** Spanish text of the matrix writes its numbers with a decimal point; shown with the comma the language uses. */
export const localDecimals = (text: string, lang: 'en' | 'es'): string => (lang === 'es' ? text.replace(/(\d)\.(\d)/g, '$1,$2') : text);

const W = 300;
const ROW = 20;
const M = { l: 14, r: 12, t: 8, b: 40 };

export function DecisionView() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  const body = c.matrix.state === 'ready' ? <Decision matrix={c.matrix.data} /> : c.matrix.state === 'loading' ? <Loading /> : <LoadFailure state={c.matrix} />;
  return (
    <PlotCard fill title={{ en: 'Which method to use', es: 'Qué método usar' }} lane="replay" provenance={prov} dataKey={stateKey} note={{ en: 'Median bits per value over the held-out fields; whiskers are bootstrap intervals that resample independent runs (the blocks, in a case cut from one volume).', es: 'Mediana de bits por valor sobre los campos reservados; los bigotes son intervalos bootstrap que remuestrean corridas independientes (los bloques, en un caso cortado de un solo volumen).' }}>
      {body}
    </PlotCard>
  );
}

function Decision({ matrix }: { matrix: MethodMatrix }) {
  const c = useCase();
  const lang = useShellLang();
  const [req, setReq] = useState<Requirement>('bound');
  const [by, setBy] = useState<'bits' | 'name'>('bits');
  const [hover, setHover] = useState<{ caseId: string; methodId: string } | null>(null);
  const bound = c.tag;
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  const perCase = useMemo(() => matrix.cases.map((k) => ({ k, ...decisionRows(matrix, k.case_id, bound, req) })), [matrix, bound, req]);
  const all = perCase.flatMap((p) => p.rows.flatMap((r) => [r.bpv.ci_low, r.bpv.ci_high, r.bpv.median]));
  const dom = paddedDomain(all, true);
  const methodIndex = new Map(matrix.methods.map((m, i) => [m.method_id, i]));
  const current = perCase.find((p) => p.k.case_id === c.caseId);
  const rec = current?.recommended ? matrix.methods.find((m) => m.method_id === current.recommended) : null;
  const requirementLabel: Record<Requirement, string> = {
    bound: lang === 'es' ? 'solo la cota' : 'the bound only',
    integrals: lang === 'es' ? 'la cota y las integrales' : 'the bound and the integrals',
    prefixes: lang === 'es' ? 'la cota con prefijos certificados' : 'the bound with certified prefixes',
  };
  const criteria = matrix.criteria;
  const comps = matrix.comparisons.filter((x) => x.case_id === c.caseId && x.bound === bound);
  const hoverRow = hover ? perCase.find((p) => p.k.case_id === hover.caseId)?.rows.find((r) => r.method_id === hover.methodId) : null;
  return (
    <div className="wb-decision" data-state="ready" data-requirement={req}>
      <div className="wb-toolbar" role="group" aria-label={lang === 'es' ? 'Requisito' : 'Requirement'}>
        {(['bound', 'integrals', 'prefixes'] as Requirement[]).map((r) => (
          <button key={r} type="button" className={`wb-seg${req === r ? ' on' : ''}`} aria-pressed={req === r} onClick={() => setReq(r)}>{requirementLabel[r]}</button>
        ))}
        <button type="button" className="wb-seg" aria-pressed={by === 'name'} onClick={() => setBy(by === 'bits' ? 'name' : 'bits')}>
          {lang === 'es' ? `Orden: ${by === 'bits' ? 'bits' : 'nombre'}` : `Order: ${by === 'bits' ? 'bits' : 'name'}`}
        </button>
      </div>
      <p className="wb-readline" aria-live="polite" data-readout="decision">
        {rec ? (lang === 'es' ? `Para ${pick(current!.k.title, lang)} con ${requirementLabel[req]} a la cota ${bound}: ${pick(rec.name, lang)} es el más barato, ${f(current!.rows.find((r) => r.method_id === rec.method_id)!.bpv.median)} bits por valor.` : `For ${pick(current!.k.title, lang)} with ${requirementLabel[req]} at bound ${bound}: ${pick(rec.name, lang)} is the cheapest, ${f(current!.rows.find((r) => r.method_id === rec.method_id)!.bpv.median)} bits per value.`) : (lang === 'es' ? `Ningún método medido cumple ${requirementLabel[req]} en este caso a la cota ${bound}.` : `No measured method meets ${requirementLabel[req]} on this case at bound ${bound}.`)}
        {hoverRow ? ` ${pick(hoverRow.name, lang)}: ${f(hoverRow.bpv.median)} [${f(hoverRow.bpv.ci_low)}, ${f(hoverRow.bpv.ci_high)}] ${lang === 'es' ? 'bits por valor' : 'bits per value'}; ${lang === 'es' ? 'error máximo / eps' : 'max error / eps'} ${f(hoverRow.maxErrOverEps)}${hoverRow.integralErrOverTau !== null ? `; ${lang === 'es' ? 'integral / tau' : 'integral / tau'} ${f(hoverRow.integralErrOverTau)}` : ''}.` : ''}
      </p>
      <div className="wb-multiples">
        {perCase.map(({ k, rows, recommended }) => {
          const shown = sortRows(rows, by, lang);
          const height = M.t + M.b + Math.max(1, shown.length) * ROW;
          const x = makeScale(dom, [M.l, W - M.r], true);
          const selected = k.case_id === c.caseId;
          return (
            <figure key={k.case_id} className={`wb-multiple${selected ? ' on' : ''}`} data-case={k.case_id} data-selected={selected || undefined}>
              <figcaption>
                <button type="button" className="wb-link" onClick={() => c.selectCase?.(k.case_id)} disabled={!c.selectCase} aria-current={selected || undefined}>{pick(k.title, lang)}</button>
                {k.publish === 'metrics-only' ? <span className="wb-tag"> {lang === 'es' ? 'solo métricas' : 'metrics only'}</span> : null}{recommended ? <span className="wb-tag"> {lang === 'es' ? '· recomendado:' : '· recommended:'} {pick(rows.find((q) => q.method_id === recommended)!.name, lang)}</span> : null}
              </figcaption>
              {shown.length === 0 ? (
                <p className="wb-note">{lang === 'es' ? 'Sin celdas medidas a esta cota.' : 'No measured cells at this bound.'}</p>
              ) : (
                <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={pick(k.title, lang)} preserveAspectRatio="xMidYMid meet">
                  <Axis scale={x} ticks={axisTicks(dom, W, true)} lang={lang} orient="x" at={height - M.b} from={M.l} to={W - M.r} far={M.t} title={lang === 'es' ? 'Bits por valor' : 'Bits per value'} />
                  {shown.map((r, i) => {
                    const y = M.t + ROW * (i + 0.5);
                    const idx = methodIndex.get(r.method_id) ?? 0;
                    const color = `var(${METHOD_TOKENS[idx % METHOD_TOKENS.length]})`;
                    const best = r.method_id === recommended;
                    return (
                      <g key={r.method_id} data-method={r.method_id} data-meets={r.meets || undefined} data-recommended={best || undefined} opacity={r.meets ? 1 : 0.4} onMouseEnter={() => setHover({ caseId: k.case_id, methodId: r.method_id })} onMouseLeave={() => setHover(null)}>
                        <title>{`${pick(r.name, lang)}: ${f(r.bpv.median)}`}</title>
                        <line x1={x(r.bpv.ci_low)} x2={x(r.bpv.ci_high)} y1={y} y2={y} stroke={color} strokeWidth={1.4} />
                        <Marker x={x(r.bpv.median)} y={y} shape={idx} size={4.5} color={color} filled={r.meets} />
                        {best && <circle cx={x(r.bpv.median)} cy={y} r={9} fill="none" stroke="var(--color-good)" strokeWidth={1.6} />}
                      </g>
                    );
                  })}
                </svg>
              )}
            </figure>
          );
        })}
      </div>
      <ul className="wb-legend wb-methods">
        {matrix.methods.map((m, i) => (
          <li key={m.method_id}>
            <svg width={14} height={14} viewBox="0 0 14 14" aria-hidden><Marker x={7} y={7} shape={i} size={4} color={`var(${METHOD_TOKENS[i % METHOD_TOKENS.length]})`} /></svg> {pick(m.name, lang)}
          </li>
        ))}
      </ul>
      <table className="caos-table wb-criteria" data-table="criteria">
        <caption>{lang === 'es' ? 'Criterios declarados y su resultado medido' : 'Declared criteria and their measured result'}</caption>
        <thead>
          <tr><th scope="col">{lang === 'es' ? 'Método' : 'Method'}</th><th scope="col">{lang === 'es' ? 'Criterio' : 'Criterion'}</th><th scope="col">{lang === 'es' ? 'Medido' : 'Measured'}</th><th scope="col">{lang === 'es' ? 'Veredicto' : 'Verdict'}</th></tr>
        </thead>
        <tbody>
          {criteria.map((cr) => (
            <tr key={cr.id} data-met={cr.met}>
              <td>{pick(matrix.methods.find((m) => m.method_id === cr.method_id)?.name ?? { en: cr.method_id, es: cr.method_id }, lang)}</td>
              <td>{localDecimals(pick(cr.statement, lang), lang)}</td>
              <td>{localDecimals(pick(cr.measured, lang), lang)}</td>
              <td>{cr.met ? (lang === 'es' ? 'Cumplido' : 'Met') : lang === 'es' ? 'No cumplido' : 'Not met'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table className="caos-table wb-comparisons" data-table="comparisons">
        <caption>{lang === 'es' ? `Comparaciones pareadas en ${pick(current?.k.title ?? { en: c.caseId, es: c.caseId }, lang)}, cota ${bound}` : `Paired comparisons on ${pick(current?.k.title ?? { en: c.caseId, es: c.caseId }, lang)}, bound ${bound}`}</caption>
        <thead>
          <tr><th scope="col">A</th><th scope="col">B</th><th scope="col">{lang === 'es' ? 'Razón mediana de bits A/B' : 'Median bits ratio A/B'}</th><th scope="col">{lang === 'es' ? 'n (corridas)' : 'n (runs)'}</th><th scope="col">Wilcoxon p</th></tr>
        </thead>
        <tbody>
          {comps.length === 0 ? (
            <tr><td colSpan={5}>{lang === 'es' ? 'Este caso no tiene comparaciones pareadas a esta cota.' : 'This case has no paired comparisons at this bound.'}</td></tr>
          ) : (
            comps.map((x) => (
              <tr key={`${x.method_a}-${x.method_b}`}>
                <td>{pick(matrix.methods.find((m) => m.method_id === x.method_a)?.name ?? { en: x.method_a, es: x.method_a }, lang)}</td>
                <td>{pick(matrix.methods.find((m) => m.method_id === x.method_b)?.name ?? { en: x.method_b, es: x.method_b }, lang)}</td>
                <td>{f(x.median_ratio)}</td>
                <td>{x.n_runs === x.n ? x.n : `${x.n} (${x.n_runs} ${lang === 'es' ? (x.n_runs === 1 ? 'corrida' : 'corridas') : x.n_runs === 1 ? 'run' : 'runs'})`}</td>
                <td>{formatNumber(x.wilcoxon_p, lang, { digits: 3 })}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
