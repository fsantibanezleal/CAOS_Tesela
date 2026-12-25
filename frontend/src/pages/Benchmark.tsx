// What every method measured, read at render time from the committed method matrix: the median bits per value of each method on
// each case at the chosen bound with the guarantees held, the criteria with their measured sentences and verdicts exactly as the
// matrix states them, the rate against the bound, and the provenance of every case. The page renders whatever rows, cases and
// criteria the matrix carries, so it is the same before and after the full bake; a cell that is not applicable or not measured
// shows its reason, and a criterion that is not met is shown as not met.
import { Callout, ChipGroup, DocPage, DocSection, formatNumber } from '@fasl-work/caos-app-shell';
import { useState } from 'react';
import { loadTolerance, useArtifact, type Loaded } from '../api/artifacts';
import { P, useT } from '../content/bi';
import type { CaseManifest, MethodMatrix, ToleranceSweep } from '../lib/contract.types';
import { ReadinessNote } from '../readiness/ReadinessNote';
import { CasesTable, ComparisonsTable, CriteriaTable, MethodsByCases, Pending, RateCard, ToleranceCard, useMatrixData } from './matrix';

const NOTE = { en: 'Reads the committed matrix of this build.', es: 'Lee la matriz versionada de esta versión.' };

export function Benchmark() {
  const { matrix, manifests, index } = useMatrixData();
  const tolerance = useArtifact((s) => loadTolerance(s), []);
  return <BenchmarkPage matrix={matrix} manifests={manifests} tolerance={tolerance} defaultCase={index.state === 'ready' ? index.data.default_case : undefined} />;
}

/** The page on loaded artifacts: the tests render it on a fixture matrix, the route on the committed one. */
export function BenchmarkPage({ matrix, manifests, tolerance = { state: 'loading' }, defaultCase }: { matrix: Loaded<MethodMatrix>; manifests: Loaded<CaseManifest[]>; tolerance?: Loaded<ToleranceSweep>; defaultCase?: string }) {
  const t = useT();
  const [chosen, setChosen] = useState<string | null>(null);
  const m = matrix.state === 'ready' ? matrix.data : null;
  const bound = m ? (m.bounds.find((b) => b.tag === chosen) ?? m.bounds[Math.min(1, m.bounds.length - 1)])?.tag ?? '' : '';
  const mf = manifests.state === 'ready' ? manifests.data : null;
  const body = (render: (matrix: MethodMatrix) => React.ReactNode) => (m ? render(m) : <Pending state={matrix} />);

  return (
    <DocPage
      title={{ en: 'Benchmark', es: 'Benchmark' }}
      lede={t(
        'What every method of the build measured on the held-out fields of every case, read from the committed method matrix and never typed: the median bits per value of each method at each bound with the guarantees it held, the criteria of the proposed methods with their measured sentences and verdicts, the rate against the bound, and the source and licence of every case.',
        'Lo que midió cada método de la versión en los campos reservados de cada caso, leído de la matriz de métodos versionada y nunca escrito a mano: la mediana de bits por valor de cada método con cada cota y las garantías que cumplió, los criterios de los métodos propuestos con sus frases medidas y sus veredictos, la tasa contra la cota, y la fuente y la licencia de cada caso.',
      )}
    >
      <DocSection title={{ en: 'Choose the bound', es: 'Elegir la cota' }} area="live" noRefsReason={NOTE}>
        <P
          en="Every table below shows one bound at a time, as a share of the value range of the case: the same fields are coded at three bounds, and the tolerance on every region integral scales with the bound. The choice only selects which cells of the matrix are read; nothing is computed in the browser on this page, and every number is the committed one."
          es="Cada tabla de abajo muestra una cota a la vez, como fracción del rango de valores del caso: los mismos campos se codifican con tres cotas, y la tolerancia de cada integral de región escala con la cota. La elección solo selecciona qué celdas de la matriz se leen; en esta página no se calcula nada en el navegador, y cada número es el versionado."
        />
        {m ? (
          <ChipGroup
            id="benchmark-bound"
            label={{ en: 'Relative bound', es: 'Cota relativa' }}
            options={m.bounds.map((b) => ({ id: b.tag, label: { en: formatNumber(b.bound_rel, 'en', { digits: 3 }), es: formatNumber(b.bound_rel, 'es', { digits: 3 }) } }))}
            value={bound}
            onChange={setChosen}
          />
        ) : (
          <Pending state={matrix} />
        )}
        <ReadinessNote ids={['method-matrix']} />
      </DocSection>

      <DocSection title={{ en: 'Bits per value by method and case', es: 'Bits por valor por método y caso' }} area="results" noRefsReason={NOTE}>
        <P
          en="Each cell is the median over the held-out fields of the case of the bits per value of every stream of the description, side information included. The header is not counted: it holds the parameters of the codec and a few numbers of each field, among them its least and greatest value, and its size in bits per value is given apart beside the rate, over the values of the case (on meshes, those of the first held-out field). Under them are the largest error over the bound and the largest region-integral error over its tolerance, both as measured: a value at most one means the guarantee held on every field. The last column counts, over the cases measured, the cells where the bound held and the cells where every integral held."
          es="Cada celda es la mediana, sobre los campos reservados del caso, de los bits por valor de todos los flujos de la descripción, con la información lateral incluida. El encabezado no se cuenta: contiene los parámetros del códec y algunos números de cada campo, entre ellos su menor y su mayor valor, y su tamaño en bits por valor se da aparte junto a la tasa, sobre los valores del caso (en las mallas no estructuradas, los del primer campo reservado). Debajo están el mayor error sobre la cota y el mayor error de integral de región sobre su tolerancia, ambos tal como se midieron: un valor a lo más uno significa que la garantía se cumplió en todos los campos. La última columna cuenta, sobre los casos medidos, las celdas donde se cumplió la cota y las celdas donde se conservaron todas las integrales."
        />
        {body((x) => (bound ? <MethodsByCases matrix={x} bound={bound} manifests={mf} /> : <Pending state={matrix} />))}
      </DocSection>

      <DocSection title={{ en: 'Criteria and their verdicts', es: 'Criterios y sus veredictos' }} area="comparison" noRefsReason={NOTE}>
        <P
          en="The proposed methods are judged by criteria declared before the measurement. Each row below gives the criterion, the method it concerns, the sentence the pipeline measured and the verdict the matrix states, met or not met. A criterion for a platform that has not been measured is not met and says so. Beside it, the paired comparisons of bits at the chosen bound, collapsed over the cases: the median of the ratio of the first method to the second, and the number of cases in which the paired signed-rank test gives a p-value under one in a hundred."
          es="Los métodos propuestos se juzgan con criterios declarados antes de la medición. Cada fila de abajo da el criterio, el método al que se refiere, la frase que midió el pipeline y el veredicto que declara la matriz, cumplido o no cumplido. Un criterio sobre una plataforma que no se ha medido no se cumple y lo dice. Junto a él, las comparaciones pareadas de bits con la cota elegida, agregadas sobre los casos: la mediana de la razón del primer método al segundo, y el número de casos en que la prueba pareada de rangos con signo da un valor p menor que uno en cien."
        />
        {body((x) => (
          <>
            <CriteriaTable matrix={x} />
            {bound && <ComparisonsTable matrix={x} bound={bound} />}
          </>
        ))}
      </DocSection>

      <DocSection title={{ en: 'Rate against the bound', es: 'Tasa contra la cota' }} area="robustness" noRefsReason={NOTE}>
        <P
          en="How the rate of each method grows as the bound tightens, from the loosest bound on the left to the tightest on the right. Choose a case to read the median bits per value of every method measured on it, or all cases to read the median over the cases of the ratio of each method's rate to the Lorenzo predictor's on the same case and bound; no number mixes the absolute rates of different cases. A method with a single point is one marker with no line. The scale of both axes is logarithmic."
          es="Cómo crece la tasa de cada método al estrechar la cota, de la cota más holgada a la izquierda a la más estricta a la derecha. Elige un caso para leer la mediana de bits por valor de cada método medido en él, o todos los casos para leer la mediana sobre los casos de la razón entre la tasa de cada método y la del predictor de Lorenzo en el mismo caso y cota; ningún número mezcla las tasas absolutas de casos distintos. Un método con un solo punto es un marcador sin línea. La escala de ambos ejes es logarítmica."
        />
        {body((x) => <RateCard matrix={x} defaultCase={defaultCase} />)}
      </DocSection>

      <DocSection title={{ en: 'What a tighter integral costs', es: 'Lo que cuesta una integral más estricta' }} area="results" noRefsReason={NOTE}>
        <P
          en="The tolerance on every region integral is a share of what the pointwise bound allows over a full region. Every other table uses the share 0.01; here it moves from 0.3 to 0.003 at the bound of one thousandth of the range, on the two-dimensional cases, and each way of holding it pays in bits against the Lorenzo predictor, which holds no integral at all. A tolerance that a codec cannot hold is a gap with its reason."
          es="La tolerancia de cada integral de región es una fracción de lo que la cota puntual permite sobre una región completa. Todas las otras tablas usan la fracción 0,01; aquí va de 0,3 a 0,003 con la cota de una milésima del rango, en los casos de dos dimensiones, y cada manera de sostenerla paga en bits frente al predictor de Lorenzo, que no conserva ninguna integral. Una tolerancia que un códec no puede sostener es un hueco con su razón."
        />
        {tolerance.state === 'ready' ? <ToleranceCard sweep={tolerance.data} matrix={m} /> : <Pending state={tolerance} />}
        <ReadinessNote ids={['tolerance-sweep']} />
      </DocSection>

      <DocSection title={{ en: 'Where every case comes from', es: 'De dónde viene cada caso' }} area="provenance" noRefsReason={NOTE}>
        <P
          en="Each row is a case with its domain, the number of held-out fields behind its medians, its split, the source and the licence the source carries, and whether the site publishes its fields or only its metrics. A licence that asks for share-alike is marked. A case whose manifest is not available shows that, and the matrix columns stay."
          es="Cada fila es un caso con su dominio, el número de campos reservados detrás de sus medianas, su partición, la fuente y la licencia que esa fuente lleva, y si el sitio publica sus campos o solo sus métricas. Una licencia que pide compartir igual está marcada. Un caso cuyo manifiesto no está disponible lo muestra, y las columnas de la matriz se mantienen."
        />
        {body((x) => <CasesTable matrix={x} manifests={mf} />)}
        {manifests.state !== 'ready' && matrix.state === 'ready' && <Pending state={manifests} />}
      </DocSection>

      <DocSection title={{ en: 'What this benchmark does not show', es: 'Lo que este benchmark no muestra' }} area="caveat" noRefsReason={NOTE}>
        <Callout variant="honest" title={t('Limits of the comparison', 'Límites de la comparación')}>
          {t(
            'The numbers are medians over the held-out fields of each case, each with the bootstrap interval the matrix holds, which resamples independent runs (simulations, not single fields); a case with a single held-out field has no interval, and a case cut from one volume resamples its blocks and describes only that volume, and the cell says so in both. A criterion that is not met stays on the page as not met. A cell that is not applicable or not measured is never filled by another method or another model, and the matrix lists the reason. The guarantees are claimed for the decoder platforms that were measured, and a platform not yet measured is not claimed.',
            'Los números son medianas sobre los campos reservados de cada caso, cada una con el intervalo bootstrap que guarda la matriz, que remuestrea corridas independientes (simulaciones, no campos sueltos); un caso con un solo campo reservado no tiene intervalo, y un caso cortado de un solo volumen remuestrea sus bloques y describe solo ese volumen, y la celda lo dice en ambos casos. Un criterio que no se cumple permanece en la página como no cumplido. Una celda no aplicable o no medida nunca se rellena con otro método ni con otro modelo, y la matriz lista la razón. Las garantías se afirman para las plataformas de decodificación que se midieron, y para una plataforma aún no medida no se afirma nada.',
          )}
        </Callout>
        <P
          en="Rates are comparable across methods of one case and one bound, since every row codes the same fields to the same bound; across cases they depend on the data, and a mean of cases is a summary, not a prediction for a new field. The page reports what was measured on the cases of this build, and it does not claim the same ordering for other data."
          es="Las tasas son comparables entre métodos de un mismo caso y una misma cota, porque cada fila codifica los mismos campos a la misma cota; entre casos dependen de los datos, y un promedio de casos es un resumen, no una predicción para un campo nuevo. La página informa lo que se midió en los casos de esta versión, y no afirma el mismo orden para otros datos."
        />
      </DocSection>
    </DocPage>
  );
}
