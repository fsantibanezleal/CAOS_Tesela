// Write-up of the case darcy, the pressure of the PDEBench two-dimensional Darcy flow. The physics is the dataset paper's
// (Takamoto et al. 2022, appendix D.4); the counts, the range, the bounds and the licence are read from the case manifest.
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
          Un fluido atraviesa un medio poroso cuya permeabilidad cambia de un punto a otro de forma aleatoria. En régimen estacionario, la presión queda fijada por esa permeabilidad y por la fuente: es el flujo de Darcy en el cuadrado unitario que PDEBench incluye como problema elíptico estacionario <Cite id="takamoto2022" />. El caso toma la presión de una realización, en una malla de {shapeText(m, lang)} valores.
        </p>
        <p>
          Quien simula acuíferos, yacimientos o rellenos porosos necesita miles de realizaciones de la permeabilidad para medir incertidumbre, y cada una deja un campo de presión que hay que guardar y revisar después. Un campo reducido sirve si el error de cada valor está acotado y si los balances por región, que aquí son suma de presiones y no una ley de conservación, se mantienen dentro de una tolerancia declarada.
        </p>
      </>
    ) : (
      <>
        <p>
          A fluid crosses a porous medium whose permeability varies at random from point to point. In steady state the pressure is fixed by that permeability and by the source: this is the Darcy flow on the unit square that PDEBench includes as its steady elliptic problem <Cite id="takamoto2022" />. The case takes the pressure of one draw, on a grid of {shapeText(m, lang)} values.
        </p>
        <p>
          Whoever simulates aquifers, reservoirs or porous fills needs thousands of draws of the permeability to measure uncertainty, and each leaves a pressure field to store and revisit. A reduced copy of the field is useful when the error of every value is bounded and when the region budgets, which here are sums of pressure and not a conservation law, stay within a declared tolerance.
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
          La variable codificada es la {m.variable.name} ({m.variable.unit}): la solución u del problema, con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)} en el conjunto del caso. El archivo trae además la permeabilidad de la misma realización, que no se mide aquí. La malla es de {shapeText(m, lang)} valores ({count(m.domain.n_values, lang)} en total) sobre el cuadrado unitario, y cada celda pesa su área. La presión carece de unidad física en el conjunto (es adimensional).
        </p>
        <p>
          El eje de muestras son las realizaciones: cada una es un campo independiente, sin orden temporal. La integral de una región es la suma de la presión de sus celdas por el área de la celda. En este problema esa suma no es una cantidad conservada; es un balance simple de la presión por región, y el caso la mantiene porque un usuario que promedia la presión por zona obtiene así el mismo promedio del original.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the {m.variable.name} ({m.variable.unit}): the solution u of the problem, with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)} over the case. The file also carries the permeability of the same draw, which is not measured here. The grid has {shapeText(m, lang)} values ({count(m.domain.n_values, lang)} in all) on the unit square, and each cell is weighted by its area. The pressure has no physical unit in the dataset (it is dimensionless).
        </p>
        <p>
          The sample axis is the draws: each one is an independent field with no time order. The integral of a region is the sum of the pressure of its cells times the cell area. In this problem that sum is not a conserved quantity; it is a plain budget of the pressure per region, and the case keeps it because a user who averages the pressure by zone then gets the same average as from the original.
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
          ? 'PDEBench resuelve el flujo de Darcy estacionario sobre el cuadrado unitario, con la permeabilidad a(x) como entrada y una fuente constante beta (el conjunto de este caso usa beta igual a 1,0):'
          : 'PDEBench solves the steady Darcy flow on the unit square, with the permeability a(x) as input and a constant source beta (this case uses the dataset with beta equal to 1.0):'}
      </p>
      <Equation
        tex="-\nabla\cdot\bigl(a(x)\,\nabla u(x)\bigr) = \beta,\quad x\in(0,1)^2, \qquad u(x)=0,\quad x\in\partial(0,1)^2"
        caption={lang === 'es' ? 'Flujo de Darcy estacionario (Takamoto et al. 2022, ecuaciones 13 y 14): u es la presión, a(x) la permeabilidad aleatoria, beta la fuente constante y la frontera del cuadrado tiene presión cero.' : 'Steady Darcy flow (Takamoto et al. 2022, equations 13 and 14): u is the pressure, a(x) the random permeability, beta the constant source, and the boundary of the square has zero pressure.'}
      />
      <p>
        {lang === 'es'
          ? 'En lugar de resolver la ecuación directamente, los autores la resuelven evolucionando en el tiempo, desde un campo inicial aleatorio, hasta el estado estacionario:'
          : 'Instead of solving the equation directly, the authors solve it by evolving in time, from a random initial field, until the steady state:'}{' '}
        <Cite id="takamoto2022" />
      </p>
      <Equation
        tex="\partial_t u(x,t) - \nabla\cdot\bigl(a(x)\,\nabla u(x,t)\bigr) = \beta,\quad x\in(0,1)^2"
        caption={lang === 'es' ? 'Evolución hacia el estado estacionario (ecuación 15 del artículo): u(x,t) es la presión en el instante t y el límite de t grande es la solución de la ecuación anterior.' : 'Evolution to the steady state (equation 15 of the paper): u(x,t) is the pressure at time t and its large-time limit is the solution of the equation above.'}
      />
      <p>
        {lang === 'es'
          ? `Lo que el caso agrega es la definición de lo que se conserva del campo recuperado v: el error puntual y la suma ponderada por región R, con el peso w de cada celda (su área). Las cotas son ${bounds(m, lang)}.`
          : `What the case adds is the definition of what is kept of the recovered field v: the pointwise error and the weighted sum over each region R, with the weight w of each cell (its area). The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="I_R(v) = \sum_{i\in R} w_i\, v_i, \qquad w_i = \Delta x\,\Delta y, \qquad \bigl|I_R(v) - I_R(u)\bigr| \le \tau"
        caption={lang === 'es' ? 'Balance de presión por región: I_R es la suma de la presión de las celdas de R por su área (Delta x por Delta y), u el campo original, v el recuperado y tau la tolerancia de la región.' : 'Pressure budget per region: I_R is the sum of the pressure of the cells of R times their area (Delta x times Delta y), u the original field, v the recovered one and tau the tolerance of the region.'}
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
          ? 'El archivo no trae partición propia; las realizaciones son independientes, así que cortar por orden de archivo no filtra información de una a otra.'
          : 'The file has no split of its own; the draws are independent, so cutting in file order leaks nothing from one to another.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{ en: <>The licence allows adapting and redistributing with attribution, which is why the bundle is published (dataset record <Cite id="darus2022" />).</>, es: <>La licencia permite adaptar y redistribuir con atribución, y por eso se publica el paquete (registro del conjunto <Cite id="darus2022" />).</> }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: un solo valor de la fuente (beta) y un solo tipo de permeabilidad aleatoria; ningún otro campo del problema (no se mide la permeabilidad); ninguna otra resolución; ni la predicción de la presión a partir de la permeabilidad, que es la tarea de aprendizaje del conjunto y no la de Tesela.'
          : 'What the case does not test: a single value of the source (beta) and a single kind of random permeability; no other field of the problem (the permeability is not measured); no other resolution; nor the prediction of the pressure from the permeability, which is the learning task of the dataset and not the task of Tesela.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The pressure is smooth, so a loose bound needs few bits per value and each tenfold tightening adds a roughly constant number of bits, as the first column of numbers shows. The bound is a fraction of the range of the pressure, and the tolerance of a region shrinks with it, so the tightest variant asks the recovery to hold the area sums to a very small share of the pressure.
    </p>
  ),
  es: (
    <p>
      La presión es suave, así que una cota holgada necesita pocos bits por valor y cada reducción por diez agrega una cantidad de bits más o menos constante, como muestra la primera columna de números. La cota es una fracción del rango de la presión y la tolerancia de una región baja con ella, de modo que la variante más estricta pide a la recuperación mantener las sumas por área en una parte muy pequeña de la presión.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the error view with the colour scale from -1 to 1: the error should look like fine, unstructured noise, with no pattern that follows the permeability. Then read the integral error over its tolerance in the table of the bounds: a value near but below one means the region budgets are kept at the edge of what was promised.',
    es: 'Mire primero la vista del error con la escala de color de -1 a 1: el error debe verse como ruido fino y sin estructura, sin un patrón que siga a la permeabilidad. Luego lea el error de integral sobre su tolerancia en la tabla de las cotas: un valor cercano a uno pero menor significa que los balances por región se mantienen al borde de lo prometido.',
  },
  ['takamoto2022', 'darus2022'],
);

export const darcy: CaseWriteup = { caseId: 'darcy', sections: [problem, variables, formalization, scope, variants, reading] };
