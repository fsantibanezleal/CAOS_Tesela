// What the write-ups of the cases have in common: number formatting, the bound list, the licence and split paragraphs read from
// the manifest, the table of the three bounds (read from the method matrix, with the manifest's own headline numbers and the
// readiness reason when the matrix is absent), and the reading section with the views that apply to the case.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { useContext, type ReactNode } from 'react';
import { CaseContext } from '../../workbench/case-state';
import { limitText } from '../../lib/limit-text';
import type { CaseManifest, MatrixCell } from '../../lib/contract.types';
import type { CaseSection, Lang } from './types';

export const n = (v: number, lang: Lang, digits = 4) => formatNumber(v, lang, { digits });
export const count = (v: number, lang: Lang) => v.toLocaleString(lang);
export const L = (lang: Lang, en: ReactNode, es: ReactNode): ReactNode => (lang === 'es' ? es : en);

export const bounds = (m: CaseManifest, lang: Lang) => m.bounds.map((b) => `${b.tag} (eps ${n(b.eps, lang)} ${m.variable.unit})`).join(', ');
export const isMetricsOnly = (m: CaseManifest) => m.publish?.mode === 'metrics';
export const shapeText = (m: CaseManifest, lang: Lang) => (m.domain.shape ? m.domain.shape.join(lang === 'es' ? ' por ' : ' by ') : '');

const POLICY: Record<string, { en: string; es: string }> = {
  contiguous: { en: 'contiguous blocks in file order', es: 'bloques contiguos en el orden del archivo' },
  interleaved: { en: 'whole flows taken at fixed positions within each kind of run', es: 'flujos completos tomados en posiciones fijas dentro de cada tipo de corrida' },
  temporal: { en: 'by time', es: 'por tiempo' },
  official: { en: 'the dataset\u2019s official split', es: 'la partición oficial del conjunto' },
  spatial: { en: 'by region of space', es: 'por región del espacio' },
};

/** The split of the case as its manifest states it: the policy, the three counts and the evaluation selection. */
export function SplitSentence({ m, lang }: { m: CaseManifest; lang: Lang }) {
  const p = POLICY[m.split.policy] ?? { en: m.split.policy, es: m.split.policy };
  return (
    <>
      {lang === 'es'
        ? `La partición es ${p.es}: ${count(m.split.train, lang)} muestras de entrenamiento, ${count(m.split.val, lang)} de validación y ${count(m.split.test, lang)} de prueba; las ${count(m.split.evaluate, lang)} de evaluación salen del lado de prueba y son los campos sobre los que se miden las medianas de la matriz. Ningún campo de prueba se usa para ajustar nada.`
        : `The split is ${p.en}: ${count(m.split.train, lang)} training, ${count(m.split.val, lang)} validation and ${count(m.split.test, lang)} test samples; the ${count(m.split.evaluate, lang)} evaluation fields come from the test side and are the fields over which the medians of the matrix are measured. No test field is used to tune anything.`}
    </>
  );
}

/** The licence of the source as the manifest states it, and what the build publishes under it. */
export function LicenceParagraph({ m, lang, extra }: { m: CaseManifest; lang: Lang; extra?: { en: ReactNode; es: ReactNode } }) {
  const id = m.source.licence_id;
  const published = !isMetricsOnly(m);
  return (
    <p>
      {lang === 'es' ? 'Licencia del conjunto según su manifiesto de fuente: ' : 'Licence of the dataset as its source manifest states it: '}
      <strong translate="no">{id}</strong>
      {m.source.licence_url ? <> (<a href={m.source.licence_url} target="_blank" rel="noreferrer" translate="no">{m.source.licence_url}</a>)</> : null}.{' '}
      {lang === 'es' ? 'Atribución: ' : 'Attribution: '}
      <span translate="no">{m.source.attribution}</span>{' '}
      {published
        ? lang === 'es'
          ? 'Esta versión publica el paquete del caso (campos y recuperaciones) con esa atribución.'
          : 'This build publishes the case bundle (fields and recoveries) with that attribution.'
        : lang === 'es'
          ? 'Esta versión publica solo las métricas medidas del caso, nunca un campo ni una recuperación.'
          : 'This build publishes the measured metrics of the case only, never a field or a recovery.'}{' '}
      {m.source.share_alike
        ? lang === 'es'
          ? 'La licencia obliga a compartir igual: toda adaptación de la base de datos que se use públicamente sigue bajo la misma licencia.'
          : 'The licence is share-alike: any adaptation of the database that is used publicly stays under the same licence.'
        : null}{' '}
      {extra ? L(lang, extra.en, extra.es) : null}
    </p>
  );
}

/** Said on the cases whose reader builds the grid with unit spacing: the integrals are sums over cells in index units. */
export function UnitSpacingNote({ lang, what }: { lang: Lang; what: { en: string; es: string } }) {
  return (
    <p data-note="index-units">
      {lang === 'es'
        ? `La lectura de este caso construye la malla regular con espaciado unitario: una integral de región es la suma de los valores de sus celdas, en unidades de índice, y no una magnitud física (${what.es}). Las razones que mide el benchmark, bits por valor, error sobre la cota y error de integral sobre su tolerancia, no cambian, porque la cota y la tolerancia se calculan sobre la misma malla.`
        : `The reader of this case builds the grid with unit spacing: a region integral is the sum of the values of its cells, in index units, and not a physical quantity (${what.en}). The ratios the benchmark measures, bits per value, error over the bound and integral error over its tolerance, are unaffected, because the bound and the tolerance are computed on the same grid.`}
    </p>
  );
}

// ------------------------------------------------------------------------------------------------ the three bounds

function certifiedCell(cells: MatrixCell[], caseId: string, tag: string): MatrixCell | undefined {
  return cells.find((c) => c.case_id === caseId && c.method_id === 'certified' && c.bound === tag);
}

/** The table of the three bounds: eps and tau from the manifest, the measured numbers of the certified recovery from the method
 * matrix; with the matrix not loaded, the manifest's headline numbers at its default bound, and the reason in place of the rest. */
export function VariantsTable({ m, lang }: { m: CaseManifest; lang: Lang }) {
  const ctx = useContext(CaseContext);
  const matrix = ctx?.matrix;
  const ready = matrix?.state === 'ready' ? matrix.data : null;
  const head = lang === 'es'
    ? ['Cota', 'eps', 'tau', 'Bits por valor', 'Error máximo / eps', 'Error de integral / tau']
    : ['Bound', 'eps', 'tau', 'Bits per value', 'Largest error / eps', 'Integral error / tau'];
  let reason: string | null = null;
  if (!ready) {
    if (!matrix) reason = lang === 'es' ? 'La matriz de métodos no está cargada en este contexto.' : 'The method matrix is not loaded in this context.';
    else if (matrix.state === 'loading') reason = lang === 'es' ? 'Cargando la matriz de métodos.' : 'Loading the method matrix.';
    else if (matrix.state === 'unavailable') reason = matrix.reason[lang];
    else if (matrix.state === 'error') reason = matrix.error;
  }
  return (
    <>
      <table className="wb-variants" data-table="variants" data-state={ready ? 'ready' : 'unavailable'}>
        <thead>
          <tr>{head.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {m.bounds.map((b) => {
            const c = ready ? certifiedCell(ready.cells, m.case_id, b.tag) : undefined;
            const measured = c && c.status === 'measured' && c.bpv != null && c.max_err_over_eps != null && c.integral_err_over_tau != null ? c : null;
            const fallback = !ready && b.tag === m.default_bound ? m.metrics : null;
            return (
              <tr key={b.tag} data-bound={b.tag}>
                <td>{b.tag} ({n(b.bound_rel * 100, lang, 3)} %)</td>
                <td>{n(b.eps, lang)} {m.variable.unit}</td>
                <td>{n(b.tau, lang)}</td>
                <td>{measured ? n(measured.bpv!.median, lang) : fallback && 'certified_bpv' in fallback ? n(fallback.certified_bpv, lang) : '-'}</td>
                <td>{measured ? limitText(measured.max_err_over_eps!, lang) : fallback && 'certified_max_err_over_eps' in fallback ? limitText(fallback.certified_max_err_over_eps, lang) : '-'}</td>
                <td>{measured ? limitText(measured.integral_err_over_tau!, lang) : fallback && 'certified_integral_err_over_tau' in fallback ? limitText(fallback.certified_integral_err_over_tau, lang) : '-'}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {reason ? (
        <p className="caos-pending" data-state="unavailable">
          {lang === 'es' ? 'Los números medidos de las otras cotas no están disponibles: ' : 'The measured numbers of the other bounds are not available: '}
          {reason}
        </p>
      ) : (
        <p className="wb-note">
          {lang === 'es'
            ? 'Medianas de la recuperación certificada sobre los campos de evaluación del caso, leídas de la matriz de métodos; una celda sin medición muestra un guion.'
            : 'Medians of the certified recovery over the evaluation fields of the case, read from the method matrix; a cell with no measurement shows a dash.'}
        </p>
      )}
    </>
  );
}

/** Section 5: the three bounds, their table, and what changes across them on this field. */
export function variantsSection(extra: { en: ReactNode; es: ReactNode }): CaseSection {
  return {
    id: 'variants',
    title: { en: 'What each variant shows', es: 'Qué muestra cada variante' },
    body: (m, lang) => (
      <>
        <p>
          {lang === 'es'
            ? `Las variantes son las tres cotas del caso, cada una una fracción del rango de valores: ${bounds(m, lang)}. La tolerancia tau de cada región sale de la cota y del peso de la región más pesada. Una cota más estricta cuesta más bits por valor; la cota y la tolerancia se cumplen en cada una.`
            : `The variants are the three bounds of the case, each a fraction of the value range: ${bounds(m, lang)}. The tolerance tau of a region comes from the bound and from the weight of the heaviest region. A tighter bound costs more bits per value; the bound and the tolerance hold at each.`}
        </p>
        <VariantsTable m={m} lang={lang} />
        {L(lang, extra.en, extra.es)}
      </>
    ),
  };
}

// ------------------------------------------------------------------------------------------------------- the views

/** Section 6: which views apply to the case, what to look at first on this field. No references block: the Context tab ends with the source line, and the gate (ADR-0017 s4) wants such a block last. */
export function readingSection(first: { en: ReactNode; es: ReactNode }): CaseSection {
  return {
    id: 'reading',
    title: { en: 'How to read and use the views', es: 'Cómo leer y usar las vistas' },
    body: (m, lang) => (
      <>
        {isMetricsOnly(m) ? (
          <>
            <p data-views="metrics-only">
              {lang === 'es'
                ? 'Este caso publica solo métricas, así que no hay campo que dibujar: faltan los grupos Describir (el campo y el parche en capas), Recuperar (el error por prefijo y el campo recuperado) y Certificar (los desplazamientos de una región), porque los tres leen el paquete del caso. Funcionan las que leen solo la matriz de métodos: Decidir (qué método usar) y Comparar métodos (tasa y distorsión), y esta página de contexto. '
                : 'This case publishes metrics only, so there is no field to draw: the groups Describe (the field and the patch in layers), Recover (the error by prefix and the recovered field) and Certify (the offsets of one region) are absent, because all three read the case bundle. The views that read the method matrix alone work: Decide (which method to use) and Compare methods (rate and distortion), and this context page. '}
              {m.publish?.reason ? m.publish.reason[lang] : null}
            </p>
          </>
        ) : (
          <p data-views="all">
            {lang === 'es'
              ? 'Aplican todas las vistas del banco de trabajo. Describir muestra el campo (el original, el recuperado o el error dividido por eps, con color de -1 a 1 que nunca debe salir de ese rango) y un parche en capas; Recuperar mide el error con cada nivel recibido; Certificar muestra el error de integral de cada desplazamiento de una región y cuál se tomó; Decidir elige el método más barato que cumple el requisito, y Comparar métodos pone todos los métodos en bits por valor y distorsión.'
              : 'All the views of the workbench apply. Describe shows the field (the original, the recovered one or the error divided by eps, with a colour from -1 to 1 that must never leave that range) and a patch in layers; Recover measures the error at each level received; Certify shows the integral error of every offset of a region and which one was taken; Decide picks the cheapest method that meets the requirement, and Compare methods puts every method in bits per value and distortion.'}
          </p>
        )}
        <p data-section-part="first-look">{L(lang, first.en, first.es)}</p>
        <p>
          {lang === 'es'
            ? 'Para usar el método sobre un campo propio, el contrato del paquete del caso describe lo que hay que escribir, y la página de implementación detalla el flujo.'
            : 'To use the method on your own field, the contract of the case bundle describes what has to be written, and the implementation page details the flow.'}
        </p>
      </>
    ),
  };
}

export const SECTION_TITLES = {
  problem: { en: 'The problem', es: 'El problema' },
  variables: { en: 'Components and variables', es: 'Componentes y variables' },
  formalization: { en: 'Formalization', es: 'Formalización' },
  scope: { en: 'Scope and assumptions', es: 'Alcance y supuestos' },
} as const;
