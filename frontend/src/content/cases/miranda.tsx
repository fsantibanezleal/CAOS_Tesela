// Write-up of the case miranda, the density of a Rayleigh-Taylor mixing layer from LLNL's Miranda code as SDRBench distributes it.
// The equations are those of the simulation paper (Cabot and Cook 2006, equations 1 to 3); the dataset facts are those of the
// SDRBench metadata. Counts, range, bounds and the publication mode come from the manifest. The reader uses unit spacing.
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
          Cuando un fluido pesado queda sobre uno liviano en un campo de gravedad, la interfaz es inestable: los dedos de fluido pesado bajan y los de fluido liviano suben, y se forma una capa de mezcla turbulenta. Es la inestabilidad de Rayleigh-Taylor, que importa en supernovas de tipo Ia, y en el mezclado de fluidos <Cite id="cabot2006" />. SDRBench distribuye un subdominio de una simulación numérica directa de ese problema, hecha con el código Miranda del Lawrence Livermore National Laboratory, y el caso toma la densidad <Cite id="zhao2020" />.
        </p>
        <p>
          Una simulación de esta clase llega a miles de millones de celdas y se guarda para analizar el mezclado, que se mide con integrales de la densidad. Un volumen reducido sirve si cada celda se desvía a lo más una cota del original y si la suma de densidad de cada bloque se mantiene dentro de una tolerancia.
        </p>
      </>
    ) : (
      <>
        <p>
          When a heavy fluid sits on top of a light one in a gravitational field, the interface is unstable: fingers of heavy fluid sink and fingers of light fluid rise, and a turbulent mixing layer forms. This is the Rayleigh-Taylor instability, which matters in type Ia supernovae, and in fluid mixing <Cite id="cabot2006" />. SDRBench distributes a subdomain of a direct numerical simulation of that problem, made with the Miranda code of Lawrence Livermore National Laboratory, and the case takes the density <Cite id="zhao2020" />.
        </p>
        <p>
          A simulation of this kind reaches billions of cells and is stored to analyse the mixing, which is measured with integrals of the density. A reduced volume is useful when every cell departs from the original by at most a bound and when the density sum of each block stays within a tolerance.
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
            La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}. El archivo del volumen guarda 256 por 384 por 384 valores de 64 bits (orden C, little-endian): es un subdominio de un paso de tiempo temprano de una simulación en una malla uniforme de 3 072 por 3 072 por 3 072, el subconjunto que contiene la capa de mezcla entre los dos fluidos, cuya densidad relativa es 1 y 3 <Cite id="zhao2020" />. Por eso la densidad va de cerca de uno a cerca de tres, y es adimensional: la simulación se plantea con números de Grashof y de Schmidt iguales a uno, sin unidades <Cite id="cabot2006" />.
          </p>
          <p>
            El eje de muestras son bloques: el volumen se corta en bloques de {shapeText(m, lang)} celdas ({count(m.domain.n_values, lang)} cada uno), numerados en orden C de la malla de bloques. El espaciado de la simulación es uniforme y el mismo en los tres ejes, pero su valor no se declara en las fuentes leídas, y la extensión física del subdominio es entonces un número de celdas por ese espaciado, sin una longitud.
          </p>
        </>
      ) : (
        <>
          <p>
            The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}. The volume file holds 256 by 384 by 384 values of 64 bits (C order, little-endian): it is a subdomain of an early time step of a simulation on a uniform grid of 3,072 by 3,072 by 3,072, the subset that contains the mixing layer between the two fluids, whose relative density is 1 and 3 <Cite id="zhao2020" />. That is why the density runs from near one to near three, and it is dimensionless: the simulation is posed with Grashof and Schmidt numbers equal to one, without units <Cite id="cabot2006" />.
          </p>
          <p>
            The sample axis is blocks: the volume is cut into blocks of {shapeText(m, lang)} cells ({count(m.domain.n_values, lang)} each), numbered in C order of the block grid. The spacing of the simulation is uniform and the same on the three axes, but its value is not stated in the sources read, so the physical extent of the subdomain is a number of cells times that spacing, without a length.
          </p>
        </>
      )}
      <UnitSpacingNote lang={lang} what={{ en: 'not a mass of fluid', es: 'no una masa de fluido' }} />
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
          ? 'Como el problema es de bajo número de Mach, los autores resuelven la forma incompresible de las ecuaciones de dos fluidos miscibles en un marco con aceleración:'
          : 'Because the problem has a low Mach number, the authors solve the incompressible form of the equations of two miscible fluids in an accelerating frame:'}{' '}
        <Cite id="cabot2006" />
      </p>
      <Equation
        tex="\frac{\partial\rho}{\partial t}+u_j\frac{\partial\rho}{\partial x_j}=-\rho\frac{\partial u_j}{\partial x_j}=\rho\frac{\partial}{\partial x_j}\!\left(\frac{D}{\rho}\frac{\partial\rho}{\partial x_j}\right), \qquad \frac{\partial\rho u_i}{\partial t}+\frac{\partial\rho u_i u_j}{\partial x_j}=\rho g_i-\frac{\partial p}{\partial x_i}+\frac{\partial\tau_{ij}}{\partial x_j}"
        caption={lang === 'es' ? 'Dos fluidos miscibles incompresibles (Cabot y Cook 2006, ecuaciones 1 y 2): rho es la densidad, u_i la velocidad, x_j la posición, t el tiempo, p la presión, g_i la aceleración (0, 0, -g), D la difusividad de masa y tau_ij el tensor de esfuerzos viscosos, con tau_ij igual a mu por (du_i/dx_j + du_j/dx_i - 2/3 delta_ij du_k/dx_k) y mu la viscosidad de cizalle. El caso codifica rho.' : 'Two incompressible miscible fluids (Cabot and Cook 2006, equations 1 and 2): rho is the density, u_i the velocity, x_j the position, t the time, p the pressure, g_i the acceleration (0, 0, -g), D the mass diffusivity and tau_ij the viscous stress tensor, with tau_ij equal to mu times (du_i/dx_j + du_j/dx_i - 2/3 delta_ij du_k/dx_k) and mu the shear viscosity. The case codes rho.'}
      />
      <Equation
        tex="A\equiv\frac{\rho_H-\rho_L}{\rho_H+\rho_L}, \qquad \frac{\rho_H}{\rho_L}=3 \;\Rightarrow\; A=\frac12"
        caption={lang === 'es' ? 'Número de Atwood (Cabot y Cook 2006, ecuación 3): rho_H es la densidad del fluido pesado, que se coloca sobre el liviano, y rho_L la del liviano; con una razón de tres el número de Atwood vale un medio.' : 'Atwood number (Cabot and Cook 2006, equation 3): rho_H is the density of the heavy fluid, placed above the light one, and rho_L that of the light one; with a ratio of three the Atwood number is one half.'}
      />
      <p>
        {lang === 'es'
          ? 'Las ecuaciones se resuelven con un esquema híbrido espectral y de Padé para las derivadas espaciales y un método de proyección de presión para el tiempo, como simulación numérica directa: todas las escalas se resuelven, con la disipación física y no numérica. La interfaz inicial tiene una zona de difusión delgada con perturbaciones de escala fina, y los bordes en x e y son periódicos. '
          : 'The equations are solved with a hybrid spectral-Padé scheme for the spatial derivatives and a pressure-projection method in time, as a direct numerical simulation: all scales are resolved, with physical and not numerical dissipation. The initial interface has a thin diffusion zone with fine-scale perturbations, and the edges in x and y are periodic. '}
        {lang === 'es' ? `Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual y la suma de cada región R, con peso uno por celda. Las cotas son ${bounds(m, lang)}.` : `What the case adds is what is kept of the recovered field v: the pointwise bound and the sum over each region R, with weight one per cell. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="S_R(v)=\sum_{i\in R} v_i, \qquad \bigl|S_R(v)-S_R(\rho)\bigr|\le\tau, \qquad \max_i|v_i-\rho_i|\le\varepsilon"
        caption={lang === 'es' ? 'S_R es la suma de la densidad de las celdas de la región R en unidades de índice (no una masa), rho el campo original, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'S_R is the sum of the density of the cells of region R in index units (not a mass), rho the original field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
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
          ? 'El conjunto no trae partición. Aquí se corta el volumen por el plano medio del eje 0: los bloques de una mitad son entrenamiento y validación, y los de la otra son prueba, y se evalúa cada bloque de prueba. Como la capa de mezcla es una franja y el corte es espacial, las dos mitades no tienen el mismo grado de mezcla, y las medianas del caso se leen con esa salvedad.'
          : 'The dataset has no split. Here the volume is cut at the mid plane of axis 0: the blocks of one half are training and validation, and those of the other half are test, and every test block is evaluated. Because the mixing layer is a band and the cut is spatial, the two halves do not have the same degree of mixing, and the medians of the case are read with that caveat.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{
          en: <>SDRBench asks to cite its paper <Cite id="zhao2020" />, to acknowledge the data provider (Lawrence Livermore National Laboratory for Miranda) and to check publication conditions, and states no licence for redistributing the fields, so this case publishes metrics only.</>,
          es: <>SDRBench pide citar su artículo <Cite id="zhao2020" />, reconocer al proveedor de los datos (Lawrence Livermore National Laboratory para Miranda) y revisar las condiciones de publicación, y no declara una licencia para redistribuir los campos, de modo que este caso publica solo métricas.</>,
        }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: los otros seis campos de este subdominio (tres de ellos llevan nombres heredados que no corresponden a su contenido, según los metadatos de SDRBench); el volumen grande de 3 072 al cubo en un tiempo tardío, que SDRBench ofrece aparte en precisión simple; otros tiempos ni otros números de Reynolds; ni una masa física, porque las sumas por región están en unidades de índice.'
          : 'What the case does not test: the other six fields of this subdomain (three of them carry legacy names that do not match their content, according to the SDRBench metadata); the large 3,072-cubed volume at a late time, which SDRBench offers separately in single precision; other times or other Reynolds numbers; nor a physical mass, because the sums per region are in index units.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The density lies between the two fluid densities, so its range is of the size of the density itself and the bounds are modest fractions of the mean. A mixing layer is a turbulent field with structure at many scales, so the tighter bounds ask for fine detail everywhere in the block, and the bits-per-value column reflects it. The comparison with the other volumes of the benchmark shows how much of that cost the integral guarantee adds.
    </p>
  ),
  es: (
    <p>
      La densidad queda entre las densidades de los dos fluidos, de modo que su rango es del tamaño de la propia densidad y las cotas son fracciones modestas de la media. Una capa de mezcla es un campo turbulento con estructura en muchas escalas, así que las cotas estrictas piden detalle fino en todo el bloque, y la columna de bits por valor lo refleja. La comparación con los otros volúmenes del banco muestra cuánto de ese costo agrega la garantía de integral.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the table of the bounds and compare its bits per value with those of the skewed Nyx density at the same relative bound. Then open the comparison view to see which methods keep the block sums within their tolerance on a turbulent field, which is the question this case asks.',
    es: 'Mire primero la tabla de las cotas y compare sus bits por valor con los de la densidad asimétrica de Nyx con la misma cota relativa. Luego abra la vista de comparación para ver qué métodos mantienen las sumas por bloque dentro de su tolerancia sobre un campo turbulento, que es la pregunta de este caso.',
  },
  ['cabot2006', 'zhao2020'],
);

export const miranda: CaseWriteup = { caseId: 'miranda', sections: [problem, variables, formalization, scope, variants, reading] };
