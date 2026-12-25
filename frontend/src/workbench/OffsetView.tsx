// V5: how one offset per region holds the region's integral, and the pruning that made the tessellation. For the selected
// region the view draws the integral error E(j) over tau of each of the K offsets against the offset in quantizer steps, the
// band of the tolerance, the offsets that conserve the region and the one the live answer takes; beside it the errors of the
// region's values over eps at the offset the reader scrubs or plays, which no offset moves past the bound. Beside them, the
// pruning tree of the tessellation from the bundle's prune.* arrays, or a declared state naming them. When the bundle records the
// tree guard's choice, its candidates are drawn as bars; a kept fixed tree has no pruned leaves, so a sentence takes the tree's place.
import { PlotCard, formatNumber, prefersReducedMotion, useLinkedCursor, usePausedViz, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { UPlotChart, type ChartSeries } from '@fasl-work/caos-app-shell/chart';
import { useEffect, useMemo } from 'react';
import type { BundleData } from '../api/artifacts';
import { offsetTable, regionErrors, rint } from '../engine/offsets';
import { LoadFailure, Loading, PUBLISHED_SHARE, Unavailable, useCase, type Live, type LiveInputs } from './case-state';
import { BAR_KEPT, BAR_OTHER } from './colors';
import { availability, guardOf, pruneNodes, regionOf, regionStats, type PruneNode } from './logic';

/** One pass of the play button lasts about this long, whatever K is. */
const PLAY_MS = 8000;

export function OffsetView() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  let body;
  if (c.data.state !== 'ready') body = c.data.state === 'loading' && c.manifest.state === 'ready' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' ? c.manifest : c.data} />;
  else if (!c.live) body = <Loading />;
  else if (!c.live.inputs) body = <ReplayNote data={c.data.data} />;
  else body = <OffsetBody data={c.data.data} live={c.live} inputs={c.live.inputs} />;
  return (
    <PlotCard fill title={{ en: 'How does the recovery hold the region’s integral without leaving the bound?', es: '¿Cómo conserva la recuperación la integral de la región sin salir de la cota?' }} lane={c.live?.replayed ? 'replay' : 'live'} provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

function ReplayNote({ data }: { data: BundleData }) {
  const missing = data.fixture ? data.bundle.missing(['prediction', 'residual.codes', 'offsets', 'expected_v']) : ['recovery.json'];
  return <Unavailable reason={{ en: 'This bundle does not carry the offsets of the recovery, so they cannot be evaluated here; the committed field is shown as a replay.', es: 'Este paquete no trae los desplazamientos de la recuperación, así que no se pueden evaluar aquí; el campo versionado se muestra como reproducción.' }} missing={missing} />;
}

function OffsetBody({ data, live, inputs }: { data: BundleData; live: Live; inputs: LiveInputs }) {
  const c = useCase();
  const lang = useShellLang();
  const reduced = prefersReducedMotion();
  const k = live.k!;
  const step = live.step!;
  const region = (c.selection ? regionOf(data, c.selection) : null) ?? 0;
  const taken = live.offsets![region];
  // the offset scrubbed is the shared cursor: the story's scrub control and this view's slider move the same value
  const linked = useLinkedCursor();
  const j = Math.max(0, Math.min(k - 1, Math.round(linked.cursor ?? taken)));
  const scrub = linked.scrub;
  useEffect(() => {
    scrub(null); // another region or another K starts at its taken offset
  }, [scrub, region, k]);
  const indices = useMemo(() => regionStats(data, { kind: 'region', id: region }).indices, [data, region]);
  const table = useMemo(() => offsetTable(step, k), [step, k]);
  const errors = useMemo(() => regionErrors({ ...inputs, indices }, step, k), [inputs, indices, step, k]);
  const stepMs = PLAY_MS / k;
  const viz = usePausedViz(
    (_dt, elapsed) => {
      const at = Math.min(k - 1, Math.floor(elapsed / stepMs));
      scrub(at);
      return at < k - 1;
    },
    { durationMs: stepMs * k },
  );
  const toggle = () => {
    if (reduced) scrub(j >= k - 1 ? 0 : j + 1);
    else if (viz.playing) viz.pause();
    else {
      scrub(0);
      viz.restart();
    }
  };
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  const n = (v: number) => formatNumber(v, lang, { decimals: 0 });
  const unit = data.doc.variable.unit.replace(/ /g, '\u00a0');
  const eps = data.doc.bound.eps;
  const tau = live.tau;
  const offsets = Array.from(table, (o) => o / step);
  const ratio = Array.from(errors, (e) => e / tau);
  const conserves = Array.from(errors, (e) => Math.abs(e) <= live.tauP!);
  const nConserving = conserves.filter(Boolean).length;
  const worst = ratio.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
  const shown = table[j];
  const at = Array.from(indices, (i) => {
    const r = inputs.truth[i] - inputs.prediction[i];
    return (step * rint((r - shown) / step) + shown + inputs.prediction[i] - inputs.truth[i]) / eps;
  });
  const largest = indices.reduce((m, i) => Math.max(m, Math.abs(live.v[i] - inputs.truth[i])), 0) / eps;
  const integralError = live.errors[region];
  const failed = live.failed.includes(region);
  const errorSeries: ChartSeries[] = [
    { id: 'all', label: { en: 'Integral error of each offset', es: 'Error de integral de cada desplazamiento' }, values: ratio, color: '--color-fg-subtle', width: 1 },
    { id: 'conserving', label: { en: 'Offsets that conserve the region', es: 'Desplazamientos que conservan la región' }, values: ratio.map((x, i) => (conserves[i] ? x : null)), color: '--color-good', mode: 'points', size: 6 },
    { id: 'taken', label: { en: 'Offset taken', es: 'Desplazamiento tomado' }, values: ratio.map((x, i) => (i === taken ? x : null)), color: '--color-accent', mode: 'points', size: 13 },
  ];
  const valueSeries: ChartSeries[] = [
    { id: 'value-error', label: { en: 'Error of each value over eps at the offset shown', es: 'Error de cada valor sobre eps con el desplazamiento mostrado' }, values: at, color: '--color-good', mode: 'points', size: 5 },
  ];
  const nodes = pruneNodes(data);
  const need = availability('pruning', data);
  const guard = guardOf(data);
  return (
    <div className="wb-offset" data-state="ready" data-region={region} data-no-offset={failed || undefined}>
      <div className="wb-toolbar">
        <button type="button" className="wb-seg" aria-pressed={viz.playing} onClick={toggle}>
          {reduced ? (lang === 'es' ? 'Siguiente desplazamiento' : 'Next offset') : viz.playing ? (lang === 'es' ? 'Pausar' : 'Pause') : lang === 'es' ? 'Recorrer los desplazamientos' : 'Play the offsets'}
        </button>
        <label className="wb-scrub">
          <span>{lang === 'es' ? 'Desplazamiento' : 'Offset'} j = {n(j)} {lang === 'es' ? 'de' : 'of'} {n(k)}</span>
          <input type="range" min={0} max={k - 1} step={1} value={j} aria-label={lang === 'es' ? 'Índice del desplazamiento de la región' : 'Offset index of the region'} onChange={(e) => { viz.pause(); scrub(Number(e.target.value)); }} />
        </label>
      </div>
      <div className="wb-offset-body">
        <div className="wb-offset-chart">
          <UPlotChart
            title={{ en: `Region ${region}: integral error over tau by offset`, es: `Región ${region}: error de integral sobre tau por desplazamiento` }}
            height="fill"
            x={{ values: offsets, label: { en: 'Offset in quantizer steps', es: 'Desplazamiento en pasos del cuantizador' }, format: { digits: 3 } }}
            y={{ label: { en: 'Integral error over tau', es: 'Error de integral sobre tau' } }}
            series={errorSeries}
            marks={[{ x: offsets[j], label: { en: `offset ${j}`, es: `desplazamiento ${j}` } }]}
            yMarks={[{ y: 1, label: { en: '+tau', es: '+tau' }, tone: 'warn' }, { y: -1, label: { en: '-tau', es: '-tau' }, tone: 'warn' }]}
          />
        </div>
        <div className="wb-offset-chart wb-compact">
          <UPlotChart
            title={{ en: 'Error of the values of the region over eps', es: 'Error de los valores de la región sobre eps' }}
            height="fill"
            x={{ values: Array.from(indices, (_, i) => i), label: { en: 'Value of the region', es: 'Valor de la región' }, format: { decimals: 0, grouping: false } }}
            y={{ label: { en: 'Error over eps', es: 'Error sobre eps' } }}
            series={valueSeries}
            yMarks={[{ y: 1, label: { en: '+eps', es: '+eps' }, tone: 'bad' }, { y: -1, label: { en: '-eps', es: '-eps' }, tone: 'bad' }]}
          />
        </div>
      </div>
      <p className="wb-readline" aria-live="polite" data-readout="offset">
        {lang === 'es' ? 'Región' : 'Region'} {region}: {n(indices.length)} {lang === 'es' ? 'valores' : 'values'}; K = {n(k)}; {n(nConserving)} {lang === 'es' ? 'la conservan' : 'conserve it'}. {lang === 'es' ? 'Tomado' : 'Taken'}: {f(table[taken])} {unit} (j = {n(taken)}). {lang === 'es' ? 'Error de integral' : 'Integral error'}: {f(integralError)} {unit} ({f(integralError / tau)} tau). {lang === 'es' ? 'Mayor error sobre eps' : 'Largest error over eps'}: {f(largest)}. {lang === 'es' ? 'El eje cubre los K puntos; el mayor llega a' : 'The axis covers all K points; the farthest reaches'} {f(worst)} tau.
      </p>
      <p className="wb-note">
        {lang === 'es'
          ? 'Por qué siempre existe uno: los K desplazamientos se reparten por igual a lo largo de un paso, de modo que el promedio de sus errores de región queda dentro de tau, y de un desplazamiento al siguiente, dando la vuelta al ciclo, el error sube a lo más 2 tau, el ancho de la banda; no puede pasar de debajo de la banda a encima de ella sin caer dentro.'
          : 'Why one always exists: the K offsets are spread evenly over one step, so the average of their region errors lies within tau, and from one offset to the next, round the cycle, the error rises by at most 2 tau, the width of the band; it cannot pass from below the band to above it without landing inside.'}
      </p>
      {live.share !== PUBLISHED_SHARE && (
        <p className="wb-note" data-note="not-cheapest">
          {lang === 'es'
            ? 'El navegador tomó el desplazamiento que conserva más cercano al del codificador; no es la elección más barata, así que no le corresponde ninguna cifra de bits.'
            : 'The browser took the conserving offset nearest to the encoder’s own; this is not the cheapest choice, so no bit figure belongs to it.'}
        </p>
      )}
      {failed && (
        <p className="wb-note wb-failed" role="status" data-flag="no-offset">
          <strong>{lang === 'es' ? 'Sin desplazamiento que conserve' : 'No offset conserves this region'}.</strong>{' '}
          {lang === 'es' ? 'Ningún desplazamiento deja la integral de la región dentro de su tolerancia; esto es un fallo de la recuperación, no un caso normal.' : 'No offset keeps the integral of this region within its tolerance; this is a failure of the recovery, not a normal case.'}
        </p>
      )}
      {guard?.kept === 'fixed' ? <FixedTreeNote guard={guard} mesh={data.doc.tessellation.kind === 'kdtree'} lang={lang} /> : nodes ? <PruneTree nodes={nodes} lang={lang} /> : <Unavailable reason={{ en: 'The pruning record of the tessellation is not in this bundle yet, so the tree cannot be drawn.', es: 'El registro de poda de la teselación aún no está en este paquete, así que no se puede dibujar el árbol.' }} missing={need.missing} />}
      {guard?.candidates && <GuardCandidates guard={guard} lang={lang} />}
    </div>
  );
}

type Guard = NonNullable<ReturnType<typeof guardOf>>;
type Candidate = NonNullable<Guard['candidates']>[number];

/** The candidate the guard kept: of the entries of the kept tree (each may be priced twice) the one of fewest bits, the first on a tie. */
function keptIndex(guard: Guard): number {
  return (guard.candidates ?? []).reduce((best, c, i) => (c.tree === guard.kept && c.patch === guard.patch && (best < 0 || c.payload_bits < guard.candidates![best].payload_bits) ? i : best), -1);
}

const treeName = (c: Candidate, lang: 'en' | 'es'): string => {
  const tree = c.tree === 'pruned' ? (lang === 'es' ? 'podado' : 'pruned') : `${lang === 'es' ? 'fijo' : 'fixed'} ${c.patch}`;
  if (!c.priced_on) return tree;
  const on = c.priced_on === 'codes' ? (lang === 'es' ? 'códigos' : 'codes') : lang === 'es' ? 'diferencias' : 'differences';
  return `${tree} (${on})`;
};

/** In place of the pruning tree when the encoder kept a fixed one: what it kept and, with the candidates, against what. */
function FixedTreeNote({ guard, mesh, lang }: { guard: Guard; mesh: boolean; lang: 'en' | 'es' }) {
  const n = (v: number) => formatNumber(v, lang, { decimals: 0 });
  const side = n(guard.patch!);
  const what = lang === 'es'
    ? `el árbol fijo de ${mesh ? `hojas de hasta ${side} valores` : `parche de lado ${side}`}`
    : `the fixed tree of ${mesh ? `leaves of at most ${side} values` : `patch side ${side}`}`;
  const cands = guard.candidates;
  let text: string;
  if (cands) {
    const b = n(cands[keptIndex(guard)].payload_bits);
    const p = n(Math.min(...cands.filter((c) => c.tree === 'pruned').map((c) => c.payload_bits)));
    text = lang === 'es' ? `El codificador eligió ${what}: ${b} bits, frente a ${p} del árbol podado.` : `The encoder kept ${what}: ${b} bits, against ${p} for the pruned tree.`;
  } else {
    text = lang === 'es'
      ? `El codificador eligió ${what}; el paquete no trae los otros candidatos porque la base de esta descripción no se reproduce solo a partir del campo.`
      : `The encoder kept ${what}; the bundle does not carry the other candidates because this description's base is not reproduced from the field alone.`;
  }
  return <p className="wb-note" data-note="fixed-tree">{text}</p>;
}

/** One bar per tree the encoder coded, its length the payload bits of the base description, which the offsets then change; the kept one marked. */
export function GuardCandidates({ guard, lang }: { guard: Guard; lang: 'en' | 'es' }) {
  const cands = guard.candidates!;
  const kept = keptIndex(guard);
  const top = Math.max(1, ...cands.map((c) => c.payload_bits));
  const n = (v: number) => formatNumber(v, lang, { decimals: 0 });
  return (
    <figure className="wb-guard" data-chart="guard-candidates">
      <figcaption className="wb-readline">{lang === 'es' ? 'Bits de cada árbol que codificó el codificador, antes de los desplazamientos que conservan las integrales' : 'Bits of every tree the encoder coded, before the offsets that keep the integrals'}</figcaption>
      <ul>
        {cands.map((c, i) => {
          const ratio = kept >= 0 ? formatNumber(c.payload_bits / cands[kept].payload_bits, lang, { digits: 4 }) : null;
          const tip = `${treeName(c, lang)}: ${n(c.payload_bits)} bits${ratio === null ? '' : lang === 'es' ? `, ${ratio} veces el elegido` : `, ${ratio} times the kept one`}`;
          return (
            <li key={i} title={tip} tabIndex={0} aria-label={tip} data-kept={i === kept || undefined}>
              <span className="wb-guard-label">{treeName(c, lang)}</span>
              <span className="wb-guard-track"><span className="wb-guard-bar" style={{ width: `${(100 * c.payload_bits) / top}%`, background: i === kept ? BAR_KEPT : BAR_OTHER }} /></span>
              <span className="wb-guard-bits">{n(c.payload_bits)}{i === kept && <strong> {lang === 'es' ? 'elegido' : 'kept'}</strong>}</span>
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

const TREE_W = 640;
const TREE_H = 150;
const MAX_NODES = 1500;

/** The pruning tree: depth down, nodes spread across; a kept leaf is filled, a pruned subtree hollow. Over MAX_NODES the deepest levels are cut. */
export function PruneTree({ nodes, lang }: { nodes: PruneNode[]; lang: 'en' | 'es' }) {
  const maxDepth = nodes.reduce((m, n) => Math.max(m, n.depth), 0);
  let cut = maxDepth;
  const perDepth = new Map<number, number>();
  for (const n of nodes) perDepth.set(n.depth, (perDepth.get(n.depth) ?? 0) + 1);
  let total = 0;
  for (let d = 0; d <= maxDepth; d += 1) {
    total += perDepth.get(d) ?? 0;
    if (total > MAX_NODES) { cut = d - 1; break; }
  }
  const shown = nodes.filter((n) => n.depth <= cut);
  const order = new Map<number, number>();
  const seen = new Map<number, number>();
  for (const n of shown) { const k = seen.get(n.depth) ?? 0; order.set(n.id, k); seen.set(n.depth, k + 1); }
  const pos = (n: PruneNode) => ({ x: 12 + ((order.get(n.id)! + 0.5) / (perDepth.get(n.depth) ?? 1)) * (TREE_W - 24), y: 10 + (n.depth / Math.max(1, cut)) * (TREE_H - 20) });
  const byId = new Map(shown.map((n) => [n.id, n]));
  return (
    <figure className="wb-tree" data-chart="prune-tree">
      <svg viewBox={`0 0 ${TREE_W} ${TREE_H}`} role="img" aria-label={lang === 'es' ? 'Árbol de poda de la teselación' : 'Pruning tree of the tessellation'} preserveAspectRatio="xMidYMid meet">
        {shown.map((n) => {
          const p = byId.get(n.parent);
          if (n.parent < 0 || !p) return null;
          const a = pos(p);
          const b = pos(n);
          return <line key={`e${n.id}`} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="var(--color-border)" strokeWidth={0.6} />;
        })}
        {shown.map((n) => {
          const p = pos(n);
          return <circle key={n.id} cx={p.x} cy={p.y} r={n.leaf ? 2.6 : 1.8} fill={n.leaf ? 'var(--color-accent)' : 'var(--color-surface)'} stroke="var(--color-accent)" strokeWidth={0.8} />;
        })}
      </svg>
      <figcaption className="wb-readline">
        {lang === 'es'
          ? `${nodes.length} nodos, ${nodes.filter((n) => n.leaf).length} hojas conservadas, profundidad ${maxDepth}${cut < maxDepth ? `; se dibujan hasta la profundidad ${cut}` : ''}.`
          : `${nodes.length} nodes, ${nodes.filter((n) => n.leaf).length} kept leaves, depth ${maxDepth}${cut < maxDepth ? `; drawn down to depth ${cut}` : ''}.`}
      </figcaption>
    </figure>
  );
}

