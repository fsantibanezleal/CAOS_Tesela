// The App route (ADR-0016 s9, ADR-0071): one CaseWorkbench on the ten cases of the matrix. The rail holds the case picker (a
// metrics-only case is marked and states why), the bounds as variants, the tolerance on the region integrals, the prefix the
// reader is on and the live values; the instrument holds the question groups: describe (the field and a patch of it), recover
// (error against bits and the field at the prefix), certify (the offset that holds a region's integral), compare (every method
// on the rate-distortion plane), decide (which method to use) and the case's write-up. The live lane is the browser's own
// recovery (engine/offsets.ts) re-run at the rail's tolerance; the replay lane is the matrix and the committed bundle.
// Focus mode is on (`focus`): the open group opens in the full viewport with ?focus=1 beside ?case= and ?view=. The URL also
// holds the bound (?bound=), the tolerance (?tol=) and the patch (?patch=l12 or r3), so any state can be shared and reloaded.
import { CaseWorkbench, ChipGroup, Knob, Readout, formatNumber, pick, replaceQueryParam, useShellLang, useWorkbenchState, type CaseDef, type WorkbenchGroup } from '@fasl-work/caos-app-shell';
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { isMetricsOnly, loadIndex, useArtifact } from '../api/artifacts';
import { CaseContext, PUBLISHED_SHARE, TOLERANCE_SHARES, defaultSelection, metricsNote, parseTolerance, useCase, useCaseData, useLive, type CaseState } from './case-state';
import { ContextView } from './ContextView';
import { DecisionView } from './DecisionView';
import { FieldView } from './FieldView';
import { availability, formatSelection, parseSelection, type Selection } from './logic';
import { PatchView } from './PatchView';
import { PrefixUnavailable, PrefixView } from './PrefixView';
import { OffsetView } from './OffsetView';
import { RateDistortionView } from './RateDistortionView';
import { ViewsRow } from '@fasl-work/caos-app-shell';
import './workbench.css';

const param = (name: string): string | null => (typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get(name));

function LiveValues() {
  const c = useCase();
  const stateKey = useWorkbenchState()?.stateKey;
  const ready = c.data.state === 'ready' && c.live ? { data: c.data.data, live: c.live } : null;
  const bits = ready ? ready.data.doc.description.streams.reduce((s, x) => s + x.bits, 0) / ready.data.doc.domain.n_values : null;
  return (
    <Readout
      title={{ en: 'Live values', es: 'Valores en vivo' }}
      lane={ready?.live.replayed ? 'replay' : 'live'}
      provenance="real"
      dataKey={stateKey}
      items={[
        { label: { en: 'Error over eps', es: 'Error sobre eps' }, value: ready ? ready.live.check.maxErrOverEps : null, unitless: true, format: { digits: 4 }, good: 1, bad: 1, better: 'lower' },
        { label: { en: 'Integral error over tau', es: 'Error de integral sobre tau' }, value: ready ? ready.live.check.integralErrOverTau : null, unitless: true, format: { digits: 4 }, good: 1, bad: 1, better: 'lower' },
        { label: { en: 'Bits per value of the published description', es: 'Bits por valor de la descripción publicada' }, value: bits, unit: { en: 'bits', es: 'bits' }, format: { digits: 4 } },
        { label: { en: 'Number of offsets K', es: 'Número de desplazamientos K' }, value: ready ? ready.live.k : null, unitless: true, format: { decimals: 0 } },
      ]}
    />
  );
}

/** What the live answer is at the tolerance of the rail: the engine's own at the published one, the browser's choice elsewhere. */
export function EngineNote() {
  const lang = useShellLang();
  const c = useCase();
  const live = c.data.state === 'ready' ? c.live : null;
  if (!live) return null;
  if (live.replayed) {
    return <p className="wb-note" data-engine="replay">{lang === 'es' ? 'Se muestra el campo versionado (reproducción): este paquete no permite repetir la recuperación.' : 'The committed field is shown (replay): this bundle cannot re-run the recovery.'}</p>;
  }
  if (live.engine !== null) {
    return (
      <p className="wb-note" data-engine={live.engine ? 'reproduced' : 'differs'} data-ms={Math.round(live.ms)} role="status">
        {live.engine
          ? lang === 'es' ? 'A la tolerancia publicada el navegador reprodujo la respuesta del motor: diferencia 0.' : 'At the published tolerance the browser reproduced the engine’s answer: difference 0.'
          : lang === 'es' ? 'El navegador NO reprodujo la respuesta del motor.' : 'The browser did NOT reproduce the engine’s answer.'}
      </p>
    );
  }
  return (
    <p className="wb-note" data-engine="browser-choice" data-ms={Math.round(live.ms)}>
      {lang === 'es'
        ? 'La elección de desplazamientos del navegador no es la más barata, así que no tiene cifra de bits; los bits salen del barrido de tolerancias y de la matriz.'
        : 'The browser’s choice of offsets is not the cheapest one, so no bit figure belongs to it; bits come from the tolerance sweep and the matrix.'}
    </p>
  );
}

/** The five tolerances, the published one marked. */
export function toleranceOptions(disabled = false) {
  return TOLERANCE_SHARES.map((s) => ({
    id: String(s),
    label: { en: `${formatNumber(s, 'en', { digits: 3 })}${s === PUBLISHED_SHARE ? ' (published)' : ''}`, es: `${formatNumber(s, 'es', { digits: 3 })}${s === PUBLISHED_SHARE ? ' (publicada)' : ''}` },
    disabled,
  }));
}

/** The tolerance of the region integrals among the five shares, the published one marked. */
export function ToleranceControl({ value, onChange, disabled }: { value: number; onChange: (share: number) => void; disabled: boolean }) {
  return (
    <ChipGroup
      id="tolerance"
      label={{ en: 'Tolerance on each region integral, share of eps times the region’s weight', es: 'Tolerancia en cada integral de región, fracción de eps por el peso de la región' }}
      options={toleranceOptions(disabled)}
      value={String(value)}
      onChange={(id) => onChange(parseTolerance(id))}
    />
  );
}

/** Views one above the other, each taking its weight of the height. */
function Stack({ weights, children }: { weights: number[]; children: ReactNode[] }) {
  return (
    <div className="wb-stack">
      {children.map((child, i) => (
        <div key={i} className="wb-stack-cell" style={{ flex: `${weights[i] ?? 1} 1 0` }}>{child}</div>
      ))}
    </div>
  );
}

/** The state the rail and the views share; the CaseWorkbench below it holds the layout. */
export function Workbench() {
  const lang = useShellLang();
  const index = useArtifact((s) => loadIndex(s), []);
  const [caseId, setCaseId] = useState<string | null>(() => param('case'));
  const [tagState, setTag] = useState<string | null>(() => param('bound'));
  const selected = caseId ?? (index.state === 'ready' ? index.data.default_case : null);
  const [selState, setSelState] = useState<Selection | null>(() => parseSelection(param('patch')));
  const [share, setShare] = useState(() => parseTolerance(param('tol')));
  const [prefix, setPrefix] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [group, setGroup] = useState<string>(() => param('view') ?? 'describe');

  const { manifest, data, matrix } = useCaseData({ caseId: selected, tag: tagState });
  const m = manifest.state === 'ready' && manifest.data.case_id === selected ? manifest.data : null;
  const tag = m ? (tagState && m.bounds.some((b) => b.tag === tagState) ? tagState : m.default_bound) : null;
  const ready = data.state === 'ready' && m && data.data.manifest.case_id === selected && data.data.tag === tag ? data.data : null;
  const live = useLive(ready, share);
  const metrics = m ? isMetricsOnly(m) : false;

  // a metrics-only case has no field: the one group that works from the matrix alone opens
  useEffect(() => {
    if (metrics && group !== 'compare' && group !== 'decide' && group !== 'context') {
      setGroup('compare');
      replaceQueryParam('view', 'compare');
    }
  }, [metrics, group]);

  const selection = useMemo(() => (ready ? defaultSelection(ready, selState ? formatSelection(selState) : param('patch')) : null), [ready, selState]);
  const select = useCallback((sel: Selection | null) => {
    setSelState(sel);
    if (sel) replaceQueryParam('patch', formatSelection(sel));
  }, []);
  const pickCase = useCallback((id: string) => {
    setCaseId(id);
    setTag(null);
    setSelState(null);
    setPrefix(0);
    setPlaying(false);
    replaceQueryParam('case', id);
  }, []);
  const pickShare = (next: number) => {
    setShare(next);
    replaceQueryParam('tol', String(next));
  };
  const pickBound = (id: string) => {
    setTag(id);
    setPlaying(false);
    replaceQueryParam('bound', id);
  };

  const state: CaseState = { caseId: selected ?? '', tag: tag ?? '', manifest, data, matrix, share, prefix, setPrefix, playing, setPlaying, selection, select, live, selectCase: pickCase };

  const publishOf = new Map(matrix.state === 'ready' ? matrix.data.cases.map((c) => [c.case_id, c.publish]) : []);
  const metricsTag = lang === 'es' ? ' (solo métricas)' : ' (metrics only)';
  const cases: CaseDef[] =
    index.state === 'ready'
      ? index.data.cases.map((c) => ({ id: c.case_id, name: c.title[lang] + (publishOf.get(c.case_id) === 'metrics-only' ? metricsTag : ''), category: c.category[lang] }))
      : [];
  const note = metricsNote(m);
  const Q = ready ? ready.doc.prefixes.length : 0;
  const rail = metrics ? (
    <>{note && <p className="wb-note" data-flag="metrics-only" role="status">{pick(note, lang)}</p>}</>
  ) : (
    <>
      <ToleranceControl value={live?.replayed ? PUBLISHED_SHARE : share} onChange={pickShare} disabled={!ready || !live || live.replayed} />
      <Knob
        id="prefix"
        label={{ en: 'Prefix', es: 'Prefijo' }}
        hint={{ en: 'How many levels of the stream have arrived; the field view shows the recovery from that prefix.', es: 'Cuántos niveles del flujo han llegado; la vista del campo muestra la recuperación desde ese prefijo.' }}
        value={Math.min(prefix, Math.max(Q - 1, 0))}
        min={0}
        max={Math.max(Q - 1, 1)}
        step={1}
        format={{ decimals: 0 }}
        disabled={Q < 2}
        onChange={(v) => {
          setPlaying(false);
          setPrefix(v);
        }}
      />
      <LiveValues />
      <EngineNote />
    </>
  );
  const bounds = m?.bounds ?? [];
  // the field of a wide grid sits above the prefix chart, a squarer one beside it; with no prefix to chart the field keeps the whole card and says why
  const shape = ready?.doc.domain.shape ?? null;
  const wide = shape !== null && shape.length === 2 && shape[1] / shape[0] >= 2;
  const prefixOk = ready ? availability('prefixes', ready).ok : true;
  const prefixNote = ready && !prefixOk ? <PrefixUnavailable missing={availability('prefixes', ready).missing} /> : undefined;
  const recoverContent = prefixNote && wide ? (
    <FieldView compact followPrefix extra={prefixNote} />
  ) : prefixNote ? (
    <ViewsRow shares={[1, 1]}><FieldView compact followPrefix extra={prefixNote} /><PatchView /></ViewsRow>
  ) : wide ? (
    <Stack weights={[3, 2]}><FieldView compact followPrefix /><PrefixView /></Stack>
  ) : (
    <ViewsRow shares={[1, 1]}><PrefixView /><FieldView compact followPrefix /></ViewsRow>
  );
  const allGroups: WorkbenchGroup[] = [
    { id: 'describe', label: { en: 'Describe', es: 'Describir' }, lane: 'live', provenance: 'real', content: <ViewsRow shares={[3, 2]}><FieldView /><PatchView /></ViewsRow> },
    { id: 'recover', label: { en: 'Recover', es: 'Recuperar' }, lane: 'live', provenance: 'real', content: recoverContent },
    { id: 'certify', label: { en: 'Certify', es: 'Certificar' }, lane: 'live', provenance: 'real', content: <OffsetView /> },
    { id: 'decide', label: { en: 'Decide', es: 'Decidir' }, lane: 'replay', provenance: 'real', content: <DecisionView /> },
  ];
  // a metrics-only case has no field: only the group that works from the matrix alone is offered
  const groups = allGroups.filter((g) => !metrics || g.id === 'decide');
  return (
    <CaseContext.Provider value={state}>
      <CaseWorkbench
        caseId={selected ?? ''}
        source={m?.real_or_synthetic}
        cases={{ cases, selectedId: selected ?? '', onSelect: pickCase, layout: 'select', deepLink: true }}
        controls={{ tol: share, prefix: Math.min(prefix, Math.max(Q - 1, 0)), patch: selection ? formatSelection(selection) : null }}
        variants={{
          variants: bounds.map((b) => ({ id: b.tag, label: { en: `Bound ${formatNumber(b.bound_rel * 100, 'en', { digits: 3 })} % of the range`, es: `Cota ${formatNumber(b.bound_rel * 100, 'es', { digits: 3 })} % del rango` }, note: { en: `eps ${formatNumber(b.eps, 'en', { digits: 4 })} ${m?.variable.unit ?? ''}; a tighter bound costs more bits per value.`, es: `eps ${formatNumber(b.eps, 'es', { digits: 4 })} ${m?.variable.unit ?? ''}; una cota más estricta cuesta más bits por valor.` }, lane: 'replay' as const })),
          activeId: tag ?? '',
          onSelect: pickBound,
          title: { en: 'Pointwise bound', es: 'Cota puntual' },
          layout: 'select' as const,
        }}
        rail={rail}
        railWidth={200}
        focus
        group={group}
        onGroupChange={(id) => {
          setGroup(id);
          replaceQueryParam('view', id);
        }}
        groups={groups}
        compare={{ label: { en: 'Compare methods', es: 'Comparar métodos' }, lane: 'replay', provenance: 'real', content: <RateDistortionView /> }}
        context={{ content: <ContextView /> }}
      />
    </CaseContext.Provider>
  );
}
