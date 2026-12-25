// The experiments of the build: the questions asked of the matrix, the cases and bounds (read from the manifests), the metrics
// with their definitions, the leakage-safe protocol with the forbidden pattern drawn, the statistics, the hypotheses with the
// verdicts the matrix states, and the coverage of the matrix. Every number an artifact holds is read at render time; the only
// numbers in prose are build parameters the tests read from the pipeline code (the region block, the tolerance share, the
// bootstrap size and seed).
import { Cite, DocPage, DocSection, Equation, Figure, TabGroups } from '@fasl-work/caos-app-shell';
import type { Loaded } from '../api/artifacts';
import { P, useT } from '../content/bi';
import { Diagram } from '../content/figures';
import type { CaseManifest, MethodMatrix } from '../lib/contract.types';
import { ReadinessNote } from '../readiness/ReadinessNote';
import { CasesTable, CoverageMatrix, CriteriaTable, Pending, useMatrixData } from './matrix';

const tex = String.raw;
const NOTE = { en: 'Reads the committed artifacts of this build.', es: 'Lee los artefactos versionados de esta versión.' };

export function Experiments() {
  const { matrix, manifests } = useMatrixData();
  return <ExperimentsPage matrix={matrix} manifests={manifests} />;
}

/** The questions the matrix answers. */
export function Questions() {
  return (
    <DocSection title={{ en: 'What the experiments ask', es: 'Qué preguntan los experimentos' }} area="question" refs={['tesela-report', 'baker2016', 'cappello2025']}>
      <P
        en={<>The first question is whether a description can be made short and still keep a guarantee the user chose. The pointwise bound is the user-facing one: every recovered value stays within the bound of the source value, on the reference decoder and on every other decoder measured. The experiment answers it per case and per bound by the largest error over the bound, measured on the decoded bytes and never on the encoder state, so a value at most one is a held guarantee and a value above one is a violation shown as such <Cite id="tesela-report" />.</>}
        es={<>La primera pregunta es si una descripción puede ser corta y aun así conservar una garantía que eligió el usuario. La cota puntual es la que ve el usuario: cada valor recuperado queda dentro de la cota respecto del valor de origen, en el decodificador de referencia y en todo otro decodificador medido. El experimento la responde por caso y por cota con el mayor error sobre la cota, medido sobre los bytes decodificados y nunca sobre el estado del codificador, de modo que un valor a lo más uno es una garantía cumplida y un valor mayor que uno es una violación mostrada como tal <Cite id="tesela-report" />.</>}
      />
      <P
        en={<>The second question is what that guarantee costs, and the third whether the integral of every region can be kept as well. Scientific users of lossy compression ask for exactly this pair: a bound on the pointwise error and quantities of interest that survive the codec <Cite id="baker2016" /> <Cite id="cappello2025" />. The rate is the bits per value of every stream of the description, side information included, so a method cannot look cheap by moving its cost into a side stream. The header is not counted: it holds the parameters of the codec and a few numbers of each field, among them its least and greatest value, and the tables give its size apart. The integral question is answered by the largest region-integral error over its tolerance, for every method, including the ones that make no promise about integrals, so the cost of ignoring them is measured and not assumed.</>}
        es={<>La segunda pregunta es qué cuesta esa garantía, y la tercera si también puede conservarse la integral de cada región. Los usuarios científicos de la compresión con pérdida piden exactamente este par: una cota del error puntual y magnitudes de interés que sobrevivan al códec <Cite id="baker2016" /> <Cite id="cappello2025" />. La tasa son los bits por valor de todos los flujos de la descripción, con la información lateral incluida, de modo que un método no pueda parecer barato trasladando su costo a un flujo lateral. El encabezado no se cuenta: contiene los parámetros del códec y algunos números de cada campo, entre ellos su menor y su mayor valor, y las tablas dan su tamaño aparte. La pregunta de las integrales se responde con el mayor error de integral de región sobre su tolerancia, para todo método, incluidos los que no prometen nada sobre integrales, de modo que el costo de ignorarlas se mide y no se supone.</>}
      />
    </DocSection>
  );
}

/** The cases and the bounds, from the manifests. */
export function CasesAndBounds({ matrix, manifests }: { matrix: Loaded<MethodMatrix>; manifests: Loaded<CaseManifest[]> }) {
  return (
    <DocSection title={{ en: 'Cases, sources and bounds', es: 'Casos, fuentes y cotas' }} area="datasets" refs={['ohana2024', 'takamoto2022', 'luo2023', 'bonnet2022', 'zhao2020', 'weatherbench2', 'odbl', 'copernicus']}>
      <P
        en={<>Each case is one scalar field of a published dataset, on a regular grid, a latitude-longitude sphere or an unstructured mesh <Cite id="ohana2024" /> <Cite id="takamoto2022" /> <Cite id="luo2023" /> <Cite id="bonnet2022" /> <Cite id="zhao2020" /> <Cite id="weatherbench2" />. The table is read from the case manifests: the domain, the number of held-out fields, how the dataset was split, and the source with its licence (<Cite id="odbl" /> and <Cite id="copernicus" /> where they apply). A case whose licence does not allow redistribution publishes its metrics only, and the table says so.</>}
        es={<>Cada caso es un campo escalar de un conjunto de datos publicado, sobre una malla regular, una esfera latitud-longitud o una malla no estructurada <Cite id="ohana2024" /> <Cite id="takamoto2022" /> <Cite id="luo2023" /> <Cite id="bonnet2022" /> <Cite id="zhao2020" /> <Cite id="weatherbench2" />. La tabla se lee de los manifiestos de los casos: el dominio, el número de campos reservados, cómo se dividió el conjunto, y la fuente con su licencia (<Cite id="odbl" /> y <Cite id="copernicus" /> donde corresponde). Un caso cuya licencia no permite la redistribución publica solo sus métricas, y la tabla lo dice.</>}
      />
      {matrix.state === 'ready' ? <CasesTable matrix={matrix.data} manifests={manifests.state === 'ready' ? manifests.data : null} /> : <Pending state={matrix} />}
      <P
        en="Every case is coded at the same three relative bounds, a share of the value range of the field, so the cost of a tighter guarantee is read at fixed fields. The region tolerance follows the bound: it is one hundredth of the bound times the weight of the heaviest region of 16 by 16 values, so it scales with the bound and with the region in the same way on every domain."
        es="Cada caso se codifica con las mismas tres cotas relativas, una fracción del rango de valores del campo, de modo que el costo de una garantía más estricta se lee sobre campos fijos. La tolerancia de región sigue a la cota: es una centésima de la cota por el peso de la región más pesada de 16 por 16 valores, de modo que escala con la cota y con la región de igual manera en todo dominio."
      />
    </DocSection>
  );
}

/** The metrics with their definitions. */
export function Metrics() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The metrics', es: 'Las métricas' }} area="metrics" refs={['tesela-report']}>
      <P
        en="Four quantities are measured on every held-out field after the description has been serialized, parsed back and decoded, which is the decode a reader would run. They are defined once here and are the same on every case, method and bound."
        es="Se miden cuatro cantidades en cada campo reservado después de serializar la descripción, leerla de nuevo y decodificarla, que es la decodificación que haría un lector. Se definen una vez aquí y son las mismas en todo caso, método y cota."
      />
      <Equation
        tex={tex`\mathrm{bpv} = \frac{8\,B}{N}, \qquad \rho_\infty = \frac{\max_i |u_i - \hat u_i|}{\varepsilon}`}
        caption={t('The rate in bits per value, with B the bytes of every stream of the description (side information included, the header left out) and N the number of values, and the largest pointwise error over the bound ε; the guarantee holds when ρ∞ is at most one.', 'La tasa en bits por valor, con B los bytes de todos los flujos de la descripción (con la información lateral, sin el encabezado) y N el número de valores, y el mayor error puntual sobre la cota ε; la garantía se cumple cuando ρ∞ es a lo más uno.')}
      />
      <Equation
        tex={tex`\rho_k = \frac{\left|\sum_{i \in P_k} w_i\,(\hat u_i - u_i)\right|}{\tau}, \qquad \tau = 0.01\,\varepsilon\, W, \qquad \rho_\tau = \max_k \rho_k`}
        caption={t('The region-integral error over its tolerance: w_i is the quadrature weight of value i, P_k the k-th region, W the weight of the heaviest region of 16 by 16 values and τ the tolerance; the integrals are kept when ρτ is at most one.', 'El error de integral de región sobre su tolerancia: w_i es el peso de cuadratura del valor i, P_k la k-ésima región, W el peso de la región más pesada de 16 por 16 valores y τ la tolerancia; las integrales se conservan cuando ρτ es a lo más uno.')}
      />
      <Equation
        tex={tex`\mathrm{rel}_{L_2} = \frac{\lVert u - \hat u\rVert_2}{\lVert u\rVert_2}, \qquad \mathrm{PSNR} = 20\log_{10}\frac{\max u - \min u}{\sqrt{\operatorname{mean}\,(u - \hat u)^2}}`}
        caption={t('The fidelity measures: relative L2 error and the peak signal-to-noise ratio on the value range of the field, both in the original units of the case.', 'Las medidas de fidelidad: el error L2 relativo y la relación señal a ruido de pico sobre el rango de valores del campo, ambas en las unidades originales del caso.')}
      />
      <P
        en="The last value of every table row is a count of cells, not an average: how many cells of the method held the bound and how many held every integral. A method that fails one field at one bound is therefore visible as a cell, not diluted in a mean."
        es="El último valor de cada fila de las tablas es un conteo de celdas y no un promedio: cuántas celdas del método cumplieron la cota y cuántas conservaron todas las integrales. Un método que falla un campo con una cota se ve así como una celda y no queda diluido en un promedio."
      />
    </DocSection>
  );
}

/** The leakage-safe protocol with the forbidden pattern drawn. */
export function Protocol() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The held-out protocol', es: 'El protocolo con datos reservados' }} area="protocol" noRefsReason={NOTE}>
      <P
        en="Every shape and count is re-read from the files at ingest, and the split of a case is a committed manifest checked against its source manifest: the training, validation and test selections must not share a sample, and the evaluated fields are a subset of the test ones. Anything fitted, a basis, a codebook, a tokenizer, a statistic of the range, is fitted on the training selection alone; the test fields only measure, and nothing is chosen on them. They have been read more than once: earlier versions of the recovery were measured on them, and a first full run was discarded for four cases and part of a fifth, after a review corrected the order in which one library received its arrays and the bound at which the parameters are chosen. No limit of a criterion moved after a reading, and the page of the wiki on measures and statistics lists the readings."
        es="Cada forma y cada conteo se vuelve a leer de los archivos al ingerir, y la partición de un caso es un manifiesto versionado verificado contra su manifiesto de origen: las selecciones de entrenamiento, validación y prueba no pueden compartir una muestra, y los campos evaluados son un subconjunto de los de prueba. Todo lo que se ajusta, una base, un libro de códigos, un tokenizador, una estadística del rango, se ajusta solo con la selección de entrenamiento; los campos de prueba solo miden, y nada se elige con ellos. Se han leído más de una vez: versiones anteriores de la recuperación se midieron en ellos, y una primera corrida completa se descartó en cuatro casos y parte de un quinto, después de que una revisión corrigiera el orden en que una biblioteca recibía sus arreglos y la cota a la que se eligen los parámetros. Ningún límite de un criterio se movió tras una lectura, y la página de la wiki sobre medidas y estadística enumera las lecturas."
      />
      <P
        en="The forbidden pattern is fitting or choosing anything on the test fields, or evaluating a codec on the state of its encoder instead of on the bytes it wrote. The first inflates every method that has a parameter to tune; the second hides a description that does not parse. The protocol closes both: parameters are chosen on validation, at each bound apart, and a description that does not parse or a decode that leaves the bound of a method that guarantees it stops the bake with the case, method, bound and sample."
        es="El patrón prohibido es ajustar o elegir algo con los campos de prueba, o evaluar un códec sobre el estado de su codificador en lugar de los bytes que escribió. Lo primero infla a todo método con un parámetro que ajustar; lo segundo oculta una descripción que no se puede leer. El protocolo cierra ambos: los parámetros se eligen con validación, a cada cota por separado, y una descripción que no se puede leer o una decodificación que sale de la cota de un método que la garantiza detiene la compilación indicando caso, método, cota y muestra."
      />
      <Figure caption={t('The protocol: the training selection fits and the validation selection chooses; the test fields only measure, on the decoded bytes. The dashed route is the forbidden one.', 'El protocolo: la selección de entrenamiento ajusta y la de validación elige; los campos de prueba solo miden, sobre los bytes decodificados. La ruta punteada es la prohibida.')}>
        <Diagram
          cols={4}
          label={{ en: 'The held-out protocol', es: 'El protocolo con datos reservados' }}
          nodes={[
            { id: 'train', col: 0, row: 0, title: { en: 'Training fields', es: 'Campos de entrenamiento' }, sub: { en: 'fit bases and codebooks', es: 'ajustan bases y libros' } },
            { id: 'val', col: 1, row: 0, title: { en: 'Validation fields', es: 'Campos de validación' }, sub: { en: 'choose parameters', es: 'eligen parámetros' } },
            { id: 'enc', col: 2, row: 0, title: { en: 'Encode and serialize', es: 'Codificar y serializar' }, sub: { en: 'the bytes of the description', es: 'los bytes de la descripción' } },
            { id: 'test', col: 3, row: 0, title: { en: 'Test fields', es: 'Campos de prueba' }, sub: { en: 'never fitted on', es: 'nunca se ajusta con ellos' }, tone: 'plain' },
            { id: 'dec', col: 2, row: 1, title: { en: 'Parse and decode', es: 'Leer y decodificar' }, sub: { en: 'what a reader would run', es: 'lo que correría un lector' } },
            { id: 'meas', col: 3, row: 1, title: { en: 'Measure', es: 'Medir' }, sub: { en: 'rate, bound, integrals', es: 'tasa, cota, integrales' }, tone: 'good' },
            { id: 'bad', col: 0, row: 1, span: 2, title: { en: 'Forbidden: tune on test fields', es: 'Prohibido: ajustar con campos de prueba' }, sub: { en: 'or measure the encoder state, not the bytes', es: 'o medir el estado del codificador, no los bytes' }, tone: 'bad' },
          ]}
          edges={[
            { from: 'train', to: 'val' },
            { from: 'val', to: 'enc' },
            { from: 'test', to: 'enc' },
            { from: 'enc', to: 'dec' },
            { from: 'dec', to: 'meas' },
            { from: 'test', to: 'bad', dashed: true },
          ]}
        />
      </Figure>
    </DocSection>
  );
}

/** The statistics. */
export function Statistics() {
  return (
    <DocSection title={{ en: 'Statistics', es: 'Estadística' }} area="question" refs={['wilcoxon1945', 'tesela-report']}>
      <P
        en={<>A run is the part of a dataset that is independent of the rest: one simulation or trajectory, one random draw, one time step of a reanalysis sampled far apart in time, or one volume. The fields of one simulation resemble each other, because they are snapshots of the same flow, so they do not count as separate pieces of evidence: the run is the unit of the statistics, and every cell and comparison of the matrix states how many runs stand behind its fields.</>}
        es={<>Una corrida es la parte de un conjunto de datos que es independiente del resto: una simulación o trayectoria, un sorteo aleatorio, un paso de tiempo de un reanálisis muestreado muy separado en el tiempo, o un volumen. Los campos de una misma simulación se parecen entre sí, porque son instantáneas del mismo flujo, así que no cuentan como piezas separadas de evidencia: la corrida es la unidad de la estadística, y cada celda y comparación de la matriz dice cuántas corridas hay detrás de sus campos.</>}
      />
      <P
        en={<>Medians over the held-out fields of a case carry a 95% percentile interval from 2000 bootstrap resamples drawn from a seeded generator, a fresh one per call so a value never depends on the order of the calls. The bootstrap resamples runs: it draws as many runs as there are, with replacement, takes every field of each drawn run and computes the median of those fields. When every field is its own run this is the plain bootstrap of the fields. A set of one field has no interval: the median is the point itself and the cell says so. When all the fields come from one volume, which is one run, the interval resamples its blocks and describes that volume and no other, and the cell says so. The sizes are those of the pipeline code, which the tests of this page read.</>}
        es={<>Las medianas sobre los campos reservados de un caso llevan un intervalo percentil de 95% de 2000 remuestreos bootstrap tomados de un generador con semilla, uno nuevo por llamada, de modo que un valor nunca depende del orden de las llamadas. El bootstrap remuestrea corridas: sortea tantas corridas como hay, con reemplazo, toma todos los campos de cada corrida sorteada y calcula la mediana de esos campos. Cuando cada campo es su propia corrida, esto es el bootstrap corriente de los campos. Un conjunto de un solo campo no tiene intervalo: la mediana es el punto mismo y la celda lo dice. Cuando todos los campos vienen de un solo volumen, que es una sola corrida, el intervalo remuestrea sus bloques y describe ese volumen y ningún otro, y la celda lo dice. Los tamaños son los del código del pipeline, que las pruebas de esta página leen.</>}
      />
      <P
        en={<>Two methods are compared on the same fields by the median of the paired ratio of their bits, taken over the fields, and by a two-sided Wilcoxon signed-rank test <Cite id="wilcoxon1945" />. The test takes one pair per run: the mean bits of each method over the run's fields. A comparison of fewer than two fields, or of fields from a single run such as one volume, has no p-value and says why; a comparison whose run pairs are all equal has p equal to one, with its reason. The comparisons table of the Benchmark page lists, per pair of methods, the ratio and the number of cases where p is below one hundredth.</>}
        es={<>Dos métodos se comparan sobre los mismos campos con la mediana de la razón pareada de sus bits, tomada sobre los campos, y con una prueba de rangos con signo de Wilcoxon de dos colas <Cite id="wilcoxon1945" />. La prueba toma un par por corrida: los bits medios de cada método sobre los campos de la corrida. Una comparación de menos de dos campos, o de campos de una sola corrida como un solo volumen, no tiene valor p y dice por qué; una comparación cuyos pares por corrida son todos iguales tiene p igual a uno, con su razón. La tabla de comparaciones de la página Benchmark lista, por par de métodos, la razón y el número de casos donde p es menor que una centésima.</>}
      />
    </DocSection>
  );
}

/** The hypotheses with the verdicts of the matrix. */
export function Hypotheses({ matrix }: { matrix: Loaded<MethodMatrix> }) {
  return (
    <DocSection title={{ en: 'Hypotheses and verdicts', es: 'Hipótesis y veredictos' }} area="question" refs={['tesela-report']}>
      <P
        en="Each criterion of the proposed methods was declared before the bake, with the method it judges and the statement it asserts. The table is the matrix's own: the statement, the measured sentence and the verdict as the pipeline computed them. A criterion that is not met is shown as not met; the page never rewrites a verdict, and a criterion that could not be measured shows the cells that were missing."
        es="Cada criterio de los métodos propuestos se declaró antes de la compilación, con el método que juzga y el enunciado que afirma. La tabla es la de la matriz: el enunciado, la frase medida y el veredicto tal como los calculó el pipeline. Un criterio que no se cumple se muestra como no cumplido; la página nunca reescribe un veredicto, y un criterio que no pudo medirse muestra las celdas que faltaron."
      />
      <P
        en="Reading the verdicts takes two steps. A criterion judged on the guarantee, the bound or the integrals, is met only when every measured cell of its method holds it, so one violation anywhere makes it not met and the sentence names how far the worst value went. A criterion judged on the rate is met when the median ratio of bits and the paired test on the cases that count both pass the thresholds declared with it, and a case that is not counted is marked as such in the sentence."
        es="Leer los veredictos toma dos pasos. Un criterio juzgado sobre la garantía (la cota o las integrales) se cumple solo cuando toda celda medida de su método la cumple, de modo que una violación en cualquier lugar lo deja no cumplido y la frase dice cuánto se alejó el peor valor. Un criterio juzgado sobre la tasa se cumple cuando la razón mediana de bits y la prueba pareada sobre los casos que cuentan superan ambas los umbrales declarados con él, y un caso que no se cuenta se marca así en la frase."
      />
      <P
        en="A met criterion is a statement about the held-out fields of this build and the platforms that were measured, and a criterion that is not met is as informative: it says which cells fell short and by how much, and so where the method needs work. Neither kind of verdict is a forecast for another field, and a later bake of the full set of cases can move a verdict in either direction, which is why the table is read from the matrix at render time and never copied here."
        es="Un criterio cumplido es una afirmación sobre los campos reservados de esta versión y las plataformas que se midieron, y un criterio no cumplido es igual de informativo: dice qué celdas quedaron cortas y por cuánto, y así dónde necesita trabajo el método. Ningún veredicto es un pronóstico para otro campo, y una compilación posterior del conjunto completo de casos puede mover un veredicto en cualquier sentido, por lo cual la tabla se lee de la matriz al renderizar y nunca se copia aquí."
      />
      {matrix.state === 'ready' ? <CriteriaTable matrix={matrix.data} /> : <Pending state={matrix} />}
    </DocSection>
  );
}

/** The coverage of the matrix, one table per bound. */
export function Coverage({ matrix }: { matrix: Loaded<MethodMatrix> }) {
  return (
    <DocSection title={{ en: 'Coverage of the matrix', es: 'Cobertura de la matriz' }} area="question" noRefsReason={NOTE}>
      <P
        en="Every case by every method at each bound, each cell as its state: measured, not applicable to the case, not measured or failed, with the reason where it is not measured. A method that does not apply to a domain, or a case that publishes metrics only, is a stated gap and never an empty cell."
        es="Cada caso por cada método en cada cota, cada celda con su estado: medida, no aplicable al caso, no medida o fallida, con la razón donde no se midió. Un método que no aplica a un dominio, o un caso que publica solo métricas, es un vacío declarado y nunca una celda en blanco."
      />
      {matrix.state === 'ready' ? matrix.data.bounds.map((b) => <CoverageMatrix key={b.tag} matrix={matrix.data} bound={b.tag} />) : <Pending state={matrix} />}
      <ReadinessNote ids={['method-matrix']} />
    </DocSection>
  );
}

export function ExperimentsPage({ matrix, manifests }: { matrix: Loaded<MethodMatrix>; manifests: Loaded<CaseManifest[]> }) {
  const t = useT();
  return (
    <DocPage
      title={{ en: 'Experiments', es: 'Experimentos' }}
      lede={t(
        'The experiments of the build: what is asked of the method matrix, the cases and bounds it is run on, the metrics and the held-out protocol, the statistics, the criteria declared before the bake with the verdicts the matrix states, and the coverage of every case by every method.',
        'Los experimentos de la versión: qué se le pregunta a la matriz de métodos, los casos y las cotas con que se corre, las métricas y el protocolo con datos reservados, la estadística, los criterios declarados antes de la compilación con los veredictos que declara la matriz, y la cobertura de cada caso por cada método.',
      )}
    >
      <TabGroups
        ariaLabel={t('Experiment topics', 'Temas de los experimentos')}
        groups={[
          {
            id: 'design',
            label: t('What is run?', '¿Qué se corre?'),
            tabs: [
              { id: 'questions', label: t('Questions', 'Preguntas'), content: <Questions /> },
              { id: 'cases', label: t('Cases and bounds', 'Casos y cotas'), content: <CasesAndBounds matrix={matrix} manifests={manifests} /> },
              { id: 'metrics', label: t('Metrics', 'Métricas'), content: <Metrics /> },
              { id: 'protocol', label: t('Protocol', 'Protocolo'), content: <Protocol /> },
            ],
          },
          {
            id: 'read',
            label: t('How is it read?', '¿Cómo se lee?'),
            tabs: [
              { id: 'statistics', label: t('Statistics', 'Estadística'), content: <Statistics /> },
              { id: 'hypotheses', label: t('Hypotheses', 'Hipótesis'), content: <Hypotheses matrix={matrix} /> },
              { id: 'coverage', label: t('Coverage', 'Cobertura'), content: <Coverage matrix={matrix} /> },
            ],
          },
        ]}
      />
    </DocPage>
  );
}
