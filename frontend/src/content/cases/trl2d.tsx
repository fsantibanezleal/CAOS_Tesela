// Write-up of the case trl2d, the density of the two-dimensional turbulent radiative layer of The Well. The equations and the
// setup are the dataset page's and the collection paper's (Ohana et al. 2024, appendix C.15); what the three-dimensional runs of
// the simulations' paper (Fielding et al. 2020) set up is said as theirs. Counts, range, bounds and licence come from the manifest.
import { Cite, Equation } from '@fasl-work/caos-app-shell';
import type { CaseSection, CaseWriteup } from './types';
import { LicenceParagraph, SECTION_TITLES, SplitSentence, bounds, count, n, readingSection, shapeText, variantsSection } from './shared';

const problem: CaseSection = {
  id: 'problem',
  title: SECTION_TITLES.problem,
  body: (_m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          En el gas que rodea a las galaxias y en el medio interestelar, nubes de gas frío y denso se mueven a través de un gas caliente y tenue. En la interfaz, la inestabilidad de Kelvin-Helmholtz produce turbulencia que mezcla las dos fases; el gas intermedio que así se forma no está en equilibrio térmico, se enfría por radiación y pasa a la fase fría, de modo que hay un flujo neto de masa de la fase caliente a la fría <Cite id="thewelltrl2d" />. The Well publica simulaciones de esta capa turbulenta radiativa en dos dimensiones <Cite id="ohana2024" />, y el artículo asociado la estudia con simulaciones en tres dimensiones <Cite id="fielding2020" />. El caso toma la densidad del gas.
        </p>
        <p>
          La decisión que sirve este caso es de almacenamiento y de uso posterior: una campaña de simulación produce muchos campos como este, y quien los analiza después necesita saber cuánto error tiene cada valor y si la masa de cada región sigue siendo la del original. Un compresor que solo promete un error por valor no responde la segunda pregunta; Tesela codifica el campo con una cota puntual y además mantiene cada integral de región dentro de su tolerancia.
        </p>
      </>
    ) : (
      <>
        <p>
          In the gas around galaxies and in the interstellar medium, clouds of cold dense gas move through a hot dilute gas. At the interface the Kelvin-Helmholtz instability produces turbulence that mixes the two phases; the intermediate gas formed this way is not in thermal equilibrium, cools by radiation and joins the cold phase, so there is a net flux of mass from the hot phase to the cold one <Cite id="thewelltrl2d" />. The Well publishes simulations of this turbulent radiative layer in two dimensions <Cite id="ohana2024" />, and the associated paper studies it with runs in three dimensions <Cite id="fielding2020" />. The case takes the gas density.
        </p>
        <p>
          The decision this case serves is storage and later use: a simulation campaign produces many fields like this one, and whoever analyses them afterwards needs to know how far each value can be off and whether the mass of each region is still that of the original. A compressor that promises only a per-value error does not answer the second question; Tesela codes the field within a pointwise bound and also keeps every region integral within its tolerance.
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
          La variable codificada es la densidad del gas, en unidades del código (la simulación es adimensional), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)} en el conjunto del caso. La malla es cartesiana y uniforme, de {shapeText(m, lang)} valores en el orden x por y ({count(m.domain.n_values, lang)} en total), sobre x en [-0,5; 0,5] e y en [-1; 2] <Cite id="thewelltrl2d" />, y cada celda pesa su área, calculada a partir de las coordenadas del archivo. El conjunto trae además la presión y la velocidad; este caso usa solo la densidad.
        </p>
        <p>
          Cada corrida guarda 101 instantes, de t = 0 a t = 159,7033 en tiempo adimensional, separados por 1,597033, y los tiempos de enfriamiento son 0,03, 0,06, 0,1, 0,18, 0,32, 0,56, 1,00, 1,78 y 3,16 <Cite id="thewelltrl2d" />. El eje de muestras es el par (corrida, instante). La integral de una región es la suma de la densidad de sus celdas por el área de cada una: la masa de la región por unidad de profundidad, en unidades del código.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the gas density, in code units (the simulation is dimensionless), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)} over the case. The grid is uniform and Cartesian, of {shapeText(m, lang)} values in the order x by y ({count(m.domain.n_values, lang)} in all), over x in [-0.5, 0.5] and y in [-1, 2] <Cite id="thewelltrl2d" />, and each cell weighs its area, computed from the coordinates of the file. The dataset also carries pressure and velocity; this case uses the density only.
        </p>
        <p>
          Each run stores 101 instants, from t = 0 to t = 159.7033 in dimensionless time, 1.597033 apart, and the cooling times are 0.03, 0.06, 0.1, 0.18, 0.32, 0.56, 1.00, 1.78 and 3.16 <Cite id="thewelltrl2d" />. The sample axis is the pair (run, instant). The integral of a region is the sum of the density of its cells times the area of each: the mass of the region per unit depth, in code units.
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
          ? 'El conjunto resuelve con Athena++ las ecuaciones de un fluido compresible con un término de energía que retira calor, con condiciones periódicas en x y de gradiente nulo en y'
          : 'The dataset solves with Athena++ the equations of a compressible fluid with an energy term that removes heat, periodic in x and with zero gradient in y'}{' '}
        <Cite id="thewelltrl2d" />:
      </p>
      <Equation
        tex="\begin{aligned} \partial_t\rho + \nabla\cdot(\rho\,\mathbf{v}) &= 0,\\ \partial_t(\rho\,\mathbf{v}) + \nabla\cdot(\rho\,\mathbf{v}\mathbf{v} + P) &= 0,\\ \partial_t E + \nabla\cdot\bigl((E+P)\,\mathbf{v}\bigr) &= -\frac{E}{t_{\rm cool}}, \qquad E=\frac{P}{\gamma-1},\quad \gamma=5/3 \end{aligned}"
        caption={lang === 'es' ? 'Las ecuaciones como las imprimen la página del conjunto y Ohana et al. 2024 (apéndice C.15): rho es la densidad, v la velocidad en dos dimensiones, P la presión, E la energía que dan como total, t_cool el tiempo de enfriamiento y gamma el índice adiabático. La primera es la conservación de la masa, y es la que el caso mantiene por región.' : 'The equations as the dataset page and Ohana et al. 2024 (appendix C.15) print them: rho is the density, v the two-dimensional velocity, P the pressure, E the energy they call total, t_cool the cooling time and gamma the adiabatic index. The first one is the conservation of mass, and it is what the case keeps per region.'}
      />
      <p>
        {lang === 'es'
          ? 'El artículo de las simulaciones describe el montaje en sus corridas tridimensionales: gas frío y denso y gas caliente y tenue en equilibrio de presión, en movimiento relativo, con la inestabilidad sembrada por un ruido pequeño, y una curva de enfriamiento que alcanza su máximo a la temperatura intermedia '
          : 'The simulations\u2019 paper describes the setup of its three-dimensional runs: cold dense gas and hot dilute gas in pressure equilibrium, in relative motion, with the instability seeded by small noise, and a cooling curve that peaks at the intermediate temperature '}
        <Cite id="fielding2020" />.
        {lang === 'es'
          ? ` Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual y la masa de cada región R, con w el área de la celda. Las cotas son ${bounds(m, lang)}.`
          : ` What the case adds is what is kept of the recovered field v: the pointwise bound and the mass of each region R, with w the area of the cell. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="M_R(v)=\sum_{i\in R} w_i\, v_i, \qquad \bigl|M_R(v)-M_R(u)\bigr|\le\tau, \qquad \max_i|v_i-u_i|\le\varepsilon"
        caption={lang === 'es' ? 'M_R es la masa por unidad de profundidad de la región R (densidad por área de celda), u el campo original, v el recuperado, w_i el área de la celda i, tau la tolerancia de cada región y eps la cota puntual.' : 'M_R is the mass per unit depth of region R (density times cell area), u the original field, v the recovered one, w_i the area of cell i, tau the tolerance of each region and eps the pointwise bound.'}
      />
      <Equation
        tex="v_i = v^{0}_i + \operatorname{clip}(\lambda_R,\, -b_i,\, b_i), \qquad \sum_{i\in R} w_i\, v_i = \hat{m}_R"
        caption={lang === 'es' ? 'La proyección certificada: v0_i es el valor que decodifica el códec base, lambda_R el único multiplicador de la región R, b_i el semiancho de la caja del valor i (una fracción de eps, o cero para un valor guardado exactamente), w_i el área de la celda y m_R la integral cuantizada que lleva el flujo para la región.' : 'The certified projection: v0_i is the value the base codec decodes, lambda_R the single multiplier of region R, b_i the half-width of the box of value i (a share of eps, or zero for a value stored exactly), w_i the area of the cell and m_R the quantized integral the stream carries for the region.'}
      />
      <p>
        {lang === 'es'
          ? 'El codificador comprueba antes de escribir que cada región alcanza su integral dentro de la caja. Cuando una no la alcanza, refina los pocos valores que hacen falta y, como último recurso, guarda la región entera exactamente; luego decodifica él mismo y verifica la cota y cada integral antes de entregar el resultado (la página de metodología lo detalla).'
          : 'The encoder checks before writing that every region reaches its integral inside the box. When one does not, it refines the few values needed and, as a last resort, stores the whole region exactly; it then decodes the result itself and verifies the bound and every integral before returning it (the methodology page gives the details).'}
      </p>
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
          ? 'Son las carpetas de entrenamiento, validación y prueba del propio conjunto, de modo que todos los instantes de una corrida quedan en una sola partición; hay una corrida por tiempo de enfriamiento en cada archivo de validación y de prueba y ocho en cada archivo de entrenamiento, y la evaluación toma los instantes 25, 50, 75 y 100 de las nueve corridas de prueba.'
          : 'These are the train, validation and test folders of the dataset itself, so every instant of a run lands in one partition; there is one run per cooling time in each validation and test file and eight in each training file, and the evaluation takes instants 25, 50, 75 and 100 of the nine test runs.'}
      </p>
      <LicenceParagraph m={m} lang={lang} />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: la presión ni la velocidad del mismo conjunto; la versión tridimensional del conjunto; tiempos de enfriamiento distintos de los nueve; mallas de otra resolución; la conservación del momento o de la energía; ni la predicción de la evolución, que es la tarea de aprendizaje del conjunto. Las integrales se certifican para las regiones de la partición del caso, no para cualquier subconjunto de la malla.'
          : 'What the case does not test: the pressure or the velocity of the same dataset; the three-dimensional version of the dataset; cooling times other than the nine; grids of another resolution; the conservation of momentum or of energy; nor the prediction of the evolution, which is the learning task of the dataset. The integrals are certified for the regions of the case\u2019s partition, not for any subset of the grid.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The density spans from the dilute hot gas to the dense cold gas, and each bound is a fraction of that whole span. The loosest bound is therefore large against the low densities and small against the high ones, so compare how the hot phase looks across the three bounds in the error view, and read the mass error over its tolerance in the table.
    </p>
  ),
  es: (
    <p>
      La densidad va desde el gas caliente y tenue hasta el gas frío y denso, y cada cota es una fracción de todo ese rango. La cota más holgada es por eso grande frente a las densidades bajas y pequeña frente a las altas, de modo que conviene comparar cómo se ve la fase caliente en las tres cotas en la vista del error, y leer en la tabla el error de masa sobre su tolerancia.
    </p>
  ),
});

const reading = readingSection({
  en: 'Look first at the field view across the mixing layer, between the cold dense gas on the left and the hot dilute gas on the right, and then at the error colour map to see where the errors gather. In the projection view, the box control changes the share of the box the live projection runs with: with a smaller box the pointwise bound is still kept, but some regions stop reaching their integral. The stored recovery does not have that gap, because its encoder refines a region until the integral holds with the full box.',
  es: 'Mire primero la vista del campo a través de la capa de mezcla, entre el gas frío y denso de la izquierda y el gas caliente y tenue de la derecha, y luego el mapa de color del error para ver dónde se juntan los errores. En la vista de proyección, el control de la caja cambia la proporción de la caja con la que corre la proyección en vivo: con una caja más pequeña la cota puntual se sigue manteniendo, pero algunas regiones dejan de alcanzar su integral. La recuperación almacenada no tiene ese hueco, porque su codificador refina una región hasta que la integral se cumple con la caja completa.',
});

export const trl2d: CaseWriteup = { caseId: 'trl2d', sections: [problem, variables, formalization, scope, variants, reading] };
