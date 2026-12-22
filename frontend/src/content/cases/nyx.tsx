// Write-up of the case nyx, the baryon density of the Nyx cosmological simulation as SDRBench distributes it. The equations are
// the Nyx paper's (Almgren et al. 2013, equations 2, 3 and 11); the dataset facts are those of the SDRBench pages. Counts, range,
// bounds and the publication mode come from the manifest. The reader uses unit spacing, and the write-up says what that means.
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
          La materia del universo se agrupa por gravedad en filamentos, vacíos y cúmulos, y la simulación cosmológica sigue esa evolución desde sus condiciones iniciales. Nyx es un código de hidrodinámica con malla adaptativa y partículas de materia oscura, acopladas por gravedad en un universo en expansión <Cite id="almgren2013" />. SDRBench distribuye una instantánea de 512 por 512 por 512 celdas, y el caso toma la densidad bariónica, el campo del gas ordinario <Cite id="zhao2020" />.
        </p>
        <p>
          Una corrida cosmológica produce volúmenes enormes que se guardan y se reanalizan muchas veces, y los análisis que importan, como el contenido de masa de una región, dependen de la densidad. Un volumen reducido sirve si cada celda queda dentro de una cota del original y si la suma de densidad de cada bloque se mantiene dentro de una tolerancia.
        </p>
      </>
    ) : (
      <>
        <p>
          The matter of the universe clumps under gravity into filaments, voids and clusters, and cosmological simulation follows that evolution from its initial conditions. Nyx is a hydrodynamics code with adaptive mesh refinement and dark-matter particles, coupled by gravity in an expanding universe <Cite id="almgren2013" />. SDRBench distributes a snapshot of 512 by 512 by 512 cells, and the case takes the baryon density, the field of ordinary gas <Cite id="zhao2020" />.
        </p>
        <p>
          A cosmological run produces huge volumes that are stored and reanalysed many times, and the analyses that matter, such as the mass content of a region, depend on the density. A reduced volume is useful when every cell stays within a bound of the original and when the density sum of each block stays within a tolerance.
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
            La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}. El archivo del volumen guarda 512 por 512 por 512 valores de 32 bits (orden C, little-endian) y la densidad está normalizada por su media, que el archivo de propiedades de SDRBench da como uno; por eso la unidad es adimensional. El rango es muy asimétrico: el máximo es órdenes de magnitud mayor que la media.
          </p>
          <p>
            El eje de muestras son bloques: el volumen se corta en bloques de {shapeText(m, lang)} celdas ({count(m.domain.n_values, lang)} cada uno), numerados en orden C de la malla de bloques. El caso mide cada bloque como un campo. La extensión física del volumen y el espaciado de la malla no los declaran las páginas de SDRBench ni los metadatos del conjunto, así que no se afirman aquí.
          </p>
        </>
      ) : (
        <>
          <p>
            The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}. The volume file holds 512 by 512 by 512 values of 32 bits (C order, little-endian) and the density is normalized by its mean, which the property file of SDRBench gives as one; that is why the unit is dimensionless. The range is very asymmetric: the maximum is orders of magnitude above the mean.
          </p>
          <p>
            The sample axis is blocks: the volume is cut into blocks of {shapeText(m, lang)} cells ({count(m.domain.n_values, lang)} each), numbered in C order of the block grid. The case measures each block as one field. The physical extent of the volume and the grid spacing are not stated by the SDRBench pages or the dataset metadata, so they are not claimed here.
          </p>
        </>
      )}
      <UnitSpacingNote lang={lang} what={{ en: 'not a baryon mass', es: 'no una masa bariónica' }} />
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
          ? 'Nyx evoluciona el gas como un fluido ideal no viscoso en coordenadas comóviles con la expansión del universo, y la materia oscura como partículas; ambos se acoplan por la gravedad. La ecuación de continuidad y la de cantidad de movimiento del gas son:'
          : 'Nyx evolves the gas as an inviscid ideal fluid in coordinates that move with the expansion of the universe, and the dark matter as particles; both are coupled by gravity. The continuity and momentum equations of the gas are:'}{' '}
        <Cite id="almgren2013" />
      </p>
      <Equation
        tex="\frac{\partial\rho_b}{\partial t} = -\frac{1}{a}\nabla\cdot(\rho_b U), \qquad \frac{\partial(a\rho_b U)}{\partial t} = -\nabla\cdot(\rho_b U U) - \nabla p + \rho_b\,\mathbf g"
        caption={lang === 'es' ? 'Gas en un universo en expansión (Almgren et al. 2013, ecuaciones 2 y 3): rho_b es la densidad bariónica comóvil, U la velocidad propia peculiar del gas, a el factor de escala del universo, p la presión comóvil y g la aceleración gravitacional. La densidad que codifica el caso es rho_b.' : 'Gas in an expanding universe (Almgren et al. 2013, equations 2 and 3): rho_b is the comoving baryon density, U the peculiar proper velocity of the gas, a the scale factor of the universe, p the comoving pressure and g the gravitational acceleration. The density the case codes is rho_b.'}
      />
      <p>
        {lang === 'es'
          ? 'La gravedad la fijan la materia oscura y los bariones juntos por la ecuación de Poisson:'
          : 'Gravity is set by the dark matter and the baryons together through the Poisson equation:'}
      </p>
      <Equation
        tex="\nabla^2\phi(\mathbf x,t) = \frac{4\pi G}{a}\bigl(\rho_b+\rho_{dm}-\rho_0\bigr), \qquad \mathbf g=-\nabla\phi"
        caption={lang === 'es' ? 'Autogravedad (Almgren et al. 2013, ecuación 11): phi es el potencial gravitacional, G la constante gravitacional, rho_dm la densidad comóvil de la materia oscura y rho_0 el promedio de rho_dm más rho_b sobre el dominio. SDRBench entrega la densidad relativa a su media.' : 'Self-gravity (Almgren et al. 2013, equation 11): phi is the gravitational potential, G the gravitational constant, rho_dm the comoving dark-matter density and rho_0 the average of rho_dm plus rho_b over the domain. SDRBench delivers the density relative to its mean.'}
      />
      <p>
        {lang === 'es'
          ? `Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual y la suma de cada región R, con peso uno por celda (espaciado unitario). Las cotas son ${bounds(m, lang)}.`
          : `What the case adds is what is kept of the recovered field v: the pointwise bound and the sum over each region R, with weight one per cell (unit spacing). The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="S_R(v)=\sum_{i\in R} v_i, \qquad \bigl|S_R(v)-S_R(\rho_b)\bigr|\le\tau, \qquad \max_i|v_i-\rho_{b,i}|\le\varepsilon"
        caption={lang === 'es' ? 'S_R es la suma de la densidad de las celdas de la región R en unidades de índice (no una masa), rho_b el campo original, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'S_R is the sum of the density of the cells of region R in index units (not a mass), rho_b the original field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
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
          ? 'El conjunto no trae partición. Aquí se corta el volumen por el plano medio del eje 0: los bloques de una mitad son entrenamiento y validación, y los de la otra mitad son prueba, y se evalúa cada bloque de prueba. Un corte espacial evita que un bloque de prueba tenga vecinos en el entrenamiento, aunque no evita que la mitad de prueba se parezca estadísticamente a la otra.'
          : 'The dataset has no split. Here the volume is cut at the mid plane of axis 0: the blocks of one half are training and validation, and those of the other half are test, and every test block is evaluated. A spatial cut keeps a test block from having neighbours in training, although it does not keep the test half from resembling the other one statistically.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{
          en: <>SDRBench asks to cite its paper <Cite id="zhao2020" />, to acknowledge the data provider and to check publication conditions, and states no licence for redistributing the fields, so this case publishes metrics only.</>,
          es: <>SDRBench pide citar su artículo <Cite id="zhao2020" />, reconocer al proveedor de los datos y revisar las condiciones de publicación, y no declara una licencia para redistribuir los campos, de modo que este caso publica solo métricas.</>,
        }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: los otros cinco campos de Nyx (densidad de materia oscura, temperatura y velocidades); la escala logarítmica de la densidad, que SDRBench ofrece aparte; otras instantáneas ni otras cosmologías; ni una masa física, porque las sumas por región están en unidades de índice. Un bloque de 128 por 128 por 128 no es el volumen completo, y las propiedades de gran escala del volumen no se miden.'
          : 'What the case does not test: the other five fields of Nyx (dark-matter density, temperature and velocities); the logarithmic scale of the density, which SDRBench offers separately; other snapshots or other cosmologies; nor a physical mass, because the sums per region are in index units. A block of 128 by 128 by 128 is not the whole volume, and the large-scale properties of the volume are not measured.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The density is extremely skewed: its mean is one while its maximum is orders of magnitude higher, and the bounds are fractions of that maximum. At the loosest bound the allowed error already exceeds the mean density by far, so most cells sit inside the bound without a description of their own and the cost in bits per value is very small; the tight bounds are the ones that begin to ask for the structure of the clumps. Read the bits-per-value column across the three rows with that skew in mind, and compare it with the volumes of the other two metrics-only cases.
    </p>
  ),
  es: (
    <p>
      La densidad es extremadamente asimétrica: su media es uno y su máximo es órdenes de magnitud mayor, y las cotas son fracciones de ese máximo. Con la cota más holgada el error permitido ya supera con mucho la densidad media, así que la mayoría de las celdas queda dentro de la cota sin una descripción propia y el costo en bits por valor es muy pequeño; las cotas estrictas son las que empiezan a pedir la estructura de los grumos. Lea la columna de bits por valor en las tres filas con esa asimetría presente, y compárela con los volúmenes de los otros dos casos de solo métricas.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the table of the bounds: the three rows differ by orders of magnitude in the allowed error, and the integral error over its tolerance is the number that says whether the block sums were kept. Then open the decision view and the comparison view, which show how each method behaves on a field this skewed.',
    es: 'Mire primero la tabla de las cotas: las tres filas difieren en órdenes de magnitud en el error permitido, y el error de integral sobre su tolerancia es el número que dice si se mantuvieron las sumas por bloque. Luego abra la vista de decisión y la de comparación, que muestran cómo se comporta cada método sobre un campo tan asimétrico.',
  },
  ['almgren2013', 'zhao2020'],
);

export const nyx: CaseWriteup = { caseId: 'nyx', sections: [problem, variables, formalization, scope, variants, reading] };
