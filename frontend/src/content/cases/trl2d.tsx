// Write-up of the case trl2d, the turbulent radiative layer of The Well in two dimensions. The text is the SDD's Cases section
// and the dataset research record, in two languages; every figure it quotes (grid, range, bounds, split, source) is read from the
// case manifest at render time.
import { Equation } from '@fasl-work/caos-app-shell';
import { formatNumber } from '@fasl-work/caos-app-shell';
import type { CaseManifest } from '../../lib/contract.types';
import type { CaseSection, CaseWriteup, Lang } from './types';

const n = (v: number, lang: Lang) => formatNumber(v, lang, { digits: 4 });
const bounds = (m: CaseManifest, lang: Lang) => m.bounds.map((b) => `${b.tag} (eps ${n(b.eps, lang)} ${m.variable.unit})`).join(', ');

const problem: CaseSection = {
  id: 'problem',
  title: { en: 'The problem', es: 'El problema' },
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          En un gas interestelar, una capa de gas frío y denso se desliza contra un viento caliente y se mezcla con él por turbulencia, mientras el gas intermedio se enfría por radiación. Es el problema de la capa turbulenta radiativa que estudia The Well, un banco de simulaciones físicas (Ohana et al. 2024): una simulación hidrodinámica compresible con enfriamiento, en una malla cartesiana uniforme de {m.domain.shape?.join(' por ')} valores, de la que se guarda la densidad en cada instante.
        </p>
        <p>
          La decisión que sirve este caso es de almacenamiento y de uso posterior: una campaña de simulación produce muchos campos como este, y quien los analiza después necesita saber cuánto error tiene cada valor y si las integrales de la región, como la masa, siguen siendo las del original. Un compresor que solo promete un error por valor no responde la segunda pregunta; Tesela codifica el campo con una cota puntual y además mantiene cada integral de región dentro de su tolerancia.
        </p>
      </>
    ) : (
      <>
        <p>
          In interstellar gas, a layer of cold dense gas slides against a hot wind and mixes with it by turbulence while the gas in between cools by radiation. This is the turbulent radiative layer studied in The Well, a collection of physical simulations (Ohana et al. 2024): a compressible hydrodynamics run with cooling, on a uniform Cartesian grid of {m.domain.shape?.join(' by ')} values, of which the density is stored at each instant.
        </p>
        <p>
          The decision this case serves is storage and later use: a simulation campaign produces many fields like this one, and whoever analyses them afterwards needs to know how far each value can be off and whether the integrals of a region, such as the mass, are still those of the original. A compressor that promises only a per-value error does not answer the second question; Tesela codes the field within a pointwise bound and also keeps every region integral within its tolerance.
        </p>
      </>
    ),
};

const variables: CaseSection = {
  id: 'variables',
  title: { en: 'Components and variables', es: 'Componentes y variables' },
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}, en una malla de {m.domain.n_values.toLocaleString('es')} valores con el peso de cada celda como su volumen. El conjunto de The Well trae además presión y velocidad; este caso usa solo la densidad.
        </p>
        <p>
          La partición es la oficial del conjunto ({m.split.train} corridas de entrenamiento, {m.split.val} de validación, {m.split.test} de prueba); las {m.split.evaluate} de evaluación salen del lado de prueba y son los campos sobre los que se miden las medianas de la matriz.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the {m.variable.name} ({m.variable.unit}), ranging from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}, on a grid of {m.domain.n_values.toLocaleString('en')} values with each cell weighted by its volume. The dataset of The Well also carries pressure and velocity; this case uses the density only.
        </p>
        <p>
          The split is the dataset's official one ({m.split.train} training, {m.split.val} validation and {m.split.test} test samples); the {m.split.evaluate} evaluation fields come from the test side and are the fields over which the medians of the matrix are measured.
        </p>
      </>
    ),
};

const formalization: CaseSection = {
  id: 'formalization',
  title: { en: 'Formalization', es: 'Formalización' },
  body: (m, lang) => (
    <>
      <p>
        {lang === 'es'
          ? 'Sea u el campo y w el peso de cada valor. El código entrega un campo recuperado v con dos garantías: una cota puntual y, para cada región R de la partición de integrales, una tolerancia de la integral.'
          : 'Let u be the field and w the weight of each value. The code delivers a recovered field v with two guarantees: a pointwise bound and, for every region R of the integral partition, a tolerance on the integral.'}
      </p>
      <Equation
        tex="\max_i |v_i - u_i| \le \varepsilon, \qquad \Bigl|\sum_{i \in R} w_i v_i - \sum_{i \in R} w_i u_i\Bigr| \le \tau \quad \text{for every region } R"
        caption={lang === 'es' ? 'Las dos garantías del campo recuperado: cota puntual eps y tolerancia tau de cada integral de región.' : 'The two guarantees of the recovered field: the pointwise bound eps and the tolerance tau of every region integral.'}
      />
      <p>
        {lang === 'es'
          ? `Las cotas de este caso son ${bounds(m, lang)}; la tolerancia tau de cada una está en el manifiesto y la lee la vista de abajo.`
          : `The bounds of this case are ${bounds(m, lang)}; the tolerance tau of each is in the manifest and is read by the views below.`}
      </p>
      <Equation
        tex="v_i = v^{0}_i + \operatorname{clip}(\lambda_R,\, -b_i,\, b_i), \qquad \sum_{i \in R} w_i\, v_i = \text{target}_R"
        caption={lang === 'es' ? 'La proyección certificada: cada valor decodificado v0 se mueve dentro de su caja b con un único multiplicador por región, elegido para que la integral dé el objetivo.' : 'The certified projection: each decoded value v0 moves inside its box b with a single multiplier per region, chosen so that the integral hits its target.'}
      />
    </>
  ),
};

const scope: CaseSection = {
  id: 'scope',
  title: { en: 'Scope and assumptions', es: 'Alcance y supuestos' },
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>Lo que se afirma vale para la densidad de este conjunto, en esta malla y en estas cotas; no se extiende a otros campos de la simulación ni a otras resoluciones sin volver a medirlo.</p>
        <p>
          Las integrales se certifican por región de la partición del caso, no por cualquier subconjunto de la malla. El campo recuperado sale de la proyección con la caja que decodifica el flujo guardado; si una región pide más movimiento del que su caja permite, el caso queda fuera de alcance en esa región y la vista de la proyección lo marca con el error integral que queda.
        </p>
        <p>Los datos son reales ({m.real_or_synthetic === 'real' ? 'no sintéticos' : 'sintéticos'}), con licencia {m.source.licence_id.replace('.', ',')}; los valores que se muestran vienen del paquete del caso, no de constantes del código.</p>
      </>
    ) : (
      <>
        <p>What is claimed holds for the density of this dataset, on this grid and at these bounds; it does not extend to other fields of the simulation or to other resolutions without measuring again.</p>
        <p>
          The integrals are certified per region of the case's partition, not for any subset of the grid. The recovered field comes from the projection with the box that the stored stream decodes; if a region asks for more movement than its box allows, the case is out of reach in that region and the projection view marks it with the integral error that remains.
        </p>
        <p>The data are {m.real_or_synthetic === 'real' ? 'real, not synthetic' : 'synthetic'}, under the {m.source.licence_id} licence; the values shown come from the case bundle, not from constants in the code.</p>
      </>
    ),
};

const variants: CaseSection = {
  id: 'variants',
  title: { en: 'What each variant shows', es: 'Qué muestra cada variante' },
  body: (m, lang) => (
    <>
      <p>
        {lang === 'es'
          ? `Las variantes son las tres cotas del caso: ${bounds(m, lang)}. Una cota más estricta cuesta más bits por valor y reduce el error máximo; la misma pantalla se recalcula con los artefactos de la cota elegida.`
          : `The variants are the three bounds of the case: ${bounds(m, lang)}. A tighter bound costs more bits per value and lowers the largest error; the same screen is recomputed from the artifacts of the chosen bound.`}
      </p>
      <p>
        {lang === 'es'
          ? 'El control de la caja cambia la proporción de la caja con la que corre la proyección en vivo: con cajas más pequeñas la cota puntual se mantiene, pero algunas regiones dejan de alcanzar su integral.'
          : 'The box control changes the share of the box the live projection runs with: with smaller boxes the pointwise bound is kept, but some regions stop reaching their integral.'}
      </p>
    </>
  ),
};

const reading: CaseSection = {
  id: 'reading',
  title: { en: 'How to read and use the views', es: 'Cómo leer y usar las vistas' },
  body: (_m, lang) =>
    lang === 'es' ? (
      <>
        <p>El campo muestra el original, el recuperado o el error dividido por eps; el color del error va de -1 a 1 y nunca debe salir de ese rango. Al elegir un parche se ven sus valores capa por capa. La vista de prefijos mide el error con cada nivel recibido; la de tasa y distorsión compara los métodos en bits por valor; la de proyección repite la bisección de una región, y la de decisión elige el método más barato que cumple el requisito.</p>
        <p>Para usarlo sobre un campo propio, el contrato del paquete del caso describe lo que hay que escribir; el flujo de la pestaña de implementación lo detalla.</p>
      </>
    ) : (
      <>
        <p>The field view shows the original, the recovered field or the error divided by eps; the error colour runs from -1 to 1 and must never leave that range. Picking a patch shows its values layer by layer. The prefix view measures the error at each level received; the rate-distortion view compares the methods in bits per value; the projection view repeats the bisection of one region, and the decision view picks the cheapest method that meets the requirement.</p>
        <p>To use it on your own field, the case bundle's contract describes what has to be written; the implementation page details the flow.</p>
      </>
    ),
};

export const trl2d: CaseWriteup = { caseId: 'trl2d', sections: [problem, variables, formalization, scope, variants, reading] };
