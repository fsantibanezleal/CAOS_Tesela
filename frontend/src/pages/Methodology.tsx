// The methods of the build, one family per sub-tab (ADR-0016 section 9C): the established error-bounded codecs the product runs
// as comparison rows, the patch bases, the learned tokenizers, the four integral-preserving comparisons, and the three methods the
// product proposes (the certified conservative recovery with its mean-anchored base, the bound-targeted tessellation with
// certified prefixes, and the full codec). Each family is one `method` section: prose, captioned equations transcribed from the
// research dossiers (cited) or from the engine's own definitions (cited to the product's technical report), an assumptions and
// limits block, a figure on the shell tokens and its references. No number of an artifact is typed here: the measured values are
// on the Benchmark page, read from the matrix.
import { Callout, Cite, DocPage, DocSection, Equation, Figure, TabGroups } from '@fasl-work/caos-app-shell';
import { P, useT } from '../content/bi';
import { BudgetBar, Diagram } from '../content/figures';

const tex = String.raw;

function Eq({ tex: source, en, es }: { tex: string; en: string; es: string }) {
  const t = useT();
  return <Equation tex={source} caption={t(en, es)} />;
}

/** 1. Prediction and error-controlled quantization. */
function Prediction() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Prediction and error-controlled quantization', es: 'Predicción y cuantización con error controlado' }} area="method" kind="classical" refs={['tao2017', 'ibarria2003', 'tian2020', 'liang2022', 'zhao2021', 'lindstrom2014', 'li2023', 'matsuda2005', 'chou1989', 'chou1989ecvq', 'jian2024', 'tesela-report']}>
      <P
        en={<>Every established codec of the build rests on one mechanism: the prediction of a value from values the decoder already holds, and the quantization of the prediction error into bins of width two times the bound. SZ predicts from the already decompressed values and quantizes the residual into intervals of width 2ε, so encoder and decoder predict identically, no error accumulates, and the reconstruction, the centre of the interval that holds the true value, is never farther than ε from it <Cite id="tao2017" />. The lossless reference of the build is different in kind: the raw floats in a zstandard frame, decoded bit-exactly, whose rate only fixes the scale against which every lossy row is read.</>}
        es={<>Todo códec establecido de la versión descansa en un mecanismo: predecir un valor a partir de valores que el decodificador ya tiene, y cuantizar el error de predicción en intervalos de ancho dos veces la cota. SZ predice desde los valores ya descomprimidos y cuantiza el residuo en intervalos de ancho 2ε, de modo que codificador y decodificador predicen igual, ningún error se acumula, y la reconstrucción, el centro del intervalo que contiene el valor verdadero, nunca queda a más de ε de él <Cite id="tao2017" />. La referencia sin pérdida de la versión es distinta en naturaleza: los flotantes crudos en un marco zstandard, decodificados bit a bit, cuya tasa solo fija la escala contra la que se lee cada fila con pérdida.</>}
      />
      <Eq
        tex={tex`q_i = \operatorname{rint}\!\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon\, q_i, \qquad |u_i - \hat u_i| \le \varepsilon`}
        en="Linear-scale quantization of the prediction error: u_i is the source value, p_i its prediction from decoded values, ε the pointwise bound, q_i the integer code that is entropy coded and û_i the reconstruction."
        es="Cuantización lineal del error de predicción: u_i es el valor de la fuente, p_i su predicción desde valores decodificados, ε la cota puntual, q_i el código entero que se codifica por entropía y û_i la reconstrucción."
      />
      <P
        en={<>The product's own Lorenzo row uses the dual form of this scheme. It first quantizes every value, q_i = rint(u_i / 2ε), and only then predicts on the integer codes, taking the first-order difference along every axis, which is the Lorenzo predictor <Cite id="ibarria2003" /> by inclusion and exclusion in one, two or three dimensions; rounding first and predicting on integers is called dual quantization <Cite id="tian2020" />. Because the prediction runs on integers in 64 bits, the decoder reproduces the codes exactly with a cumulative sum along each axis, whatever its floating-point behaviour, and the bound is a property of the first step alone. On a mesh or a point cloud the values are scanned in the order of a space-filling tree and the one-dimensional form is used. The first-order two-dimensional predictor is the one printed by Tao and collaborators <Cite id="tao2017" />, and the engine's definition is recorded in the technical report <Cite id="tesela-report" />.</>}
        es={<>La fila de Lorenzo del producto usa la forma dual de este esquema. Primero cuantiza cada valor, q_i = rint(u_i / 2ε), y recién entonces predice sobre los códigos enteros, tomando la diferencia de primer orden a lo largo de cada eje, que es el predictor de Lorenzo <Cite id="ibarria2003" /> por inclusión y exclusión en una, dos o tres dimensiones; redondear primero y predecir sobre enteros se llama cuantización dual <Cite id="tian2020" />. Como la predicción corre sobre enteros de 64 bits, el decodificador reproduce los códigos exactamente con una suma acumulada a lo largo de cada eje, sea cual sea su comportamiento de punto flotante, y la cota es propiedad del primer paso solamente. En una malla no estructurada o una nube de puntos los valores se recorren en el orden de un árbol que llena el espacio y se usa la forma unidimensional. El predictor bidimensional de primer orden es el que publican Tao y colaboradores <Cite id="tao2017" />, y la definición del motor está registrada en el informe técnico <Cite id="tesela-report" />.</>}
      />
      <Eq
        tex={tex`r_{ij} = q_{ij} - q_{i-1,j} - q_{i,j-1} + q_{i-1,j-1}, \qquad q_{ij} = \sum_{a \le i}\sum_{b \le j} r_{ab}, \qquad \hat u_{ij} = 2\varepsilon\, q_{ij}`}
        en="The dual Lorenzo transform on a two-dimensional grid: r_ij is the residual that is coded, q_ij the integer code of the value at row i and column j (zero outside the grid), and the double sum is the exact decoder; û_ij is the reconstruction."
        es="La transformada de Lorenzo dual en una malla regular bidimensional: r_ij es el residuo que se codifica, q_ij el código entero del valor en la fila i y la columna j (cero fuera de la malla), y la doble suma es el decodificador exacto; û_ij es la reconstrucción."
      />
      <Figure caption={t('The common path of the error-bounded rows: prediction, quantization into bins of width 2ε, entropy coding, and a verification that stores any value still outside the bound.', 'El camino común de las filas con cota de error: predicción, cuantización en intervalos de ancho 2ε, codificación por entropía, y una verificación que guarda todo valor que aún quede fuera de la cota.')}>
        <Diagram
          cols={4}
          label={{ en: 'Prediction and error-controlled quantization', es: 'Predicción y cuantización con error controlado' }}
          nodes={[
            { id: 'u', col: 0, row: 0, title: { en: 'Field u', es: 'Campo u' }, sub: { en: 'values on the domain', es: 'valores en el dominio' }, tone: 'plain' },
            { id: 'p', col: 1, row: 0, title: { en: 'Predict', es: 'Predecir' }, sub: { en: 'from decoded values only', es: 'solo desde valores decodificados' } },
            { id: 'q', col: 2, row: 0, title: { en: 'Quantize', es: 'Cuantizar' }, sub: { en: 'bins of width 2ε', es: 'intervalos de ancho 2ε' } },
            { id: 'e', col: 3, row: 0, title: { en: 'Entropy code', es: 'Codificar por entropía' }, sub: { en: 'the description streams', es: 'los flujos de la descripción' }, tone: 'good' },
            { id: 'v', col: 2, row: 1, title: { en: 'Verify and escape', es: 'Verificar y guardar excepciones' }, sub: { en: 'a value outside ε after the cast is stored apart', es: 'un valor fuera de ε tras la conversión se guarda aparte' }, tone: 'warn' },
          ]}
          edges={[
            { from: 'u', to: 'p' },
            { from: 'p', to: 'q' },
            { from: 'q', to: 'e' },
            { from: 'q', to: 'v', label: { en: 'check', es: 'revisar' } },
            { from: 'v', to: 'e', dashed: true },
          ]}
        />
      </Figure>
      <P
        en={<>The three external codecs are run through their own libraries, each at the absolute bound, as comparison rows. SZ3 composes a preprocessor, a predictor, a quantizer, an encoder and a lossless stage <Cite id="liang2022" />; its interpolation predictor visits points level by level and predicts an odd-index point from four known neighbours with the weights below, derived from a not-a-knot cubic spline <Cite id="zhao2021" />. ZFP in fixed-accuracy mode transforms blocks of four values per axis, codes bit planes with group testing, and bounds the absolute error by two to the power of the minimum exponent; the documentation states that this bound is conservative and not tight, so the build reports the measured error of the row and never the nominal one <Cite id="lindstrom2014" />. SPERR applies a wavelet transform and an embedded coder, then reconstructs the data and stores every point that still exceeds the tolerance as a position and a correction, which is what gives it a pointwise bound <Cite id="li2023" />. The three take arrays, and the values of a mesh have no order of their own: SPERR is not run on a mesh, and SZ3 and ZFP receive its values as one line, in the order of a space-filling curve, or in the order of the file where that takes at least half a percent fewer bits on the validation fields at that bound.</>}
        es={<>Los tres códecs externos se ejecutan con sus propias bibliotecas, cada uno a la cota absoluta, como filas de comparación. SZ3 compone un preprocesador, un predictor, un cuantizador, un codificador y una etapa sin pérdida <Cite id="liang2022" />; su predictor por interpolación visita los puntos nivel por nivel y predice un punto de índice impar desde cuatro vecinos conocidos con los pesos de abajo, derivados de un spline cúbico con la condición not-a-knot <Cite id="zhao2021" />. ZFP en modo de exactitud fija transforma bloques de cuatro valores por eje, codifica planos de bits con pruebas de grupo y acota el error absoluto por dos elevado al exponente mínimo; la documentación declara que esta cota es conservadora y no ajustada, así que la versión informa el error medido de la fila y nunca el nominal <Cite id="lindstrom2014" />. SPERR aplica una transformada de ondeletas y un codificador embebido, luego reconstruye los datos y guarda como posición y corrección cada punto que aún excede la tolerancia, lo que le da una cota puntual <Cite id="li2023" />. Los tres reciben arreglos, y los valores de una malla no estructurada no tienen un orden propio: SPERR no se ejecuta en ella, y SZ3 y ZFP reciben sus valores en una sola línea, en el orden de una curva que llena el espacio, o en el del archivo donde ese usa al menos medio por ciento menos de bits en los campos de validación a esa cota.</>}
      />
      <Eq
        tex={tex`p_i = -\tfrac{1}{16}\, d_{i-3} + \tfrac{9}{16}\, d_{i-1} + \tfrac{9}{16}\, d_{i+1} - \tfrac{1}{16}\, d_{i+3}, \qquad |u_j - \hat u_j| \le \tau_{\mathrm{pw}} \ \ \forall j`}
        en="Left: the cubic-spline interpolation of SZ3, where p_i is the prediction of the point i from the four decoded neighbours d at offsets minus three, minus one, plus one and plus three along the axis. Right: the pointwise tolerance τ_pw the SPERR outlier coder enforces, where j runs over every value."
        es="Izquierda: la interpolación por spline cúbico de SZ3, donde p_i es la predicción del punto i desde los cuatro vecinos decodificados d en los desplazamientos menos tres, menos uno, más uno y más tres a lo largo del eje. Derecha: la tolerancia puntual τ_pw que impone el codificador de valores atípicos de SPERR, donde j recorre todos los valores."
      />
      <P
        en={<>Each wrapper in the build decodes inside its own encode and lets the shared base class store, in an escape stream, any value that still lies outside ε in the source precision. The wrapper is the reason the rows of this family are guaranteed by construction and not by hope: a library whose nominal bound is loose or whose conversion rounds a float can only cost a few extra values, never a violation. Rows that a library refuses, such as a wavelet coder asked to compress a one-dimensional array or an array with an axis of size one, are recorded as not applicable with the library's own reason, and a row whose optional library is missing on the machine is recorded as not measured.</>}
        es={<>Cada envoltura de la versión decodifica dentro de su propio codificador y deja que la clase base compartida guarde, en un flujo de excepciones, todo valor que aún quede fuera de ε en la precisión de la fuente. La envoltura es la razón de que las filas de esta familia estén garantizadas por construcción y no por esperanza: una biblioteca cuya cota nominal es holgada o cuya conversión redondea un flotante solo puede costar unos pocos valores extra, nunca una violación. Las filas que una biblioteca rechaza, como un codificador de ondeletas al que se le pide comprimir un arreglo unidimensional o un arreglo con un eje de tamaño uno, se registran como no aplicables con la razón de la propia biblioteca, y una fila cuya biblioteca opcional falta en la máquina se registra como no medida.</>}
      />
      <h3>{t('Where the bits go after the quantizer', 'A dónde van los bits después del cuantizador')}</h3>
      <P
        en={<>The quantizer leaves an array of integers, and what they cost is set by the entropy coder. One table for the whole array prices every symbol by how often it occurs anywhere, while the spread of the symbols often changes across a field. The adaptive form of the product sends a few tables and says where each applies: a tree over the array (binary in one dimension, a quadtree in two, an octree in three) whose every leaf names one of up to eight tables. The integers coded may be the codes or their first differences along every axis. The decoder reads the tree and the classes and searches for nothing. The tree is chosen by the coded bits, with its own cost counted.</>}
        es={<>El cuantizador deja un arreglo de enteros, y lo que cuestan lo fija el codificador de entropía. Una sola tabla para todo el arreglo valora cada símbolo según cuántas veces aparece en cualquier parte, mientras que la dispersión de los símbolos suele cambiar a lo largo de un campo. La forma adaptativa del producto envía unas pocas tablas y dice dónde se aplica cada una: un árbol sobre el arreglo (binario en una dimensión, cuaternario en dos, octal en tres) en el que cada hoja nombra una de hasta ocho tablas. Los enteros codificados pueden ser los códigos o sus primeras diferencias a lo largo de cada eje. El decodificador lee el árbol y las clases y no busca nada. El árbol se elige por los bits codificados, contando su propio costo.</>}
      />
      <Eq
        tex={tex`L = L_{\mathrm{map}} + \sum_{c=1}^{C} \sum_{i \in S_c} -\log_2 P_c(x_i)`}
        en="The total the encoder minimizes, in bits: L_map counts the split flags and the classes of the leaves, C the number of classes, S_c the symbols of class c, x_i a symbol and P_c the table of class c."
        es="El total que minimiza el codificador, en bits: L_map cuenta las marcas de división y las clases de las hojas, C es el número de clases, S_c los símbolos de la clase c, x_i un símbolo y P_c la tabla de la clase c."
      />
      <P
        en={<>The encoder alternates the pruning of the tree with the re-estimation of the tables, tries 2, 4 and 8 classes, and writes the candidate with the fewest real bytes. The plain form, one table, is always a candidate, so the result is never longer than the plain one. The Lorenzo row with classes, the certified recovery over it and the tessellation use this form. Choosing a class per quadtree leaf on coded bits, with alternating re-fitting, is due to Matsuda and collaborators <Cite id="matsuda2005" />; pruning a tree and clustering under a rate cost to Chou, Lookabaugh and Gray <Cite id="chou1989" /><Cite id="chou1989ecvq" />; and several entropy tables for climate fields to CliZ <Cite id="jian2024" />. Here it is applied to the residual of an error-bounded codec, and nothing more is claimed. It only prices the residual and cannot improve the prediction: where the statistics are the same everywhere the map is overhead and the plain form is kept, encoding takes longer, and the search is local, with no guarantee of the best map.</>}
        es={<>El codificador alterna la poda del árbol con la reestimación de las tablas, prueba 2, 4 y 8 clases, y escribe el candidato con menos bytes reales. La forma simple, una tabla, es siempre un candidato, así que el resultado nunca es más largo que el simple. La fila de Lorenzo con clases, la recuperación certificada sobre ella y la teselación usan esta forma. Elegir una clase por hoja de un árbol cuaternario según los bits codificados, con reajuste alternado, se debe a Matsuda y colaboradores <Cite id="matsuda2005" />; podar un árbol y agrupar bajo un costo de tasa, a Chou, Lookabaugh y Gray <Cite id="chou1989" /><Cite id="chou1989ecvq" />; y usar varias tablas de entropía en campos climáticos, a CliZ <Cite id="jian2024" />. Aquí se aplica al residuo de un códec con cota de error, y no se afirma nada más. Solo pone precio al residuo y no puede mejorar la predicción: donde la estadística es la misma en todas partes el mapa es un sobrecosto y se conserva la forma simple, codificar tarda más, y la búsqueda es local, sin garantía del mejor mapa.</>}
      />
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The bound is on values, not on any integral of them: none of these rows keeps the integral of a region, and the Benchmark page measures how far each drifts. The bound of the dual form holds only while max|u| / 2ε stays inside the exactness of 64-bit floats, and the engine refuses a bound finer than that. The three external codecs are comparison rows run through their libraries, not re-implementations, so their rates are those of the library versions installed on the measuring machine.',
          'La cota es sobre valores, no sobre ninguna integral de ellos: ninguna de estas filas conserva la integral de una región, y la página Benchmark mide cuánto se aleja cada una. La cota de la forma dual vale solo mientras max|u| / 2ε quede dentro de la exactitud de los flotantes de 64 bits, y el motor rechaza una cota más fina que eso. Los tres códecs externos son filas de comparación ejecutadas con sus bibliotecas, no reimplementaciones, así que sus tasas son las de las versiones instaladas en la máquina que mide.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 2. Patch bases. */
function PatchBases() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Patch bases', es: 'Bases por parches' }} area="method" kind="classical" refs={['ballester2020', 'gray1984', 'tesela-report']}>
      <P
        en={<>A patch codec cuts the domain into patches (square blocks on a grid or the sphere grid, leaves of a k-d tree on a mesh or a point cloud), describes each patch by its mean and a short prediction from a basis fitted on training fields, and codes the rest with the error-bounded residual of the previous family. Three bases are run. The principal-component basis is the orthogonal basis of the mean-removed training patches: for a set of orthogonal factors the error of a truncated representation equals the error of the dropped coefficients, which is the Parseval argument that the Tucker model of TTHRESH rests on <Cite id="ballester2020" />. A field chooses, for itself, how many components to keep and the step of their coefficients, by the fewest bits.</>}
        es={<>Un códec por parches corta el dominio en parches (bloques cuadrados en una malla regular o en la malla de la esfera, hojas de un árbol k-d en una malla no estructurada o una nube de puntos), describe cada parche por su media y una predicción corta desde una base ajustada con campos de entrenamiento, y codifica el resto con el residuo con cota de la familia anterior. Se ejecutan tres bases. La base de componentes principales es la base ortogonal de los parches de entrenamiento sin su media: para un conjunto de factores ortogonales el error de una representación truncada es el error de los coeficientes descartados, que es el argumento de Parseval en que descansa el modelo de Tucker de TTHRESH <Cite id="ballester2020" />. Cada campo elige, por sí mismo, cuántos componentes conservar y el paso de sus coeficientes, según el menor número de bits.</>}
      />
      <Eq
        tex={tex`\hat p_k = \hat m_k \mathbf 1 + \sum_{j=1}^{K} \hat c_{kj}\, \mathbf b_j, \qquad C = \frac{1}{N}\sum_{n=1}^{N} (\mathbf x_n - \bar m_n \mathbf 1)(\mathbf x_n - \bar m_n \mathbf 1)^{\top}, \qquad C\,\mathbf b_j = \lambda_j \mathbf b_j`}
        en="The principal-component prediction of patch k: m̂_k is its quantized mean, b_j the j-th unit eigenvector of the covariance C of the N mean-removed training patches x_n (with means m̄_n), λ_j the eigenvalues in decreasing order, K the number of components kept and ĉ_kj the quantized coefficient of the patch on b_j."
        es="La predicción por componentes principales del parche k: m̂_k es su media cuantizada, b_j el j-ésimo vector propio unitario de la covarianza C de los N parches de entrenamiento sin media x_n (con medias m̄_n), λ_j los valores propios en orden decreciente, K el número de componentes conservados y ĉ_kj el coeficiente cuantizado del parche sobre b_j."
      />
      <P
        en={<>The second basis is a codebook of shapes. A patch is split into a gain and a unit shape, x = g s, the codebook of unit shapes is trained by the generalized Lloyd algorithm with codebook splitting on the unit-norm, mean-removed training patches, and a patch is coded by the index of the codeword closest to its shape and a quantized gain <Cite id="gray1984" />. In the build the codewords are renormalized to unit norm after every update, so that choosing the codeword of largest inner product is the same as choosing the nearest one, and a patch with a zero gain code carries no shape index at all. The codebook is fitted on the training fields only, and its state is hashed into the header of every description so that a decoder refuses a different one.</>}
        es={<>La segunda base es un libro de formas. Un parche se separa en una ganancia y una forma unitaria, x = g s, el libro de formas unitarias se entrena con el algoritmo de Lloyd generalizado con división del libro sobre los parches de entrenamiento sin media y de norma unitaria, y un parche se codifica con el índice del código más cercano a su forma y una ganancia cuantizada <Cite id="gray1984" />. En la versión los códigos se renormalizan a norma unitaria tras cada actualización, de modo que elegir el código de mayor producto interno equivale a elegir el más cercano, y un parche con código de ganancia cero no lleva ningún índice de forma. El libro se ajusta solo con campos de entrenamiento, y su estado se resume en un hash dentro del encabezado de cada descripción para que un decodificador rechace uno distinto.</>}
      />
      <Eq
        tex={tex`\hat s_k = \mathbf y_{i^\ast}, \quad i^\ast = \arg\max_i \langle \mathbf s_k, \mathbf y_i\rangle, \qquad \mathbf y_i \leftarrow \frac{\sum_{k \in V_i} \mathbf s_k}{\left\|\sum_{k \in V_i} \mathbf s_k\right\|}, \qquad \hat p_k = \hat m_k \mathbf 1 + \hat g_k\, \hat s_k`}
        en="Shape-gain quantization: s_k is the unit shape of patch k, y_i the codewords, i* the chosen index, V_i the training shapes assigned to codeword i in a Lloyd iteration, ĝ_k the quantized gain and p̂_k the prediction of the patch."
        es="Cuantización forma-ganancia: s_k es la forma unitaria del parche k, y_i los códigos, i* el índice elegido, V_i las formas de entrenamiento asignadas al código i en una iteración de Lloyd, ĝ_k la ganancia cuantizada y p̂_k la predicción del parche."
      />
      <P
        en={<>The third basis needs no training: tensor Legendre polynomials on the patch, with its points mapped to the unit cube. The degree of every patch is written in a side stream, lowered where a patch has fewer points than coefficients, and chosen by the encoder in three passes: each patch first picks its degree alone by the fewest estimated bits, then field-level static models of the coefficient codes, the residual codes and the degrees are built from those choices, and the patches choose again against those models. The decoder and the stream layout do not depend on how the degrees were chosen. A field that is a polynomial of the chosen degree is recovered exactly, which is one of the oracles of the build, and the codec runs on grids, the sphere grid and meshes alike. The primary source of the polynomial fit is not among the references of this page, so only the engine's definition is stated <Cite id="tesela-report" />.</>}
        es={<>La tercera base no necesita entrenamiento: polinomios de Legendre tensoriales sobre el parche, con sus puntos mapeados al cubo unitario. El grado de cada parche se escribe en un flujo lateral, se baja donde un parche tiene menos puntos que coeficientes, y el codificador lo elige en tres pasadas: cada parche elige primero su grado solo, por el menor número estimado de bits, luego se construyen modelos estáticos de nivel de campo de los códigos de coeficientes, los códigos de residuo y los grados a partir de esas elecciones, y los parches eligen de nuevo contra esos modelos. El decodificador y la disposición de los flujos no dependen de cómo se eligieron los grados. Un campo que es un polinomio del grado elegido se recupera exactamente, lo que es uno de los oráculos de la versión, y el códec corre en mallas regulares, en la malla de la esfera y en mallas no estructuradas por igual. La fuente primaria del ajuste polinomial no está entre las referencias de esta página, así que solo se enuncia la definición del motor <Cite id="tesela-report" />.</>}
      />
      <Eq
        tex={tex`\hat p_k(\mathbf x) = \sum_{|\alpha| \le d_k} \hat c_{k\alpha} \prod_{a=1}^{D} P_{\alpha_a}(x_a), \qquad \mathbf x \in [-1,1]^D, \qquad \text{then } u_i - \hat p_{k(i)}(\mathbf x_i) \text{ is quantized at } 2\varepsilon`}
        en="The Legendre prediction of patch k: d_k is the degree chosen for the patch, α the multi-index of the polynomial of D variables, P_n the Legendre polynomial of degree n, x the coordinates of a point mapped to the unit cube of the patch and ĉ the quantized coefficients; the residual of every value against the prediction is coded at ε."
        es="La predicción de Legendre del parche k: d_k es el grado elegido para el parche, α el multiíndice del polinomio de D variables, P_n el polinomio de Legendre de grado n, x las coordenadas de un punto mapeadas al cubo unitario del parche y ĉ los coeficientes cuantizados; el residuo de cada valor contra la predicción se codifica a ε."
      />
      <P
        en={<>Before any basis acts, every patch is reduced to its mean. The mean of a patch is quantized at 2ε and coded as an integer; on a grid the integers are coded as the Lorenzo difference over the grid of patches, and on a mesh or a point cloud as the first difference along the order of the leaves, so a smooth field pays little for its means. The basis then describes only what the mean leaves, which is why a patch of the same field at a loose bound can be a mean alone and at a tight bound a mean, a few components and a residual. The region of a patch is also the unit of the integral budgets of the recovery families, which is why the same blocks, of 16 by 16 values, are used throughout the build.</>}
        es={<>Antes de que actúe cualquier base, cada parche se reduce a su media. La media de un parche se cuantiza a 2ε y se codifica como entero; en una malla regular los enteros se codifican como la diferencia de Lorenzo sobre la malla de parches, y en una malla no estructurada o una nube de puntos como la primera diferencia a lo largo del orden de las hojas, de modo que un campo suave paga poco por sus medias. La base describe entonces solo lo que deja la media, por lo que un parche del mismo campo con una cota holgada puede ser solo una media y con una cota estricta una media, unos pocos componentes y un residuo. La región de un parche es también la unidad de los presupuestos integrales de las familias de recuperación, por lo que se usan los mismos bloques, de 16 por 16 valores, en toda la versión.</>}
      />
      <Figure caption={t('The three patch bases share one ending: whatever the prediction, the residual against it is quantized at the bound.', 'Las tres bases por parches comparten un final: sea cual sea la predicción, el residuo contra ella se cuantiza a la cota.')}>
        <Diagram
          cols={3}
          label={{ en: 'Patch bases', es: 'Bases por parches' }}
          nodes={[
            { id: 'cut', col: 1, row: 0, title: { en: 'Cut into patches', es: 'Cortar en parches' }, sub: { en: 'blocks or k-d leaves', es: 'bloques u hojas k-d' }, tone: 'plain' },
            { id: 'pca', col: 0, row: 1, title: { en: 'Principal components', es: 'Componentes principales' }, sub: { en: 'basis fitted on training patches', es: 'base ajustada con parches de entrenamiento' } },
            { id: 'vq', col: 1, row: 1, title: { en: 'Shape and gain codebook', es: 'Libro de formas y ganancias' }, sub: { en: 'Lloyd with splitting', es: 'Lloyd con división' } },
            { id: 'leg', col: 2, row: 1, title: { en: 'Legendre polynomials', es: 'Polinomios de Legendre' }, sub: { en: 'no training', es: 'sin entrenamiento' } },
            { id: 'res', col: 1, row: 2, title: { en: 'Residual at the bound', es: 'Residuo a la cota' }, sub: { en: 'dual quantization at ε, escapes stored apart', es: 'cuantización dual a ε, excepciones aparte' }, tone: 'good' },
          ]}
          edges={[
            { from: 'cut', to: 'pca' },
            { from: 'cut', to: 'vq' },
            { from: 'cut', to: 'leg' },
            { from: 'pca', to: 'res' },
            { from: 'vq', to: 'res' },
            { from: 'leg', to: 'res' },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The bases are fitted on training fields and their states are shared decoder state: the rate of a row counts the streams of the description, and the matrix reports the bytes of the state apart. A basis fitted on one case says nothing about another case, and a patch family struggles on a field whose detail is uneven, because every patch pays for the same description. The bound never comes from the basis: it comes from the residual step, so a poor basis costs bits and never correctness.',
          'Las bases se ajustan con campos de entrenamiento y sus estados son estado compartido del decodificador: la tasa de una fila cuenta los flujos de la descripción, y la matriz informa aparte los bytes del estado. Una base ajustada en un caso no dice nada de otro caso, y una familia por parches sufre en un campo de detalle desigual, porque cada parche paga la misma descripción. La cota nunca viene de la base: viene del paso del residuo, así que una base mala cuesta bits y nunca corrección.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 3. Learned tokenizers. */
function LearnedTokenizers() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Learned tokenizers', es: 'Tokenizadores aprendidos' }} area="method" kind="learned" refs={['vandenoord2017', 'lancucki2020', 'mentzer2023', 'zeghidour2021', 'lee2022rq', 'liu2021', 'tancik2020', 'sitzmann2020', 'perez2018', 'tesela-report']}>
      <P
        en={<>A learned tokenizer maps a field, or each patch of it, to a short sequence of discrete symbols and decodes a prediction from the symbols alone; the symbols are what is shared between patches and what a downstream model could read. The vector-quantized autoencoder replaces each latent vector by its nearest codeword, z_q = e_k with k the index of the closest entry, and trains through the non-differentiable choice by copying the gradient of the decoder input to the encoder output; the codebook and the encoder are pulled toward each other by two terms with stop-gradients <Cite id="vandenoord2017" />. The main failure of this family is codebook collapse, a small share of the codes in use; data-dependent initialization of the codebook from the encoder outputs and the replacement of unused codes are the published remedies, and the build applies both together with an exponential moving average of the codebook <Cite id="lancucki2020" /><Cite id="zeghidour2021" />.</>}
        es={<>Un tokenizador aprendido mapea un campo, o cada parche de él, a una secuencia corta de símbolos discretos y decodifica una predicción solo desde los símbolos; los símbolos son lo que se comparte entre parches y lo que un modelo posterior podría leer. El autocodificador con cuantización vectorial reemplaza cada vector latente por su código más cercano, z_q = e_k con k el índice de la entrada más próxima, y entrena a través de la elección no diferenciable copiando el gradiente de la entrada del decodificador a la salida del codificador; el libro y el codificador se acercan entre sí por dos términos con gradiente detenido <Cite id="vandenoord2017" />. La falla principal de esta familia es el colapso del libro, una fracción pequeña de los códigos en uso; la inicialización del libro con las salidas del codificador y el reemplazo de códigos sin uso son los remedios publicados, y la versión aplica ambos junto con un promedio móvil exponencial del libro <Cite id="lancucki2020" /><Cite id="zeghidour2021" />.</>}
      />
      <Eq
        tex={tex`z_q = e_k, \ \ k = \arg\min_j \|z_e - e_j\|_2, \qquad \mathcal L = \|x - \hat x\|_2^2 + \|\operatorname{sg}[z_e] - e\|_2^2 + \beta\, \|z_e - \operatorname{sg}[e]\|_2^2`}
        en="The vector-quantized autoencoder: z_e is the encoder output, e_j the codebook entries, z_q the quantized latent, sg the stop-gradient (identity forward, zero derivative), x the input and x̂ its reconstruction, and β the weight of the commitment term (0.25 in the original experiments)."
        es="El autocodificador con cuantización vectorial: z_e es la salida del codificador, e_j las entradas del libro, z_q el latente cuantizado, sg el gradiente detenido (identidad hacia adelante, derivada cero), x la entrada y x̂ su reconstrucción, y β el peso del término de compromiso (0,25 en los experimentos originales)."
      />
      <P
        en={<>Finite scalar quantization avoids the codebook altogether. Each latent channel is bounded by a hyperbolic tangent scaled to its number of levels and then rounded, so the implicit codebook is the product of the levels, every code is reachable by construction, and no codebook loss, commitment loss or entropy penalty is needed <Cite id="mentzer2023" />. The residual form stacks several such stages, each coding what the previous ones left, so that the sum of the first d stages is a coarse-to-fine approximation of the latent; trained with the later stages dropped at random, every prefix of stages decodes <Cite id="lee2022rq" /><Cite id="zeghidour2021" />. That is the property the tessellation of the next family builds on: a description truncated after any stage still decodes, at a rate that grows with the stages kept.</>}
        es={<>La cuantización escalar finita evita el libro por completo. Cada canal latente se acota con una tangente hiperbólica escalada a su número de niveles y luego se redondea, de modo que el libro implícito es el producto de los niveles, todo código es alcanzable por construcción, y no hacen falta pérdida del libro, pérdida de compromiso ni penalización de entropía <Cite id="mentzer2023" />. La forma residual apila varias etapas así, cada una codificando lo que dejaron las anteriores, de modo que la suma de las d primeras etapas es una aproximación de gruesa a fina del latente; entrenada con las etapas finales descartadas al azar, todo prefijo de etapas decodifica <Cite id="lee2022rq" /><Cite id="zeghidour2021" />. Esa es la propiedad sobre la que se construye la teselación de la familia siguiente: una descripción truncada tras cualquier etapa aún decodifica, a una tasa que crece con las etapas conservadas.</>}
      />
      <Eq
        tex={tex`\hat z = \operatorname{round}\!\big(\lfloor L/2 \rfloor \tanh z\big), \quad |\mathcal C| = \prod_i L_i, \qquad r_0 = z,\ \ \hat z_d = Q(r_{d-1}),\ \ r_d = r_{d-1} - \hat z_d, \qquad \hat z^{(d)} = \sum_{i \le d} \hat z_i`}
        en="Left: finite scalar quantization of a latent channel z with L levels, whose implicit codebook C has the product of the numbers of levels L_i as its size. Right: residual quantization, where r_d is the residual after d stages, Q the quantizer of one stage, ẑ_d its output and ẑ^(d) the prefix approximation after d stages."
        es="Izquierda: cuantización escalar finita de un canal latente z con L niveles, cuyo libro implícito C tiene como tamaño el producto de los números de niveles L_i. Derecha: cuantización residual, donde r_d es el residuo tras d etapas, Q el cuantizador de una etapa, ẑ_d su salida y ẑ^(d) la aproximación del prefijo tras d etapas."
      />
      <P
        en={<>Two other rows predict instead of tokenizing. The autoencoder predictor follows AE-SZ: the field is cut into blocks, a small convolutional autoencoder maps each block to a few latent values quantized uniformly, and for every block the encoder keeps the cheaper of two ways to code it against the bound, the local Lorenzo predictor or the autoencoder prediction followed by the quantized residual, with one flag per block <Cite id="liu2021" />. The set-field tokenizer works on any two-dimensional domain: a set encoder reads the points of a patch as coordinates and values, the coordinates entering through random Fourier features <Cite id="tancik2020" />, pools them to a short latent vector quantized by finite scalar quantization, and a decoder with sine activations <Cite id="sitzmann2020" /> modulated feature by feature by the patch code <Cite id="perez2018" /> predicts the value at any coordinate of the patch.</>}
        es={<>Otras dos filas predicen en lugar de tokenizar. El predictor con autocodificador sigue a AE-SZ: el campo se corta en bloques, un autocodificador convolucional pequeño mapea cada bloque a unos pocos valores latentes cuantizados de modo uniforme, y para cada bloque el codificador conserva la más barata de dos formas de codificarlo contra la cota, el predictor local de Lorenzo o la predicción del autocodificador seguida del residuo cuantizado, con una marca por bloque <Cite id="liu2021" />. El tokenizador de conjuntos funciona en cualquier dominio bidimensional: un codificador de conjuntos lee los puntos de un parche como coordenadas y valores, con las coordenadas introducidas mediante rasgos de Fourier aleatorios <Cite id="tancik2020" />, los agrupa en un vector latente corto cuantizado por cuantización escalar finita, y un decodificador con activaciones seno <Cite id="sitzmann2020" /> modulado rasgo a rasgo por el código del parche <Cite id="perez2018" /> predice el valor en cualquier coordenada del parche.</>}
      />
      <Eq
        tex={tex`\gamma(\mathbf v) = \big[\cos(2\pi \mathbf b_j^{\top}\mathbf v),\ \sin(2\pi \mathbf b_j^{\top}\mathbf v)\big]_{j=1}^{m}, \quad \phi(\mathbf h) = \sin(\omega_0 W \mathbf h + \mathbf b), \quad \operatorname{FiLM}(\mathbf h \mid \mathbf c) = \mathbf s(\mathbf c) \odot \mathbf h + \mathbf o(\mathbf c)`}
        en="The pieces of the set-field network: γ the random Fourier features of a coordinate v with frequencies b_j drawn from a Gaussian, φ a sine layer with weights W, bias b and frequency scale ω0 (30 in the original initialization), and FiLM the feature-wise scale s and shift o computed from the conditioning vector c, here the quantized patch code."
        es="Las piezas de la red del tokenizador de conjuntos: γ los rasgos de Fourier aleatorios de una coordenada v con frecuencias b_j sorteadas de una gaussiana, φ una capa seno con pesos W, sesgo b y escala de frecuencia ω0 (30 en la inicialización original), y FiLM la escala s y el desplazamiento o por rasgo calculados desde el vector de condicionamiento c, aquí el código cuantizado del parche."
      />
      <P
        en={<>None of these networks takes an error bound as a target, and none can promise one; the build gives them one from outside. Whatever a network predicts, the residual of the source against its prediction is quantized at ε, so the reconstruction is the prediction plus a multiple of 2ε and the pointwise error is at most ε for any weights, trained or not. What the network decides is only how many bits the residual then costs. The state of a network is the shared decoder state of the row: its hash is written in every header, its size is reported apart as model bytes, and a row whose model is absent or was trained on another split is recorded as not measured, never filled by another model.</>}
        es={<>Ninguna de estas redes toma una cota de error como objetivo, y ninguna puede prometer una; la versión se la da desde fuera. Sea cual sea la predicción de una red, el residuo de la fuente contra su predicción se cuantiza a ε, de modo que la reconstrucción es la predicción más un múltiplo de 2ε y el error puntual es a lo más ε para cualesquiera pesos, entrenados o no. Lo que decide la red es solo cuántos bits cuesta entonces el residuo. El estado de una red es el estado compartido del decodificador de la fila: su hash se escribe en cada encabezado, su tamaño se informa aparte como bytes del modelo, y una fila cuyo modelo falta o se entrenó con otra partición se registra como no medida, nunca rellenada con otro modelo.</>}
      />
      <Figure caption={t('A learned row: the network predicts from discrete symbols, and the residual step gives the bound whatever the network does.', 'Una fila aprendida: la red predice desde símbolos discretos, y el paso del residuo da la cota haga lo que haga la red.')}>
        <Diagram
          cols={4}
          label={{ en: 'A learned tokenizer', es: 'Un tokenizador aprendido' }}
          nodes={[
            { id: 'enc', col: 0, row: 0, title: { en: 'Encoder', es: 'Codificador' }, sub: { en: 'field or patch to a latent vector', es: 'campo o parche a un vector latente' } },
            { id: 'qz', col: 1, row: 0, title: { en: 'Quantizer', es: 'Cuantizador' }, sub: { en: 'codebook or scalar levels give the symbols', es: 'libro o niveles escalares dan los símbolos' }, tone: 'good' },
            { id: 'dec', col: 2, row: 0, title: { en: 'Decoder', es: 'Decodificador' }, sub: { en: 'a prediction from the symbols alone', es: 'una predicción solo desde los símbolos' } },
            { id: 'res', col: 3, row: 0, title: { en: 'Residual at the bound', es: 'Residuo a la cota' }, sub: { en: 'quantized at 2ε against the prediction', es: 'cuantizado a 2ε contra la predicción' }, tone: 'warn' },
          ]}
          edges={[
            { from: 'enc', to: 'qz' },
            { from: 'qz', to: 'dec' },
            { from: 'dec', to: 'res' },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The learned tokenizers run on two-dimensional grids, the sphere grid and two-dimensional meshes within one 8 GB GPU; three-dimensional fields are covered by the recovery layer on top of the established codecs, not by a learned tokenizer. A learned decoder agrees with its encoder on the machine and library versions that made it and may differ by rounding on another machine, so the matrix records the platform with every learned result and the bound is claimed only for the decoders that were measured. A tokenizer may lose to an established codec in rate at a tight bound, and the page reports it as measured.',
          'Los tokenizadores aprendidos corren en mallas regulares bidimensionales, en la malla de la esfera y en mallas bidimensionales no estructuradas dentro de una GPU de 8 GB; los campos tridimensionales los cubre la capa de recuperación sobre los códecs establecidos, no un tokenizador aprendido. Un decodificador aprendido coincide con su codificador en la máquina y las versiones de biblioteca que lo hicieron y puede diferir por redondeo en otra máquina, así que la matriz registra la plataforma con cada resultado aprendido y la cota se afirma solo para los decodificadores que se midieron. Un tokenizador puede perder en tasa frente a un códec establecido con una cota estricta, y la página lo informa tal como se midió.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 4. Integral constraints. */
function IntegralConstraints() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Integral constraints', es: 'Restricciones integrales' }} area="method" kind="classical" refs={['hansen2023', 'jiao2022', 'liu2025', 'lee2022qoi', 'ainsworth2019', 'zhang2010', 'li2023', 'tesela-report']}>
      <P
        en={<>A pointwise bound says nothing about what a region holds. For a channel u with quadrature weights w, the budget of a region P_k, its mass, energy or flux, is the weighted sum of its values, and the build asks the recovery to keep every such sum within a declared tolerance τ of the source's. Four other ways to keep it are run as comparison rows: two that a team would try first, and two published methods that hold the average of a region. All are measured on the same held-out fields as the proposed recovery of the next family.</>}
        es={<>Una cota puntual no dice nada de lo que contiene una región. Para un canal u con pesos de cuadratura w, el presupuesto de una región P_k, su masa, energía o flujo, es la suma ponderada de sus valores, y la versión pide a la recuperación que mantenga cada una de esas sumas a menos de una tolerancia declarada τ de la de la fuente. Se ejecutan como filas de comparación otras cuatro formas de lograrlo: dos que un equipo probaría primero, y dos métodos publicados que sostienen el promedio de una región. Todas se miden en los mismos campos reservados que la recuperación propuesta de la familia siguiente.</>}
      />
      <Eq
        tex={tex`m_k = \sum_{i \in P_k} w_i\, u_i, \qquad W_k = \sum_{i \in P_k} w_i, \qquad \Big|\sum_{i \in P_k} w_i\, (\hat u_i - u_i)\Big| \le \tau \quad \text{for every region } k`}
        en="The budget of a region: m_k is the integral of the source over region P_k, W_k the weight of the region (its area or volume), w_i the quadrature weight of value i, û the recovered field and τ the tolerance on every region integral."
        es="El presupuesto de una región: m_k es la integral de la fuente sobre la región P_k, W_k el peso de la región (su área o volumen), w_i el peso de cuadratura del valor i, û el campo recuperado y τ la tolerancia sobre cada integral de región."
      />
      <P
        en={<>The first way corrects the decoded field after decoding, by the equality-constrained least-squares update that ProbConserv derives for a learned model and that, with the constraint noise sent to zero, converges to the constrained minimizer of the weighted distance to the model output <Cite id="hansen2023" />. With one integral per region it is a uniform shift of the region's values by the deficit divided by the region's weight. The integrals are restored, but the shift is added on top of a base error that may already sit at the bound, so the pointwise error can reach the bound plus the shift. A comparable study found the same trade: a constrained post-processing kept derived quantities within a small normalized error while the error of the primary data rose by about nine to ten percent <Cite id="lee2022qoi" />.</>}
        es={<>La primera forma corrige el campo decodificado después de decodificar, con la actualización de mínimos cuadrados con restricción de igualdad que ProbConserv deriva para un modelo aprendido y que, con el ruido de la restricción llevado a cero, converge al minimizador restringido de la distancia ponderada a la salida del modelo <Cite id="hansen2023" />. Con una integral por región es un desplazamiento uniforme de los valores de la región por el déficit dividido por el peso de la región. Las integrales se restauran, pero el desplazamiento se suma sobre un error base que ya puede estar en la cota, así que el error puntual puede llegar a la cota más el desplazamiento. Un estudio comparable halló el mismo intercambio: un posprocesamiento con restricciones mantuvo las cantidades derivadas dentro de un error normalizado pequeño mientras el error de los datos primarios subía alrededor de un nueve a un diez por ciento <Cite id="lee2022qoi" />.</>}
      />
      <Eq
        tex={tex`\mathbf x = \mathbf x_0 - W^{-1} G^{\top}\big(G W^{-1} G^{\top}\big)^{-1}(G\mathbf x_0 - \mathbf b), \qquad \hat u_i = v_{0,i} + \frac{\hat m_k - \sum_{j \in P_k} w_j\, v_{0,j}}{W_k} \ \ (i \in P_k)`}
        en="Left: the equality-constrained least-squares correction, where x_0 is the decoded field, G the matrix whose rows are the weighted region sums, b the target values of the constraints, W the diagonal matrix of weights and x the corrected field. Right: its form for one integral per region, where v_0 is the decoded field, m̂_k the transmitted integral of region k and the quotient the uniform shift."
        es="Izquierda: la corrección de mínimos cuadrados con restricción de igualdad, donde x_0 es el campo decodificado, G la matriz cuyas filas son las sumas ponderadas por región, b los valores objetivo de las restricciones, W la matriz diagonal de pesos y x el campo corregido. Derecha: su forma para una integral por región, donde v_0 es el campo decodificado, m̂_k la integral transmitida de la región k y el cociente el desplazamiento uniforme."
      />
      <P
        en={<>The second way tightens the pointwise bound until it implies the integral tolerance: if every value is within ε' of the source, a region's integral is within ε' times the region's weight, so ε' = min(ε, τ divided by the largest region weight), less the decoder tolerance, makes every integral hold by the triangle inequality and needs no side stream. It is the way quantity-of-interest preserving compression derives pointwise bounds from the tolerance of a derived quantity <Cite id="jiao2022" />, and the way MGARD bounds a bounded linear functional by dividing the tolerance by the functional's operator norm <Cite id="ainsworth2019" />. Its cost is rate: the quantization step is 2ε', and the plateau regime of an embedded coder gives about one extra bit per value for every halving of the step <Cite id="li2023" />. A third precedent, the scaling limiter of high-order schemes, keeps a cell average exactly while bringing the values of the cell inside given bounds <Cite id="zhang2010" />, which is the shape of the guarantee the next family aims at.</>}
        es={<>La segunda forma ajusta la cota puntual hasta que implique la tolerancia de integral: si todo valor está a menos de ε' de la fuente, la integral de una región está a menos de ε' veces el peso de la región, de modo que ε' = min(ε, τ dividido por el mayor peso de región), menos la tolerancia del decodificador, hace que toda integral se cumpla por la desigualdad triangular y no necesita flujo lateral. Es la forma en que la compresión que preserva cantidades de interés deriva cotas puntuales desde la tolerancia de una cantidad derivada <Cite id="jiao2022" />, y la forma en que MGARD acota un funcional lineal acotado dividiendo la tolerancia por la norma de operador del funcional <Cite id="ainsworth2019" />. Su costo es tasa: el paso de cuantización es 2ε', y el régimen de meseta de un codificador embebido da cerca de un bit extra por valor por cada reducción a la mitad del paso <Cite id="li2023" />. Un tercer precedente, el limitador de escala de los esquemas de alto orden, conserva exactamente el promedio de una celda mientras lleva los valores de la celda dentro de cotas dadas <Cite id="zhang2010" />, que es la forma de la garantía a la que apunta la familia siguiente.</>}
      />
      <Eq
        tex={tex`\varepsilon' = \min\!\Big(\varepsilon,\ \frac{\tau - \delta \max_k W_k}{\max_k W_k}\Big), \qquad \Big|\sum_{i \in P_k} w_i(\hat u_i - u_i)\Big| \le \sum_{i \in P_k} w_i\, |\hat u_i - u_i| \le \varepsilon'\, W_k \le \tau, \qquad \Delta R \approx \log_2\frac{\varepsilon}{\varepsilon'}`}
        en="The tightened pointwise bound: ε' is the bound the base codec is run at, δ the declared decoder tolerance, W_k the weight of region k and τ the integral tolerance. The chain of inequalities is the triangle inequality that makes every region integral hold; ΔR is the extra rate in bits per value at high rate, one bit for every halving of the quantization step."
        es="La cota puntual más estricta: ε' es la cota a la que corre el códec base, δ la tolerancia declarada del decodificador, W_k el peso de la región k y τ la tolerancia de integral. La cadena de desigualdades es la desigualdad triangular que hace que toda integral de región se cumpla; ΔR es la tasa extra en bits por valor a tasa alta, un bit por cada reducción a la mitad del paso de cuantización."
      />
      <P
        en={<>The first published method, the running budget of Jiao and collaborators <Cite id="jiao2022" />, gives each value, as it is coded, a bound taken from what is left of its region's budget: the tolerance less the absolute value of the error already accumulated, shared over the weight still to be coded. The absolute value is needed: the printed formula is signed, and with a signed error a region can end at three times its tolerance. The bound is rounded down to one of a few levels, whose index is sent with the code. The product's row uses the authors' rule for plain averages, which doubles the bound while more than half of the region's weight remains.</>}
        es={<>El primer método publicado, el presupuesto acumulado de Jiao y colaboradores <Cite id="jiao2022" />, da a cada valor, al codificarlo, una cota tomada de lo que queda del presupuesto de su región: la tolerancia menos el valor absoluto del error ya acumulado, repartida sobre el peso que falta por codificar. El valor absoluto es necesario: la fórmula impresa tiene signo, y con un error con signo una región puede terminar en tres veces su tolerancia. La cota se redondea hacia abajo a uno de unos pocos niveles, cuyo índice se envía con el código. La fila del producto usa la regla de los autores para promedios simples, que duplica la cota mientras quede más de la mitad del peso de la región.</>}
      />
      <Eq
        tex={tex`b_i = \min\!\Big(\varepsilon_b,\ \frac{\tau' - |e_k|}{R_{k,i}}\Big), \qquad |e_k + w_i(\hat u_i - u_i)| \le |e_k| + \frac{w_i}{R_{k,i}}\big(\tau' - |e_k|\big) \le \tau'`}
        en="The running budget: b_i is the bound of value i before it is rounded down to a level, ε_b the global bound, τ' the tolerance less its margins, e_k the weighted error already accumulated in region k, R the weight of the region still to be coded (value i included) and w_i the weight of the value. The inequality shows by induction that the region stays within τ'."
        es="El presupuesto acumulado: b_i es la cota del valor i antes de redondearla a un nivel, ε_b la cota global, τ' la tolerancia menos sus márgenes, e_k el error ponderado ya acumulado en la región k, R el peso de la región que falta por codificar (incluido el valor i) y w_i el peso del valor. La desigualdad muestra por inducción que la región permanece dentro de τ'."
      />
      <P
        en={<>The second is the restoration step of QPET <Cite id="liu2025" />. QPET derives bounds per value from the tolerance, among them a statistical bound for regions that it states is not strict, and then validates and corrects without loss. The product runs only the correction: the base codes the field at a bound ε_b no looser than ε, and then, in every region whose integral is out of tolerance, source values are stored exactly, one by one, those that add most to the excess first, until the region is inside. Both methods guarantee the average of every region, and in this comparison the predictor and the entropy coder are ours, so their rates are not those of the authors' compressors.</>}
        es={<>El segundo es el paso de restauración de QPET <Cite id="liu2025" />. QPET deriva cotas por valor desde la tolerancia, entre ellas una cota estadística para regiones que declara no estricta, y luego valida y corrige sin pérdida. El producto ejecuta solo la corrección: la base codifica el campo a una cota ε_b no más holgada que ε, y después, en cada región cuya integral está fuera de tolerancia, se guardan valores de la fuente exactamente, uno por uno, primero los que más aportan al exceso, hasta que la región queda dentro. Ambos métodos garantizan el promedio de cada región, y en esta comparación el predictor y el codificador de entropía son nuestros, así que sus tasas no son las de los compresores de los autores.</>}
      />
      <Eq
        tex={tex`n_k = \min\Big\{ n : \Big|\sum_{j>n} d_{(j)}\Big| \le \tau' \Big\}, \qquad d_i = w_i\,(y_i - u_i), \qquad \hat u_i = \begin{cases} u_i & i \in S_k \\ y_i & \text{otherwise} \end{cases}`}
        en="The restoration: y is the base's decoded field, d_i the weighted error of value i, d_(j) these errors ordered by their contribution to the excess, n_k the fewest values stored in region k and S_k those values."
        es="La restauración: y es el campo decodificado de la base, d_i el error ponderado del valor i, d_(j) esos errores ordenados por su aporte al exceso, n_k el menor número de valores guardados en la región k y S_k esos valores."
      />
      <P
        en={<>The rows show what there is to trade. The projection after decoding is cheap in rate and can leave the pointwise bound; the other three keep both guarantees and pay for it in rate, by a finer step everywhere, by bounds that shrink as a budget is spent, or by values stored exactly. All use the same regions as the rest of the build, blocks of 16 by 16 values on a grid or the sphere grid and the leaves of a k-d tree of the same size on a mesh or a point cloud, and the same tolerance, one hundredth of what the bound allows over a full block, so that a tolerance is a share of the bound and not an unrelated number. The Benchmark page measures them beside the recovery of the next family, on every case and at every bound.</>}
        es={<>Las filas muestran qué compromisos hay. La proyección tras decodificar es barata en tasa y puede salirse de la cota puntual; las otras tres conservan ambas garantías y lo pagan en tasa, con un paso más fino en todas partes, con cotas que se achican a medida que se gasta un presupuesto, o con valores guardados exactamente. Todas usan las mismas regiones que el resto de la versión, bloques de 16 por 16 valores en una malla regular o en la malla de la esfera y las hojas de un árbol k-d del mismo tamaño en una malla no estructurada o una nube de puntos, y la misma tolerancia, una centésima de lo que permite la cota sobre un bloque completo, de modo que una tolerancia es una fracción de la cota y no un número sin relación. La página Benchmark las mide junto a la recuperación de la familia siguiente, en cada caso y con cada cota.</>}
      />
      <Figure caption={t('Four other ways to keep a region integral, and what each gives up or adds.', 'Otras cuatro formas de conservar una integral de región, y a qué renuncia o qué agrega cada una.')}>
        <Diagram
          cols={4}
          label={{ en: 'Integral constraints', es: 'Restricciones integrales' }}
          nodes={[
            { id: 'base', col: 1, row: 0, span: 2, title: { en: 'Bound ε on values, tolerance τ on regions', es: 'Cota ε en valores, tolerancia τ en regiones' }, sub: { en: 'a bound alone lets region integrals drift', es: 'una cota sola deja que las integrales de región se desvíen' }, tone: 'plain' },
            { id: 'lsq', col: 0, row: 1, title: { en: 'Projection after decoding', es: 'Proyección tras decodificar' }, sub: { en: 'integrals restored, pointwise bound can be lost', es: 'integrales restauradas, la cota puntual puede perderse' }, tone: 'bad' },
            { id: 'tight', col: 1, row: 1, title: { en: 'Tightened pointwise bound', es: 'Cota puntual más estricta' }, sub: { en: 'both hold, a finer step everywhere', es: 'ambas se cumplen, un paso más fino en todas partes' }, tone: 'warn' },
            { id: 'run', col: 2, row: 1, title: { en: 'Running budget', es: 'Presupuesto acumulado' }, sub: { en: 'a bound per value from what is left', es: 'una cota por valor según lo que queda' }, tone: 'warn' },
            { id: 'rest', col: 3, row: 1, title: { en: 'Restoration', es: 'Restauración' }, sub: { en: 'exact values where a region fails', es: 'valores exactos donde una región falla' }, tone: 'warn' },
          ]}
          edges={[
            { from: 'base', to: 'lsq' },
            { from: 'base', to: 'tight' },
            { from: 'base', to: 'run' },
            { from: 'base', to: 'rest' },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'These rows handle linear functionals only, the weighted sum of a channel over a region; a nonlinear derived quantity is not covered. The projection after decoding loses the pointwise bound by design and the page measures how far. The running budget holds the tolerance by induction and the restoration by checking the decoded field; a region whose error is spread over many small contributions needs many exact values in the latter. None of them has a proof of optimality in rate, and a divergence-free reconstruction of a vector field is outside this build.',
          'Estas filas tratan solo funcionales lineales, la suma ponderada de un canal sobre una región; una cantidad derivada no lineal no está cubierta. La proyección tras decodificar pierde la cota puntual por diseño y la página mide cuánto. El presupuesto acumulado sostiene la tolerancia por inducción y la restauración verificando el campo decodificado; una región cuyo error se reparte en muchas contribuciones pequeñas necesita muchos valores exactos en la segunda. Ninguna tiene una prueba de optimalidad en tasa, y la reconstrucción de un campo vectorial sin divergencia queda fuera de esta versión.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 5. Certified conservative recovery: one offset of the quantizer per region, and the projection for bases without that grid. */
function CertifiedRecovery() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Certified conservative recovery', es: 'Recuperación conservativa certificada' }} area="method" kind="classical" refs={['tesela-report', 'chen2001', 'bist2000', 'cont2014', 'doerr2006', 'cox1987', 'benedetto2006', 'lipshitz1992']}>
      <P
        en={<>A base codec that keeps every value within ε of the source promises nothing about the sum a region holds: the errors can all point the same way, so the integral of a region can be off by ε times the weight of the region. The recovery asks that integral to be within a tolerance τ far smaller than that, so the errors have to be steered without loosening the bound.</>}
        es={<>Un códec base que mantiene cada valor a menos de ε de la fuente no promete nada sobre la suma que contiene una región: los errores pueden apuntar todos hacia el mismo lado, así que la integral de una región puede desviarse ε veces el peso de la región. La recuperación pide que esa integral esté a menos de una tolerancia τ mucho menor que eso, así que hay que dirigir los errores sin aflojar la cota.</>}
      />
      <P
        en={<>Where the base codec ends in a uniform quantizer, the recovery steers them by moving the grid of that quantizer. For each value the base has a prediction p and an integer code q of the residual r = u − p, with a step s = 2ε_q. The recovery gives every region one offset o, a fraction of a step: the encoder codes q = rint((r − o) / s) and the decoder returns v = p + (s q + o). Moving the grid does not widen its bins, so every value stays within s/2 = ε_q of the source, and the pointwise bound holds for any offset. The method is the product's own and its definitions are those of the engine, recorded in the technical report <Cite id="tesela-report" />.</>}
        es={<>Cuando el códec base termina en un cuantizador uniforme, la recuperación los dirige moviendo la grilla de ese cuantizador. Para cada valor la base tiene una predicción p y un código entero q del residuo r = u − p, con un paso s = 2ε_q. La recuperación da a cada región un desplazamiento o de la grilla, una fracción de paso: el codificador codifica q = rint((r − o) / s) y el decodificador devuelve v = p + (s q + o). Mover la grilla no ensancha sus intervalos, así que cada valor queda a menos de s/2 = ε_q de la fuente, y la cota puntual vale para cualquier desplazamiento. El método es propio del producto y sus definiciones son las del motor, registradas en el informe técnico <Cite id="tesela-report" />.</>}
      />
      <Eq
        tex={tex`q_i = \operatorname{rint}\!\Big(\frac{u_i - p_i - o_{j}}{s}\Big), \qquad v_i = p_i + (s\,q_i + o_{j}), \qquad |v_i - u_i| \le \frac{s}{2} = \varepsilon_q`}
        en="The decoder of the offset: u_i is the source value, p_i its prediction, s = 2ε_q the step, o_j the offset of the region that holds value i, q_i the integer code and v_i the recovered value."
        es="El decodificador del desplazamiento: u_i es el valor de la fuente, p_i su predicción, s = 2ε_q el paso, o_j el desplazamiento de la región que contiene el valor i, q_i el código entero y v_i el valor recuperado."
      />
      <BudgetBar
        label={{ en: 'The budget of the pointwise bound', es: 'El presupuesto de la cota puntual' }}
        total={{ en: 'ε = ε_q + δ + σ', es: 'ε = ε_q + δ + σ' }}
        parts={[
          { id: 'eq', share: 86, tone: 'accent', symbol: 'ε_q', name: { en: 'what the base codec may use: it runs at ε_q, and the offset takes no part of the bound', es: 'lo que puede usar el códec base: corre a ε_q, y el desplazamiento no toma parte de la cota' } },
          { id: 'd', share: 8, tone: 'warn', symbol: 'δ', name: { en: 'the declared decoder tolerance: the largest difference allowed between the predictions of two machines', es: 'la tolerancia declarada del decodificador: la mayor diferencia permitida entre las predicciones de dos máquinas' } },
          { id: 's', share: 6, tone: 'plain', symbol: 'σ', name: { en: 'a margin for the rounding of floating-point numbers', es: 'un margen para el redondeo de los números de punto flotante' } },
        ]}
      />
      <P
        en={<>Moving the grid of a region changes the sum of its errors. Take K offsets spread evenly over one step, o_j = (j − ⌊K/2⌋) s / K for j from 0 to K − 1, and write E_k(j) for the weighted sum of the errors of region k at offset j, where W_k is the weight of the region. Then some offset always leaves that sum within the tolerance, provided there are enough of them.</>}
        es={<>Mover la grilla de una región cambia la suma de sus errores. Se toman K desplazamientos repartidos de forma pareja en un paso, o_j = (j − ⌊K/2⌋) s / K para j de 0 a K − 1, y se escribe E_k(j) para la suma ponderada de los errores de la región k en el desplazamiento j, donde W_k es el peso de la región. Entonces siempre hay algún desplazamiento que deja esa suma dentro de la tolerancia, siempre que haya suficientes.</>}
      />
      <Eq
        tex={tex`K \ge \frac{s\,W_k}{2\tau} \ \Longrightarrow\ \exists\, j:\ |E_k(j)| \le \tau, \qquad E_k(j) = \sum_{i \in P_k} w_i\,\big(v_i(o_j) - u_i\big)`}
        en="The theorem. Hypothesis: a finite field, positive weights w_i of sum W_k over region P_k, a uniform quantizer of step s on a residual whose prediction does not depend on the offset, one integral per region, and at least s W_k / (2τ) offsets. Conclusion: some offset keeps the integral of the region within τ, and every value stays within s/2 of the source."
        es="El teorema. Hipótesis: un campo finito, pesos positivos w_i de suma W_k sobre la región P_k, un cuantizador uniforme de paso s sobre un residuo cuya predicción no depende del desplazamiento, una integral por región, y al menos s W_k / (2τ) desplazamientos. Conclusión: algún desplazamiento mantiene la integral de la región a menos de τ, y cada valor queda a menos de s/2 de la fuente."
      />
      <P
        en={<>The proof is short. For one value, the errors at the K offsets are K points spaced s/K apart within half a step of zero, so the size of their mean is at most s/(2K); hence the mean of E_k(j) over the offsets is at most W_k s/(2K), which is at most τ, and the sums cannot all lie above τ, nor all below −τ. From one offset to the next, going round cyclically, the error of each value either rises by s/K or falls, so E_k rises by at most W_k s/K, which is at most 2τ. Suppose now that no offset lands between −τ and τ: then some sum lies below that band and some above it. Going round the cycle from one below, the first one above is preceded by one below, which is a rise of more than 2τ in one step and contradicts the previous sentence. So some offset conserves the region.</>}
        es={<>La demostración es corta. Para un valor, los errores en los K desplazamientos son K puntos separados en s/K a menos de medio paso de cero, así que el tamaño de su media es a lo más s/(2K); por lo tanto la media de E_k(j) sobre los desplazamientos es a lo más W_k s/(2K), que es a lo más τ, y las sumas no pueden estar todas sobre τ ni todas bajo −τ. De un desplazamiento al siguiente, recorriéndolos en ciclo, el error de cada valor sube en s/K o baja, así que E_k sube a lo más W_k s/K, que es a lo más 2τ. Si ningún desplazamiento cayera entre −τ y τ, habría alguna suma bajo esa banda y alguna sobre ella. Al recorrer el ciclo desde una de abajo, la primera de arriba viene precedida por una de abajo, lo que es una subida de más de 2τ en un solo paso y contradice la frase anterior. Entonces algún desplazamiento conserva la región.</>}
      />
      <P
        en={<>The count is tight, which here means that it cannot be lowered for every field: in a region whose values all have the residual s/(2K), every offset leaves a sum of at least W_k s/(2K) in size, which exceeds τ whenever K is below s W_k/(2τ). The encoder asks for a slightly smaller tolerance τ' and takes K = ⌊ε_q W_max / τ'⌋ + 1, just above what the theorem needs for the heaviest region; with a tolerance of one hundredth of ε times the weight of a region, that is about a hundred offsets.</>}
        es={<>La cuenta es ajustada, lo que aquí significa que no puede rebajarse para todo campo: en una región cuyos valores tienen todos el residuo s/(2K), cada desplazamiento deja una suma de tamaño al menos W_k s/(2K), que excede τ siempre que K esté bajo s W_k/(2τ). El codificador pide una tolerancia τ' algo menor y toma K = ⌊ε_q W_max / τ'⌋ + 1, apenas sobre lo que el teorema necesita para la región más pesada; con una tolerancia de una centésima de ε por el peso de una región, son cerca de cien desplazamientos.</>}
      />
      <P
        en={<>Each ingredient is old. In quantization index modulation one of several shifted quantizers is used per block and its index is the message <Cite id="chen2001" />, and video coding has tried offsets per block to keep the cheapest in rate and distortion <Cite id="bist2000" />, in neither case to hold a sum. Totals have been kept by one shared rounding threshold <Cite id="cont2014" /> or by rounding a table entry by entry <Cite id="doerr2006" /><Cite id="cox1987" />; sigma-delta quantization carries the error forward sample by sample <Cite id="benedetto2006" />; and dither shapes the error with a random offset shared with the decoder <Cite id="lipshitz1992" />.</>}
        es={<>Cada ingrediente es antiguo. En la modulación por índice de cuantización se usa por bloque uno de varios cuantizadores desplazados y su índice es el mensaje <Cite id="chen2001" />, y la codificación de video ha probado desplazamientos por bloque para quedarse con el más barato en tasa y distorsión <Cite id="bist2000" />, en ninguno de los dos casos para sostener una suma. Los totales se han conservado con un umbral de redondeo compartido <Cite id="cont2014" /> o redondeando una tabla celda por celda <Cite id="doerr2006" /><Cite id="cox1987" />; la cuantización sigma-delta arrastra el error muestra a muestra <Cite id="benedetto2006" />; y el dither da forma al error con un desplazamiento aleatorio compartido con el decodificador <Cite id="lipshitz1992" />.</>}
      />
      <P
        en={<>Usually several offsets conserve a region, and the encoder takes among them the one that codes cheapest. It prices an offset by the bits of the symbols that change with the codes of the region (its own and, where the base codes differences, the ones that follow) under a histogram of the current symbols, plus the bits of the index given the indices the other regions already use. Regions are visited in order, the histogram is rebuilt after each pass, and at most four passes are made, stopping early when nothing changes or the gain is very small. At the end three assignments are measured with the coder of the base, the index stream included: every region on the conserving offset nearest to zero, every region on the one with the smallest error, and the best pass; the smallest is kept. The smallest error is not the rule because it ignores bits: any sum inside the tolerance satisfies the promise equally, while the codes behind it can cost very differently.</>}
        es={<>Normalmente varios desplazamientos conservan una región, y el codificador toma entre ellos el que codifica más barato. Valora un desplazamiento por los bits de los símbolos que cambian con los códigos de la región (los suyos y, donde la base codifica diferencias, los que siguen) bajo un histograma de los símbolos actuales, más los bits del índice dados los índices que ya usan las demás regiones. Las regiones se visitan en orden, el histograma se reconstruye tras cada pasada, y se hacen a lo más cuatro pasadas, deteniéndose antes si nada cambia o la ganancia es muy pequeña. Al final se miden tres asignaciones con el codificador de la base, incluido el flujo de índices: cada región en el desplazamiento conservativo más cercano a cero, cada región en el de menor error, y la mejor pasada; se conserva la más corta. El menor error no es la regla porque ignora los bits: cualquier suma dentro de la tolerancia cumple igualmente la promesa, mientras que los códigos que hay detrás pueden costar muy distinto.</>}
      />
      <P
        en={<>What is transmitted is one index per region, in a last stream of the description: at most ⌈log2 K⌉ bits, fewer when the indices are uneven, and no stream at all when K is 1. No integral of any region, no multiplier and no refinement are sent. The codes computed on the shifted grid take the place of the base's residual codes, and the base's own streams are otherwise unchanged.</>}
        es={<>Lo que se transmite es un índice por región, en un último flujo de la descripción: a lo más ⌈log2 K⌉ bits, menos cuando los índices son desparejos, y ningún flujo cuando K es 1. No se envía la integral de ninguna región, ningún multiplicador ni refinamiento. Los códigos calculados en la grilla desplazada toman el lugar de los códigos de residuo de la base, y los flujos propios de la base no cambian en lo demás.</>}
      />
      <P
        en={<>Another machine may compute the prediction p slightly differently. The decoder tolerance δ declares the largest difference allowed and the budgets set it aside: if two predictions differ by at most δ, the pointwise bound and the region integrals still hold, because the codes and the offsets are integers and read the same everywhere. For the Lorenzo base the prediction is zero, so its decode repeats exactly; a learned base computes in double precision, and a description made in single precision is only known to hold on the machine that wrote it. Before it returns, the encoder decodes in the same process, checks the bound at every value and the tolerance on every region, and raises an error if either fails.</>}
        es={<>Otra máquina puede calcular la predicción p de forma algo distinta. La tolerancia del decodificador δ declara la mayor diferencia permitida y los presupuestos la apartan: si dos predicciones difieren a lo más en δ, la cota puntual y las integrales de región siguen valiendo, porque los códigos y los desplazamientos son enteros y se leen igual en todas partes. Para la base de Lorenzo la predicción es cero, así que su decodificación se repite exactamente; una base aprendida calcula en doble precisión, y de una descripción hecha en precisión simple solo se sabe que vale en la máquina que la escribió. Antes de devolver, el codificador decodifica en el mismo proceso, verifica la cota en cada valor y la tolerancia en cada región, y lanza un error si alguna falla.</>}
      />
      <Eq
        tex={tex`\varepsilon_q = \varepsilon - \delta - \sigma, \qquad \tau' = \tau - (\delta + \sigma_{\mathrm{int}})\, W_{\max}, \qquad K = \Big\lfloor \frac{\varepsilon_q\, W_{\max}}{\tau'} \Big\rfloor + 1`}
        en="The budgets of the offset: ε_q is the bound of the base, τ' the tolerance the encoder asks of every region, W_max the largest region weight, δ the decoder tolerance, σ and σ_int the margins for floating-point rounding of a value and of a sum, and K the number of offsets."
        es="Los presupuestos del desplazamiento: ε_q es la cota de la base, τ' la tolerancia que el codificador exige a cada región, W_max el mayor peso de región, δ la tolerancia del decodificador, σ y σ_int los márgenes del redondeo de punto flotante de un valor y de una suma, y K el número de desplazamientos."
      />
      <P
        en={<>The offset needs a grid to move. The Lorenzo predictor, the Legendre and principal-component patch bases, the shape codebook, the learned tokenizers and the tessellation have one. SZ3, ZFP, SPERR, the lossless reference and the block autoencoder are used as they come, and three constraints per region are more than one offset can meet; these are recovered by a projection. The projection splits the bound differently: the base runs at ε_q = ε − b − δ − σ, where b = βε is the half-width of a box and β its share; the encoder stores the integral of each region quantized to a step of 2τ'; and the decoder moves the values of the base reconstruction, inside the box, until each region has its stored integral. Whatever multiplier a machine computes, the clip keeps the move inside the box, so the pointwise bound survives.</>}
        es={<>El desplazamiento necesita una grilla que mover. La tienen el predictor de Lorenzo, las bases por parches de Legendre y de componentes principales, el libro de formas, los tokenizadores aprendidos y la teselación. SZ3, ZFP, SPERR, la referencia sin pérdida y el autocodificador por bloques se usan tal como vienen, y tres restricciones por región son más de lo que un desplazamiento puede cumplir; estos se recuperan con una proyección. La proyección reparte la cota de otra manera: la base corre a ε_q = ε − b − δ − σ, donde b = βε es el semiancho de una caja y β su fracción; el codificador guarda la integral de cada región cuantizada con un paso de 2τ'; y el decodificador mueve los valores de la reconstrucción base, dentro de la caja, hasta que cada región tiene su integral guardada. Sea cual sea el multiplicador que calcule una máquina, el recorte mantiene el movimiento dentro de la caja, así que la cota puntual sobrevive.</>}
      />
      <Eq
        tex={tex`v_i = v_{0,i} + \operatorname{clip}(\lambda_{k(i)}, -b_i, b_i), \qquad |v_i - u_i| \le |v_i - v_{0,i}| + |v_{0,i} - u_i| \le b + \varepsilon_q + \delta + \sigma = \varepsilon`}
        en="The projection: v_0 is the base reconstruction, λ_k the multiplier of the region k(i) that holds value i, b_i the half-width of the box of value i (b, or zero for a value stored exactly) and u the source."
        es="La proyección: v_0 es la reconstrucción base, λ_k el multiplicador de la región k(i) que contiene el valor i, b_i el semiancho de la caja del valor i (b, o cero para un valor guardado exactamente) y u la fuente."
      />
      <Eq
        tex={tex`\sum_{i \in P_k} w_i \operatorname{clip}(\lambda_k, -b_i, b_i) = r_k, \qquad G(\boldsymbol\lambda) = \sum_i w_i\, \boldsymbol\phi_i \operatorname{clip}(\boldsymbol\phi_i^{\top}\boldsymbol\lambda, -b_i, b_i) - \mathbf r_k, \qquad J = \sum_{i:\ \text{unclipped}} w_i\, \boldsymbol\phi_i \boldsymbol\phi_i^{\top}`}
        en="The multiplier. Left: with one integral per region, λ_k is found exactly by sorting the breakpoints of the boxes, r_k being the integral still missing. Middle and right: with three constraints, the integral and the two first moments about the weighted centroid, φ_i = (1, x − x̄, y − ȳ), a semismooth Newton iteration solves G = 0 with the generalized Jacobian J."
        es="El multiplicador. Izquierda: con una integral por región, λ_k se halla exactamente ordenando los puntos de quiebre de las cajas, siendo r_k la integral que aún falta. Centro y derecha: con tres restricciones, la integral y los dos primeros momentos respecto del centroide ponderado, φ_i = (1, x − x̄, y − ȳ), una iteración de Newton semisuave resuelve G = 0 con el jacobiano generalizado J."
      />
      <P
        en={<>A region whose missing integral does not fit in its boxes is refined by value: the encoder picks the fewest values whose base error has the sign of the missing amount, largest weighted error first, codes them at finer levels and, as a last resort, stores the region exactly. The box share β is chosen from a small grid by the fewest payload bits and written in the header. A base can also freeze its errors: on a field that is mostly a near-constant background a predictor can decode the background as one constant and leave every region integral far off. The mean-anchored base removes the cause: the description first carries the region means quantized at a step of 2b, the base codes the field minus that piecewise-constant anchor, and the decoder adds it back before the projection. The encoder tries the anchor and no anchor and keeps the shorter description.</>}
        es={<>Una región cuya integral faltante no cabe en sus cajas se refina por valor: el codificador elige el menor número de valores cuyo error base tiene el signo de lo que falta, primero el de mayor error ponderado, los codifica a niveles más finos y, como último recurso, guarda la región exactamente. La fracción de caja β se elige en una grilla pequeña por el menor número de bits de carga y se escribe en el encabezado. Una base también puede congelar sus errores: en un campo que es sobre todo un fondo casi constante, un predictor puede decodificar el fondo como una constante y dejar cada integral de región muy desviada. La base anclada en medias elimina la causa: la descripción lleva primero las medias de región cuantizadas con un paso de 2b, la base codifica el campo menos esa ancla constante por tramos, y el decodificador la suma de vuelta antes de la proyección. El codificador prueba con y sin ancla y conserva la descripción más corta.</>}
      />
      <Eq
        tex={tex`\mu_k = \frac{\sum_{i \in P_k} w_i\, x_i}{W_k}, \quad a_k = \operatorname{rint}\!\Big(\frac{\mu_k}{2b}\Big), \quad m_i = 2b\, a_{k(i)}, \qquad v_{0} = m + \hat r, \quad r = x - m \ \text{ coded at } \varepsilon_q`}
        en="The mean-anchored base of the projection: μ_k is the weighted mean of region k, a_k its integer anchor code with step 2b, m_i the anchor field (piecewise constant, in double precision), r the residual the base codes at ε_q, r̂ its decoded value and v_0 the base reconstruction handed to the projection."
        es="La base anclada en medias de la proyección: μ_k es la media ponderada de la región k, a_k su código de ancla entero con paso 2b, m_i el campo ancla (constante por tramos, en doble precisión), r el residuo que la base codifica a ε_q, r̂ su valor decodificado y v_0 la reconstrucción base que se entrega a la proyección."
      />
      <Figure caption={t('The two paths of the certified recovery: the offset, for a base that has a quantizer grid, and the projection, for a base that has none or for three constraints per region.', 'Los dos caminos de la recuperación certificada: el desplazamiento, para una base que tiene grilla de cuantización, y la proyección, para una base que no la tiene o para tres restricciones por región.')}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          <div style={{ flex: '1 1 280px', minWidth: 0 }}>
            <Diagram
              cols={1}
              label={{ en: 'Certified recovery by the offset', es: 'Recuperación certificada por el desplazamiento' }}
              nodes={[
                { id: 'obase', col: 0, row: 0, title: { en: 'Base with a quantizer grid', es: 'Base con grilla de cuantización' }, sub: { en: 'runs at ε_q: prediction and residual', es: 'corre a ε_q: predicción y residuo' } },
                { id: 'ochoose', col: 0, row: 1, title: { en: 'One offset per region', es: 'Un desplazamiento por región' }, sub: { en: 'among those that conserve, the cheapest to code', es: 'entre los que conservan, el más barato de codificar' }, tone: 'good' },
                { id: 'odec', col: 0, row: 2, title: { en: 'Decoder adds it', es: 'El decodificador lo suma' }, sub: { en: 'v = p + (s q + o)', es: 'v = p + (s q + o)' }, tone: 'accent' },
                { id: 'oout', col: 0, row: 3, title: { en: 'Recovered field', es: 'Campo recuperado' }, sub: { en: 'every value within ε, every region integral within τ', es: 'cada valor a menos de ε, cada integral de región a menos de τ' }, tone: 'good' },
              ]}
              edges={[
                { from: 'obase', to: 'ochoose' },
                { from: 'ochoose', to: 'odec' },
                { from: 'odec', to: 'oout' },
              ]}
            />
          </div>
          <div style={{ flex: '1 1 280px', minWidth: 0 }}>
            <Diagram
              cols={1}
              label={{ en: 'Certified recovery by the projection', es: 'Recuperación certificada por la proyección' }}
              nodes={[
                { id: 'pbase', col: 0, row: 0, title: { en: 'Base without a grid', es: 'Base sin grilla' }, sub: { en: 'field minus anchor, at a tighter ε_q', es: 'campo menos ancla, a un ε_q más estrecho' } },
                { id: 'ptarg', col: 0, row: 1, title: { en: 'Integrals and refinement', es: 'Integrales y refinamiento' }, sub: { en: 'sent in the description', es: 'se envían en la descripción' }, tone: 'warn' },
                { id: 'pproj', col: 0, row: 2, title: { en: 'Projection inside the box', es: 'Proyección dentro de la caja' }, sub: { en: 'the clip keeps the pointwise bound', es: 'el recorte conserva la cota puntual' }, tone: 'accent' },
                { id: 'pout', col: 0, row: 3, title: { en: 'Recovered field', es: 'Campo recuperado' }, sub: { en: 'every value within ε, every region integral within τ', es: 'cada valor a menos de ε, cada integral de región a menos de τ' }, tone: 'good' },
              ]}
              edges={[
                { from: 'pbase', to: 'ptarg' },
                { from: 'ptarg', to: 'pproj' },
                { from: 'pproj', to: 'pout' },
              ]}
            />
          </div>
        </div>
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The offset needs a quantizer to move, so a compressor used as a black box takes the projection, and so do three constraints per region. The offsets are not free: they cost up to log2 K bits a region and change the codes, K grows as the tolerance shrinks, and one index per region weighs most on a field that codes at almost no bits. The guarantee is claimed for the decoder platforms that were measured, and the matrix lists each one with its own result. The tolerance must exceed the margins for δ and rounding times the weight of the heaviest region. What the guarantee costs in rate is measured and shown on the Benchmark page with the verdict the matrix states. The live recovery in the browser runs the offset for one integral per region; the three-constraint form is the engine\'s.',
          'El desplazamiento necesita un cuantizador que mover, así que un compresor usado como caja negra toma la proyección, y lo mismo ocurre con tres restricciones por región. Los desplazamientos no son gratis: cuestan hasta log2 K bits por región y cambian los códigos, K crece cuando la tolerancia se achica, y un índice por región pesa más en un campo que se codifica casi sin bits. La garantía se afirma para las plataformas de decodificación que se midieron, y la matriz lista cada una con su propio resultado. La tolerancia debe exceder los márgenes de δ y de redondeo por el peso de la región más pesada. Lo que la garantía cuesta en tasa se mide y se muestra en la página Benchmark con el veredicto que declara la matriz. La recuperación en vivo en el navegador usa el desplazamiento para una integral por región; la forma de tres restricciones es la del motor.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 6. Bound-targeted tessellation with certified prefixes. */
function Tessellation() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Bound-targeted tessellation with certified prefixes', es: 'Teselación dirigida por la cota con prefijos certificados' }} area="method" kind="learned" refs={['sullivan1998', 'burstedde2011', 'cavoretto2016', 'mentzer2023', 'zeghidour2021', 'zhu2026', 'liang2021', 'magri2023', 'yang2025', 'tesela-report']}>
      <P
        en={<>A fixed tessellation spends the same description on a flat patch and on a patch full of detail. The bound-targeted tessellation chooses where the description spends its bits. It keeps the representation of the set-field tokenizer, a mean, a gain and a short sequence of residual quantizer levels per patch, and makes two choices per field from the bits actually coded: the shape of the tessellation, a quadtree on grids and the sphere grid and a median-split k-d tree on meshes and point clouds, and the number of residual levels each patch stores. Patches are indexed by their position in the tree, in the Morton order that bit interleaving gives <Cite id="burstedde2011" />, and a node above a maximum size is always split while a node at the minimum size is always a leaf, so only the nodes in between carry a split flag.</>}
        es={<>Una teselación fija gasta la misma descripción en un parche plano y en un parche lleno de detalle. La teselación dirigida por la cota elige dónde gasta sus bits la descripción. Conserva la representación del tokenizador de conjuntos, una media, una ganancia y una secuencia corta de niveles de cuantizador residual por parche, y toma dos decisiones por campo a partir de los bits realmente codificados: la forma de la teselación, un árbol cuaternario en mallas regulares y en la malla de la esfera y un árbol k-d de división por mediana en mallas no estructuradas y nubes de puntos, y el número de niveles residuales que guarda cada parche. Los parches se indexan por su posición en el árbol, en el orden de Morton que da el entrelazado de bits <Cite id="burstedde2011" />, y un nodo sobre un tamaño máximo se divide siempre mientras que un nodo de tamaño mínimo es siempre una hoja, de modo que solo los nodos intermedios llevan una marca de división.</>}
      />
      <Eq
        tex={tex`J^{\ast}(n) = [\,n \text{ is a decision node}\,] + \min\!\big(J_{\mathrm{leaf}}(n),\ J_{\mathrm{split}}(n)\big), \qquad J_{\mathrm{split}}(n) = \sum_{c \in \operatorname{children}(n)} J^{\ast}(c), \qquad J_{\mathrm{leaf}}(n) = \min_{0 \le l \le 4} J_{\mathrm{leaf}}(n, l)`}
        en="The bottom-up pruning of the candidate tree: J*(n) is the least total of coded bits in the subtree of node n, the bracket is one bit for the split flag of a decision node, J_leaf the cost of coding n as one patch with its best number of levels l, and J_split the sum over the children. A tie keeps the leaf."
        es="La poda de abajo hacia arriba del árbol candidato: J*(n) es el menor total de bits codificados en el subárbol del nodo n, el corchete es un bit por la marca de división de un nodo de decisión, J_leaf el costo de codificar n como un parche con su mejor número de niveles l, y J_split la suma sobre los hijos. Un empate conserva la hoja."
      />
      <P
        en={<>This is the Lagrangian mode decision of operational rate-distortion coding, J = D + λR, with the distortion term gone: the error-bounded residual holds the distortion at the bound for every tessellation, so what differs between trees is the rate alone, and the cost of a leaf is the bits of its streams <Cite id="sullivan1998" />. The cost of a leaf at l levels adds the bits of the level count, of the mean as a difference to the parent, of the gain index, of the bound indices of its prefixes, of the symbols of each quantizer it stores, and of the residual codes against its prediction at l levels, every one priced by a static model of its stream built from symbol counts with add-one smoothing. The models are iterated twice: the first pruning counts every candidate node, the second counts only the streams of the tree the first one chose.</>}
        es={<>Esta es la decisión de modo lagrangiana de la codificación operacional tasa-distorsión, J = D + λR, sin el término de distorsión: el residuo con cota mantiene la distorsión en la cota para toda teselación, así que lo que difiere entre árboles es solo la tasa, y el costo de una hoja son los bits de sus flujos <Cite id="sullivan1998" />. El costo de una hoja con l niveles suma los bits del número de niveles, de la media como diferencia con el padre, del índice de ganancia, de los índices de cota de sus prefijos, de los símbolos de cada cuantizador que guarda, y de los códigos de residuo contra su predicción con l niveles, cada uno valorado con un modelo estático de su flujo construido con conteos de símbolos con suavizado que suma uno a cada conteo. Los modelos se iteran dos veces: la primera poda cuenta todos los nodos candidatos, la segunda cuenta solo los flujos del árbol que eligió la primera.</>}
      />
      <P
        en={<>The residual of a patch often stays correlated with its neighbours, which first differences remove (the operation Zhu, Ranka and Rangarajan apply to the residual of a learned compressor under a block error target <Cite id="zhu2026" />), and sometimes differences add symbols instead. So every tree is priced twice, on the residual integers and on their differences, is coded with the classes described under prediction and quantization, and the shorter description is kept. The pruning is exact for its estimate and not for the coded bytes, so a guard also codes every fixed tiling in the range of patch sizes with the same network and keeps the shortest result, which is therefore never longer than any of those fixed tilings.</>}
        es={<>El residuo de un parche suele seguir correlacionado con sus vecinos, lo que las primeras diferencias eliminan (la operación que Zhu, Ranka y Rangarajan aplican al residuo de un compresor aprendido bajo un error objetivo por bloque <Cite id="zhu2026" />), y a veces las diferencias en cambio agregan símbolos. Por eso cada árbol se valora dos veces, sobre los enteros del residuo y sobre sus diferencias, se codifica con las clases descritas en predicción y cuantización, y se conserva la descripción más corta. La poda es exacta para su estimación y no para los bytes codificados, así que una guarda codifica además cada teselación fija del rango de tamaños de parche con la misma red y conserva el resultado más corto, que por lo tanto nunca es más largo que ninguna de esas teselaciones fijas.</>}
      />
      <Eq
        tex={tex`\operatorname{cost}(a) = -\log_2\frac{c(a) + 1}{\sum_{a'} c(a') + |\mathcal A|}, \qquad \hat m = 2\varepsilon\, i_m, \quad g = \max_{i}|u_i - \hat m|, \quad j_g = \Big\lceil 8 \log_2\frac{g}{\varepsilon} \Big\rceil, \quad \hat g = \varepsilon\, 2^{j_g/8}`}
        en="Left: the cost in bits of a symbol a under the static model of its stream, where c(a) is its count and A the alphabet seen. Right: the normalization of a patch, where m̂ is the mean quantized at 2ε with integer index i_m, g the largest deviation from the mean, j_g the gain index (zero for a flat patch, whose gain is then one) and ĝ the dequantized gain."
        es="Izquierda: el costo en bits de un símbolo a bajo el modelo estático de su flujo, donde c(a) es su conteo y A el alfabeto visto. Derecha: la normalización de un parche, donde m̂ es la media cuantizada a 2ε con índice entero i_m, g la mayor desviación respecto de la media, j_g el índice de ganancia (cero para un parche plano, cuya ganancia entonces es uno) y ĝ la ganancia descuantizada."
      />
      <P
        en={<>The network of the method is the residual form of the set-field network, with finite scalar quantization in several stages <Cite id="mentzer2023" /><Cite id="zeghidour2021" />, and one change: it is conditioned on the scale of the patch, s_k = (log2 n_k − 6) / 6 for n_k points, so that one network serves every patch size of the tree. The prediction of a patch from its first r stages is its quantized mean plus its dequantized gain times the decoder output for the first r codes and the coordinates, and the prediction with no stage is the mean alone, which needs no network call. Every prefix therefore decodes, and the residual coded at the bound is the one against the prediction at the number of levels the patch stores. Overlapping or blended patches would need a partition of unity, whose pointwise error cannot exceed the worst overlapping local error <Cite id="cavoretto2016" />; the build uses disjoint patches and does not blend.</>}
        es={<>La red del método es la forma residual de la red del tokenizador de conjuntos, con cuantización escalar finita en varias etapas <Cite id="mentzer2023" /><Cite id="zeghidour2021" />, y un cambio: está condicionada por la escala del parche, s_k = (log2 n_k − 6) / 6 para n_k puntos, de modo que una sola red sirve para todos los tamaños de parche del árbol. La predicción de un parche desde sus primeras r etapas es su media cuantizada más su ganancia descuantizada multiplicada por la salida del decodificador para los primeros r códigos y las coordenadas, y la predicción sin etapas es la media sola, que no necesita llamar a la red. Así todo prefijo decodifica, y el residuo codificado a la cota es el que va contra la predicción al número de niveles que guarda el parche. Parches superpuestos o mezclados necesitarían una partición de la unidad, cuyo error puntual no puede exceder el peor error local superpuesto <Cite id="cavoretto2016" />; la versión usa parches disjuntos y no mezcla.</>}
      />
      <P
        en={<>Each patch also stores a certified bound for every prefix. For a prefix of r stages the encoder measures the largest deviation of the patch's values from the prediction at r stages, adds a small margin that covers another machine's rounding of the network, and rounds up onto the logarithmic grid B(j) = ε 2<sup>j/8</sup>, writing the index j in one byte. A reader who receives a description truncated after any stage thus gets a field together with a bound for each of its patches, at about one byte per patch and level, and the bound is a measured maximum rounded up, never an estimate. The property is checked on the held-out fields of every case: a violated prefix bound would refute the method.</>}
        es={<>Cada parche guarda además una cota certificada para cada prefijo. Para un prefijo de r etapas el codificador mide la mayor desviación de los valores del parche respecto de la predicción a r etapas, suma un pequeño margen que cubre el redondeo de la red en otra máquina, y redondea hacia arriba sobre la grilla logarítmica B(j) = ε 2<sup>j/8</sup>, escribiendo el índice j en un byte. Un lector que recibe una descripción truncada tras cualquier etapa obtiene así un campo junto con una cota para cada uno de sus parches, a cerca de un byte por parche y nivel, y la cota es un máximo medido redondeado hacia arriba, nunca una estimación. La propiedad se verifica en los campos reservados de cada caso: una cota de prefijo violada refutaría el método.</>}
      />
      <P
        en={<>Reading part of a description with a stated error is established for error-bounded compressors: a multilevel decomposition read by bit planes <Cite id="liang2021" />, a sum of components of decreasing tolerance over any compressor <Cite id="magri2023" />, and bit planes over interpolation levels with a proved bound on the error of the planes not loaded <Cite id="yang2025" />. There the statement concerns the field as a whole; here the bound is measured and stored for every leaf and concerns the learned symbols. Nothing more is claimed.</>}
        es={<>Leer parte de una descripción con un error declarado está establecido en los compresores con cota de error: una descomposición multinivel leída por planos de bits <Cite id="liang2021" />, una suma de componentes de tolerancia decreciente sobre cualquier compresor <Cite id="magri2023" />, y planos de bits sobre niveles de interpolación con una cota demostrada del error de los planos no cargados <Cite id="yang2025" />. Allí la afirmación trata del campo como un todo; aquí la cota se mide y se guarda para cada hoja y trata de los símbolos aprendidos. No se afirma nada más.</>}
      />
      <Eq
        tex={tex`\hat p_k^{(r)} =\hat m_k + \hat g_k\, \operatorname{Dec}\big(\hat z_k^{(r)}, s_k, \mathbf x\big)\ \ (r \ge 1), \quad \hat p_k^{(0)} = \hat m_k, \qquad j_k^{(r)} = \max\!\Big(0,\ \Big\lceil 8 \log_2\frac{\max_{i \in k}|u_i - \hat p_{k,i}^{(r)}| + \delta_{\mathrm{pre}}}{\varepsilon} \Big\rceil\Big)`}
        en="The prefix prediction and its certified bound index: p̂ at r stages is the quantized mean plus the dequantized gain times the decoder Dec applied to the prefix code ẑ^(r), the patch scale s_k and the coordinates x; j is the bound index of patch k at r stages, the logarithm of the largest deviation plus the margin δ_pre relative to ε, rounded up."
        es="La predicción de prefijo y su índice de cota certificada: p̂ a r etapas es la media cuantizada más la ganancia descuantizada multiplicada por el decodificador Dec aplicado al código de prefijo ẑ^(r), la escala del parche s_k y las coordenadas x; j es el índice de cota del parche k a r etapas, el logaritmo de la mayor desviación más el margen δ_pre relativo a ε, redondeado hacia arriba."
      />
      <Figure caption={t('The tessellation: a candidate tree is pruned bottom-up on coded bits, each leaf keeps the number of levels that costs least, and every prefix carries its bound.', 'La teselación: un árbol candidato se poda de abajo hacia arriba según los bits codificados, cada hoja conserva el número de niveles que cuesta menos, y cada prefijo lleva su cota.')}>
        <Diagram
          cols={4}
          label={{ en: 'The bound-targeted tessellation', es: 'La teselación dirigida por la cota' }}
          nodes={[
            { id: 'cand', col: 0, row: 0, title: { en: 'Candidate tree', es: 'Árbol candidato' }, sub: { en: 'quadtree or k-d tree between two sizes', es: 'árbol cuaternario o k-d entre dos tamaños' }, tone: 'plain' },
            { id: 'cost', col: 1, row: 0, title: { en: 'Cost of each node', es: 'Costo de cada nodo' }, sub: { en: 'bits of every stream, per level count', es: 'bits de cada flujo, por número de niveles' } },
            { id: 'prune', col: 2, row: 0, title: { en: 'Prune bottom-up', es: 'Podar de abajo hacia arriba' }, sub: { en: 'keep the leaf or the split that codes fewer bits', es: 'conservar la hoja o la división que codifica menos bits' }, tone: 'good' },
            { id: 'bound', col: 3, row: 0, title: { en: 'Bound per prefix', es: 'Cota por prefijo' }, sub: { en: 'a measured maximum, rounded up on a log grid', es: 'un máximo medido, redondeado hacia arriba en una grilla logarítmica' }, tone: 'warn' },
          ]}
          edges={[
            { from: 'cand', to: 'cost' },
            { from: 'cost', to: 'prune' },
            { from: 'prune', to: 'bound' },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The guard compares whole descriptions of one field with the same network, and only against the fixed tilings of the patch range, not against every tree. At tight bounds the learned symbols often do not pay for themselves and the tree keeps none, which leaves the patch means, the residual and a single prefix; the ablation table of the Benchmark page shows the same coding of the residual on fixed patches and on the Lorenzo predictor. The network is only a predictor, so its gain over the patch mean is measured per case. Training runs per case on a GPU and never in continuous integration, and a learned description is reproducible on the machine and library versions that made it. Three-dimensional grids are not covered. The claim against the fixed-size tokenizer is the criterion shown on the Benchmark page, with its verdict from the matrix.',
          'La guarda compara descripciones completas de un campo con la misma red, y solo contra las teselaciones fijas del rango de parches, no contra todo árbol. A cotas estrictas los símbolos aprendidos a menudo no compensan su costo y el árbol no conserva ninguno, lo que deja las medias de parche, el residuo y un solo prefijo; la tabla de ablación de la página Benchmark muestra la misma codificación del residuo sobre parches fijos y sobre el predictor de Lorenzo. La red es solo un predictor, así que su ganancia sobre la media del parche se mide por caso. El entrenamiento corre por caso en una GPU y nunca en integración continua, y una descripción aprendida es reproducible en la máquina y las versiones de biblioteca que la hicieron. Las mallas regulares tridimensionales no están cubiertas. La afirmación frente al tokenizador de tamaño fijo es el criterio que muestra la página Benchmark, con su veredicto de la matriz.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 7. The full codec. */
function FullCodec() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The full codec', es: 'El códec completo' }} area="method" kind="learned" refs={['tesela-report', 'angelopoulos2021']}>
      <P
        en={<>The full codec composes the two proposed methods: the certified conservative recovery runs with the bound-targeted tessellation as its base, by offsets. The tessellation predicts each patch and codes the residual at the bound ε_q, and the recovery gives every region one offset of that residual's grid, so the recovered value is the tessellation's prediction plus the shifted code. The tree and the learned symbols are made without the offsets, and only the residual codes are computed again. Nothing extra is trained. The result is one description with a rate, a fidelity, a pointwise bound, the integral of every region and a bound for every prefix. It is reported as a row of its own in the matrix and does not replace either method alone.</>}
        es={<>El códec completo compone los dos métodos propuestos: la recuperación conservativa certificada corre con la teselación dirigida por la cota como base, mediante desplazamientos. La teselación predice cada parche y codifica el residuo a la cota ε_q, y la recuperación da a cada región un desplazamiento de la grilla de ese residuo, así que el valor recuperado es la predicción de la teselación más el código desplazado. El árbol y los símbolos aprendidos se hacen sin los desplazamientos, y solo los códigos de residuo se calculan de nuevo. No se entrena nada adicional. El resultado es una descripción con una tasa, una fidelidad, una cota puntual, la integral de cada región y una cota para cada prefijo. Se informa como una fila propia de la matriz y no reemplaza a ninguno de los dos métodos por separado.</>}
      />
      <Eq
        tex={tex`\hat u_i = p_{T,i} + \big(2\varepsilon_q\, q_i + o_{j_k}\big), \qquad \varepsilon_q = \varepsilon - \delta - \sigma, \qquad \tau' = \tau - (\delta + \sigma_{\mathrm{int}})\, W_{\max}`}
        en="The recovery over the tessellation: p_T is the tessellation's prediction, q the residual code, o the offset of the region k that holds value i, ε_q the bound of the base and τ' the tolerance asked of every region."
        es="La recuperación sobre la teselación: p_T es la predicción de la teselación, q el código de residuo, o el desplazamiento de la región k que contiene el valor i, ε_q la cota de la base y τ' la tolerancia exigida a cada región."
      />
      <Eq
        tex={tex`R_{\mathrm{full}} = R_{\mathrm{tree}} + R_{\mathrm{levels}} + R_{\mathrm{means}} + R_{\mathrm{gains}} + R_{\mathrm{bounds}} + R_{\mathrm{symbols}} + R_{\mathrm{res}} + R_{\mathrm{offsets}}`}
        en="The rate of the full description as the sum of its streams, in bits: the tree, the levels, the patch means, the gains, the prefix bounds, the quantizer symbols and the bounded residual of the tessellation, and the offset indices of the recovery. The residual's escape stream is empty under the offsets."
        es="La tasa de la descripción completa como la suma de sus flujos, en bits: el árbol, los niveles, las medias de parche, las ganancias, las cotas de prefijo, los símbolos de los cuantizadores y el residuo con cota de la teselación, y los índices de desplazamiento de la recuperación. El flujo de excepciones del residuo queda vacío con los desplazamientos."
      />
      <P
        en={<>The offsets come last, so the prefixes of the full description are the prefixes of its base. A prefix decodes to the tessellation's prediction, with no residual and no offset, and carries the pointwise bound the tessellation certified for it and no statement about integrals. The guarantees of the full description apply to the whole of it: the pointwise bound and the region integrals hold for the recovered field, and the prefix bounds hold for every truncation.</>}
        es={<>Los desplazamientos van al final, así que los prefijos de la descripción completa son los prefijos de su base. Un prefijo decodifica a la predicción de la teselación, sin residuo y sin desplazamiento, y lleva la cota puntual que la teselación certificó para él y ninguna afirmación sobre integrales. Las garantías de la descripción completa se aplican a toda ella: la cota puntual y las integrales de región valen para el campo recuperado, y las cotas de prefijo valen para toda truncación.</>}
      />
      <P
        en={<>What each guarantee costs can be read stream by stream. The pointwise bound costs a step 2ε_q slightly finer than 2ε, by the decoder tolerance and the rounding margin. The region integrals cost the offsets stream and the change the offsets make in the residual codes; there is no anchor, no transmitted integral and no refinement. The certified prefixes cost one byte per patch and level in the bounds stream. The Benchmark page measures the total against the base methods alone, so the price of each guarantee is a measured ratio, shown with the verdict of its criterion, and the ablation tables isolate the share of the tessellation, of the levels and of the bounds stream.</>}
        es={<>Lo que cuesta cada garantía puede leerse flujo por flujo. La cota puntual cuesta un paso 2ε_q algo más fino que 2ε, por la tolerancia del decodificador y el margen de redondeo. Las integrales de región cuestan el flujo de desplazamientos y el cambio que estos hacen en los códigos de residuo; no hay ancla, ni integral transmitida ni refinamiento. Los prefijos certificados cuestan un byte por parche y nivel en el flujo de cotas. La página Benchmark mide el total contra los métodos base solos, así que el precio de cada garantía es una razón medida, mostrada con el veredicto de su criterio, y las tablas de ablación aíslan la parte de la teselación, de los niveles y del flujo de cotas.</>}
      />
      <P
        en={<>Certification here is of a different kind from the statistical bands that conformal prediction gives a surrogate model, whose coverage holds on average over exchangeable data and per cell, not for each value <Cite id="angelopoulos2021" />. A bound of this build is a maximum measured on the field being described, decoded the way a reader would decode it, and it holds for the value and the region it names. The cost of that strength is that the encoder must see the field and run the decoder; the method is a codec and not a predictor of unseen fields. Its encoder runs the network and also tries each fixed tiling of the guard, and the matrix reports the encode time.</>}
        es={<>La certificación aquí es de naturaleza distinta a las bandas estadísticas que da la predicción conforme a un modelo sustituto, cuya cobertura vale en promedio sobre datos intercambiables y por celda, no para cada valor <Cite id="angelopoulos2021" />. Una cota de esta versión es un máximo medido en el campo que se describe, decodificado como lo decodificaría un lector, y vale para el valor y la región que nombra. El costo de esa fortaleza es que el codificador debe ver el campo y correr el decodificador; el método es un códec y no un predictor de campos no vistos. Su codificador corre la red y además prueba cada teselación fija de la guarda, y la matriz informa el tiempo de codificación.</>}
      />
      <Figure caption={t('The full codec: the tessellation is the base of the certified recovery, and the container holds the streams of both.', 'El códec completo: la teselación es la base de la recuperación certificada, y el contenedor guarda los flujos de ambas.')}>
        <Diagram
          cols={3}
          label={{ en: 'The full codec', es: 'El códec completo' }}
          nodes={[
            { id: 'field', col: 0, row: 0, title: { en: 'Field and weights', es: 'Campo y pesos' }, sub: { en: 'bound ε and tolerance τ chosen by the user', es: 'cota ε y tolerancia τ elegidas por el usuario' }, tone: 'plain' },
            { id: 'tess', col: 1, row: 0, title: { en: 'Tessellation at ε_q', es: 'Teselación a ε_q' }, sub: { en: 'tree, levels, symbols, prefix bounds', es: 'árbol, niveles, símbolos, cotas de prefijo' }, tone: 'accent' },
            { id: 'cert', col: 2, row: 0, title: { en: 'Certified recovery', es: 'Recuperación certificada' }, sub: { en: 'one offset per region', es: 'un desplazamiento por región' }, tone: 'good' },
            { id: 'desc', col: 1, row: 1, span: 2, title: { en: 'One description container', es: 'Un contenedor de descripción' }, sub: { en: 'every value within ε, every region integral within τ, every prefix with its bound', es: 'cada valor a menos de ε, cada integral de región a menos de τ, cada prefijo con su cota' }, tone: 'good' },
          ]}
          edges={[
            { from: 'field', to: 'tess' },
            { from: 'tess', to: 'cert', label: { en: 'base', es: 'base' } },
            { from: 'cert', to: 'desc' },
            { from: 'tess', to: 'desc', dashed: true },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The full codec inherits the limits of both methods: it needs a trained network per case, runs on two-dimensional domains, and its guarantees are claimed for the decoder platforms that were measured. A description is not a fixed-rate stream and not a predictor of other fields. The guard multiplies its encode time. Where the measured rate or the prefix property misses its criterion, the Benchmark page says so with the matrix\'s own sentence, and no row is hidden.',
          'El códec completo hereda los límites de ambos métodos: necesita una red entrenada por caso, corre en dominios bidimensionales, y sus garantías se afirman para las plataformas de decodificación que se midieron. Una descripción no es un flujo de tasa fija ni un predictor de otros campos. La guarda multiplica su tiempo de codificación. Donde la tasa medida o la propiedad de prefijos no cumple su criterio, la página Benchmark lo dice con la frase de la propia matriz, y ninguna fila se oculta.',
        )}
      </Callout>
    </DocSection>
  );
}

export function Methodology() {
  const t = useT();
  return (
    <DocPage
      title={{ en: 'Methodology', es: 'Metodología' }}
      lede={t(
        'The methods of the build, family by family, with the definitions the engine runs: the established error-bounded codecs, the patch bases, the learned tokenizers, the four other ways of keeping region integrals that they are compared with, and the three methods the product proposes, which keep a pointwise bound, the integral of every region and a certified bound for every prefix of the description.',
        'Los métodos de la versión, familia por familia, con las definiciones que ejecuta el motor: los códecs establecidos con cota de error, las bases por parches, los tokenizadores aprendidos, las otras cuatro formas de conservar integrales de región con que se comparan, y los tres métodos que propone el producto, que conservan una cota puntual, la integral de cada región y una cota certificada para cada prefijo de la descripción.',
      )}
    >
      <TabGroups
        ariaLabel={t('Method families', 'Familias de métodos')}
        groups={[
          {
            id: 'established',
            label: t('Established building blocks', 'Bloques establecidos'),
            tabs: [
              { id: 'prediction', label: t('Prediction and quantization', 'Predicción y cuantización'), content: <Prediction /> },
              { id: 'patches', label: t('Patch bases', 'Bases por parches'), content: <PatchBases /> },
              { id: 'tokenizers', label: t('Learned tokenizers', 'Tokenizadores aprendidos'), content: <LearnedTokenizers /> },
              { id: 'constraints', label: t('Integral constraints', 'Restricciones integrales'), content: <IntegralConstraints /> },
            ],
          },
          {
            id: 'proposed',
            label: t('The proposed methods', 'Los métodos propuestos'),
            tabs: [
              { id: 'certified', label: t('Certified recovery', 'Recuperación certificada'), content: <CertifiedRecovery /> },
              { id: 'tessellation', label: t('Tessellation', 'Teselación'), content: <Tessellation /> },
              { id: 'full', label: t('The full codec', 'El códec completo'), content: <FullCodec /> },
            ],
          },
        ]}
      />
    </DocPage>
  );
}

export const METHOD_SECTIONS = { Prediction, PatchBases, LearnedTokenizers, IntegralConstraints, CertifiedRecovery, Tessellation, FullCodec };
