// Write-up of the case isabel, the pressure of the Hurricane Isabel simulation at time step 48 as SDRBench distributes it. The
// domain extent is that of the IEEE Visualization 2004 contest page; the equations are those of the WRF solver description
// (Skamarock et al. 2008, equations 2.6, 2.7 and 2.10). Counts, range, bounds and the publication mode come from the manifest.
import { Cite, Equation } from '@fasl-work/caos-app-shell';
import type { CaseSection, CaseWriteup } from './types';
import { LicenceParagraph, SECTION_TITLES, SplitSentence, UnitSpacingNote, bounds, count, n, readingSection, shapeText, variantsSection } from './shared';

const problem: CaseSection = {
  id: 'problem',
  title: SECTION_TITLES.problem,
  body: (_m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          El huracán Isabel fue el más intenso de la temporada atlántica de 2003. El Centro Nacional de Investigación Atmosférica de los Estados Unidos (NCAR) lo simuló con el modelo de investigación y pronóstico del tiempo WRF, y los datos se publicaron para el concurso de visualización de IEEE de 2004 <Cite id="vis2004" />. SDRBench distribuye sus trece variables en un volumen de 100 por 500 por 500 celdas, y el caso toma la presión en el paso de tiempo 48 <Cite id="zhao2020" />.
        </p>
        <p>
          Quien estudia tormentas guarda muchos pasos de tiempo de volúmenes como este, y de ellos le importa la estructura de la presión alrededor del ojo y que las sumas por zona, que se usan para promediar, no se desvíen. Un volumen reducido sirve si cada celda se desvía a lo más una cota del original y si la suma de presión de cada bloque se mantiene dentro de una tolerancia.
        </p>
      </>
    ) : (
      <>
        <p>
          Hurricane Isabel was the strongest of the 2003 Atlantic season. The US National Center for Atmospheric Research (NCAR) simulated it with the Weather Research and Forecasting model (WRF), and the data were released for the IEEE Visualization 2004 contest <Cite id="vis2004" />. SDRBench distributes its thirteen variables in a volume of 100 by 500 by 500 cells, and the case takes the pressure at time step 48 <Cite id="zhao2020" />.
        </p>
        <p>
          Whoever studies storms stores many time steps of volumes like this one, and cares about the structure of the pressure around the eye and that the sums per zone, which are used to average, do not drift. A reduced volume is useful when every cell departs from the original by at most a bound and when the pressure sum of each block stays within a tolerance.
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
            La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}. El concurso la describe como el peso de la atmósfera sobre un punto de la malla, con valores positivos y negativos, y la unidad pascal es la del manifiesto de la fuente (la página del concurso no imprime una unidad para esta variable). El archivo de SDRBench guarda 100 por 500 por 500 valores de 32 bits en el orden (z, y, x), y reemplaza por cero el fondo donde hay suelo, que el original marca con un valor especial.
          </p>
          <p>
            El dominio físico del concurso es de 2 139 km de este a oeste (medidos en el borde sur; 1 741 km en el borde norte por la curvatura de la Tierra) por 2 004 km de norte a sur por 19,8 km de altura, de modo que el espaciado es de unos 4,28 km y 4,0 km en horizontal y 0,198 km en vertical (la división de esas longitudes por 500, 500 y 100 celdas) <Cite id="vis2004" />. Hay 48 pasos de tiempo con una hora entre ellos; el caso usa el 48.
          </p>
          <p>
            El eje de muestras son bloques: el volumen se corta en bloques de {shapeText(m, lang)} celdas ({count(m.domain.n_values, lang)} cada uno), numerados en orden C de la malla de bloques. Este caso es uno de los que leen la malla con espaciado unitario: el espaciado físico de arriba no entra en el peso de las celdas.
          </p>
        </>
      ) : (
        <>
          <p>
            The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}. The contest describes it as the weight of the atmosphere above a grid point, with positive and negative values, and the pascal unit is that of the source manifest (the contest page prints no unit for this variable). The SDRBench file holds 100 by 500 by 500 values of 32 bits in the order (z, y, x), and replaces by zero the background where there is ground, which the original marks with a special value.
          </p>
          <p>
            The physical domain of the contest is 2,139 km east to west (measured at the southern latitude; 1,741 km at the northern one because of the curvature of the Earth) by 2,004 km north to south by 19.8 km of height, so the spacing is about 4.28 km and 4.0 km horizontally and 0.198 km vertically (those lengths divided by 500, 500 and 100 cells) <Cite id="vis2004" />. There are 48 time steps one hour apart; the case uses step 48.
          </p>
          <p>
            The sample axis is blocks: the volume is cut into blocks of {shapeText(m, lang)} cells ({count(m.domain.n_values, lang)} each), numbered in C order of the block grid. This case is one of those that read the grid with unit spacing: the physical spacing above does not enter the weight of the cells.
          </p>
        </>
      )}
      <UnitSpacingNote lang={lang} what={{ en: 'not a mass of air or a force', es: 'no una masa de aire ni una fuerza' }} />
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
          ? 'El concurso nombra el modelo WRF como origen de los datos. La descripción del solver de investigación del WRF escribe las ecuaciones de Euler en forma de flujo con una coordenada vertical que sigue la masa de aire seco; las de conservación de la masa de aire seco, de la temperatura potencial y de estado son:'
          : 'The contest names the WRF model as the origin of the data. The description of the research solver of WRF writes the Euler equations in flux form with a vertical coordinate that follows the mass of dry air; those of conservation of dry-air mass, of potential temperature and of state are:'}{' '}
        <Cite id="skamarock2008" />
      </p>
      <Equation
        tex="\partial_t\mu+\nabla\cdot\mathbf V=0, \qquad \partial_t\Theta+\nabla\cdot(\mathbf V\theta)=F_\Theta, \qquad p=p_0\left(\frac{R_d\,\theta}{p_0\,\alpha}\right)^{\gamma}"
        caption={lang === 'es' ? 'Ecuaciones del solver WRF (Skamarock et al. 2008, ecuaciones 2.6, 2.7 y 2.10): mu es la masa de aire seco por unidad de área de la columna, V el flujo de masa (mu por la velocidad), theta la temperatura potencial, Theta igual a mu por theta, F_Theta los términos de forzamiento, p la presión, p_0 una presión de referencia, R_d la constante del aire seco, alpha el inverso de la densidad y gamma la razón de calores específicos. El caso codifica p.' : 'Equations of the WRF solver (Skamarock et al. 2008, equations 2.6, 2.7 and 2.10): mu is the dry-air mass per unit area of the column, V the mass flux (mu times the velocity), theta the potential temperature, Theta equal to mu times theta, F_Theta the forcing terms, p the pressure, p_0 a reference pressure, R_d the gas constant of dry air, alpha the inverse of the density and gamma the ratio of specific heats. The case codes p.'}
      />
      <p>
        {lang === 'es'
          ? `Que la corrida de 2003 usara exactamente esta versión del solver no lo dicen las fuentes leídas; las ecuaciones son la descripción publicada del modelo, no una transcripción de la corrida. La presión del concurso es la presión que el modelo entrega, no una variable que el caso derive. Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual y la suma de cada región R, con peso uno por celda. Las cotas son ${bounds(m, lang)}.`
          : `That the 2003 run used exactly this version of the solver is not stated by the sources read; the equations are the published description of the model, not a transcription of the run. The pressure of the contest is the pressure the model delivers, not a variable the case derives. What the case adds is what is kept of the recovered field v: the pointwise bound and the sum over each region R, with weight one per cell. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="S_R(v)=\sum_{i\in R} v_i, \qquad \bigl|S_R(v)-S_R(p)\bigr|\le\tau, \qquad \max_i|v_i-p_i|\le\varepsilon"
        caption={lang === 'es' ? 'S_R es la suma de la presión de las celdas de la región R en unidades de índice (no una masa ni una fuerza), p el campo original, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'S_R is the sum of the pressure of the cells of region R in index units (not a mass or a force), p the original field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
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
          ? 'El conjunto no trae partición. Aquí se corta el volumen por el plano medio del eje 1: los bloques de una mitad son entrenamiento y validación, y los de la otra mitad son prueba, y se evalúa cada bloque de prueba. Las dos mitades no contienen lo mismo, porque la tormenta no llena el volumen de forma uniforme, y las medianas del caso se leen con esa salvedad.'
          : 'The dataset has no split. Here the volume is cut at the mid plane of axis 1: the blocks of one half are training and validation, and those of the other half are test, and every test block is evaluated. The two halves do not contain the same thing, because the storm does not fill the volume uniformly, and the medians of the case are read with that caveat.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{
          en: <>The data provider asks for the attribution quoted above and SDRBench asks to cite its paper <Cite id="zhao2020" /> and to check publication conditions; no licence for redistributing the fields is stated, so this case publishes metrics only.</>,
          es: <>El proveedor de los datos pide la atribución citada arriba y SDRBench pide citar su artículo <Cite id="zhao2020" /> y revisar las condiciones de publicación; no se declara una licencia para redistribuir los campos, de modo que este caso publica solo métricas.</>,
        }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: los otros doce campos del huracán (humedad, viento, temperatura, hidrometeoros) ni los otros 47 pasos de tiempo; la presión en las celdas que ocupa el suelo, que se rellenaron con cero y no representan la atmósfera; ni una magnitud física integrada, porque las sumas por región están en unidades de índice y no usan el espaciado físico.'
          : 'What the case does not test: the other twelve fields of the hurricane (moisture, wind, temperature, hydrometeors) or the other 47 time steps; the pressure in the cells that the ground occupies, which were filled with zero and do not represent the atmosphere; nor a physical integrated quantity, because the sums per region are in index units and do not use the physical spacing.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The pressure is smooth in the large, and the bounds are fractions of its range of a few thousand pascals, so each bound is a fixed share of the contrast between the lowest and the highest pressure of the volume. The cells that were set to zero where there is ground form a flat region that costs almost nothing and also sits at a value far from the pressure itself. Compare the three rows through the bits per value and through the integral error over its tolerance.
    </p>
  ),
  es: (
    <p>
      La presión es suave a gran escala, y las cotas son fracciones de su rango de unos pocos miles de pascales, de modo que cada cota es una parte fija del contraste entre la presión más baja y la más alta del volumen. Las celdas puestas en cero donde hay suelo forman una región plana que cuesta casi nada y que además está en un valor lejano a la propia presión. Compara las tres filas por los bits por valor y por el error de integral sobre su tolerancia.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the table of the bounds and at the integral error over its tolerance, then at the comparison view, which shows how each method fares on a smooth atmospheric field with a flat region. The decision view picks the cheapest method that meets the requirement for this case.',
    es: 'Mira primero la tabla de las cotas y el error de integral sobre su tolerancia, y luego la vista de comparación, que muestra cómo le va a cada método sobre un campo atmosférico suave con una región plana. La vista de decisión elige el método más barato que cumple el requisito en este caso.',
  },
);

export const isabel: CaseWriteup = { caseId: 'isabel', sections: [problem, variables, formalization, scope, variants, reading] };
