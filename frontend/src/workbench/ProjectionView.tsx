// V5: the certified projection of one region, step by step, and the pruning that made the tessellation. For the selected
// region the view draws the shift of every value from its decoded value, v - v0, against the box it may move in (+/- b' at the
// rail's share), at the iterate of a bisection on the multiplier the reader scrubs or plays; the last iterate is the live
// lane's own answer. A region whose integral target is out of reach at that share is marked with its remaining integral error.
// Beside it, the pruning tree of the tessellation from the bundle's prune.* arrays, or a declared state naming them.
import { PlotCard, formatNumber, prefersReducedMotion, useLinkedCursor, usePausedViz, useShellLang, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { UPlotChart, type ChartSeries } from '@fasl-work/caos-app-shell/chart';
import { useMemo } from 'react';
import type { BundleData } from '../api/artifacts';
import { bisectionTrace, projectK1, regionIndices } from '../engine/recovery';
import { LoadFailure, Loading, Unavailable, useCase } from './case-state';
import { availability, pruneNodes, regionOf, type PruneNode } from './logic';

export const BISECTION_STEPS = 24;
const STEP_MS = 350;

export function ProjectionView() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  let body;
  if (c.data.state !== 'ready') body = c.data.state === 'loading' && c.manifest.state === 'ready' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' ? c.manifest : c.data} />;
  else if (!c.data.data.fixture || !c.live || !c.live.inputs) body = <Unavailable reason={{ en: 'The recovery fixture of this bound is not in the build, so the projection cannot be re-run step by step.', es: 'El fixture de recuperación de esta cota no está en el build, así que la proyección no se puede repetir paso a paso.' }} missing={['recovery.json']} />;
  else body = <ProjectionBody data={c.data.data} />;
  return (
    <PlotCard fill title={{ en: 'The projection of one region, step by step', es: 'La proyección de una región, paso a paso' }} lane="live" provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

function ProjectionBody({ data }: { data: BundleData }) {
  const c = useCase();
  const lang = useShellLang();
  const reduced = prefersReducedMotion();
  // the iterate is the shared scrub cursor: the story's scrub control and this view's slider move the same value
  const linked = useLinkedCursor();
  const step = Math.max(0, Math.min(BISECTION_STEPS, Math.round(linked.cursor ?? 0)));
  const setStep = (next: number | ((s: number) => number)) => linked.scrub(typeof next === 'function' ? next(step) : next);
  const inputs = c.live!.inputs!;
  const region = (c.selection ? regionOf(data, c.selection) : null) ?? 0;
  const trace = useMemo(() => bisectionTrace(inputs, region, BISECTION_STEPS, c.share), [inputs, region, c.share]);
  const viz = usePausedViz(
    (_dt, elapsed) => {
      const s = Math.min(BISECTION_STEPS, Math.floor(elapsed / STEP_MS));
      setStep(s);
      return s < BISECTION_STEPS;
    },
    { durationMs: STEP_MS * (BISECTION_STEPS + 1) },
  );
  const f = (v: number) => formatNumber(v, lang, { digits: 4 });
  const s = Math.min(step, BISECTION_STEPS);
  const unit = data.doc.variable.unit.replace(/ /g, '\u00a0');
  const idx = trace.indices;
  const v0 = inputs.v0;
  const shift = Array.from(trace.values[s], (v, i) => v - v0[idx[i]]);
  const share = c.share;
  const b = idx.map((i) => inputs.box[i] * share);
  const infeasible = c.live!.infeasible.includes(region);
  const live = projectK1(inputs, share);
  let integral = 0;
  for (const i of idx) integral += inputs.weights[i] * live.v[i];
  const remaining = Math.abs(integral - inputs.targets[region]);
  const tau = data.doc.bound.tau;
  const series: ChartSeries[] = [
    { id: 'shift', label: { en: 'Shift v - v0 at the iterate', es: 'Desplazamiento v - v0 en la iteración' }, values: shift, color: '--color-good', width: 2, dots: idx.length <= 64 },
    { id: 'up', label: { en: 'Box edge +b', es: 'Borde de la caja +b' }, values: b, color: '--color-accent', dash: [6, 4] },
    { id: 'down', label: { en: 'Box edge -b', es: 'Borde de la caja -b' }, values: b.map((x) => -x), color: '--color-accent', dash: [6, 4] },
  ];
  const lambdaSeries: ChartSeries[] = [
    { id: 'lambda', label: { en: 'Multiplier at each iterate', es: 'Multiplicador en cada iteración' }, values: trace.lambdas, color: '--color-warn', dots: true },
    { id: 'exact', label: { en: 'Exact multiplier of the solver', es: 'Multiplicador exacto del solver' }, values: trace.lambdas.map(() => trace.exact), color: '--color-fg-subtle', dash: [3, 3] },
  ];
  const toggle = () => {
    if (reduced) setStep((s0) => (s0 >= BISECTION_STEPS ? 0 : s0 + 1));
    else if (viz.playing) viz.pause();
    else {
      setStep(0);
      viz.restart();
    }
  };
  const nodes = pruneNodes(data);
  const need = availability('pruning', data);
  return (
    <div className="wb-projection" data-state="ready" data-region={region} data-infeasible={infeasible || undefined}>
      <div className="wb-toolbar">
        <button type="button" className="wb-seg" aria-pressed={viz.playing} onClick={toggle}>
          {reduced ? (lang === 'es' ? 'Siguiente iteración' : 'Next iteration') : viz.playing ? (lang === 'es' ? 'Pausar' : 'Pause') : lang === 'es' ? 'Reproducir la bisección' : 'Play the bisection'}
        </button>
        <label className="wb-scrub">
          <span>{lang === 'es' ? 'Iteración' : 'Iteration'} {s} / {BISECTION_STEPS}</span>
          <input type="range" min={0} max={BISECTION_STEPS} step={1} value={s} aria-label={lang === 'es' ? 'Iteración de la bisección' : 'Bisection iteration'} onChange={(e) => { viz.pause(); setStep(Number(e.target.value)); }} />
        </label>
      </div>
      <div className="wb-projection-body">
        <div className="wb-projection-chart">
          <UPlotChart
            title={{ en: `Region ${region}: shifts against the box`, es: `Región ${region}: desplazamientos frente a la caja` }}
            height="fill"
            x={{ values: idx.map((_, i) => i), label: { en: 'Value of the region', es: 'Valor de la región' }, format: { decimals: 0, grouping: false } }}
            y={{ label: { en: data.doc.variable.name, es: data.doc.variable.name }, unit }}
            series={series}
          />
        </div>
        <div className="wb-projection-chart wb-compact">
          <UPlotChart
            title={{ en: 'Multiplier by iteration', es: 'Multiplicador por iteración' }}
            height="fill"
            x={{ values: trace.lambdas.map((_, i) => i), label: { en: 'Iteration', es: 'Iteración' }, format: { decimals: 0, grouping: false } }}
            y={{ label: { en: 'Multiplier', es: 'Multiplicador' }, unit }}
            series={lambdaSeries}
          />
        </div>
      </div>
      <p className="wb-readline" aria-live="polite" data-readout="projection">
        {lang === 'es' ? 'Región' : 'Region'} {region}: {idx.length} {lang === 'es' ? 'valores' : 'values'}; {lang === 'es' ? 'iteración' : 'iterate'} {s}: {lang === 'es' ? 'multiplicador' : 'multiplier'} {f(trace.lambdas[s])} ({lang === 'es' ? 'exacto' : 'exact'} {f(trace.exact)}); {lang === 'es' ? 'caja a' : 'box at'} {formatNumber(share * 100, lang, { digits: 3 })} %. {lang === 'es' ? 'Error integral de la región tras la proyección' : 'Region integral error after the projection'}: {f(remaining)} {unit} ({f(tau > 0 ? remaining / tau : 0)} tau).
      </p>
      {infeasible && (
        <p className="wb-note wb-infeasible" role="status" data-flag="infeasible">
          <strong>{lang === 'es' ? 'Fuera de alcance' : 'Out of reach'}.</strong>{' '}
          {lang === 'es' ? 'Con esta caja la integral objetivo de la región no se alcanza: la proyección satura en el borde de la caja y deja el error integral de arriba.' : 'With this box the target integral of the region cannot be reached: the projection saturates at the box edge and leaves the integral error above.'}
        </p>
      )}
      {nodes ? <PruneTree nodes={nodes} lang={lang} /> : <Unavailable reason={{ en: 'The pruning record of the tessellation is not in this bundle yet, so the tree cannot be drawn.', es: 'El registro de poda de la teselación aún no está en este paquete, así que no se puede dibujar el árbol.' }} missing={need.missing} />}
    </div>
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

export { regionIndices };
