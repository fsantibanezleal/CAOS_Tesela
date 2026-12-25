// How the build is made: the architecture, the stages of the offline pipeline and what each writes, the engine package and the
// lanes, the contracts of the catalog (the list is checked against the catalog by a test), the recovery that runs in the
// browser and its parity check, what is reproducible and the deploy. No path or repository name is written in the text.
import { Callout, Cite, DocPage, DocSection, Equation, Figure, TabGroups } from '@fasl-work/caos-app-shell';
import { P, useT } from '../content/bi';
import { Diagram } from '../content/figures';
import { ReadinessTable } from '../readiness/ReadinessTable';

const tex = String.raw;
const THIS = { en: 'Describes this build.', es: 'Describe esta versión.' };

/** The contracts of the catalog: id, version and the role, in the order of the catalog. A test holds this list to the catalog. */
export const CONTRACTS: { id: string; version: string; en: string; es: string }[] = [
  { id: 'source-manifest', version: '1.0.0', en: 'the files of a dataset with their size and hash', es: 'los archivos de un conjunto de datos con su tamaño y su hash' },
  { id: 'split-manifest', version: '1.1.1', en: 'the train, validation, test and evaluation selections of a case', es: 'las selecciones de entrenamiento, validación, prueba y evaluación de un caso' },
  { id: 'field-record', version: '2.0.0', en: 'one held-out field with its checks', es: 'un campo reservado con sus verificaciones' },
  { id: 'description-container', version: '1.2.0', en: 'the bytes of a description: header, streams and side information', es: 'los bytes de una descripción: encabezado, flujos e información lateral' },
  { id: 'tokenizer', version: '1.2.0', en: 'a trained tokenizer checkpoint with its hashes', es: 'un punto de control de tokenizador entrenado con sus hashes' },
  { id: 'result-record', version: '4.1.0', en: 'the measurements of one method on one field at one bound', es: 'las mediciones de un método sobre un campo con una cota' },
  { id: 'method-matrix', version: '4.2.0', en: 'every method by every case by every bound, with the criteria', es: 'cada método por cada caso por cada cota, con los criterios' },
  { id: 'case-index', version: '3.0.0', en: 'the list of cases the site offers', es: 'la lista de casos que ofrece el sitio' },
  { id: 'case-manifest', version: '5.2.0', en: 'one case: domain, source, licence, split and what it publishes', es: 'un caso: dominio, fuente, licencia, partición y qué publica' },
  { id: 'case-bundle', version: '2.2.0', en: 'the values the live lane recovers from', es: 'los valores desde los que recupera el carril en vivo' },
  { id: 'recovery-fixture', version: '2.0.0', en: 'the reference recovery the browser must reproduce', es: 'la recuperación de referencia que el navegador debe reproducir' },
  { id: 'tolerance-sweep', version: '1.0.0', en: 'what each way of holding the integrals costs as the tolerance moves', es: 'lo que cuesta cada forma de conservar las integrales al mover la tolerancia' },
  { id: 'readiness', version: '2.0.0', en: 'the state of every contract, computed from the catalog', es: 'el estado de cada contrato, calculado desde el catálogo' },
  { id: 'api', version: '2.1.0', en: 'the optional service, dormant in this build', es: 'el servicio opcional, inactivo en esta versión' },
];

/** The stages of the offline pipeline, in order, with what each writes. */
export const STAGES: { id: string; en: string; es: string }[] = [
  { id: 'ingest', en: 'downloads the files a split needs and checks their size and hash against the source manifest', es: 'descarga los archivos que necesita una partición y verifica su tamaño y su hash contra el manifiesto de origen' },
  { id: 'preprocess', en: 'streams the training statistics and writes one checked field record per held-out field', es: 'calcula en flujo las estadísticas de entrenamiento y escribe un registro verificado por campo reservado' },
  { id: 'split', en: 'expands the committed selections to sample ids and refuses a sample that two of them share', es: 'expande las selecciones versionadas a identificadores de muestra y rechaza una muestra que compartan dos de ellas' },
  { id: 'train', en: 'fits the baseline tokenizer and the learned ones one at a time and writes each checkpoint with its hashes', es: 'ajusta el tokenizador baseline y los aprendidos de a uno y escribe cada punto de control con sus hashes' },
  { id: 'infer', en: 'chooses the tokenizer that answers a case, a released checkpoint or the baseline, and says why', es: 'elige el tokenizador que responde a un caso, un punto de control publicado o el baseline, y dice por qué' },
  { id: 'evaluate', en: 'encodes, serializes, parses and decodes every method at every bound and measures the result records', es: 'codifica, serializa, lee y decodifica cada método con cada cota y mide los registros de resultado' },
  { id: 'export', en: 'turns the measurements into the matrix, the case manifests, the case bundles and the recovery fixtures', es: 'convierte las mediciones en la matriz, los manifiestos de casos, los paquetes de casos y los fixtures de recuperación' },
  { id: 'validate', en: 'checks every exported document against its schema before the site can read it', es: 'verifica cada documento exportado contra su esquema antes de que el sitio pueda leerlo' },
];

export function Architecture() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The architecture', es: 'La arquitectura' }} area="architecture" noRefsReason={THIS}>
      <P
        en="The build has one direction of flow. An offline pipeline reads the published datasets and writes small committed artifacts; the site copies them and replays them with no server; a recovery in the browser re-runs the certified decode on the published case bundles; the methods themselves live in a separate engine package that the pipeline installs like any other dependency, so the product carries no internal package of its own."
        es="La versión tiene un solo sentido de flujo. Un pipeline fuera de línea lee los conjuntos de datos publicados y escribe artefactos pequeños y versionados; el sitio los copia y los reproduce sin servidor; una recuperación en el navegador vuelve a correr la decodificación certificada sobre los paquetes de casos publicados; los métodos mismos viven en un paquete de motor separado que el pipeline instala como cualquier otra dependencia, de modo que el producto no lleva ningún paquete interno propio."
      />
      <Figure caption={t('The parts of the build and the direction of flow between them: the engine is a dependency, the committed artifacts are the only interface between the pipeline and the site.', 'Las partes de la versión y el sentido del flujo entre ellas: el motor es una dependencia, y los artefactos versionados son la única interfaz entre el pipeline y el sitio.')}>
        <Diagram
          cols={4}
          label={{ en: 'The architecture of the build', es: 'La arquitectura de la versión' }}
          nodes={[
            { id: 'data', col: 0, row: 0, title: { en: 'Published datasets', es: 'Conjuntos publicados' }, sub: { en: 'read-only sources', es: 'fuentes de solo lectura' }, tone: 'plain' },
            { id: 'pipe', col: 1, row: 0, title: { en: 'Offline pipeline', es: 'Pipeline fuera de línea' }, sub: { en: 'stages, checks, bake', es: 'etapas, verificaciones, compilación' } },
            { id: 'art', col: 2, row: 0, title: { en: 'Committed artifacts', es: 'Artefactos versionados' }, sub: { en: 'matrix, manifests, bundles', es: 'matriz, manifiestos, paquetes' }, tone: 'good' },
            { id: 'site', col: 3, row: 0, title: { en: 'Static site', es: 'Sitio estático' }, sub: { en: 'replay, no server', es: 'reproducción, sin servidor' } },
            { id: 'eng', col: 1, row: 1, title: { en: 'Engine package', es: 'Paquete del motor' }, sub: { en: 'the methods, on PyPI', es: 'los métodos, en PyPI' }, tone: 'accent' },
            { id: 'live', col: 3, row: 1, title: { en: 'Recovery in the browser', es: 'Recuperación en el navegador' }, sub: { en: 'offset decode and checks', es: 'decodificación y verificaciones' } },
          ]}
          edges={[
            { from: 'data', to: 'pipe' },
            { from: 'pipe', to: 'art' },
            { from: 'art', to: 'site' },
            { from: 'eng', to: 'pipe', label: { en: 'dependency', es: 'dependencia' } },
            { from: 'site', to: 'live' },
          ]}
        />
      </Figure>
    </DocSection>
  );
}

export function PipelineStages() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The stages of the pipeline', es: 'Las etapas del pipeline' }} noRefsReason={THIS}>
      <P
        en="The pipeline runs a case through named stages in a fixed order, on the workstation. It never runs in continuous integration, which neither trains nor downloads data: the tests there use small fixtures. A stage that finds a missing or stale input stops with the reason and leaves nothing half written."
        es="El pipeline pasa un caso por etapas con nombre en un orden fijo, en la estación de trabajo. Nunca corre en integración continua, que no entrena ni descarga datos: las pruebas allí usan fixtures pequeños. Una etapa que encuentra una entrada ausente o desactualizada se detiene con la razón y no deja nada a medio escribir."
      />
      <ol>
        {STAGES.map((s) => (
          <li key={s.id}>
            <strong>{s.id}</strong>: {t(s.en, s.es)}.
          </li>
        ))}
      </ol>
    </DocSection>
  );
}

export function Engine() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The engine and what it guarantees', es: 'El motor y lo que garantiza' }} area="engine" refs={['tesela-report']}>
      <P
        en={<>The engine is a package of its own, published on PyPI, that holds every method of the build: the error-bounded rows, the patch bases, the learned tokenizers, the certified recovery, the mean-anchored base and the bound-targeted tessellation <Cite id="tesela-report" />. This repository calls it through its public functions and measures it; it does not reimplement it. The version of the engine that produced the matrix is recorded in the matrix itself and shown on the Benchmark page.</>}
        es={<>El motor es un paquete propio, publicado en PyPI, que contiene todos los métodos de la versión: las filas con cota de error, las bases por parches, los tokenizadores aprendidos, la recuperación certificada, la base anclada en la media y la teselación dirigida por la cota <Cite id="tesela-report" />. Este repositorio lo llama por sus funciones públicas y lo mide; no lo reimplementa. La versión del motor que produjo la matriz queda registrada en la matriz misma y se muestra en la página Benchmark.</>}
      />
      <P
        en="The guarantee is stated once and checked at two places. The base codec runs at a bound that is the user's bound less an allowance for the decoder and for rounding, and the offset of the quantizer keeps the integral of a region without using any of it. The engine checks its own decode of every description, and the pipeline then decodes the serialized bytes of every held-out field and fails the bake if a method that guarantees the bound leaves it. Where the projection is used instead, a further share of the bound is given to its box."
        es="La garantía se enuncia una vez y se verifica en dos lugares. El códec base corre a una cota que es la del usuario menos un margen para el decodificador y el redondeo, y el desplazamiento del cuantizador conserva la integral de una región sin usar nada de ella. El motor verifica su propia decodificación de cada descripción, y luego el pipeline decodifica los bytes serializados de cada campo reservado y hace fallar la compilación si un método que garantiza la cota sale de ella. Cuando en cambio se usa la proyección, se entrega además una parte de la cota a su caja."
      />
      <Equation
        tex={tex`|u_i - \hat u_i| \;\le\; \varepsilon_q + \delta + \sigma \;=\; \varepsilon \quad (\text{offset}), \qquad |u_i - \hat u_i| \;\le\; \varepsilon_q + b + \delta + \sigma \;=\; \varepsilon \quad (\text{projection})`}
        caption={t('The decomposition of the certified bound: ε_q is the bound of the base codec, δ the decoder tolerance, σ the rounding margin, b the half-width of the box that only the projection needs, and ε the bound the user chose.', 'La descomposición de la cota certificada: ε_q es la cota del códec base, δ la tolerancia del decodificador, σ el margen de redondeo, b el semiancho de la caja que solo la proyección necesita y ε la cota elegida por el usuario.')}
      />
      <Callout variant="honest" title={t('What is claimed and what is not', 'Qué se afirma y qué no')}>
        {t('The bound is claimed for the decoder platforms that were measured, and a platform that has not been measured is listed as not claimed on the Benchmark page, in the verdict of its criterion.', 'La cota se afirma para las plataformas de decodificación que se midieron, y una plataforma que no se midió figura como no afirmada en la página Benchmark, en el veredicto de su criterio.')}
      </Callout>
    </DocSection>
  );
}

export function Lanes() {
  return (
    <DocSection title={{ en: 'Lanes: offline, replay and live', es: 'Carriles: fuera de línea, reproducción y en vivo' }} area="lanes" noRefsReason={THIS}>
      <P
        en="Every number the site shows belongs to one of three lanes and says which. The offline lane is what the pipeline computed on the workstation and the site shows as is: the matrix, the criteria and the case manifests. The replay lane is what the site reads from a committed artifact at the version in its address: the case bundles. The live lane is what the browser computes itself, on the published bundles, when the reader chooses a value."
        es="Cada número que muestra el sitio pertenece a uno de tres carriles y dice a cuál. El carril fuera de línea es lo que el pipeline calculó en la estación de trabajo y el sitio muestra tal cual: la matriz, los criterios y los manifiestos de casos. El carril de reproducción es lo que el sitio lee de un artefacto versionado con la versión en su dirección: los paquetes de casos. El carril en vivo es lo que el navegador calcula por sí mismo, sobre los paquetes publicados, cuando el lector elige un valor."
      />
      <P
        en="The split has a purpose beyond honesty about provenance. The offline lane carries the measurements that need hours and a GPU, the replay lane carries what a static host can serve, and the live lane carries only what is cheap enough to run on a page and can be checked against the offline reference. A view never mixes lanes without saying so."
        es="La división tiene un propósito más allá de la honestidad sobre la procedencia. El carril fuera de línea lleva las mediciones que requieren horas y una GPU, el de reproducción lleva lo que puede servir un alojamiento estático, y el carril en vivo lleva solo lo que es lo bastante barato para correr en una página y además puede verificarse contra la referencia fuera de línea. Una vista nunca mezcla carriles sin decirlo."
      />
    </DocSection>
  );
}

export function Contracts() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The contracts', es: 'Los contratos' }} area="contract" noRefsReason={THIS}>
      <P
        en="Every boundary between two stages, and between the pipeline and the site, is a versioned contract with a schema, an example, a producer test and a consumer test. The producer and the consumer validate against the same schema file, and the types of the site are generated from it, so a change of a contract moves both sides in one change and a schema that changed under the same version fails a check. A contract whose data is missing does not render a blank: it reports one of a fixed set of states, computed from the catalog, which the table at the end of the page shows."
        es="Cada frontera entre dos etapas, y entre el pipeline y el sitio, es un contrato versionado con un esquema, un ejemplo, una prueba del productor y una del consumidor. El productor y el consumidor validan contra el mismo archivo de esquema, y los tipos del sitio se generan desde él, de modo que un cambio de contrato mueve ambos lados en un mismo cambio y un esquema que cambió bajo la misma versión hace fallar una verificación. Un contrato cuyos datos faltan no muestra un espacio en blanco: informa uno de un conjunto fijo de estados, calculado desde el catálogo, que muestra la tabla al final de la página."
      />
      <table className="caos-table" data-state="ready">
        <thead>
          <tr>
            <th>{t('Contract', 'Contrato')}</th>
            <th>{t('Version', 'Versión')}</th>
            <th className="caos-col-text">{t('What it carries', 'Qué lleva')}</th>
          </tr>
        </thead>
        <tbody>
          {CONTRACTS.map((c) => (
            <tr key={c.id}>
              <td>{c.id}</td>
              <td>{c.version}</td>
              <td className="caos-col-text">{t(c.en, c.es)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ReadinessTable />
    </DocSection>
  );
}

export function LiveRecovery() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The recovery in the browser', es: 'La recuperación en el navegador' }} refs={['tesela-report']}>
      <P
        en={<>The live lane runs a port of the offset decode on the published case bundles, one integral per region <Cite id="tesela-report" />. A bundle holds, for each region, the offset the encoder chose, and for each value the prediction and the integer code. At the published tolerance the browser adds them as the engine does, compares its result with the engine's bit for bit, and checks both guarantees on its own values.</>}
        es={<>El carril en vivo corre un port de la decodificación por desplazamientos sobre los paquetes de casos publicados, una integral por región <Cite id="tesela-report" />. Un paquete guarda, para cada región, el desplazamiento que eligió el codificador, y para cada valor la predicción y el código entero. A la tolerancia publicada el navegador los suma como lo hace el motor, compara su resultado con el del motor bit a bit, y verifica ambas garantías sobre sus propios valores.</>}
      />
      <Equation
        tex={tex`v_i = p_i + (s\, q_i + o_{j_k}), \qquad o_j = \Big(j - \Big\lfloor \tfrac{K}{2} \Big\rfloor\Big)\frac{s}{K}, \qquad K = \Big\lfloor \frac{\varepsilon_q\, W_{\max}}{\tau'} \Big\rfloor + 1`}
        caption={t('The decode that both implementations run: p_i the prediction, q_i the code, s the step, o the offset of the region k that holds value i, K the number of offsets, W_max the heaviest region weight, ε_q the bound of the base and τ\' the tolerance less its margins.', 'La decodificación que corren ambas implementaciones: p_i la predicción, q_i el código, s el paso, o el desplazamiento de la región k que contiene el valor i, K el número de desplazamientos, W_max el peso de la región más pesada, ε_q la cota de la base y τ\' la tolerancia menos sus márgenes.')}
      />
      <P
        en="The reader may also choose another tolerance. The number of offsets then follows from it, and the browser takes in each region the conserving offset nearest to the one the encoder chose, computes the codes again, decodes and checks both guarantees. It does not search for the cheapest offset, so it reports no bit figure for that choice. A region in which no offset conserves is reported as failed, and a case without an offset fixture shows the committed field as a replay."
        es="El lector también puede elegir otra tolerancia. El número de desplazamientos se deduce entonces de ella, y el navegador toma en cada región el desplazamiento que conserva más cercano al que eligió el codificador, calcula los códigos de nuevo, decodifica y verifica ambas garantías. No busca el desplazamiento más barato, así que no informa una cifra de bits para esa elección. Una región en que ningún desplazamiento conserva se informa como fallida, y un caso sin un fixture de desplazamientos muestra el campo versionado como reproducción."
      />
      <P
        en="The two implementations, the reference in Python and the port in TypeScript, are held together by a parity test on committed recovery fixtures. For the offset the port does the same floating-point operations in the same order, so it must reproduce the engine exactly. Bundles recovered by a projection are replayed, and their port is checked against its fixtures within the decoder tolerance."
        es="Las dos implementaciones, la referencia en Python y el port en TypeScript, se mantienen unidas con una prueba de paridad sobre fixtures de recuperación versionados. Para el desplazamiento el port hace las mismas operaciones de punto flotante en el mismo orden, así que debe reproducir el motor exactamente. Los paquetes recuperados por proyección se reproducen, y su port se verifica contra sus fixtures dentro de la tolerancia del decodificador."
      />
    </DocSection>
  );
}

export function Reproducibility() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Reproducibility', es: 'Reproducibilidad' }} area="reproducibility" noRefsReason={THIS}>
      <P
        en="A measurement can be traced to the bytes it came from. Every downloaded file is checked against the size and hash of its source manifest before it is used; every tokenizer checkpoint carries the hashes of its weights; the bootstrap that gives the intervals of the matrix draws from a seeded generator, a fresh one per call, so the same fields give the same intervals; and the matrix records the version of the engine that produced it. What the pipeline cannot make identical, the speed of a run on a shared workstation, is reported as a measurement with its interval and is never a criterion."
        es="Una medición puede rastrearse hasta los bytes de los que provino. Cada archivo descargado se verifica contra el tamaño y el hash de su manifiesto de origen antes de usarse; cada punto de control de tokenizador lleva los hashes de sus pesos; el bootstrap que da los intervalos de la matriz extrae sus muestras de un generador con semilla, uno nuevo por llamada, de modo que los mismos campos dan los mismos intervalos; y la matriz registra la versión del motor que la produjo. Lo que el pipeline no puede hacer idéntico, la velocidad de una corrida en una estación compartida, se informa como una medición con su intervalo y nunca es un criterio."
      />
      <Callout variant="honest" title={t('A rerun is not a certificate', 'Una repetición no es un certificado')}>
        {t('Reproducing a run shows that the pipeline is deterministic where it claims to be. It does not widen what the matrix claims: the guarantees hold on the held-out fields of the cases and the platforms that were measured.', 'Reproducir una corrida muestra que el pipeline es determinista donde dice serlo. No amplía lo que afirma la matriz: las garantías valen en los campos reservados de los casos y en las plataformas que se midieron.')}
      </Callout>
    </DocSection>
  );
}

export function Deployment() {
  return (
    <DocSection title={{ en: 'Deployment', es: 'Despliegue' }} area="deployment" noRefsReason={THIS}>
      <P
        en="The site is a static build on GitHub Pages: every artifact it reads is committed, there is no server and no secret, and the live lane runs in the browser on the published case bundles. A bundle is published only for a case whose licence allows it; a case that does not publishes its metrics and the site says so. Before a release the measured gate runs the pages in a real browser, at every size, theme and language, and a failure stops the deploy."
        es="El sitio es una compilación estática en GitHub Pages: todo artefacto que lee está versionado, no hay servidor ni secreto, y el carril en vivo corre en el navegador sobre los paquetes de casos publicados. Un paquete se publica solo para un caso cuya licencia lo permite; un caso que no lo permite publica sus métricas y el sitio lo dice. Antes de una versión, la verificación con mediciones recorre las páginas en un navegador real, en cada tamaño, tema e idioma, y una falla detiene el despliegue."
      />
    </DocSection>
  );
}

export function Implementation() {
  const t = useT();
  return (
    <DocPage
      title={{ en: 'Implementation', es: 'Implementación' }}
      lede={t(
        'How the build is made, in four questions: how the pipeline, the engine and the site fit together, what runs where, what the contracts say and how the browser recovers a field, and whether a result can be reproduced and where it is deployed.',
        'Cómo está hecha la versión, en cuatro preguntas: cómo encajan el pipeline, el motor y el sitio, qué corre dónde, qué dicen los contratos y cómo recupera un campo el navegador, y si un resultado puede reproducirse y dónde se despliega.',
      )}
    >
      <TabGroups
        ariaLabel={t('Implementation topics', 'Temas de implementación')}
        groups={[
          {
            id: 'built',
            label: t('How is it built?', '¿Cómo está hecha?'),
            tabs: [
              { id: 'architecture', label: t('Architecture', 'Arquitectura'), content: <Architecture /> },
              { id: 'pipeline', label: t('Pipeline', 'Pipeline'), content: <PipelineStages /> },
              { id: 'engine', label: t('Engine', 'Motor'), content: <Engine /> },
            ],
          },
          {
            id: 'runs',
            label: t('What runs where?', '¿Qué corre dónde?'),
            tabs: [
              { id: 'lanes', label: t('Lanes', 'Carriles'), content: <Lanes /> },
              { id: 'live', label: t('Browser recovery', 'Recuperación en el navegador'), content: <LiveRecovery /> },
            ],
          },
          {
            id: 'trust',
            label: t('Can it be trusted?', '¿Se puede confiar?'),
            tabs: [
              { id: 'contracts', label: t('Contracts', 'Contratos'), content: <Contracts /> },
              { id: 'reproducibility', label: t('Reproducibility', 'Reproducibilidad'), content: <Reproducibility /> },
              { id: 'deployment', label: t('Deployment', 'Despliegue'), content: <Deployment /> },
            ],
          },
        ]}
      />
    </DocPage>
  );
}
