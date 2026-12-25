// Write-up of the case swe, the water depth of the PDEBench two-dimensional shallow-water radial dam break. The equations and
// the setup are the dataset paper's (Takamoto et al. 2022, appendix D.7); counts, range, bounds and licence come from the manifest.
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
          Una columna circular de agua se suelta de golpe en un estanque plano: es la rotura radial de una presa, y la superficie libre se propaga hacia afuera en un frente de onda. PDEBench la simula con las ecuaciones de aguas someras, el modelo estándar para flujos de superficie libre cuando la profundidad es pequeña frente a la escala horizontal <Cite id="takamoto2022" />. El caso toma la profundidad del agua en una malla regular de {shapeText(m, lang)} valores.
        </p>
        <p>
          Quien modela inundaciones, mareas o desembalses guarda miles de estados de la superficie, y de ellos le importa que la profundidad no se desvíe más de una cota en ningún punto y que el volumen de agua de cada zona siga siendo el del original, porque el volumen es lo que se conserva en estas ecuaciones.
        </p>
      </>
    ) : (
      <>
        <p>
          A circular column of water is released at once in a flat pond: this is the radial dam break, and the free surface spreads outward in a wave front. PDEBench simulates it with the shallow-water equations, the standard model of free-surface flow when the depth is small against the horizontal scale <Cite id="takamoto2022" />. The case takes the water depth on a grid of {shapeText(m, lang)} values.
        </p>
        <p>
          Whoever models floods, tides or reservoir releases stores thousands of states of the surface, and cares that the depth does not stray beyond a bound at any point and that the water volume of each zone stays that of the original, because volume is what these equations conserve.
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
          La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}, en una malla regular de {shapeText(m, lang)} valores ({count(m.domain.n_values, lang)} en total) sobre un dominio cuadrado de [-2,5; 2,5] por lado según el artículo, con cada celda ponderada por su área. El archivo trae mil trayectorias de 101 pasos de tiempo; el caso usa solo el canal de la profundidad.
        </p>
        <p>
          El eje de muestras es el par (trayectoria, paso de tiempo), numerado primero por trayectoria. La integral de una región es la profundidad por el área de sus celdas, es decir el volumen de agua de la región, en las unidades de longitud de la simulación (el artículo no declara una unidad de longitud para el dominio). Es la cantidad que las ecuaciones conservan, de modo que aquí el balance por región tiene sentido físico.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}, on a grid of {shapeText(m, lang)} values ({count(m.domain.n_values, lang)} in all) over a square domain of [-2.5, 2.5] on each side according to the paper, each cell weighted by its area. The file holds one thousand trajectories of 101 time steps; the case uses the depth channel only.
        </p>
        <p>
          The sample axis is the pair (trajectory, time step), numbered trajectory first. The integral of a region is the depth times the area of its cells, that is the water volume of the region, in the length units of the simulation (the paper declares no length unit for the domain). It is the quantity the equations conserve, so the budget per region has a physical meaning here.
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
          ? 'PDEBench simula el sistema hiperbólico de las aguas someras en dos dimensiones con el paquete PyClaw, un solver de volúmenes finitos:'
          : 'PDEBench simulates the two-dimensional hyperbolic shallow-water system with the PyClaw package, a finite-volume solver:'}{' '}
        <Cite id="takamoto2022" />
      </p>
      <Equation
        tex="\begin{aligned} \partial_t h + \partial_x(hu) + \partial_y(hv) &= 0,\\ \partial_t(hu) + \partial_x\!\left(u^2 h + \tfrac12 g_r h^2\right) + \partial_y(uvh) &= -g_r h\,\partial_x b,\\ \partial_t(hv) + \partial_y\!\left(v^2 h + \tfrac12 g_r h^2\right) + \partial_x(uvh) &= -g_r h\,\partial_y b \end{aligned}"
        caption={lang === 'es' ? 'Aguas someras en 2D (Takamoto et al. 2022, ecuaciones 20a a 20c): h es la profundidad del agua, u y v las velocidades horizontal y vertical, hu y hv las cantidades de movimiento por dirección, g_r la aceleración de la gravedad y b la batimetría. La primera ecuación es la conservación del volumen de agua.' : 'Two-dimensional shallow water (Takamoto et al. 2022, equations 20a to 20c): h is the water depth, u and v the horizontal and vertical velocities, hu and hv the momentum per direction, g_r the gravitational acceleration and b the bathymetry. The first equation is the conservation of the water volume.'}
      />
      <p>
        {lang === 'es'
          ? 'El problema que se incluye es la rotura radial de una presa sobre el cuadrado de lado cinco, con la altura inicial en forma de un montículo circular en el centro:'
          : 'The problem included is the radial dam break on the square of side five, with the initial height a circular bump at the centre:'}
      </p>
      <Equation
        tex="\Omega=[-2.5,\,2.5]^2, \qquad h(t{=}0,x,y)=\begin{cases}2.0, & \sqrt{x^2+y^2}\le r\\ 1.0, & \sqrt{x^2+y^2}> r\end{cases}, \qquad r\sim\mathcal{U}(0.3,\,0.7)"
        caption={lang === 'es' ? 'Condición inicial (ecuación 21 del artículo): sqrt(x^2+y^2) es la distancia al centro del dominio, r el radio de la columna, sorteado de forma uniforme entre 0,3 y 0,7 en cada trayectoria, 2,0 la altura dentro de la columna y 1,0 el nivel fuera de ella. El artículo escribe la desigualdad con r y la distancia intercambiadas; aquí se lee como lo dice su texto, un montículo circular en el centro.' : 'Initial condition (equation 21 of the paper): sqrt(x^2+y^2) is the distance to the centre of the domain, r the radius of the column, drawn uniformly between 0.3 and 0.7 for each trajectory, 2.0 the height inside the column and 1.0 the level outside it. The paper prints the inequality with r and the distance exchanged; it is read here as its text says, a circular bump at the centre.'}
      />
      <p>
        {lang === 'es'
          ? `Lo que el caso agrega es lo que se conserva del campo recuperado v: la cota puntual y el volumen de agua de cada región R, con w el área de la celda. Las cotas son ${bounds(m, lang)}.`
          : `What the case adds is what is kept of the recovered field v: the pointwise bound and the water volume of each region R, with w the area of the cell. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="V_R(v) = \sum_{i\in R} w_i\, v_i, \qquad \bigl|V_R(v)-V_R(h)\bigr| \le \tau, \qquad \max_i |v_i - h_i| \le \varepsilon"
        caption={lang === 'es' ? 'V_R es el volumen de agua de la región R (profundidad por área de celda), h el campo original, v el recuperado, tau la tolerancia del volumen de cada región y eps la cota puntual.' : 'V_R is the water volume of region R (depth times cell area), h the original field, v the recovered one, tau the tolerance of the volume of each region and eps the pointwise bound.'}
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
          ? 'De una trayectoria a otra de este conjunto solo cambia el radio de la presa, y la malla lo redondea: sus 1.000 trayectorias son 81 flujos distintos, cada uno repetido en 1 a 38 trayectorias idénticas. Por eso la partición toma flujos completos: de cada siete, en el orden en que aparecen en el archivo, uno va a validación y uno a prueba, con todas sus trayectorias y pasos de tiempo, y ningún campo de prueba tiene una copia en entrenamiento. Los campos de evaluación son tres pasos de tiempo de cada uno de los 12 flujos de prueba. Los radios están muy juntos, así que un método aprendido interpola aquí entre vecinos: el campo de entrenamiento más cercano a uno evaluado difiere de él entre 0,011 y 0,050 m en su peor valor.'
          : 'Only the radius of the dam changes from one trajectory of this dataset to another, and the grid rounds it: its 1,000 trajectories are 81 different flows, each repeated in 1 to 38 identical trajectories. The split therefore takes whole flows: of every seven, in the order in which they appear in the file, one goes to validation and one to test, with all their trajectories and time steps, and no test field has a copy in training. The evaluation fields are three time steps of each of the 12 test flows. The radii are close together, so a learned method interpolates between neighbours here: the training field closest to an evaluated one differs from it by 0.011 to 0.050 m at its worst value.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{ en: <>The licence allows adapting and redistributing with attribution, which is why the bundle is published (dataset record <Cite id="darus2022" />).</>, es: <>La licencia permite adaptar y redistribuir con atribución, y por eso se publica el paquete (registro del conjunto <Cite id="darus2022" />).</> }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: otras condiciones de borde u otra batimetría que las de este conjunto; el campo de velocidades (solo se mide la profundidad, y cada componente de un campo vectorial se describiría por separado); mallas más finas que la de 128 por 128; ni la predicción de la evolución, que es la tarea de aprendizaje del conjunto.'
          : 'What the case does not test: boundary conditions or bathymetry other than those of this dataset; the velocity field (only the depth is measured, and each component of a vector field would be described separately); grids finer than 128 by 128; nor the prediction of the evolution, which is the learning task of the dataset.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The field is flat water with a moving front, so most values sit at the rest level and cost few bits, and what the bound changes is how sharply the front must be resolved. Since the bound is a fraction of the depth range, the loosest variant tolerates a front smeared over several cells, while the tightest asks every cell on the front to be within a very small part of the depth.
    </p>
  ),
  es: (
    <p>
      El campo es agua plana con un frente que se mueve, así que la mayoría de los valores está en el nivel de reposo y cuesta pocos bits, y lo que cambia la cota es cuán nítido debe resolverse el frente. Como la cota es una fracción del rango de profundidad, la variante más holgada tolera un frente difuminado en varias celdas, y la más estricta pide que cada celda del frente quede dentro de una parte muy pequeña de la profundidad.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the front of the wave in the field view and at where the largest errors sit in the error colour map: they gather on the front, where the depth changes fastest. Then compare the volume error over its tolerance across the three bounds.',
    es: 'Mira primero el frente de la onda en la vista del campo y dónde están los mayores errores en el mapa de color del error: se juntan en el frente, donde la profundidad cambia más rápido. Luego compara el error de volumen sobre su tolerancia en las tres cotas.',
  },
);

export const swe: CaseWriteup = { caseId: 'swe', sections: [problem, variables, formalization, scope, variants, reading] };
