// V3: what each method pays in bits for a given error. The plane draws one curve per method through its three bounds, bits per
// value against the largest error over eps (or the relative L2 error), from the method matrix of the selected case, with the
// bootstrap interval of the bits as a whisker; a method toggles on and off, the distortion axis switches, and hovering (or
// focusing) a point names the method, its bound and the stream breakdown where the bundle holds it. Beside it, the spectrum
// ratio of each method's recovery over the field's, from the bundle's spectrum arrays or a declared state naming them.
import { PlotCard, ViewsRow, formatNumber, pick, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { UPlotChart } from '@fasl-work/caos-app-shell/chart';
import { useMemo, useState, type ReactNode } from 'react';
import type { MethodMatrix } from '../lib/contract.types';
import { LoadFailure, Loading, Unavailable, useCase } from './case-state';
import { availability, rdCurves, spectrumRatios, streamBreakdown, type CurvePoint, type DistortionMetric } from './logic';
import { Axis, Marker, METHOD_TOKENS, axisTicks, makeScale, paddedDomain } from './svgplot';

const W = 640;
const H = 340;
const M = { l: 62, r: 16, t: 14, b: 44 };

export function RateDistortionView() {
  const c = useCase();
  // the spectrum card is drawn only when the bundle holds the spectra; otherwise the plane takes the whole view and the card's
  // reason is stated under it, so no half of the view is a note
  const spectrumDrawable = c.data.state === 'ready' && (c.data.data.doc.domain.kind === 'grid' || c.data.data.doc.domain.kind === 'latlon') && availability('spectrum', c.data.data).ok && spectrumRatios(c.data.data) !== null;
  if (spectrumDrawable) {
    return (
      <ViewsRow shares={[3, 2]}>
        <PlanePanel />
        <SpectrumPanel />
      </ViewsRow>
    );
  }
  return <PlanePanel below={<SpectrumNote />} />;
}

function PlanePanel({ below }: { below?: ReactNode }) {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  const body = c.matrix.state === 'ready' ? <Plane matrix={c.matrix.data} below={below} /> : c.matrix.state === 'loading' ? <Loading /> : <LoadFailure state={c.matrix} />;
  return (
    <PlotCard fill title={{ en: 'Rate and distortion by method', es: 'Tasa y distorsión por método' }} lane="replay" provenance={prov} dataKey={stateKey} note={{ en: 'Medians over the held-out fields of the case; the whisker is the exact bootstrap interval of the bits, resampling independent runs (the blocks, in a case cut from one volume); markers of different methods are spread up to 12 px apart so each can be reached.', es: 'Medianas sobre los campos reservados del caso; el bigote es el intervalo bootstrap exacto de los bits, que remuestrea corridas independientes (los bloques, en un caso cortado de un solo volumen); los marcadores de métodos distintos se separan hasta 12 px para poder alcanzar cada uno.' }}>
      {body}
    </PlotCard>
  );
}

function Plane({ matrix, below }: { matrix: MethodMatrix; below?: ReactNode }) {
  const c = useCase();
  const lang = useShellLang();
  const [metric, setMetric] = useState<DistortionMetric>('max-err');
  const [off, setOff] = useState<Set<string>>(new Set());
  const [hover, setHover] = useState<{ method: string; point: CurvePoint } | null>(null);
  const curves = useMemo(() => rdCurves(matrix, c.caseId, metric), [matrix, c.caseId, metric]);
  const shown = curves.filter((k) => !off.has(k.method_id));
  const all = shown.flatMap((k) => k.points);
  if (curves.length === 0) return <Unavailable reason={{ en: 'The matrix has no measured cell for this case.', es: 'La matriz no tiene ninguna celda medida para este caso.' }} />;
  const xs = all.flatMap((p) => [p.x, p.ciLow, p.ciHigh]);
  const x = makeScale(paddedDomain(xs, true), [M.l, W - M.r], true);
  const y = makeScale(paddedDomain(all.map((p) => p.y), true, metric === 'max-err' ? [1] : []), [H - M.b, M.t], true);
  const bounds = manifest(c)?.bounds ?? [];
  const eps = (tag: string) => bounds.find((b) => b.tag === tag)?.eps ?? null;
  const unit = c.data.state === 'ready' ? c.data.data.doc.variable.unit : '';
  const breakdown = c.data.state === 'ready' && hover && hover.method === c.data.data.doc.description.codec_id && hover.point.tag === c.tag ? streamBreakdown(c.data.data.doc) : null;
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  const readout = hover
    ? `${pick(curves.find((k) => k.method_id === hover.method)!.name, lang)}: ${lang === 'es' ? 'cota' : 'bound'} ${hover.point.tag}${eps(hover.point.tag) !== null ? ` (eps ${f(eps(hover.point.tag)!)} ${unit})` : ''}; ${f(hover.point.x)} ${lang === 'es' ? 'bits por valor' : 'bits per value'} [${f(hover.point.ciLow)}, ${f(hover.point.ciHigh)}]; ${metric === 'max-err' ? (lang === 'es' ? 'error máximo / eps' : 'max error / eps') : 'rel. L2'} ${f(hover.point.y)}${breakdown ? `; ${lang === 'es' ? 'flujos' : 'streams'}: ${breakdown.map((s) => `${s.name} ${f(s.bitsPerValue)}`).join(', ')}` : ''}`
    : lang === 'es' ? 'Pase el puntero o enfoque un punto para leer método, cota y flujos.' : 'Hover or focus a point to read the method, the bound and the streams.';
  return (
    <div className="wb-rd" data-state="ready" data-metric={metric}>
      <div className="wb-toolbar" role="group" aria-label={lang === 'es' ? 'Eje de distorsión' : 'Distortion axis'}>
        <button type="button" className={`wb-seg${metric === 'max-err' ? ' on' : ''}`} aria-pressed={metric === 'max-err'} onClick={() => setMetric('max-err')}>{lang === 'es' ? 'Error máximo / eps' : 'Max error / eps'}</button>
        <button type="button" className={`wb-seg${metric === 'rel-l2' ? ' on' : ''}`} aria-pressed={metric === 'rel-l2'} onClick={() => setMetric('rel-l2')}>{lang === 'es' ? 'L2 relativo' : 'Relative L2'}</button>
        {curves.map((k, i) => (
          <button key={k.method_id} type="button" className={`wb-seg${off.has(k.method_id) ? '' : ' on'}`} aria-pressed={!off.has(k.method_id)} onClick={() => setOff((s) => { const n = new Set(s); if (n.has(k.method_id)) n.delete(k.method_id); else n.add(k.method_id); return n; })} style={{ borderColor: `var(${METHOD_TOKENS[i % METHOD_TOKENS.length]})` }}>
            {pick(k.name, lang)}
          </button>
        ))}
      </div>
      <svg className="wb-svg" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={lang === 'es' ? 'Plano tasa-distorsión' : 'Rate-distortion plane'} data-chart="rate-distortion" preserveAspectRatio="xMidYMid meet">
        <Axis scale={x} ticks={axisTicks(x.domain, W - M.l - M.r, true)} lang={lang} orient="x" at={H - M.b} from={M.l} to={W - M.r} far={M.t} title={lang === 'es' ? 'Bits por valor' : 'Bits per value'} />
        <Axis scale={y} ticks={axisTicks(y.domain, H - M.t - M.b, true)} lang={lang} orient="y" at={M.l} from={M.t} to={H - M.b} far={W - M.r} title={metric === 'max-err' ? (lang === 'es' ? 'Error máximo / eps' : 'Max error / eps') : 'rel. L2'} />
        {metric === 'max-err' && y.domain[0] < 1 && y.domain[1] > 1 && (
          <g>
            <line x1={M.l} x2={W - M.r} y1={y(1)} y2={y(1)} stroke="var(--color-bad)" strokeDasharray="5 4" strokeWidth={1.2} />
            <text x={W - M.r - 4} y={y(1) - 4} textAnchor="end" fontSize={11} fill="var(--color-bad)">{lang === 'es' ? 'la cota (1 eps)' : 'the bound (1 eps)'}</text>
          </g>
        )}
        {shown.map((k) => {
          const idx = curves.findIndex((q) => q.method_id === k.method_id);
          const color = `var(${METHOD_TOKENS[idx % METHOD_TOKENS.length]})`;
          return (
            <g key={k.method_id} data-method={k.method_id}>
              <polyline fill="none" stroke={color} strokeWidth={1.6} points={k.points.map((p) => `${x(p.x)},${y(p.y)}`).join(' ')} />
              {k.points.map((p) => (
                <line key={p.tag} x1={x(p.ciLow)} x2={x(p.ciHigh)} y1={y(p.y)} y2={y(p.y)} stroke={color} strokeWidth={1} opacity={0.5} />
              ))}
            </g>
          );
        })}
        {shown.flatMap((k) => {
          const idx = curves.findIndex((q) => q.method_id === k.method_id);
          const color = `var(${METHOD_TOKENS[idx % METHOD_TOKENS.length]})`;
          return k.points.map((p) => (
            <g key={`${k.method_id}-${p.tag}`} data-point={`${k.method_id}-${p.tag}`} tabIndex={0} role="img" aria-label={`${pick(k.name, lang)} ${p.tag}: ${f(p.x)} ${lang === 'es' ? 'bits por valor' : 'bits per value'}, ${f(p.y)}`} onMouseEnter={() => setHover({ method: k.method_id, point: p })} onFocus={() => setHover({ method: k.method_id, point: p })} onMouseLeave={() => setHover(null)} onBlur={() => setHover(null)} style={{ cursor: 'pointer', outline: 'none' }}>
              <circle cx={x(p.x) + dodge(idx)} cy={y(p.y)} r={3} fill="transparent" />
              <Marker x={x(p.x) + dodge(idx)} y={y(p.y)} shape={idx} size={4} color={color} filled={p.tag === c.tag} />
            </g>
          ));
        })}
      </svg>
      <p className="wb-readline" aria-live="polite">{readout}</p>
      {below}
    </div>
  );
}

/** Markers of different methods at one location are spread 8 px apart (the whisker and the curve stay exact), so each stays reachable. */
const dodge = (idx: number) => ((idx % 4) - 1.5) * 8;

const manifest = (c: ReturnType<typeof useCase>) => (c.manifest.state === 'ready' ? c.manifest.data : null);

function SpectrumNote() {
  const c = useCase();
  if (c.data.state !== 'ready') return <Unavailable reason={c.data.state === 'unavailable' ? c.data.reason : { en: 'The spectra come with the bundle of the case.', es: 'Los espectros vienen con el paquete del caso.' }} />;
  const kind = c.data.data.doc.domain.kind;
  if (kind !== 'grid' && kind !== 'latlon') return <Unavailable reason={{ en: 'The radial spectrum is defined on a grid or the sphere grid only.', es: 'El espectro radial se define solo en una malla regular o en la malla esférica.' }} />;
  return <Unavailable reason={{ en: 'The spectra of the recoveries are not in this bundle yet, so the spectrum ratio cannot be drawn.', es: 'Los espectros de las recuperaciones aún no están en este paquete, así que no se puede dibujar la razón de espectros.' }} missing={availability('spectrum', c.data.data).missing} />;
}

function SpectrumPanel() {
  const c = useCase();
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const m = manifest(c);
  const prov: Provenance = m?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  let body;
  if (c.data.state !== 'ready') body = c.data.state === 'loading' && c.manifest.state === 'ready' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' ? c.manifest : c.data} />;
  else if (c.data.data.doc.domain.kind !== 'grid' && c.data.data.doc.domain.kind !== 'latlon') body = <Unavailable reason={{ en: 'The radial spectrum is defined on a grid or the sphere grid only.', es: 'El espectro radial se define solo en una malla regular o en la malla esférica.' }} />;
  else {
    const need = availability('spectrum', c.data.data);
    const ratios = spectrumRatios(c.data.data);
    body = need.ok && ratios ? (
      <UPlotChart
        title={{ en: 'Power spectrum of each recovery over the field', es: 'Espectro de potencia de cada recuperación sobre el campo' }}
        height="fill"
        x={{ values: ratios.k, label: { en: 'Radial wavenumber', es: 'Número de onda radial' }, log: ratios.k.every((v) => v > 0), format: { digits: 3 } }}
        y={{ label: { en: 'Power ratio', es: 'Razón de potencia' }, unit: { en: 'recovery / field', es: 'recuperación / campo' } }}
        series={ratios.series.map((s) => ({ id: s.method_id, label: pick(matrixName(c, s.method_id), lang), values: s.ratio }))}
        yMarks={[{ y: 1, label: { en: 'equal', es: 'igual' }, tone: 'neutral' }]}
      />
    ) : (
      <Unavailable reason={{ en: 'The spectra of the recoveries are not in this bundle yet, so their ratio cannot be drawn.', es: 'Los espectros de las recuperaciones aún no están en este paquete, así que no se puede dibujar su razón.' }} missing={need.missing} />
    );
  }
  return (
    <PlotCard fill title={{ en: 'Spectrum ratio', es: 'Razón de espectros' }} lane="replay" provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

function matrixName(c: ReturnType<typeof useCase>, id: string) {
  return (c.matrix.state === 'ready' ? c.matrix.data.methods.find((m) => m.method_id === id)?.name : null) ?? id;
}
