// Write-up of the case diffreact, the activator of the PDEBench two-dimensional diffusion-reaction system (FitzHugh-Nagumo reaction
// terms). The equations and parameters are the dataset paper's (Takamoto et al. 2022, appendix D.9); counts, range, bounds and
// licence come from the manifest.
import { Cite, Equation } from '@fasl-work/caos-app-shell';
import type { CaseSection, CaseWriteup } from './types';
import { LicenceParagraph, SECTION_TITLES, SplitSentence, bounds, count, n, readingSection, shapeText, variantsSection } from './shared';

const problem: CaseSection = {
  id: 'problem',
  title: SECTION_TITLES.problem,
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          Dos sustancias que se difunden y reaccionan entre sí, un activador y un inhibidor, forman patrones espontáneos: manchas y frentes que aparecen desde un ruido inicial. Es el modelo con el que se estudia la formación de patrones biológicos, y PDEBench lo incluye como un problema difícil porque las dos variables están acopladas de forma no lineal <Cite id="takamoto2022" />. El caso toma el activador, en una malla de {shapeText(m, lang)} valores.
        </p>
        <p>
          Quien explora estos sistemas lanza muchas simulaciones desde ruidos iniciales distintos y compara los patrones que resultan. Un campo reducido sirve si cada valor del activador tiene un error acotado y si la cantidad total de activador por zona, que aquí no se conserva porque la reacción la crea y la destruye, se mantiene dentro de una tolerancia declarada y no se desvía.
        </p>
      </>
    ) : (
      <>
        <p>
          Two substances that diffuse and react with each other, an activator and an inhibitor, form spontaneous patterns: spots and fronts that emerge from an initial noise. It is the model used to study biological pattern formation, and PDEBench includes it as a hard problem because the two variables are coupled non-linearly <Cite id="takamoto2022" />. The case takes the activator, on a grid of {shapeText(m, lang)} values.
        </p>
        <p>
          Whoever explores these systems launches many simulations from different initial noises and compares the patterns that result. A reduced copy of the field is useful when each value of the activator has a bounded error and when the total amount of activator per zone, which is not conserved here because the reaction creates and destroys it, stays within a declared tolerance and does not drift.
        </p>
      </>
    ),
};

const variables: CaseSection = {
  id: 'variables',
  title: SECTION_TITLES.variables,
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          La variable codificada es el {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}, en una malla de {shapeText(m, lang)} valores ({count(m.domain.n_values, lang)} en total) sobre el cuadrado (-1, 1) por (-1, 1), con cada celda ponderada por su área. El archivo trae mil trayectorias de 101 pasos de tiempo con dos canales: el activador, que este caso mide, y el inhibidor. El artículo reduce una simulación de 512 por 512 a 128 por 128 para el entrenamiento.
        </p>
        <p>
          El eje de muestras es el par (trayectoria, paso de tiempo). La integral de una región es la suma del activador de sus celdas por el área; el activador no es una cantidad conservada, de modo que es un balance simple por región. Su sentido es práctico: el promedio del activador por zona es lo que un analista usa para describir el patrón, y no debe derivar.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}, on a grid of {shapeText(m, lang)} values ({count(m.domain.n_values, lang)} in all) over the square (-1, 1) by (-1, 1), each cell weighted by its area. The file holds one thousand trajectories of 101 time steps with two channels: the activator, which this case measures, and the inhibitor. The paper reduces a 512 by 512 simulation to 128 by 128 for training.
        </p>
        <p>
          The sample axis is the pair (trajectory, time step). The integral of a region is the sum of the activator of its cells times the area; the activator is not a conserved quantity, so this is a plain budget per region. Its sense is practical: the mean activator per zone is what an analyst uses to describe the pattern, and it must not drift.
        </p>
      </>
    ),
};

const formalization: CaseSection = {
  id: 'formalization',
  title: SECTION_TITLES.formalization,
  body: (m, lang) => (
    <>
      <p>
        {lang === 'es'
          ? 'El sistema acopla el activador u y el inhibidor v por difusión y por una reacción de FitzHugh-Nagumo:'
          : 'The system couples the activator u and the inhibitor v through diffusion and a FitzHugh-Nagumo reaction:'}{' '}
        <Cite id="takamoto2022" />
      </p>
      <Equation
        tex="\partial_t u = D_u(\partial_{xx}u+\partial_{yy}u) + R_u(u,v), \qquad \partial_t v = D_v(\partial_{xx}v+\partial_{yy}v) + R_v(u,v)"
        caption={lang === 'es' ? 'Difusión-reacción en 2D (Takamoto et al. 2022, ecuación 24): u es el activador, v el inhibidor, D_u y D_v sus coeficientes de difusión y R_u, R_v las funciones de reacción.' : 'Two-dimensional diffusion-reaction (Takamoto et al. 2022, equation 24): u is the activator, v the inhibitor, D_u and D_v their diffusion coefficients and R_u, R_v the reaction functions.'}
      />
      <Equation
        tex="R_u(u,v)=u-u^3-k-v,\qquad R_v(u,v)=u-v,\qquad k=5\times10^{-3},\; D_u=1\times10^{-3},\; D_v=5\times10^{-3}"
        caption={lang === 'es' ? 'Reacción de FitzHugh-Nagumo con los parámetros del artículo (ecuaciones 25 y 26): k es la constante de la reacción del activador.' : 'FitzHugh-Nagumo reaction with the parameters of the paper (equations 25 and 26): k is the constant of the activator reaction.'}
      />
      <p>
        {lang === 'es'
          ? 'El dominio es x e y en (-1, 1) y el tiempo en (0, 5]. La condición inicial es ruido normal estándar, u(0, x, y) con distribución normal de media cero y varianza uno, y la frontera es de no flujo (Neumann): D_u por la derivada normal de u y D_v por la de v se anulan en el borde. El artículo integra con volúmenes finitos y Runge-Kutta de cuarto orden.'
          : 'The domain is x and y in (-1, 1) and time in (0, 5]. The initial condition is standard normal noise, u(0, x, y) normally distributed with zero mean and unit variance, and the boundary is no-flow (Neumann): D_u times the normal derivative of u and D_v times that of v vanish at the edge. The paper integrates with finite volumes and fourth-order Runge-Kutta.'}
      </p>
      <p>
        {lang === 'es'
          ? `Lo que el caso agrega es lo que se mantiene del campo recuperado: la cota puntual del activador y la suma ponderada de cada región R, con w el área de la celda. Las cotas son ${bounds(m, lang)}.`
          : `What the case adds is what is kept of the recovered field: the pointwise bound of the activator and the weighted sum of each region R, with w the area of the cell. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="A_R(v) = \sum_{i\in R} w_i\, v_i, \qquad \bigl|A_R(v)-A_R(u)\bigr| \le \tau, \qquad \max_i |v_i-u_i|\le\varepsilon"
        caption={lang === 'es' ? 'A_R es la suma del activador por área en la región R, u el campo original del activador, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'A_R is the sum of the activator times area over region R, u the original activator field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
      />
    </>
  ),
};

const scope: CaseSection = {
  id: 'scope',
  title: SECTION_TITLES.scope,
  body: (m, lang) => (
    <>
      <p>
        <SplitSentence m={m} lang={lang} />{' '}
        {lang === 'es'
          ? 'Se corta por trayectoria, de modo que todos los pasos de una trayectoria quedan en una sola partición.'
          : 'It is cut by trajectory, so every step of a trajectory lands in one partition.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{ en: <>The licence allows adapting and redistributing with attribution, which is why the bundle is published (dataset record <Cite id="darus2022" />).</>, es: <>La licencia permite adaptar y redistribuir con atribución, y por eso se publica el paquete (registro del conjunto <Cite id="darus2022" />).</> }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: el inhibidor (otro campo de la misma simulación, que se describiría aparte); otros parámetros de difusión o reacción; otras condiciones de borde; una resolución mayor que 128 por 128; ni la predicción del patrón, que es la tarea de aprendizaje del conjunto. Los patrones de este sistema son finos, y el caso mide cuánto cuesta reproducirlos dentro de una cota, no si el patrón es el correcto.'
          : 'What the case does not test: the inhibitor (another field of the same simulation, which would be described separately); other diffusion or reaction parameters; other boundary conditions; a resolution above 128 by 128; nor the prediction of the pattern, which is the learning task of the dataset. The patterns of this system are fine, and the case measures what it costs to reproduce them within a bound, not whether the pattern is the right one.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The activator starts as white noise and organizes into patterns, so the early steps are close to noise, which has little structure for a description to exploit, and later steps carry patterns. Every bound is a fraction of one range that covers both kinds of step, so the same bound is a different share of the detail in an early and in a late step; read the table with that in mind.
    </p>
  ),
  es: (
    <p>
      El activador parte como ruido blanco y se organiza en patrones, así que los pasos iniciales se parecen al ruido, que ofrece poca estructura que una descripción pueda aprovechar, y los posteriores traen patrones. Cada cota es una fracción de un único rango que cubre ambos tipos de paso, de modo que la misma cota es una parte distinta del detalle en un paso inicial y en uno tardío; la tabla se lee con eso presente.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the patch view on a spot of the pattern, where the values change sign across a short distance, and at the field view of a step from the early part of a trajectory, which is close to noise. Then read the bits per value against the other fields of the benchmark in the comparison view.',
    es: 'Mire primero la vista del parche sobre una mancha del patrón, donde los valores cambian de signo en una distancia corta, y la vista del campo de un paso de la parte inicial de una trayectoria, que se parece al ruido. Luego lea los bits por valor frente a los otros campos del banco en la vista de comparación.',
  },
  ['takamoto2022', 'darus2022'],
);

export const diffreact: CaseWriteup = { caseId: 'diffreact', sections: [problem, variables, formalization, scope, variants, reading] };
