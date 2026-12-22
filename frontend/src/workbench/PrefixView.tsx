// V4: how fast the error falls as more symbols arrive. The measured max error of each prefix is computed here, live, from
// its prefix.<q> array against the truth; the certified bound is the band above it (the field's, and the selected patch's
// row of tess.bounds); the prefix the reader is on is the now line. The slider is in the rail; this view plays the arrival of
// the levels (paused by default, any input pauses it, and under reduced motion it steps one level per press instead).
import { PlotCard, formatNumber, prefersReducedMotion, usePausedViz, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { UPlotChart, type ChartSeries } from '@fasl-work/caos-app-shell/chart';
import { useEffect, useMemo } from 'react';
import type { BundleData } from '../api/artifacts';
import { LoadFailure, Loading, Unavailable, useCase } from './case-state';
import { availability, prefixBand, prefixMeasured } from './logic';

const STEP_MS = 900;

export function PrefixView() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  let body;
  if (c.data.state !== 'ready') body = c.data.state === 'loading' && c.manifest.state === 'ready' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' ? c.manifest : c.data} />;
  else {
    const need = availability('prefixes', c.data.data);
    body = need.ok ? <PrefixBody data={c.data.data} /> : <PrefixUnavailable missing={need.missing} />;
  }
  return (
    <PlotCard fill title={{ en: 'Error against bits, prefix by prefix', es: 'Error frente a bits, prefijo a prefijo' }} lane="live" provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

/** The declared state of the prefix chart, also shown under the field when the recover group has no card for the chart. */
export function PrefixUnavailable({ missing }: { missing: string[] }) {
  return <Unavailable reason={{ en: 'The description of this case carries no prefixes in the bundle yet, so the error of each prefix cannot be measured.', es: 'La descripción de este caso aún no trae prefijos en el paquete, así que no se puede medir el error de cada prefijo.' }} missing={missing} />;
}

function PrefixBody({ data }: { data: BundleData }) {
  const c = useCase();
  const lang = useShellLang();
  const rows = useMemo(() => prefixMeasured(data), [data]);
  const patchRows = useMemo(() => (c.selection ? prefixMeasured(data, c.selection) : null), [data, c.selection]);
  const leaf = c.selection?.kind === 'leaf' && data.bundle.has('tess.bounds') ? c.selection.id : null;
  const patchBand = useMemo(() => (leaf === null ? null : prefixBand(data, leaf)), [data, leaf]);
  const Q = rows.length;
  const reduced = prefersReducedMotion();
  const viz = usePausedViz(
    (_dt, elapsed) => {
      const i = Math.min(Q - 1, Math.floor(elapsed / STEP_MS));
      c.setPrefix(i);
      return i < Q - 1;
    },
    { durationMs: STEP_MS * Q, onPlayingChange: (p) => c.setPlaying(p) },
  );
  // an input anywhere (the rail's slider) clears `playing`: the loop stops with it
  useEffect(() => {
    if (!c.playing && viz.playing) viz.pause();
  }, [c.playing, viz]);
  const now = rows[Math.min(c.prefix, Q - 1)];
  const unit = data.doc.variable.unit.replace(/ /g, '\u00a0');
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  const series: ChartSeries[] = [
    { id: 'bound', label: { en: 'Certified bound (field)', es: 'Cota certificada (campo)' }, values: rows.map((r) => r.bound), color: '--color-accent', dash: [6, 4], dots: true },
    { id: 'measured', label: { en: 'Measured max error', es: 'Error máximo medido' }, values: rows.map((r) => r.measured), color: '--color-good', dots: true, width: 2 },
    ...(patchRows && patchBand
      ? ([
          { id: 'patch-bound', label: { en: 'Certified bound (selected patch)', es: 'Cota certificada (parche elegido)' }, values: patchBand, color: '--color-warn', dash: [2, 3], dots: true },
          { id: 'patch-measured', label: { en: 'Measured max error (selected patch)', es: 'Error máximo medido (parche elegido)' }, values: patchRows.map((r) => r.measured), color: '--color-bad', dots: true },
        ] as ChartSeries[])
      : []),
  ];
  const play = () => {
    if (reduced) c.setPrefix(c.prefix + 1 >= Q ? 0 : c.prefix + 1);
    else if (viz.playing) viz.pause();
    else {
      c.setPrefix(0);
      viz.restart();
    }
  };
  return (
    <div className="wb-prefix" data-state="ready" data-playing={c.playing || undefined}>
      <div className="wb-toolbar">
        <button type="button" className="wb-seg" aria-pressed={c.playing} onClick={play}>
          {reduced ? (lang === 'es' ? 'Siguiente nivel' : 'Next level') : c.playing ? (lang === 'es' ? 'Pausar' : 'Pause') : lang === 'es' ? 'Reproducir la llegada de niveles' : 'Play the arrival of levels'}
        </button>
        <span className="wb-readline">
          {lang === 'es' ? 'Nivel' : 'Level'} {now.level} {lang === 'es' ? 'de' : 'of'} {Q}: {f(now.bitsPerValue)} {lang === 'es' ? 'bits por valor' : 'bits per value'}; {lang === 'es' ? 'error medido' : 'measured error'} {f(now.measured)} {unit}; {lang === 'es' ? 'cota certificada' : 'certified bound'} {f(now.bound)} {unit}
        </span>
      </div>
      <div className="wb-prefix-chart">
        <UPlotChart
          title={{ en: 'Max error and certified bound at each prefix', es: 'Error máximo y cota certificada en cada prefijo' }}
          height="fill"
          x={{ values: rows.map((r) => r.bitsPerValue), label: { en: 'Bits per value so far', es: 'Bits por valor hasta ahora' }, format: { digits: 3 } }}
          y={{ label: { en: 'Max error', es: 'Error máximo' }, unit, log: rows.every((r) => r.measured > 0 && r.bound > 0) }}
          series={series}
          marks={[{ x: now.bitsPerValue, label: { en: 'now', es: 'ahora' } }]}
          yMarks={[{ y: data.doc.bound.eps, label: { en: 'eps', es: 'eps' }, tone: 'neutral' }]}
        />
      </div>
    </div>
  );
}
