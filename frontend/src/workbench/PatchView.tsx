// V2: one patch opened in layers, in the order of the recovery: the mean and gain of the patch, the prefix decodes, the
// prediction, the codes and the region's offset, the recovered value, and the integral of its region in the source against the
// recovery. Only the layers the bundle holds are shown, each with its numbers; the absent ones are listed by name in a
// declared state. The chart draws the patch's values layer by layer up to the layer the reader stepped to; hovering a point
// reads its value at each layer and the original.
import { PlotCard, formatNumber, pick, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { UPlotChart, type ChartSeries } from '@fasl-work/caos-app-shell/chart';
import { useMemo, useState } from 'react';
import type { BundleData } from '../api/artifacts';
import { LoadFailure, Loading, Unavailable, useCase } from './case-state';
import { patchLayers, regionStats, type Layer } from './logic';

export function PatchView() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  let body;
  if (c.data.state !== 'ready') body = c.data.state === 'loading' && c.manifest.state === 'ready' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' ? c.manifest : c.data} />;
  else if (!c.selection || !c.live) body = <Loading />;
  else body = <PatchBody data={c.data.data} />;
  return (
    <PlotCard fill title={{ en: 'One patch in layers', es: 'Un parche en capas' }} lane={c.live && !c.live.replayed ? 'live' : 'replay'} provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

function layerSeries(layer: Layer, c: ReturnType<typeof useCase>, idx: Uint32Array): ChartSeries[] {
  const data = c.data.state === 'ready' ? c.data.data : null;
  if (!data || !c.live) return [];
  const { bundle, doc } = data;
  const pick_ = (arr: ArrayLike<number>) => Array.from(idx, (i) => arr[i]);
  switch (layer.id) {
    case 'gain': {
      const sel = c.selection!;
      if (sel.kind !== 'leaf' || layer.missing.length) return [];
      const mean = bundle.values('tess.mean')[sel.id];
      return [{ id: 'mean', label: { en: 'Patch mean', es: 'Media del parche' }, values: Array.from(idx, () => mean), color: '--color-fg-faint', dash: [4, 4], width: 1.5 }];
    }
    case 'prefixes':
      return doc.prefixes.map((p, q) => ({ id: p.array, label: { en: `Prefix ${p.level}`, es: `Prefijo ${p.level}` }, values: pick_(bundle.values(p.array)), width: 1, color: (['--color-fg-subtle', '--color-warn', '--color-accent'] as const)[q % 3] }));
    case 'prediction':
      return layer.note ? [] : [{ id: 'prediction', label: { en: 'Prediction', es: 'Predicción' }, values: pick_(bundle.values('prediction')), color: '--color-warn', width: 1.5 }];
    case 'recovered':
      return [{ id: 'recovered', label: { en: 'Recovered value', es: 'Valor recuperado' }, values: pick_(c.live.v), color: '--color-good', width: 2 }];
    default:
      return [];
  }
}

function PatchBody({ data }: { data: BundleData }) {
  const c = useCase();
  const lang = useShellLang();
  const [active, setActive] = useState(5);
  const sel = c.selection!;
  const live = c.live!;
  const layers = useMemo(() => patchLayers(data, sel, live), [data, sel, live]);
  const { indices } = useMemo(() => regionStats(data, sel), [data, sel]);
  const shown = layers.filter((l) => l.missing.length === 0 && l.needs === undefined);
  const absent = layers.filter((l) => l.missing.length > 0 || l.needs !== undefined);
  const upTo = Math.min(active, shown.length - 1);
  const series: ChartSeries[] = useMemo(() => {
    const truth = data.bundle.values('truth');
    const base: ChartSeries[] = [{ id: 'original', label: { en: 'Original', es: 'Original' }, values: Array.from(indices, (i) => truth[i]), color: '--color-fg', width: 2 }];
    return [...base, ...shown.slice(0, upTo + 1).flatMap((l) => layerSeries(l, c, indices))];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, indices, shown.length, upTo, live, sel]);
  const unit = data.doc.variable.unit.replace(/ /g, '\u00a0');
  const fmt = (v: number | null) => (v === null ? '-' : formatNumber(v, lang, { digits: 5 }));
  if (indices.length === 0) return <Unavailable reason={{ en: 'This patch holds no value.', es: 'Este parche no contiene ningún valor.' }} />;
  return (
    <div className="wb-patch" data-state="ready" data-patch={`${sel.kind}${sel.id}`}>
      <div className="wb-toolbar" role="group" aria-label={lang === 'es' ? 'Capas del parche' : 'Patch layers'}>
        {shown.map((l, i) => (
          <button key={l.id} type="button" aria-pressed={i === upTo} className={`wb-seg${i === upTo ? ' on' : ''}`} onClick={() => setActive(i)}>
            {i + 1}. {pick(l.title, lang)}
          </button>
        ))}
      </div>
      <div className="wb-patch-body">
        <div className="wb-patch-chart">
          <UPlotChart
            title={{ en: `Values of the ${sel.kind === 'leaf' ? 'patch' : 'region'} ${sel.id}, layer by layer`, es: `Valores de ${sel.kind === 'leaf' ? 'el parche' : 'la región'} ${sel.id}, capa por capa` }}
            height="fill"
            x={{ values: Array.from(indices, (_, i) => i), label: { en: 'Position in the patch', es: 'Posición en el parche' }, format: { decimals: 0, grouping: false } }}
            y={{ label: { en: data.doc.variable.name, es: data.doc.variable.name }, unit, format: { decimals: 4 } }}
            series={series}
            zoomOff={undefined}
          />
        </div>
        <table className="caos-table wb-layer-table" data-layers={shown.map((l) => l.id).join(' ')}>
          <tbody>
            {shown.flatMap((l, i) => [
              <tr key={l.id} className={i === upTo ? 'wb-layer-on' : undefined}>
                <th colSpan={2} scope="colgroup">{i + 1}. {pick(l.title, lang)}</th>
              </tr>,
              ...(l.note
                ? [
                    <tr key={`${l.id}-note`} data-layer-note={l.id}>
                      <td colSpan={2}>{pick(l.note, lang)}</td>
                    </tr>,
                  ]
                : []),
              ...l.numbers.map((n) => (
                <tr key={`${l.id}-${n.id}`} className={i === upTo ? 'wb-layer-on' : undefined} data-number={n.id}>
                  <td>{pick(n.label, lang)}</td>
                  <td>{fmt(n.value)} {n.unit ?? ''}</td>
                </tr>
              )),
            ])}
          </tbody>
        </table>
      </div>
      {absent.length > 0 && (
        <Unavailable
          reason={{
            en: `Layers not in this bundle yet: ${absent.map((l) => `${l.title.en}${l.needs ? ' (select a leaf of the tessellation)' : ''}`).join('; ')}.`,
            es: `Capas que aún no están en este paquete: ${absent.map((l) => `${l.title.es}${l.needs ? ' (elige una hoja de la teselación)' : ''}`).join('; ')}.`,
          }}
          missing={absent.flatMap((l) => l.missing)}
        />
      )}
    </div>
  );
}
