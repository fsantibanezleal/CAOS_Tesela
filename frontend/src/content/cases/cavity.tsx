// Write-up of the case cavity, the x-velocity of the CFDBench lid-driven cavity flow. The equations, the operating parameters and
// the grid are the dataset paper's (Luo et al. 2023, sections 3.1 and 3.2, appendix E.1); counts, range, bounds and licence come
// from the manifest. The reader builds its grid with unit spacing, and the write-up says what that means for the integrals.
import { Cite, Equation } from '@fasl-work/caos-app-shell';
import type { CaseSection, CaseWriteup } from './types';
import { LicenceParagraph, SECTION_TITLES, SplitSentence, UnitSpacingNote, bounds, count, n, readingSection, shapeText, variantsSection } from './shared';

const problem: CaseSection = {
  id: 'problem',
  title: SECTION_TITLES.problem,
  body: (m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          Un fluido llena un recipiente rectangular cerrado (cuadrado en la corrida base) cuya tapa se desliza con velocidad constante y arrastra al fluido por viscosidad hasta formar un vórtice principal y vórtices secundarios en las esquinas. La cavidad con tapa deslizante es un problema de referencia para verificar métodos de mecánica de fluidos computacional, y tiene usos como el recubrimiento de superficies y el flujo oceánico impulsado por el viento <Cite id="luo2023" />. El caso toma la componente x de la velocidad, en una malla regular de {shapeText(m, lang)} valores.
        </p>
        <p>
          Quien entrena o evalúa modelos sustitutos de estos flujos maneja muchas corridas con distintas velocidades de tapa, propiedades del fluido y geometrías. Un campo reducido sirve si cada velocidad guardada se desvía a lo más una cota del original, y si los balances por región se mantienen dentro de una tolerancia declarada, aunque aquí los balances son sumas por celda y no una magnitud física, como se explica abajo.
        </p>
      </>
    ) : (
      <>
        <p>
          A fluid fills a closed rectangular container (square in the baseline run) whose lid slides at constant speed and drags the fluid by viscosity until a main vortex and secondary vortices in the corners form. The lid-driven cavity is a standard problem for verifying methods of computational fluid dynamics, with uses such as surface coating and wind-driven ocean flow <Cite id="luo2023" />. The case takes the x component of the velocity, on a grid of {shapeText(m, lang)} values.
        </p>
        <p>
          Whoever trains or evaluates surrogate models of these flows handles many runs with different lid speeds, fluid properties and geometries. A reduced copy of the field is useful when every stored velocity departs from the original by at most a bound, and when the region budgets stay within a declared tolerance, although here the budgets are sums over cells and not a physical quantity, as explained below.
        </p>
      </>
    ),
};

const variables: CaseSection = {
  id: 'variables',
  title: SECTION_TITLES.variables,
  body: (m, lang) => (
    <>
      {lang === 'es' ? (
        <>
          <p>
            La variable codificada es la componente {m.variable.name} de la velocidad ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}, en una malla regular de {shapeText(m, lang)} valores ({count(m.domain.n_values, lang)} en total). El conjunto interpola la salida del solver a 64 por 64 celdas; el valor de cada celda es el promedio de los puntos del solver que caen en ella, y las celdas vacías se llenan con el promedio de las vecinas. La primera dimensión del arreglo es y, y la tapa es su última fila, que la vista del campo dibuja abajo.
          </p>
          <p>
            Cada corrida cambia una condición: la velocidad de la tapa (de 1 a 50 m/s), las propiedades del fluido (densidad y viscosidad) o la geometría, donde el largo y el ancho toman cada uno uno de los valores 0,01, 0,02, 0,03, 0,04 y 0,05 m; la corrida base tiene un recipiente de 0,01 por 0,01 m, tapa a 10 m/s, densidad de 1 kg/m3 y viscosidad de 1e-5 Pa s <Cite id="luo2023" />. Los archivos de metadatos de las corridas de geometría declaran otra velocidad de tapa y otro fluido que el artículo; sus campos muestran la tapa de la corrida base, así que esta página sigue al artículo y a los campos. Como el rango de valores lo fija la corrida de tapa más rápida, una cota que es una fracción del rango es grande para una corrida lenta. El eje de muestras es el par (corrida, paso de tiempo), con un paso de 0,1 s entre cuadros.
          </p>
        </>
      ) : (
        <>
          <p>
            The coded variable is the {m.variable.name} component of the velocity ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}, on a grid of {shapeText(m, lang)} values ({count(m.domain.n_values, lang)} in all). The dataset interpolates the solver output to 64 by 64 cells; the value of each cell is the average of the solver points that fall in it, and empty cells are filled with the average of their neighbours. The first dimension of the array is y, and the lid is its last row, which the field view draws at the bottom.
          </p>
          <p>
            Each run changes one condition: the lid speed (from 1 to 50 m/s), the properties of the fluid (density and viscosity) or the geometry, where the length and the width each take one of 0.01, 0.02, 0.03, 0.04 and 0.05 m; the baseline run has a container of 0.01 by 0.01 m, a lid at 10 m/s, density of 1 kg/m3 and viscosity of 1e-5 Pa s <Cite id="luo2023" />. The metadata files of the geometry runs declare another lid speed and another fluid than the paper; their fields show the lid of the baseline run, so this page follows the paper and the fields. Since the value range is set by the fastest-lid run, a bound that is a fraction of the range is large for a slow run. The sample axis is the pair (run, time step), with a step of 0.1 s between frames.
          </p>
        </>
      )}
      <UnitSpacingNote lang={lang} what={{ en: 'not a mass, an energy or a flux', es: 'no una masa, una energía ni un flujo' }} />
      <p>
        {lang === 'es'
          ? 'El dominio físico es el de cada corrida: largo y ancho de 0,01 a 0,05 m cada uno, con una celda de largo/64 por ancho/64 según la construcción del artículo (apéndice E.1), de modo que el espaciado físico cambia de una corrida a otra y puede diferir entre las dos direcciones, y la malla del caso no lo lleva.'
          : 'The physical domain is that of each run: a length and a width of 0.01 to 0.05 m each, with a cell of length/64 by width/64 by the construction in the paper (appendix E.1), so the physical spacing changes from one run to another and can differ between the two directions, and the grid of the case does not carry it.'}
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
          ? 'CFDBench trata el fluido como newtoniano e incompresible, con las ecuaciones de continuidad y de cantidad de movimiento en dos dimensiones, resueltas con ANSYS Fluent '
          : 'CFDBench treats the fluid as Newtonian and incompressible, with the two-dimensional continuity and momentum equations, solved with ANSYS Fluent '}
        <Cite id="luo2023" />:
      </p>
      <Equation
        tex="\begin{aligned} \partial_x u + \partial_y v &= 0,\\ \partial_t u + u\,\partial_x u + v\,\partial_y u &= -\tfrac{1}{\rho}\partial_x p + \tfrac{\mu}{\rho}\bigl(\partial_{xx}u+\partial_{yy}u\bigr),\\ \partial_t v + u\,\partial_x v + v\,\partial_y v &= -\tfrac{1}{\rho}\partial_y p + \tfrac{\mu}{\rho}\bigl(\partial_{xx}v+\partial_{yy}v\bigr) \end{aligned}"
        caption={lang === 'es' ? 'Navier-Stokes incompresible en 2D (Luo et al. 2023, ecuación 2): u y v son las componentes x e y de la velocidad, p la presión, rho la densidad y mu la viscosidad dinámica; en la frontera (u, v) es constante, con la tapa moviéndose a la velocidad u_top y las otras tres paredes en reposo. El caso codifica u.' : 'Incompressible Navier-Stokes in 2D (Luo et al. 2023, equation 2): u and v are the x and y components of the velocity, p the pressure, rho the density and mu the dynamic viscosity; on the boundary (u, v) is constant, with the lid moving at the speed u_top and the other three walls at rest. The case codes u.'}
      />
      <p>
        {lang === 'es'
          ? `Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual y la suma de cada región R, con w el peso de la celda, que en este caso es uno. Las cotas son ${bounds(m, lang)}.`
          : `What the case adds is what is kept of the recovered field v: the pointwise bound and the sum over each region R, with w the weight of the cell, which in this case is one. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="S_R(v) = \sum_{i\in R} v_i, \qquad \bigl|S_R(v)-S_R(u)\bigr| \le \tau, \qquad \max_i |v_i-u_i|\le\varepsilon"
        caption={lang === 'es' ? 'S_R es la suma de los valores de las celdas de la región R (peso uno por celda, en unidades de índice, no una integral física), u el campo original, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'S_R is the sum of the values of the cells of region R (weight one per cell, in index units, not a physical integral), u the original field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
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
          ? 'El archivo lista las corridas por tipo (condiciones de borde, geometrías y propiedades del fluido) y, dentro de cada tipo, por parámetro; por eso su último tramo es un solo rincón de los parámetros. El conjunto varía por separado la densidad y la viscosidad, pero la velocidad depende de ellas solo por el número de Reynolds: sus 158 corridas son 108 flujos, y 30 de ellos aparecen en dos a seis corridas, que son copias salvo una escala. Por eso la partición toma flujos completos. De cada diez flujos de un tipo, en ese orden, uno va a validación y uno a prueba, con todas sus corridas: cada partición tiene los tres tipos y ningún campo de prueba tiene una copia en el entrenamiento. Las corridas duran distinto, de modo que las muestras no guardan la proporción de los flujos. Cada uno de los 10 flujos de prueba aporta tres o cuatro campos de evaluación de su primera corrida, a un paso constante que termina en su último cuadro y sin su condición inicial; los cuadros de una misma corrida se parecen, y las medianas del caso se leen con esa salvedad. Los parámetros están muestreados de forma densa, así que un método aprendido interpola aquí entre vecinos: salvo una escala, el campo de entrenamiento más cercano a uno de evaluación difiere de él entre 0,2 y 4,6 por ciento (L2 relativa) en los recipientes cuadrados y entre 29 y 39 por ciento en los dos de otra forma.'
          : 'The archive lists the runs by kind (boundary conditions, geometries and fluid properties) and, within a kind, by parameter, so its last stretch is a single corner of the parameters. The dataset varies density and viscosity apart, but the velocity depends on them only through the Reynolds number: its 158 runs are 108 flows, and 30 of them appear in two to six runs, which are copies up to a scale. The split therefore takes whole flows. Of every ten flows of a kind, in that order, one goes to validation and one to test, with all its runs: each partition holds the three kinds, and no test field has a copy in training. Runs differ in length, so the samples do not keep the proportion of the flows. Each of the 10 test flows gives three or four evaluation fields from its first run, at a constant step that ends at its last frame and without its initial condition; frames of one run resemble each other, and the medians of the case are read with that caveat. The parameters are sampled densely, so a learned method interpolates between neighbours here: up to a scale, the closest training field to an evaluation one differs from it by 0.2 to 4.6 percent (relative L2) in the square containers and by 29 to 39 percent in the two of another shape.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{ en: 'The licence is a software licence applied to the data by its tag on the hosting site; it allows redistribution with its notices, which is why the bundle is published.', es: 'La licencia es una licencia de software aplicada a los datos por su etiqueta en el sitio de alojamiento; permite redistribuir con sus avisos, y por eso se publica el paquete.' }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: la componente y de la velocidad ni la presión; los otros tres problemas de CFDBench (tubo, presa y cilindro); el flujo a resolución distinta de 64 por 64; la salida original del solver, que no se interpoló; ni una cantidad física integrada, porque las integrales de este caso son sumas por celda.'
          : 'What the case does not test: the y component of the velocity or the pressure; the other three problems of CFDBench (tube, dam and cylinder); the flow at a resolution other than 64 by 64; the original solver output, which was not interpolated; nor a physical integrated quantity, because the integrals of this case are sums over cells.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The velocity is smooth inside the cavity and changes sharply in the thin layer next to the lid and in the corners. The range runs from a negative return flow to the lid speed, so each bound is a fraction of a wide range: the loosest variant lets a value of a slow run move by a large share of its own speed. Compare the three rows through the largest error over eps, which stays below one at every bound, and read the bits per value as the cost of keeping the thin layer within the bound.
    </p>
  ),
  es: (
    <p>
      La velocidad es suave dentro de la cavidad y cambia con fuerza en la capa delgada junto a la tapa y en las esquinas. El rango va desde un flujo de retorno negativo hasta la velocidad de la tapa, de modo que cada cota es una fracción de un rango ancho: la variante más holgada deja que un valor de una corrida lenta se mueva una parte grande de su propia velocidad. Compara las tres filas por el mayor error sobre eps, que queda bajo uno en cada cota, y lee los bits por valor como el costo de mantener la capa delgada dentro de la cota.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the field view of a run with a fast lid: the shear layer next to the lid, which this view draws at the bottom, and the main vortex, and then at the error colour map, where the largest errors should sit in that layer. Remember when reading integral errors that the sums are in index units.',
    es: 'Mira primero la vista del campo de una corrida con tapa rápida: la capa de cizalle junto a la tapa, que esta vista dibuja abajo, y el vórtice principal, y luego el mapa de color del error, donde los mayores errores deben estar en esa capa. Al leer los errores de integral recuerda que las sumas están en unidades de índice.',
  },
);

export const cavity: CaseWriteup = { caseId: 'cavity', sections: [problem, variables, formalization, scope, variants, reading] };
