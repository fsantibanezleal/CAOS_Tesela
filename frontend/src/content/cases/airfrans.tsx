// Write-up of the case airfrans, the reduced pressure of the AirfRANS Reynolds-averaged flows around airfoils, on the unstructured
// mesh of each simulation. The equations and the setup are the dataset paper's (Bonnet et al. 2022, section 3 and appendix F);
// counts, range, bounds and licence come from the manifest. The data are ODbL 1.0 and the write-up says what that asks.
import { Cite, Equation } from '@fasl-work/caos-app-shell';
import type { CaseSection, CaseWriteup } from './types';
import { LicenceParagraph, SECTION_TITLES, SplitSentence, bounds, count, n, readingSection, variantsSection } from './shared';

const problem: CaseSection = {
  id: 'problem',
  title: SECTION_TITLES.problem,
  body: (_m, lang) =>
    lang === 'es' ? (
      <>
        <p>
          El aire fluye alrededor de un perfil de ala a una velocidad subsónica, a nivel del mar y a 298,15 K, con un número de Reynolds de dos a seis millones, de modo que la capa límite es turbulenta. AirfRANS resuelve ese flujo con las ecuaciones de Navier-Stokes promediadas por Reynolds (RANS) y publica mil simulaciones, cada una con un perfil, un Reynolds y un ángulo de ataque propios <Cite id="bonnet2022" />. El caso toma la presión reducida, en los nodos de la malla de cada simulación.
        </p>
        <p>
          Quien diseña perfiles busca el que dé más sustentación por unidad de arrastre, y la presión sobre el perfil y a su alrededor es de donde salen esas fuerzas. Un campo reducido sirve si la presión de cada nodo se desvía a lo más una cota del original y si los balances de presión por región, ponderados por el área de cada nodo, se mantienen dentro de una tolerancia, aunque no son una ley de conservación.
        </p>
      </>
    ) : (
      <>
        <p>
          Air flows around an airfoil at a subsonic speed, at sea level and 298.15 K, with a Reynolds number of two to six million, so the boundary layer is turbulent. AirfRANS solves that flow with the Reynolds-averaged Navier-Stokes (RANS) equations and publishes one thousand simulations, each with its own airfoil, Reynolds number and angle of attack <Cite id="bonnet2022" />. The case takes the reduced pressure, at the nodes of the mesh of each simulation.
        </p>
        <p>
          Whoever designs airfoils looks for the one with the most lift per drag, and the pressure on and around the airfoil is where those forces come from. A reduced copy of the field is useful when the pressure at every node departs from the original by at most a bound and when the pressure budgets per region, weighted by the area of each node, stay within a declared tolerance, although they are not a conservation law.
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
          La variable codificada es la {m.variable.name} cinemática, es decir la presión dividida por la densidad ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)} en el conjunto del caso. Cada simulación tiene su propia malla de cuadriláteros, en forma de C alrededor del perfil, con celdas muy finas junto a la pared. El artículo simula hasta 200 cuerdas, con 250 000 a 300 000 celdas <Cite id="bonnet2022" />, y los archivos publicados conservan la parte que rodea al perfil, unos 6,4 m a lo largo del flujo por 3,2 m a lo ancho, con {count(155727, lang)} a {count(210412, lang)} nodos según el conteo hecho en los archivos. Cada nodo pesa un área, la de su celda agrupada, calculada sobre su propia malla después de dividir cada cuadrilátero en dos triángulos.
        </p>
        <p>
          El eje de muestras son las simulaciones, y por eso el dominio es una malla por muestra. La integral de una región es la suma de la presión reducida de sus nodos por el área de cada uno, en m4/s2. No es una cantidad que se conserve: la presión reducida de un flujo estacionario no se integra a una fuerza sobre el perfil, así que es un balance simple de la presión por región. Como las celdas crecen al alejarse del perfil, el peso de una región varía mucho de una zona a otra, y la tolerancia se calcula con el peso de la región más pesada.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the kinematic {m.variable.name}, that is the pressure divided by the density ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)} over the case. Each simulation has its own mesh of quadrilaterals, C-shaped around the airfoil, with very fine cells next to the wall. The paper simulates out to 200 chords with 250,000 to 300,000 cells <Cite id="bonnet2022" />, and the published files keep the part around the airfoil, about 6.4 m along the flow by 3.2 m across, with {count(155727, lang)} to {count(210412, lang)} nodes as counted in the files. Each node weighs an area, that of its lumped cell, computed on its own mesh after splitting every quadrilateral into two triangles.
        </p>
        <p>
          The sample axis is the simulations, which is why the domain is one mesh per sample. The integral of a region is the sum of the reduced pressure of its nodes times the area of each, in m4/s2. It is not a conserved quantity: the reduced pressure of a steady flow does not integrate to a force on the airfoil, so this is a plain budget of the pressure per region. Because the cells grow away from the airfoil, the weight of a region varies strongly from one zone to another, and the tolerance is computed with the weight of the heaviest region.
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
          ? 'Con un número de Mach menor que 0,3 el flujo se trata como incompresible, y se resuelven las ecuaciones RANS en estado estacionario, con una viscosidad turbulenta que cierra el sistema:'
          : 'With a Mach number below 0.3 the flow is treated as incompressible, and the steady RANS equations are solved, with a turbulent viscosity that closes the system:'}{' '}
        <Cite id="bonnet2022" />
      </p>
      <Equation
        tex="\partial_i \bar u_i = 0, \qquad \partial_j(\bar u_i \bar u_j) = -\partial_i\!\left(\frac{\bar p}{\rho}\right) + (\nu+\nu_t)\,\partial^2_{jj}\bar u_i,\quad i\in\{1,2\}"
        caption={lang === 'es' ? 'RANS incompresible en 2D (Bonnet et al. 2022, ecuaciones 1 y 2): la barra indica un promedio de conjunto, u es la velocidad, p la presión efectiva, rho la densidad, nu la viscosidad cinemática, nu_t la viscosidad turbulenta y se suma sobre los índices repetidos. Con la presión reducida p/rho (que se escribe p) la ecuación no depende de rho; el caso codifica esa presión reducida.' : 'Incompressible RANS in 2D (Bonnet et al. 2022, equations 1 and 2): the bar denotes an ensemble average, u is the velocity, p the effective pressure, rho the density, nu the kinematic viscosity, nu_t the turbulent viscosity, and repeated indices are summed. With the reduced pressure p/rho (written p) the equation does not depend on rho; the case codes that reduced pressure.'}
      />
      <p>
        {lang === 'es'
          ? 'La viscosidad turbulenta la fija el modelo k-omega SST, y las simulaciones se hicieron con OpenFOAM v2112 sobre mallas generadas con blockMesh '
          : 'The turbulent viscosity is set by the k-omega SST model, and the simulations were run with OpenFOAM v2112 on meshes generated with blockMesh '}
        <Cite id="bonnet2022" />
        {lang === 'es'
          ? `. Lo que el caso agrega es lo que se mantiene del campo recuperado v: la cota puntual en cada nodo y la suma ponderada por área de cada región R. Las cotas son ${bounds(m, lang)}.`
          : `. What the case adds is what is kept of the recovered field v: the pointwise bound at each node and the area-weighted sum of each region R. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="B_R(v)=\sum_{i\in R} a_i\, v_i, \qquad \bigl|B_R(v)-B_R(p)\bigr|\le\tau, \qquad \max_i|v_i-p_i|\le\varepsilon"
        caption={lang === 'es' ? 'B_R es la suma de la presión reducida por el área a_i de cada nodo de la región R (el área agrupada de su celda), p el campo original, v el recuperado, tau la tolerancia de la región y eps la cota puntual.' : 'B_R is the sum of the reduced pressure times the area a_i of each node of region R (the lumped area of its cell), p the original field, v the recovered one, tau the tolerance of the region and eps the pointwise bound.'}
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
          ? 'Es la tarea completa oficial del conjunto (800 simulaciones de entrenamiento y 200 de prueba según el artículo); aquí el último 10 % de la lista de entrenamiento es la validación, y las simulaciones de evaluación se eligen con un paso constante sobre las de prueba.'
          : 'It is the official full task of the dataset (800 training and 200 test simulations according to the paper); here the last 10 % of the training list is the validation, and the evaluation simulations are chosen with a constant step over the test ones.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{
          en: <>Under the Open Database License <Cite id="odbl" />, a publicly used adaptation of the database stays under the same licence and the notice above must accompany it: the case bundle is published with that notice and under that licence. Whether trained weights fall under the licence is not settled by its text and is not claimed here.</>,
          es: <>Bajo la Open Database License <Cite id="odbl" />, una adaptación de la base de datos que se use públicamente sigue bajo la misma licencia y debe ir con el aviso de arriba: el paquete del caso se publica con ese aviso y bajo esa licencia. Si los pesos entrenados quedan bajo la licencia no lo resuelve su texto y aquí no se afirma.</>,
        }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: perfiles fuera de las familias NACA de cuatro y cinco dígitos; flujos fuera del rango de Reynolds y de ángulo de ataque del conjunto; las otras tareas del conjunto (datos escasos, extrapolación en Reynolds y en ángulo); los otros campos (velocidad y viscosidad turbulenta) ni las fuerzas de sustentación y arrastre, que se obtienen de la presión y del esfuerzo en la pared; ni la sustentación sobre el perfil como magnitud mantenida por el caso.'
          : 'What the case does not test: airfoils outside the NACA four and five digit families; flows outside the Reynolds and angle-of-attack range of the dataset; the other tasks of the dataset (scarce data, extrapolation in Reynolds and in angle); the other fields (velocity and turbulent viscosity) nor the lift and drag forces, which come from the pressure and the wall shear stress; nor the lift on the airfoil as a quantity the case keeps.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The pressure is nearly uniform away from the airfoil and varies strongly near the leading edge and on the suction side, and the meshes put most of their nodes where it varies. The bound is a fraction of a range set by the suction peak, so the loosest variant tolerates an error that is small against the peak and large against the pressure toward the border of the region the files cover. The tolerance of a region follows the heaviest region, which lies where the cells are largest, toward the border of the region the files cover.
    </p>
  ),
  es: (
    <p>
      La presión es casi uniforme al alejarse del perfil y varía con fuerza cerca del borde de ataque y en el lado de succión, y las mallas ponen la mayoría de sus nodos donde varía. La cota es una fracción de un rango que fija el pico de succión, de modo que la variante más holgada tolera un error pequeño frente al pico y grande frente a la presión hacia el borde de la región que cubren los archivos. La tolerancia de una región sigue a la región más pesada, que está donde las celdas son más grandes, hacia el borde de la región que cubren los archivos.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the field view near the leading edge and the suction side of the airfoil, where the pressure drops, and then at the error colour map to see that the errors are small against the bound even there. The cells grow away from the airfoil, so the nodes are concentrated near it.',
    es: 'Mira primero la vista del campo cerca del borde de ataque y del lado de succión del perfil, donde la presión baja, y luego el mapa de color del error para ver que los errores son pequeños frente a la cota incluso ahí. Las celdas crecen al alejarse del perfil, de modo que los nodos se concentran cerca de él.',
  },
);

export const airfrans: CaseWriteup = { caseId: 'airfrans', sections: [problem, variables, formalization, scope, variants, reading] };
