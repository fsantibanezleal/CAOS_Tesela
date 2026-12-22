import { SceneCallouts, StoryFrame, formatNumber, pick, useLinkedCursor, useLinkedItem, useLinkedView, useShellLang, type SceneCalloutDef, type StoryStep } from '@fasl-work/caos-app-shell';
import { useNavigate, useParams, useSearchParams } from 'react-router';
import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { loadIndex, useArtifact, type BundleData } from '../api/artifacts';
import { caseAbsent } from '../readiness/readiness';
import { useReadiness } from '../readiness/useReadiness';
import { CaseContext, LoadFailure, Loading, defaultSelection, metricsNote, useCaseData, useLive, type CaseState } from '../workbench/case-state';
import { DecisionView } from '../workbench/DecisionView';
import { FieldView } from '../workbench/FieldView';
import { PatchView } from '../workbench/PatchView';
import { PrefixView } from '../workbench/PrefixView';
import { BISECTION_STEPS, ProjectionView } from '../workbench/ProjectionView';
import { decisionRows, formatSelection, parseSelection, regionsOf, streamBreakdown, type Selection } from '../workbench/logic';
import './story.css';

/**
 * A callout anchor written as a fraction of the drawing, moved to the fraction of the whole stage it falls on once the
 * header band the cards take is measured: the drawing starts under the band, so an anchor never lands under a card.
 */
export function anchorInDrawing(anchor: { x: number; y: number }, band: number, stageHeight: number): { x: number; y: number } {
  if (!(stageHeight > 0) || !(band > 0) || band >= stageHeight) return anchor;
  return { x: anchor.x, y: (band + anchor.y * (stageHeight - band)) / stageHeight };
}

/** The height the drawing keeps on a phone under the callout band: the four views' controls and labels fit in it. */
export const PHONE_DRAWING_FLOOR = 490;

/** The phone stage floor: the measured band plus the drawing's floor, within the shell's bounds (620 px before the band is measured). */
export function storyStageFloor(band: number): number {
  return Math.min(900, Math.max(620, Math.round(band + PHONE_DRAWING_FLOOR)));
}

/** The story's stage: the callouts in the shell's header placement, and the drawing under the band they measure (shell 0.24.0). */
function StoryStage({ items, children, onBand }: { items: SceneCalloutDef[]; children: ReactNode; onBand?: (band: number) => void }) {
  const host = useRef<HTMLDivElement>(null);
  const [band, setBand] = useState(0);
  const [height, setHeight] = useState(0);
  useLayoutEffect(() => {
    const el = host.current;
    if (!el) return undefined;
    const measure = () => setHeight(el.clientHeight);
    measure();
    if (typeof ResizeObserver === 'undefined') return undefined;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const placed = useMemo(() => items.map((item) => ({ ...item, anchor: anchorInDrawing(item.anchor, band, height) })), [items, band, height]);
  return <div ref={host} className="template-story-stage"><SceneCallouts items={placed} placement="header" className="template-story-callouts" onLayout={({ bandHeight }) => { setBand(bandHeight); onBand?.(bandHeight); }}/><div className="template-story-drawing" style={band > 0 ? { paddingTop: band } : undefined}>{children}</div></div>;
}

/** The regions the story offers as selectable objects: the largest by number of values, so each is a patch worth looking at. */
export function storyRegions(data: BundleData, count = 4): { id: string; region: number; n: number }[] {
  const { starts } = regionsOf(data);
  return Array.from({ length: starts.length - 1 }, (_, region) => ({ id: formatSelection({ kind: 'region', id: region }), region, n: starts[region + 1] - starts[region] }))
    .sort((a, b) => b.n - a.n || a.region - b.region)
    .slice(0, count);
}
/** One selectable region, drawn on the scene side (over the stage) or the panel side; both read and write the shared selection. */
function RegionChip({ id, side, label }: { id: string; side: 'scene' | 'panel'; label: string }) {
  const linked = useLinkedItem(id, side);
  const select = useLinkedView((state) => state.select);
  return <button type="button" className="template-story-chip" {...linked} onClick={() => select(id, side)}>{label}</button>;
}

export const STORY_STEPS = ['measure', 'describe', 'recover', 'certify', 'decide'] as const;
export type StoryStepId = (typeof STORY_STEPS)[number];

export interface StoryNumbers {
  range: [number, number];
  nValues: number;
  eps: number;
  tau: number;
  nRegions: number;
  /** The largest integral target over the regions, from the bundle's targets array. */
  largestIntegral: number;
  bitsPerValue: number;
  streams: { name: string; bitsPerValue: number }[];
  maxErrOverEps: number;
  integralErrOverTau: number;
  nOutOfReach: number;
  replayed: boolean;
  recommended: { name: { en: string; es: string }; bpv: number } | null;
  nMeeting: number;
  nMethods: number;
}

/** Every number the story shows, read from the manifest, the bundle, the live recovery and the matrix; none is a constant. */
export function storyNumbers(state: Pick<CaseState, 'tag' | 'data' | 'manifest' | 'matrix' | 'live'>): StoryNumbers | null {
  if (state.data.state !== 'ready' || state.manifest.state !== 'ready' || !state.live) return null;
  const { doc, bundle } = state.data.data;
  const m = state.manifest.data;
  const targets = bundle.values('targets');
  let largest = 0;
  for (const t of targets) largest = Math.max(largest, Math.abs(t));
  const streams = streamBreakdown(doc);
  const rows = state.matrix.state === 'ready' ? decisionRows(state.matrix.data, m.case_id, state.tag, 'integrals') : { rows: [], recommended: null };
  const best = rows.rows.find((r) => r.method_id === rows.recommended);
  return {
    range: m.variable.range,
    nValues: doc.domain.n_values,
    eps: doc.bound.eps,
    tau: doc.bound.tau,
    nRegions: targets.length,
    largestIntegral: largest,
    bitsPerValue: streams.reduce((s, x) => s + x.bitsPerValue, 0),
    streams: streams.map((s) => ({ name: s.name, bitsPerValue: s.bitsPerValue })),
    maxErrOverEps: state.live.check.maxErrOverEps,
    integralErrOverTau: state.live.check.integralErrOverTau,
    nOutOfReach: state.live.infeasible.length,
    replayed: state.live.replayed,
    recommended: best ? { name: best.name, bpv: best.bpv.median } : null,
    nMeeting: rows.rows.filter((r) => r.meets).length,
    nMethods: rows.rows.length,
  };
}

export function Story() {
  const lang = useShellLang();
  const { step = 'measure' } = useParams();
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const [stageBand, setStageBand] = useState(0);
  const readiness = useReadiness();
  const index = useArtifact((state) => loadIndex(state), []);
  const caseId = query.get('case') ?? (index.state === 'ready' ? index.data.default_case : null);
  const indexEntry = index.state === 'ready' && caseId ? (index.data.cases.find((entry) => entry.case_id === caseId) ?? null) : null;
  const { manifest, data, matrix } = useCaseData({ caseId, tag: query.get('bound') });
  const m = manifest.state === 'ready' && manifest.data.case_id === caseId ? manifest.data : null;
  const tag = m ? (m.bounds.some((b) => b.tag === query.get('bound')) ? query.get('bound')! : m.default_bound) : null;
  const ready = data.state === 'ready' && m && data.data.manifest.case_id === caseId && data.data.tag === tag ? data.data : null;
  const live = useLive(ready, 1);
  const selectedId = useLinkedView((state) => state.selectedId);
  const cursor = useLinkedCursor();
  const selection: Selection | null = useMemo(() => (ready ? defaultSelection(ready, selectedId ? formatSelection(parseSelection(selectedId) ?? { kind: 'region', id: 0 }) : null) : null), [ready, selectedId]);
  const prefix = ready ? Math.max(0, Math.min(Math.max(ready.doc.prefixes.length - 1, 0), Math.round(cursor.cursor ?? 0))) : 0;
  const setPrefix = cursor.scrub;
  const [playing, setPlaying] = useState(false);
  const from = query.get('from');
  const safeFrom = from && from.startsWith('/app') && !from.startsWith('//') && !from.includes('\\') ? from : null;
  const exit = `/app?case=${encodeURIComponent(caseId ?? '')}${tag ? `&bound=${encodeURIComponent(tag)}` : ''}`;
  const t = (en: string, es: string) => (lang === 'es' ? es : en);
  const absent = m && indexEntry ? caseAbsent(readiness ?? null, m.case_id, indexEntry.manifest_path) : false;
  const note = metricsNote(m);

  const state: CaseState = { caseId: caseId ?? '', tag: tag ?? '', manifest, data, matrix, share: 1, prefix, setPrefix, playing, setPlaying, selection, select: () => undefined, live };
  const nums = storyNumbers(state);

  if (!ready || !nums || !m || !tag || absent) {
    const failed = manifest.state === 'unavailable' || manifest.state === 'error' ? manifest : data.state === 'unavailable' || data.state === 'error' ? data : null;
    return (
      <section className="template-story-state" data-state={failed || absent || note ? 'unavailable' : 'loading'}>
        <h1>{t('Guided case story', 'Recorrido guiado del caso')}</h1>
        {note ? <p>{pick(note, lang)}</p> : failed ? <LoadFailure state={failed} /> : absent ? <p>{t('This case is listed as not available in the release evidence.', 'Este caso figura como no disponible en la evidencia de la versión.')}</p> : <Loading />}
        <a href={safeFrom ?? exit}>{t('Return to the workbench', 'Volver al banco de trabajo')}</a>
      </section>
    );
  }

  const f = (v: number, digits = 4) => formatNumber(v, lang, { digits });
  const unit = m.variable.unit;
  const source = { en: `Case bundle and live recovery, ${m.case_id}, bound ${tag}`, es: `Paquete del caso y recuperación en vivo, ${m.case_id}, cota ${tag}` };
  const matrixSource = { en: `Method matrix, ${m.case_id}, bound ${tag}`, es: `Matriz de métodos, ${m.case_id}, cota ${tag}` };
  const biggest = [...nums.streams].sort((a, b) => b.bitsPerValue - a.bitsPerValue)[0];
  const definitions: Record<StoryStepId, SceneCalloutDef[]> = {
    measure: [
      { id: 'range', eyebrow: { en: 'LARGEST VALUE', es: 'VALOR MÁXIMO' }, value: f(nums.range[1]), unit, state: 'normal', anchor: { x: 0.7, y: 0.3 }, source: { en: `Case manifest, ${m.case_id}`, es: `Manifiesto del caso, ${m.case_id}` } },
      { id: 'eps', eyebrow: { en: 'POINTWISE BOUND', es: 'COTA PUNTUAL' }, value: f(nums.eps), unit, state: 'selected', anchor: { x: 0.3, y: 0.55 }, source },
      { id: 'tau', eyebrow: { en: 'INTEGRAL TOLERANCE', es: 'TOLERANCIA INTEGRAL' }, value: f(nums.tau), unit: { en: `${unit} per region`, es: `${unit} por región` }, state: 'normal', anchor: { x: 0.6, y: 0.78 }, source },
    ],
    describe: [
      { id: 'bits', eyebrow: { en: 'BITS PER VALUE', es: 'BITS POR VALOR' }, value: f(nums.bitsPerValue), unit: { en: 'bits', es: 'bits' }, state: 'selected', anchor: { x: 0.25, y: 0.4 }, source },
      { id: 'stream', eyebrow: { en: `LARGEST STREAM: ${biggest?.name ?? ''}`.toUpperCase(), es: `FLUJO MAYOR: ${biggest?.name ?? ''}`.toUpperCase() }, value: f(biggest?.bitsPerValue ?? 0), unit: { en: 'bits per value', es: 'bits por valor' }, state: 'normal', anchor: { x: 0.6, y: 0.3 }, source },
      { id: 'values', eyebrow: { en: 'VALUES CODED', es: 'VALORES CODIFICADOS' }, value: formatNumber(nums.nValues, lang, { decimals: 0 }), unit: { en: 'values', es: 'valores' }, state: 'normal', anchor: { x: 0.75, y: 0.7 }, source: { en: `Case manifest, ${m.case_id}`, es: `Manifiesto del caso, ${m.case_id}` } },
    ],
    recover: [
      { id: 'err', eyebrow: { en: 'LARGEST ERROR OVER EPS', es: 'ERROR MÁXIMO SOBRE EPS' }, value: f(nums.maxErrOverEps), unit: { en: 'at most 1 holds the bound', es: 'a lo más 1 cumple la cota' }, state: nums.maxErrOverEps <= 1 ? 'selected' : 'warning', anchor: { x: 0.3, y: 0.35 }, source },
      { id: 'bound', eyebrow: { en: 'POINTWISE BOUND', es: 'COTA PUNTUAL' }, value: f(nums.eps), unit, state: 'normal', anchor: { x: 0.5, y: 0.2 }, source },
      { id: 'int', eyebrow: { en: 'REGION INTEGRAL OVER TAU', es: 'INTEGRAL DE REGIÓN SOBRE TAU' }, value: f(nums.integralErrOverTau), unit: { en: 'at most 1 holds every integral', es: 'a lo más 1 cumple cada integral' }, state: nums.integralErrOverTau <= 1 ? 'normal' : 'warning', anchor: { x: 0.65, y: 0.6 }, source },
    ],
    certify: [
      { id: 'regions', eyebrow: { en: 'REGIONS CERTIFIED', es: 'REGIONES CERTIFICADAS' }, value: formatNumber(nums.nRegions - nums.nOutOfReach, lang, { decimals: 0 }), unit: { en: `of ${nums.nRegions}`, es: `de ${nums.nRegions}` }, state: 'selected', anchor: { x: 0.3, y: 0.5 }, source },
      { id: 'reach', eyebrow: { en: 'REGIONS OUT OF REACH', es: 'REGIONES FUERA DE ALCANCE' }, value: formatNumber(nums.nOutOfReach, lang, { decimals: 0 }), unit: { en: 'regions', es: 'regiones' }, state: nums.nOutOfReach ? 'warning' : 'normal', anchor: { x: 0.7, y: 0.4 }, source },
      { id: 'largest', eyebrow: { en: 'LARGEST REGION INTEGRAL', es: 'MAYOR INTEGRAL DE REGIÓN' }, value: f(nums.largestIntegral), unit: { en: `${unit} times weight`, es: `${unit} por peso` }, state: 'normal', anchor: { x: 0.5, y: 0.8 }, source },
    ],
    decide: [
      { id: 'rec', eyebrow: { en: 'CHEAPEST METHOD THAT KEEPS THE INTEGRALS', es: 'MÉTODO MÁS BARATO QUE CUMPLE LAS INTEGRALES' }, value: nums.recommended ? pick(nums.recommended.name, lang) : '-', unit: nums.recommended ? { en: `${f(nums.recommended.bpv)} bits per value`, es: `${f(nums.recommended.bpv)} bits por valor` } : { en: 'none measured', es: 'ninguno medido' }, state: 'selected', anchor: { x: 0.3, y: 0.4 }, source: matrixSource },
      { id: 'bits', eyebrow: { en: 'THE CERTIFIED STREAM', es: 'EL FLUJO CERTIFICADO' }, value: f(nums.bitsPerValue), unit: { en: 'bits per value', es: 'bits por valor' }, state: 'normal', anchor: { x: 0.5, y: 0.2 }, source },
      { id: 'meet', eyebrow: { en: 'METHODS THAT MEET IT', es: 'MÉTODOS QUE LO CUMPLEN' }, value: formatNumber(nums.nMeeting, lang, { decimals: 0 }), unit: { en: `of ${nums.nMethods} measured`, es: `de ${nums.nMethods} medidos` }, state: 'normal', anchor: { x: 0.7, y: 0.65 }, source: matrixSource },
    ],
  };
  const stage: Record<StoryStepId, ReactNode> = {
    measure: <FieldView />,
    describe: <PatchView />,
    recover: <PrefixView />,
    certify: <ProjectionView />,
    decide: <DecisionView />,
  };
  const text: Record<StoryStepId, { verb: { en: string; es: string }; headline: { en: string; es: string }; summary: { en: string; es: string }; body: ReactNode }> = {
    measure: {
      verb: { en: 'Measure the field', es: 'Medir el campo' },
      headline: { en: `${formatNumber(nums.nValues, 'en', { decimals: 0 })} values, each held within ${f(nums.eps)} ${unit}`, es: `${formatNumber(nums.nValues, 'es', { decimals: 0 })} valores, cada uno dentro de ${f(nums.eps)} ${unit}` },
      summary: { en: 'The field and the two promises made about it: a pointwise bound and a tolerance on every region integral.', es: 'El campo y las dos promesas sobre él: una cota puntual y una tolerancia en cada integral de región.' },
      body: <p>{t('Values run from', 'Los valores van de')} <strong>{f(nums.range[0])}</strong> {t('to', 'a')} <strong>{f(nums.range[1])} {unit}</strong>. {t('The integral of the', 'La integral de la')} {m.variable.name} {t('over the largest region is', 'sobre la mayor región es')} <strong>{f(nums.largestIntegral)}</strong>.</p>,
    },
    describe: {
      verb: { en: 'Describe it in bits', es: 'Describirlo en bits' },
      headline: { en: `${f(nums.bitsPerValue)} bits per value`, es: `${f(nums.bitsPerValue)} bits por valor` },
      summary: { en: 'The stream the decoder reads, split by what each part carries.', es: 'El flujo que lee el decodificador, repartido según lo que lleva cada parte.' },
      body: <p>{nums.streams.map((s) => `${s.name}: ${f(s.bitsPerValue)}`).join('; ')} {t('bits per value.', 'bits por valor.')}</p>,
    },
    recover: {
      verb: { en: 'Recover it', es: 'Recuperarlo' },
      headline: { en: `Largest error is ${f(nums.maxErrOverEps)} of the bound`, es: `El error máximo es ${f(nums.maxErrOverEps)} de la cota` },
      summary: { en: 'The browser re-runs the recovery and measures its own result against the original.', es: 'El navegador repite la recuperación y mide su propio resultado contra el original.' },
      body: <p>{nums.replayed ? t('The committed recovery is shown (no recovery fixture for this bound).', 'Se muestra la recuperación guardada (esta cota no tiene fixture de recuperación).') : t('Recomputed in this page from the decoded values and their boxes.', 'Recalculado en esta página desde los valores decodificados y sus cajas.')} {t('Largest error over eps:', 'Error máximo sobre eps:')} <strong>{f(nums.maxErrOverEps)}</strong>.</p>,
    },
    certify: {
      verb: { en: 'Certify the integrals', es: 'Certificar las integrales' },
      headline: { en: `Largest region integral error is ${f(nums.integralErrOverTau)} of its tolerance`, es: `El mayor error integral de región es ${f(nums.integralErrOverTau)} de su tolerancia` },
      summary: { en: 'One multiplier per region moves every value inside its box until the integral is right.', es: 'Un multiplicador por región mueve cada valor dentro de su caja hasta que la integral sea la correcta.' },
      body: <p>{formatNumber(nums.nOutOfReach, lang, { decimals: 0 })} {t('of', 'de')} {formatNumber(nums.nRegions, lang, { decimals: 0 })} {t('regions are out of reach at this box.', 'regiones quedan fuera de alcance con esta caja.')}</p>,
    },
    decide: {
      verb: { en: 'Decide', es: 'Decidir' },
      headline: nums.recommended ? { en: `${pick(nums.recommended.name, 'en')} keeps the integrals at ${f(nums.recommended.bpv)} bits per value`, es: `${pick(nums.recommended.name, 'es')} cumple las integrales con ${f(nums.recommended.bpv)} bits por valor` } : { en: 'No measured method keeps the integrals here', es: 'Ningún método medido cumple las integrales aquí' },
      summary: { en: 'Every method measured on the same fields, with its interval.', es: 'Cada método medido sobre los mismos campos, con su intervalo.' },
      body: <p>{formatNumber(nums.nMeeting, lang, { decimals: 0 })} {t('of', 'de')} {formatNumber(nums.nMethods, lang, { decimals: 0 })} {t('methods meet the bound and the integrals at', 'métodos cumplen la cota y las integrales a')} {tag}.</p>,
    },
  };
  const chips = storyRegions(ready);
  const chipLabel = (c: { region: number; n: number }) => `${t('Region', 'Región')} ${c.region} (${formatNumber(c.n, lang, { decimals: 0 })})`;
  const params = new URLSearchParams({ case: m.case_id, bound: tag });
  if (safeFrom) params.set('from', safeFrom);
  const steps: StoryStep[] = STORY_STEPS.map((id, i) => ({
    id,
    number: i + 1,
    verb: text[id].verb,
    headline: text[id].headline,
    summary: text[id].summary,
    href: `/story/${id}?${params.toString()}`,
    accent: (i + 1) as 1 | 2 | 3 | 4 | 5,
    stage: <StoryStage items={definitions[id]} onBand={setStageBand}><div className="template-story-card"><CaseContext.Provider value={state}>{stage[id]}</CaseContext.Provider></div><div className="template-story-chips" role="group" aria-label={t('Regions on the scene', 'Regiones en la escena')}>{chips.map((c) => <RegionChip key={c.id} id={c.id} side="scene" label={chipLabel(c)} />)}</div></StoryStage>,
    panel: (
      <section className="template-story-evidence">
        <h2>{pick(text[id].verb, lang)}</h2>
        {text[id].body}
        <div className="template-story-chips" role="group" aria-label={t('Select a region', 'Elegir una región')}>{chips.map((c) => <RegionChip key={c.id} id={c.id} side="panel" label={chipLabel(c)} />)}</div>
        <label className="template-story-scrub"><span {...cursor.markerProps}>{t('Scrub the iteration and the level', 'Recorrer la iteración y el nivel')} {Math.round(cursor.cursor ?? 0)}</span><input type="range" min={0} max={BISECTION_STEPS} step={1} {...cursor.inputProps} aria-label={t('Scrub the bisection iteration and the prefix level', 'Recorrer la iteración de la bisección y el nivel del prefijo')} /></label>
        <p><strong>{pick(m.title, lang)}</strong> · {m.case_id} · {tag}</p>
        <span className="badge" data-provenance={m.real_or_synthetic}>{m.real_or_synthetic === 'real' ? t('Real data', 'Datos reales') : t('Synthetic data', 'Datos sintéticos')}</span>
      </section>
    ),
  }));
  return <StoryFrame className="template-story" steps={steps} activeId={STORY_STEPS.includes(step as StoryStepId) ? step : 'measure'} mobileStageMinHeight={storyStageFloor(stageBand)} onStepChange={(next) => navigate(`/story/${next}?${params.toString()}`)} onExit={() => navigate(safeFrom ?? exit)} />;
}
