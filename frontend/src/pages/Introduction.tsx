import { Callout, Cite, DocPage, DocSection, Equation, ExecutiveView, Figure, Glossary, Tabs } from '@fasl-work/caos-app-shell';
import executive from '../../../content/executive.json';
import product from '../../../product.json';
import { L, P, useT } from '../content/bi';
import { Diagram } from '../content/figures';

/** The Introduction has two views (problem-context-first): the executive view, first and the default, rendered by the shell
 *  from content/executive.json, and the technical view. The product writes the data file; it never designs the executive view. */
export function Introduction() {
  return <IntroductionPage data={executive} />;
}

export function IntroductionPage({ data }: { data: unknown }) {
  const t = useT();
  return (
    <DocPage
      title={{ en: 'Introduction', es: 'Introducción' }}
      lede={t(
        `${product.tagline.en} The executive view frames the problem space for a decision maker; the technical view gives the problem, the principles, the definitions and the limits of what the build proves.`,
        `${product.tagline.es} La vista ejecutiva enmarca el espacio del problema para quien decide; la vista técnica da el problema, los principios, las definiciones y los límites de lo que la versión demuestra.`,
      )}
    >
      <Tabs
        ariaLabel={t('Introduction views', 'Vistas de la introducción')}
        tabs={[
          { id: 'executive', label: t('Executive', 'Ejecutiva'), content: <ExecutiveView data={data} base={import.meta.env.BASE_URL} /> },
          { id: 'technical', label: t('Technical', 'Técnica'), content: <TechnicalView /> },
        ]}
      />
    </DocPage>
  );
}

const tex = String.raw;

/** The description and the recovery as a drawing: the field goes in, a description comes out, and the recovery is certified. */
function OverviewFigure() {
  return (
    <Diagram
      cols={4}
      label={{ en: 'From a field to its description and back', es: 'De un campo a su descripción y de vuelta' }}
      nodes={[
        { id: 'u', col: 0, row: 0, title: { en: 'Field u', es: 'Campo u' }, sub: { en: 'values and weights on a domain', es: 'valores y pesos en un dominio' }, tone: 'plain' },
        { id: 'tess', col: 1, row: 0, title: { en: 'Tessellation', es: 'Teselación' }, sub: { en: 'patches sized by the bound', es: 'parches dimensionados por la cota' } },
        { id: 'sym', col: 2, row: 0, title: { en: 'Symbols and side information', es: 'Símbolos e información lateral' }, sub: { en: 'the description, in bytes', es: 'la descripción, en bytes' }, tone: 'accent' },
        { id: 'rec', col: 3, row: 0, title: { en: 'Recovery', es: 'Recuperación' }, sub: { en: 'one offset per region', es: 'un desplazamiento por región' } },
        { id: 'out', col: 3, row: 1, title: { en: 'Recovered field', es: 'Campo recuperado' }, sub: { en: 'bound and integrals certified', es: 'cota e integrales certificadas' }, tone: 'good' },
        { id: 'user', col: 0, row: 1, span: 2, title: { en: 'What the user chooses', es: 'Lo que elige el usuario' }, sub: { en: 'the bound ε and the regions', es: 'la cota ε y las regiones' }, tone: 'plain' },
      ]}
      edges={[
        { from: 'u', to: 'tess' },
        { from: 'tess', to: 'sym' },
        { from: 'sym', to: 'rec' },
        { from: 'rec', to: 'out' },
        { from: 'user', to: 'tess', dashed: true },
      ]}
    />
  );
}

export function TechnicalView() {
  const t = useT();
  return (
    <>
      <DocSection title={{ en: 'The problem', es: 'El problema' }} area="problem" refs={['baker2016', 'cappello2025', 'tesela-report']}>
        <P
          en={<>Simulations and observations produce fields, a physical quantity sampled at many points of a domain with a weight for each point (an area, a volume), faster than they can be stored or moved. A description shorter than the field is useful only if four things hold together: its rate, counted in bits per value for every stream of the description, side information included, with the header (the codec's parameters and a few numbers of each field, among them its least and greatest value) left out and its size given apart; its fidelity; a guarantee, that every recovered value stays within a pointwise bound the user chose; and physical consistency, that the integral of the field over every patch of the domain is kept within a stated tolerance, so that mass and budgets survive locally and globally <Cite id="baker2016" /> <Cite id="cappello2025" />.</>}
          es={<>Las simulaciones y las observaciones producen campos, una magnitud física muestreada en muchos puntos de un dominio con un peso para cada punto (un área, un volumen), más rápido de lo que se pueden almacenar o mover. Una descripción más corta que el campo es útil solo si se cumplen juntas cuatro cosas: su tasa, contada en bits por valor para todos los flujos de la descripción, con la información lateral incluida y sin el encabezado (los parámetros del códec y algunos números de cada campo, entre ellos su menor y su mayor valor), cuyo tamaño se da aparte; su fidelidad; una garantía: que cada valor recuperado queda dentro de una cota puntual que eligió el usuario; y la consistencia física: que la integral del campo sobre cada parche del dominio se conserva dentro de una tolerancia declarada, de modo que la masa y los balances sobreviven local y globalmente <Cite id="baker2016" /> <Cite id="cappello2025" />.</>}
        />
        <P
          en={<>The established tools cover part of this. Error-bounded codecs meet the pointwise bound, on arrays and, read as a one-dimensional sequence, on meshes, but produce no discrete symbols that can be shared across patches and do not keep integrals; learned tokenizers produce compact discrete symbols but take no error-bound target; and the published ways to keep integrals either loosen the pointwise bound or pay for both guarantees in rate <Cite id="tesela-report" />. The problem of this build is the gap between them: a short discrete description with both guarantees, on grids, on the sphere and on unstructured meshes. Forecasting with the descriptions, learned tokenizers for volumes, and divergence-free recovery of vector fields are outside its scope.</>}
          es={<>Las herramientas establecidas cubren una parte. Los códecs con cota de error cumplen la cota puntual, en arreglos y, leídas como una secuencia unidimensional, en mallas no estructuradas, pero no producen símbolos discretos que puedan compartirse entre parches y no conservan integrales; los tokenizadores aprendidos producen símbolos discretos compactos pero no aceptan una cota de error como objetivo; y las formas publicadas de conservar integrales o aflojan la cota puntual o pagan ambas garantías en tasa <Cite id="tesela-report" />. El problema de esta versión es la brecha entre ellas: una descripción discreta corta con ambas garantías, en mallas regulares, en la esfera y en mallas no estructuradas. Predecir con las descripciones, los tokenizadores aprendidos para volúmenes y la recuperación sin divergencia de campos vectoriales quedan fuera de su alcance.</>}
        />
      </DocSection>
      <DocSection title={{ en: 'The principles it rests on', es: 'Los principios en que se apoya' }} area="principles" refs={['tao2017', 'vandenoord2017', 'tesela-report']}>
        <P
          en={<>Error-bounded compression predicts each value from values the decoder already has and quantizes the prediction error into bins whose width is twice the bound, so the error of every value is at most the bound by construction <Cite id="tao2017" />. Everything the build runs as an established row stands on that mechanism, and so does the description of the proposed methods: the guarantee is a property of the quantizer, not of a model that might be wrong on a field it has not seen.</>}
          es={<>La compresión con cota de error predice cada valor a partir de valores que el decodificador ya tiene y cuantiza el error de predicción en intervalos cuyo ancho es el doble de la cota, de modo que el error de cada valor es a lo más la cota por construcción <Cite id="tao2017" />. Todo lo que la versión corre como fila establecida se apoya en ese mecanismo, y también la descripción de los métodos propuestos: la garantía es una propiedad del cuantizador y no de un modelo que podría equivocarse en un campo que no ha visto.</>}
        />
        <P
          en={<>Learned tokenizers add the second principle: a vector-quantized code turns patches into a short sequence of discrete symbols that a model can share across patches <Cite id="vandenoord2017" />. Conserving an integral is a condition on the sum of the errors of a region, and the grid of the quantizer can be moved, region by region, by one offset that keeps that sum within its tolerance without widening any bin; a theorem says such an offset exists when enough offsets are tried <Cite id="tesela-report" />. Where a base has no quantizer grid to move, the values are projected instead, inside a box around the decoded values. The build combines the three: symbols for rate, the quantizer for the pointwise bound, and the offset of the quantizer for the integrals.</>}
          es={<>Los tokenizadores aprendidos añaden el segundo principio: un código cuantizado vectorialmente convierte parches en una secuencia corta de símbolos discretos que un modelo puede compartir entre parches <Cite id="vandenoord2017" />. Conservar una integral es una condición sobre la suma de los errores de una región, y la grilla del cuantizador puede moverse, región por región, con un desplazamiento que mantiene esa suma dentro de su tolerancia sin ensanchar ningún intervalo; un teorema dice que ese desplazamiento existe cuando se prueban suficientes <Cite id="tesela-report" />. Cuando una base no tiene grilla de cuantización que mover, en cambio, los valores se proyectan, dentro de una caja alrededor de los valores decodificados. La versión combina los tres: símbolos para la tasa, el cuantizador para la cota puntual y el desplazamiento del cuantizador para las integrales.</>}
        />
      </DocSection>
      <DocSection title={{ en: 'The definitions', es: 'Las definiciones' }} area="math" refs={['tesela-report', 'tao2017']}>
        <Equation
          tex={tex`\hat u = R(D), \qquad |u_i - \hat u_i| \le \varepsilon \;\; \forall i, \qquad \Bigl|\sum_{i \in P_k} w_i\,(\hat u_i - u_i)\Bigr| \le \tau \;\; \forall k`}
          caption={t('The two guarantees of a recovery: the description D is turned back into a field û by the recovery R; every value is within the bound ε of the source, and every region P_k keeps its integral within τ, with w_i the weight of value i.', 'Las dos garantías de una recuperación: la descripción D se convierte de nuevo en un campo û con la recuperación R; cada valor queda dentro de la cota ε respecto del origen, y cada región P_k conserva su integral dentro de τ, con w_i el peso del valor i.')}
        />
        <Equation
          tex={tex`q_i = \operatorname{rint}\!\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon\, q_i`}
          caption={t('The quantizer behind the pointwise bound: p_i is the prediction of value i from decoded values and q_i the integer code that is entropy coded; the rounding leaves an error of at most ε.', 'El cuantizador detrás de la cota puntual: p_i es la predicción del valor i a partir de valores decodificados y q_i el código entero que se codifica por entropía; el redondeo deja un error de a lo más ε.')}
        />
        <Equation
          tex={tex`v_i = p_i + (s\, q_i + o_{j_k}), \quad s = 2\varepsilon_q, \qquad \varepsilon = \varepsilon_q + \delta + \sigma, \qquad \Bigl|\sum_{i \in P_k} w_i\,(v_i - u_i)\Bigr| \le \tau`}
          caption={t('The certified recovery: the decoder returns the prediction p_i plus the code q_i on a quantizer grid of step s moved by the offset o of the region k that holds value i. The offset is chosen so that the integral of the region stays within τ, and it takes no part of the bound: the bound ε splits only into ε_q of the base codec, the decoder tolerance δ and the rounding margin σ.', 'La recuperación certificada: el decodificador devuelve la predicción p_i más el código q_i en una grilla de cuantización de paso s movida por el desplazamiento o de la región k que contiene el valor i. El desplazamiento se elige para que la integral de la región quede dentro de τ, y no toma parte de la cota: la cota ε solo se reparte entre ε_q del códec base, la tolerancia del decodificador δ y el margen de redondeo σ.')}
        />
        <Glossary
          entries={[
            { term: 'u, û', definition: { en: 'the source field and the field recovered from its description', es: 'el campo de origen y el campo recuperado desde su descripción' } },
            { term: 'w_i', definition: { en: 'the weight of value i: a cell area, a cell volume or a latitude weight', es: 'el peso del valor i: un área de celda, un volumen de celda o un peso de latitud' } },
            { term: 'ε', definition: { en: 'the pointwise bound the user chooses, as a share of the value range', es: 'la cota puntual que elige el usuario, como fracción del rango de valores' } },
            { term: 'τ', definition: { en: 'the tolerance on the integral of a region', es: 'la tolerancia sobre la integral de una región' } },
            { term: 'P_k', definition: { en: 'the k-th region (patch) of the domain', es: 'la k-ésima región (parche) del dominio' } },
            { term: 'D', definition: { en: 'the description: patches, discrete symbols and side information, in bytes', es: 'la descripción: parches, símbolos discretos e información lateral, en bytes' } },
            { term: 'bpv', definition: { en: 'bits per value of every stream of the description; the header is not counted', es: 'bits por valor de todos los flujos de la descripción; el encabezado no se cuenta' } },
            { term: 'ε_q', definition: { en: 'the bound the base codec runs at', es: 'la cota a la que corre el códec base' } },
            { term: 's', definition: { en: 'the step of the quantizer, twice ε_q', es: 'el paso del cuantizador, el doble de ε_q' } },
            { term: 'o', definition: { en: 'the offset of a region: how far its quantizer grid is moved, a fraction of a step', es: 'el desplazamiento de una región: cuánto se mueve su grilla de cuantización, una fracción de paso' } },
            { term: 'K', definition: { en: 'the number of offsets the encoder can choose from', es: 'el número de desplazamientos entre los que puede elegir el codificador' } },
            { term: 'δ', definition: { en: 'the decoder tolerance, the largest difference allowed between the predictions of two machines, reserved from the bound', es: 'la tolerancia del decodificador, la mayor diferencia permitida entre las predicciones de dos máquinas, reservada de la cota' } },
            { term: 'σ', definition: { en: 'a margin for the rounding of floating-point numbers', es: 'un margen para el redondeo de los números de punto flotante' } },
          ]}
        />
      </DocSection>
      <DocSection title={{ en: 'What the build measures', es: 'Qué mide la versión' }} area="pipeline" noRefsReason={{ en: 'Describes this build.', es: 'Describe esta versión.' }}>
        <ol>
          <li>{t('Each case, a scalar field of a published dataset on a grid, the sphere or a mesh, is split into training, validation and test fields, and the test fields are held out.', 'Cada caso, un campo escalar de un conjunto de datos publicado en una malla regular, la esfera o una malla no estructurada, se divide en campos de entrenamiento, validación y prueba, y los de prueba se reservan.')}</li>
          <li>{t('Every method is run on the held-out fields at three bounds, and its description is serialized, parsed back and decoded, as a reader would do.', 'Cada método se corre sobre los campos reservados con tres cotas, y su descripción se serializa, se lee de nuevo y se decodifica, como lo haría un lector.')}</li>
          <li>{t('The rate, the largest error over the bound and the largest region-integral error over its tolerance are measured, with medians, bootstrap intervals and paired tests.', 'Se miden la tasa, el mayor error sobre la cota y el mayor error de integral de región sobre su tolerancia, con medianas, intervalos bootstrap y pruebas pareadas.')}</li>
          <li>{t('The criteria declared for the proposed methods are judged on those measurements, and a criterion that is not met is published as not met.', 'Los criterios declarados para los métodos propuestos se juzgan con esas mediciones, y un criterio que no se cumple se publica como no cumplido.')}</li>
          <li>{t('The measurements are exported as documents that the site reads, and the Benchmark and Experiments pages render them without retyping a number.', 'Las mediciones se exportan como documentos que lee el sitio, y las páginas Benchmark y Experimentos los muestran sin volver a escribir un número.')}</li>
        </ol>
        <Figure caption={t('A field becomes a description by tessellation and symbols, and is recovered with one offset of the quantizer per region, which keeps every integral; the user chooses only the bound and the regions.', 'Un campo se convierte en descripción por teselación y símbolos, y se recupera con un desplazamiento del cuantizador por región, que conserva cada integral; el usuario elige solo la cota y las regiones.')}>
          <OverviewFigure />
        </Figure>
      </DocSection>
      <DocSection title={{ en: 'What is exact and what is not', es: 'Qué es exacto y qué no' }} area="honesty" noRefsReason={{ en: 'States the limits of this build.', es: 'Declara los límites de esta versión.' }}>
        <P
          en="The pointwise bound is exact by construction for every value, on the decoder platforms that were measured; a platform that has not been measured is not claimed. The integral guarantee is exact up to the decoder tolerance that the bound reserves, and holds only where the region tolerance is above that allowance, a condition that fails on a mesh graded toward its far field unless the tolerance is scaled by the heaviest region. The rate, the criteria and the comparisons are measurements on the held-out fields of the cases of this build, and they are not a prediction for another field."
          es="La cota puntual es exacta por construcción para cada valor, en las plataformas de decodificación que se midieron; para una plataforma que no se midió no se afirma nada. La garantía de integral es exacta salvo la tolerancia de decodificador que la cota reserva, y vale solo donde la tolerancia de región supera ese margen, condición que falla en una malla graduada hacia su campo lejano si la tolerancia no se escala por la región más pesada. La tasa, los criterios y las comparaciones son mediciones sobre los campos reservados de los casos de esta versión, y no son una predicción para otro campo."
        />
        <Callout variant="honest" title={t('A measurement, not a promise', 'Una medición, no una promesa')}>
          {t('A criterion that the matrix states as not met stays on the Benchmark page as not met, and a cell that was not measured shows its reason. Nothing here is filled from another method or another model.', 'Un criterio que la matriz declara no cumplido permanece en la página Benchmark como no cumplido, y una celda que no se midió muestra su razón. Nada aquí se completa con otro método u otro modelo.')}
        </Callout>
      </DocSection>
      <DocSection title={{ en: 'The pages of the site', es: 'Las páginas del sitio' }} noRefsReason={{ en: 'Describes this site.', es: 'Describe este sitio.' }}>
        <L
          items={[
            { en: 'App: the workbench on the published cases, where the reader chooses a case, a bound and a method and sees the recovery.', es: 'App: el banco de trabajo sobre los casos publicados, donde el lector elige un caso, una cota y un método y ve la recuperación.' },
            { en: 'Introduction: the problem and how to read the build (this page).', es: 'Introducción: el problema y cómo leer la versión (esta página).' },
            { en: 'Methodology: the families of methods with the definitions the engine runs.', es: 'Metodología: las familias de métodos con las definiciones que ejecuta el motor.' },
            { en: 'Implementation: the pipeline, the engine, the lanes, the contracts and the deploy.', es: 'Implementación: el pipeline, el motor, los carriles, los contratos y el despliegue.' },
            { en: 'Experiments: the questions, the cases, the metrics, the protocol and the verdicts.', es: 'Experimentos: las preguntas, los casos, las métricas, el protocolo y los veredictos.' },
            { en: 'Benchmark: what every method measured on every case, read from the committed matrix.', es: 'Benchmark: lo que midió cada método en cada caso, leído de la matriz versionada.' },
          ]}
        />
      </DocSection>
    </>
  );
}
