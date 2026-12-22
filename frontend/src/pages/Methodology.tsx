// The methods of the build, one family per sub-tab (ADR-0016 section 9C): the established error-bounded codecs the product runs
// as comparison rows, the patch bases, the learned tokenizers, the two integral-preserving baselines, and the three methods the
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
    <DocSection title={{ en: 'Prediction and error-controlled quantization', es: 'Predicción y cuantización con error controlado' }} area="method" kind="classical" refs={['tao2017', 'liang2022', 'zhao2021', 'lindstrom2014', 'li2023', 'tesela-report']}>
      <P
        en={<>Every established codec of the build rests on one mechanism: the prediction of a value from values the decoder already holds, and the quantization of the prediction error into bins of width two times the bound. SZ predicts from the already decompressed values and quantizes the residual into intervals of width 2ε, so encoder and decoder predict identically, no error accumulates, and the reconstruction, the centre of the interval that holds the true value, is never farther than ε from it <Cite id="tao2017" />. The lossless reference of the build is different in kind: the raw floats in a zstandard frame, decoded bit-exactly, whose rate only fixes the scale against which every lossy row is read.</>}
        es={<>Todo códec establecido de la versión descansa en un mecanismo: predecir un valor a partir de valores que el decodificador ya tiene, y cuantizar el error de predicción en intervalos de ancho dos veces la cota. SZ predice desde los valores ya descomprimidos y cuantiza el residuo en intervalos de ancho 2ε, de modo que codificador y decodificador predicen igual, ningún error se acumula, y la reconstrucción, el centro del intervalo que contiene el valor verdadero, nunca queda a más de ε de él <Cite id="tao2017" />. La referencia sin pérdida de la versión es distinta en naturaleza: los flotantes crudos en un marco zstandard, decodificados bit a bit, cuya tasa sólo fija la escala contra la que se lee cada fila con pérdida.</>}
      />
      <Eq
        tex={tex`q_i = \operatorname{rint}\!\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon\, q_i, \qquad |u_i - \hat u_i| \le \varepsilon`}
        en="Linear-scale quantization of the prediction error: u_i is the source value, p_i its prediction from decoded values, ε the pointwise bound, q_i the integer code that is entropy coded and û_i the reconstruction."
        es="Cuantización lineal del error de predicción: u_i es el valor de la fuente, p_i su predicción desde valores decodificados, ε la cota puntual, q_i el código entero que se codifica por entropía y û_i la reconstrucción."
      />
      <P
        en={<>The product's own Lorenzo row uses the dual form of this scheme. It first quantizes every value, q_i = rint(u_i / 2ε), and only then predicts on the integer codes, taking the first-order difference along every axis, which is the Lorenzo predictor by inclusion and exclusion in one, two or three dimensions. Because the prediction runs on integers in 64 bits, the decoder reproduces the codes exactly with a cumulative sum along each axis, whatever its floating-point behaviour, and the bound is a property of the first step alone. On a mesh or a point cloud the values are scanned in the order of a space-filling tree and the one-dimensional form is used. The first-order two-dimensional predictor is the one printed by Tao and collaborators <Cite id="tao2017" />, and the engine's definition is recorded in the technical report <Cite id="tesela-report" />.</>}
        es={<>La fila de Lorenzo del producto usa la forma dual de este esquema. Primero cuantiza cada valor, q_i = rint(u_i / 2ε), y recién entonces predice sobre los códigos enteros, tomando la diferencia de primer orden a lo largo de cada eje, que es el predictor de Lorenzo por inclusión y exclusión en una, dos o tres dimensiones. Como la predicción corre sobre enteros de 64 bits, el decodificador reproduce los códigos exactamente con una suma acumulada a lo largo de cada eje, sea cual sea su comportamiento de punto flotante, y la cota es propiedad del primer paso solamente. En una malla o una nube de puntos los valores se recorren en el orden de un árbol que llena el espacio y se usa la forma unidimensional. El predictor bidimensional de primer orden es el que imprimen Tao y colaboradores <Cite id="tao2017" />, y la definición del motor está registrada en el informe técnico <Cite id="tesela-report" />.</>}
      />
      <Eq
        tex={tex`r_{ij} = q_{ij} - q_{i-1,j} - q_{i,j-1} + q_{i-1,j-1}, \qquad q_{ij} = \sum_{a \le i}\sum_{b \le j} r_{ab}, \qquad \hat u_{ij} = 2\varepsilon\, q_{ij}`}
        en="The dual Lorenzo transform on a two-dimensional grid: r_ij is the residual that is coded, q_ij the integer code of the value at row i and column j (zero outside the grid), and the double sum is the exact decoder; û_ij is the reconstruction."
        es="La transformada de Lorenzo dual en una malla bidimensional: r_ij es el residuo que se codifica, q_ij el código entero del valor en la fila i y la columna j (cero fuera de la malla), y la doble suma es el decodificador exacto; û_ij es la reconstrucción."
      />
      <Figure caption={t('The common path of the error-bounded rows: prediction, quantization into bins of width 2ε, entropy coding, and a verification that stores any value still outside the bound.', 'El camino común de las filas con cota de error: predicción, cuantización en intervalos de ancho 2ε, codificación por entropía, y una verificación que guarda todo valor que aún quede fuera de la cota.')}>
        <Diagram
          cols={4}
          label={{ en: 'Prediction and error-controlled quantization', es: 'Predicción y cuantización con error controlado' }}
          nodes={[
            { id: 'u', col: 0, row: 0, title: { en: 'Field u', es: 'Campo u' }, sub: { en: 'values on the domain', es: 'valores en el dominio' }, tone: 'plain' },
            { id: 'p', col: 1, row: 0, title: { en: 'Predict', es: 'Predecir' }, sub: { en: 'from decoded values only', es: 'sólo desde valores decodificados' } },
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
        en={<>The three external codecs are run through their own libraries, each at the absolute bound, as comparison rows. SZ3 composes a preprocessor, a predictor, a quantizer, an encoder and a lossless stage <Cite id="liang2022" />; its interpolation predictor visits points level by level and predicts an odd-index point from four known neighbours with the weights below, derived from a not-a-knot cubic spline <Cite id="zhao2021" />. ZFP in fixed-accuracy mode transforms blocks of four values per axis, codes bit planes with group testing, and bounds the absolute error by two to the power of the minimum exponent; the documentation states that this bound is conservative and not tight, so the build reports the measured error of the row and never the nominal one <Cite id="lindstrom2014" />. SPERR applies a wavelet transform and an embedded coder, then reconstructs the data and stores every point that still exceeds the tolerance as a position and a correction, which is what gives it a pointwise bound <Cite id="li2023" />.</>}
        es={<>Los tres códecs externos se ejecutan con sus propias bibliotecas, cada uno a la cota absoluta, como filas de comparación. SZ3 compone un preprocesador, un predictor, un cuantizador, un codificador y una etapa sin pérdida <Cite id="liang2022" />; su predictor por interpolación visita los puntos nivel por nivel y predice un punto de índice impar desde cuatro vecinos conocidos con los pesos de abajo, derivados de un spline cúbico sin nudo fijo <Cite id="zhao2021" />. ZFP en modo de exactitud fija transforma bloques de cuatro valores por eje, codifica planos de bits con pruebas de grupo y acota el error absoluto por dos elevado al exponente mínimo; la documentación declara que esta cota es conservadora y no ajustada, así que la versión informa el error medido de la fila y nunca el nominal <Cite id="lindstrom2014" />. SPERR aplica una transformada de ondeletas y un codificador embebido, luego reconstruye los datos y guarda como posición y corrección cada punto que aún excede la tolerancia, lo que le da una cota puntual <Cite id="li2023" />.</>}
      />
      <Eq
        tex={tex`p_i = -\tfrac{1}{16}\, d_{i-3} + \tfrac{9}{16}\, d_{i-1} + \tfrac{9}{16}\, d_{i+1} - \tfrac{1}{16}\, d_{i+3}, \qquad |u_j - \hat u_j| \le \tau_{\mathrm{pw}} \ \ \forall j`}
        en="Left: the cubic-spline interpolation of SZ3, where p_i is the prediction of the point i from the four decoded neighbours d at offsets minus three, minus one, plus one and plus three along the axis. Right: the pointwise tolerance τ_pw the SPERR outlier coder enforces, where j runs over every value."
        es="Izquierda: la interpolación por spline cúbico de SZ3, donde p_i es la predicción del punto i desde los cuatro vecinos decodificados d en los desplazamientos menos tres, menos uno, más uno y más tres a lo largo del eje. Derecha: la tolerancia puntual τ_pw que impone el codificador de valores atípicos de SPERR, donde j recorre todos los valores."
      />
      <P
        en={<>Each wrapper in the build decodes inside its own encode and lets the shared base class store, in an escape stream, any value that still lies outside ε in the source precision. The wrapper is the reason the rows of this family are guaranteed by construction and not by hope: a library whose nominal bound is loose or whose conversion rounds a float can only cost a few extra values, never a violation. Rows that a library refuses, such as a wavelet coder asked to compress a one-dimensional array or an array with an axis of size one, are recorded as not applicable with the library's own reason, and a row whose optional library is missing on the machine is recorded as not measured.</>}
        es={<>Cada envoltura de la versión decodifica dentro de su propio codificador y deja que la clase base compartida guarde, en un flujo de excepciones, todo valor que aún quede fuera de ε en la precisión de la fuente. La envoltura es la razón de que las filas de esta familia estén garantizadas por construcción y no por esperanza: una biblioteca cuya cota nominal es holgada o cuya conversión redondea un flotante sólo puede costar unos pocos valores extra, nunca una violación. Las filas que una biblioteca rechaza, como un codificador de ondeletas al que se le pide comprimir un arreglo unidimensional o un arreglo con un eje de tamaño uno, se registran como no aplicables con la razón de la propia biblioteca, y una fila cuya biblioteca opcional falta en la máquina se registra como no medida.</>}
      />
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The bound is on values, not on any integral of them: none of these rows keeps the integral of a region, and the Benchmark page measures how far each drifts. The bound of the dual form holds only while max|u| / 2ε stays inside the exactness of 64-bit floats, and the engine refuses a bound finer than that. The three external codecs are comparison rows run through their libraries, not re-implementations, so their rates are those of the library versions installed on the measuring machine.',
          'La cota es sobre valores, no sobre ninguna integral de ellos: ninguna de estas filas conserva la integral de una región, y la página Benchmark mide cuánto se aleja cada una. La cota de la forma dual vale sólo mientras max|u| / 2ε quede dentro de la exactitud de los flotantes de 64 bits, y el motor rechaza una cota más fina que eso. Los tres códecs externos son filas de comparación ejecutadas con sus bibliotecas, no reimplementaciones, así que sus tasas son las de las versiones instaladas en la máquina que mide.',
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
        es={<>Un códec por parches corta el dominio en parches (bloques cuadrados en una malla o en la malla de la esfera, hojas de un árbol k-d en una malla no estructurada o una nube de puntos), describe cada parche por su media y una predicción corta desde una base ajustada con campos de entrenamiento, y codifica el resto con el residuo con cota de la familia anterior. Se ejecutan tres bases. La base de componentes principales es la base ortogonal de los parches de entrenamiento sin su media: para un conjunto de factores ortogonales el error de una representación truncada es el error de los coeficientes descartados, que es el argumento de Parseval en que descansa el modelo de Tucker de TTHRESH <Cite id="ballester2020" />. Cada campo elige, por sí mismo, cuántos componentes conservar y el paso de sus coeficientes, según los bits mínimos.</>}
      />
      <Eq
        tex={tex`\hat p_k = \hat m_k \mathbf 1 + \sum_{j=1}^{K} \hat c_{kj}\, \mathbf b_j, \qquad C = \frac{1}{N}\sum_{n=1}^{N} (\mathbf x_n - \bar m_n \mathbf 1)(\mathbf x_n - \bar m_n \mathbf 1)^{\top}, \qquad C\,\mathbf b_j = \lambda_j \mathbf b_j`}
        en="The principal-component prediction of patch k: m̂_k is its quantized mean, b_j the j-th unit eigenvector of the covariance C of the N mean-removed training patches x_n (with means m̄_n), λ_j the eigenvalues in decreasing order, K the number of components kept and ĉ_kj the quantized coefficient of the patch on b_j."
        es="La predicción por componentes principales del parche k: m̂_k es su media cuantizada, b_j el j-ésimo vector propio unitario de la covarianza C de los N parches de entrenamiento sin media x_n (con medias m̄_n), λ_j los valores propios en orden decreciente, K el número de componentes conservados y ĉ_kj el coeficiente cuantizado del parche sobre b_j."
      />
      <P
        en={<>The second basis is a codebook of shapes. A patch is split into a gain and a unit shape, x = g s, the codebook of unit shapes is trained by the generalized Lloyd algorithm with codebook splitting on the unit-norm, mean-removed training patches, and a patch is coded by the index of the codeword closest to its shape and a quantized gain <Cite id="gray1984" />. In the build the codewords are renormalized to unit norm after every update, so that choosing the codeword of largest inner product is the same as choosing the nearest one, and a patch with a zero gain code carries no shape index at all. The codebook is fitted on the training fields only, and its state is hashed into the header of every description so that a decoder refuses a different one.</>}
        es={<>La segunda base es un libro de formas. Un parche se separa en una ganancia y una forma unitaria, x = g s, el libro de formas unitarias se entrena con el algoritmo de Lloyd generalizado con división del libro sobre los parches de entrenamiento sin media y de norma unitaria, y un parche se codifica con el índice del código más cercano a su forma y una ganancia cuantizada <Cite id="gray1984" />. En la versión los códigos se renormalizan a norma unitaria tras cada actualización, de modo que elegir el código de mayor producto interno equivale a elegir el más cercano, y un parche con código de ganancia cero no lleva ningún índice de forma. El libro se ajusta sólo con campos de entrenamiento, y su estado se codifica en un hash dentro del encabezado de cada descripción para que un decodificador rechace uno distinto.</>}
      />
      <Eq
        tex={tex`\hat s_k = \mathbf y_{i^\ast}, \quad i^\ast = \arg\max_i \langle \mathbf s_k, \mathbf y_i\rangle, \qquad \mathbf y_i \leftarrow \frac{\sum_{k \in V_i} \mathbf s_k}{\left\|\sum_{k \in V_i} \mathbf s_k\right\|}, \qquad \hat p_k = \hat m_k \mathbf 1 + \hat g_k\, \hat s_k`}
        en="Shape-gain quantization: s_k is the unit shape of patch k, y_i the codewords, i* the chosen index, V_i the training shapes assigned to codeword i in a Lloyd iteration, ĝ_k the quantized gain and p̂_k the prediction of the patch."
        es="Cuantización forma-ganancia: s_k es la forma unitaria del parche k, y_i los códigos, i* el índice elegido, V_i las formas de entrenamiento asignadas al código i en una iteración de Lloyd, ĝ_k la ganancia cuantizada y p̂_k la predicción del parche."
      />
      <P
        en={<>The third basis needs no training: tensor Legendre polynomials on the patch, with its points mapped to the unit cube. The degree of every patch is written in a side stream, lowered where a patch has fewer points than coefficients, and chosen by the encoder in three passes: each patch first picks its degree alone by the fewest estimated bits, then field-level static models of the coefficient codes, the residual codes and the degrees are built from those choices, and the patches choose again against those models. The decoder and the stream layout do not depend on how the degrees were chosen. A field that is a polynomial of the chosen degree is recovered exactly, which is one of the oracles of the build, and the codec runs on grids, the sphere grid and meshes alike. The primary source of the polynomial fit is not among the references of this page, so only the engine's definition is stated <Cite id="tesela-report" />.</>}
        es={<>La tercera base no necesita entrenamiento: polinomios de Legendre tensoriales sobre el parche, con sus puntos mapeados al cubo unitario. El grado de cada parche se escribe en un flujo lateral, se baja donde un parche tiene menos puntos que coeficientes, y el codificador lo elige en tres pasadas: cada parche elige primero su grado solo, por los bits estimados mínimos, luego se construyen modelos estáticos de nivel de campo de los códigos de coeficientes, los códigos de residuo y los grados a partir de esas elecciones, y los parches eligen de nuevo contra esos modelos. El decodificador y la disposición de los flujos no dependen de cómo se eligieron los grados. Un campo que es un polinomio del grado elegido se recupera exactamente, lo que es uno de los oráculos de la versión, y el códec corre en mallas regulares, en la malla de la esfera y en mallas no estructuradas por igual. La fuente primaria del ajuste polinomial no está entre las referencias de esta página, así que sólo se enuncia la definición del motor <Cite id="tesela-report" />.</>}
      />
      <Eq
        tex={tex`\hat p_k(\mathbf x) = \sum_{|\alpha| \le d_k} \hat c_{k\alpha} \prod_{a=1}^{D} P_{\alpha_a}(x_a), \qquad \mathbf x \in [-1,1]^D, \qquad \text{then } u_i - \hat p_{k(i)}(\mathbf x_i) \text{ is quantized at } 2\varepsilon`}
        en="The Legendre prediction of patch k: d_k is the degree chosen for the patch, α the multi-index of the polynomial of D variables, P_n the Legendre polynomial of degree n, x the coordinates of a point mapped to the unit cube of the patch and ĉ the quantized coefficients; the residual of every value against the prediction is coded at ε."
        es="La predicción de Legendre del parche k: d_k es el grado elegido para el parche, α el multiíndice del polinomio de D variables, P_n el polinomio de Legendre de grado n, x las coordenadas de un punto mapeadas al cubo unitario del parche y ĉ los coeficientes cuantizados; el residuo de cada valor contra la predicción se codifica a ε."
      />
      <P
        en={<>Before any basis acts, every patch is reduced to its mean. The mean of a patch is quantized at 2ε and coded as an integer; on a grid the integers are coded as the Lorenzo difference over the grid of patches, and on a mesh or a point cloud as the first difference along the order of the leaves, so a smooth field pays little for its means. The basis then describes only what the mean leaves, which is why a patch of the same field at a loose bound can be a mean alone and at a tight bound a mean, a few components and a residual. The region of a patch is also the unit of the integral budgets of the recovery families, which is why the same blocks, of 16 by 16 values, are used throughout the build.</>}
        es={<>Antes de que actúe cualquier base, cada parche se reduce a su media. La media de un parche se cuantiza a 2ε y se codifica como entero; en una malla regular los enteros se codifican como la diferencia de Lorenzo sobre la grilla de parches, y en una malla no estructurada o una nube de puntos como la primera diferencia a lo largo del orden de las hojas, de modo que un campo suave paga poco por sus medias. La base describe entonces sólo lo que deja la media, por lo que un parche del mismo campo con una cota holgada puede ser sólo una media y con una cota estricta una media, unos pocos componentes y un residuo. La región de un parche es también la unidad de los presupuestos integrales de las familias de recuperación, por lo que se usan los mismos bloques, de 16 por 16 valores, en toda la versión.</>}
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
        es={<>Un tokenizador aprendido mapea un campo, o cada parche de él, a una secuencia corta de símbolos discretos y decodifica una predicción sólo desde los símbolos; los símbolos son lo que se comparte entre parches y lo que un modelo posterior podría leer. El autocodificador con cuantización vectorial reemplaza cada vector latente por su código más cercano, z_q = e_k con k el índice de la entrada más próxima, y entrena a través de la elección no diferenciable copiando el gradiente de la entrada del decodificador a la salida del codificador; el libro y el codificador se acercan entre sí por dos términos con gradiente detenido <Cite id="vandenoord2017" />. La falla principal de esta familia es el colapso del libro, una fracción pequeña de los códigos en uso; la inicialización del libro con las salidas del codificador y el reemplazo de códigos sin uso son los remedios publicados, y la versión aplica ambos junto con un promedio móvil exponencial del libro <Cite id="lancucki2020" /><Cite id="zeghidour2021" />.</>}
      />
      <Eq
        tex={tex`z_q = e_k, \ \ k = \arg\min_j \|z_e - e_j\|_2, \qquad \mathcal L = \|x - \hat x\|_2^2 + \|\operatorname{sg}[z_e] - e\|_2^2 + \beta\, \|z_e - \operatorname{sg}[e]\|_2^2`}
        en="The vector-quantized autoencoder: z_e is the encoder output, e_j the codebook entries, z_q the quantized latent, sg the stop-gradient (identity forward, zero derivative), x the input and x̂ its reconstruction, and β the weight of the commitment term (0.25 in the original experiments)."
        es="El autocodificador con cuantización vectorial: z_e es la salida del codificador, e_j las entradas del libro, z_q el latente cuantizado, sg el gradiente detenido (identidad hacia adelante, derivada cero), x la entrada y x̂ su reconstrucción, y β el peso del término de compromiso (0,25 en los experimentos originales)."
      />
      <P
        en={<>Finite scalar quantization avoids the codebook altogether. Each latent channel is bounded by a hyperbolic tangent scaled to its number of levels and then rounded, so the implicit codebook is the product of the levels, every code is reachable by construction, and no codebook loss, commitment loss or entropy penalty is needed <Cite id="mentzer2023" />. The residual form stacks several such stages, each coding what the previous ones left, so that the sum of the first d stages is a coarse-to-fine approximation of the latent; trained with the later stages dropped at random, every prefix of stages decodes <Cite id="lee2022rq" /><Cite id="zeghidour2021" />. That is the property the tessellation of the next family builds on: a description truncated after any stage still decodes, at a rate that grows with the stages kept.</>}
        es={<>La cuantización escalar finita evita el libro por completo. Cada canal latente se acota con una tangente hiperbólica escalada a su número de niveles y luego se redondea, de modo que el libro implícito es el producto de los niveles, todo código es alcanzable por construcción, y no hacen falta pérdida del libro, pérdida de compromiso ni penalización de entropía <Cite id="mentzer2023" />. La forma residual apila varias etapas así, cada una codificando lo que dejaron las anteriores, de modo que la suma de las d primeras etapas es una aproximación gruesa a fina del latente; entrenada con las etapas finales descartadas al azar, todo prefijo de etapas decodifica <Cite id="lee2022rq" /><Cite id="zeghidour2021" />. Esa es la propiedad sobre la que se construye la teselación de la familia siguiente: una descripción truncada tras cualquier etapa aún decodifica, a una tasa que crece con las etapas conservadas.</>}
      />
      <Eq
        tex={tex`\hat z = \operatorname{round}\!\big(\lfloor L/2 \rfloor \tanh z\big), \quad |\mathcal C| = \prod_i L_i, \qquad r_0 = z,\ \ \hat z_d = Q(r_{d-1}),\ \ r_d = r_{d-1} - \hat z_d, \qquad \hat z^{(d)} = \sum_{i \le d} \hat z_i`}
        en="Left: finite scalar quantization of a latent channel z with L levels, whose implicit codebook C has the product of the numbers of levels L_i as its size. Right: residual quantization, where r_d is the residual after d stages, Q the quantizer of one stage, ẑ_d its output and ẑ^(d) the prefix approximation after d stages."
        es="Izquierda: cuantización escalar finita de un canal latente z con L niveles, cuyo libro implícito C tiene como tamaño el producto de los números de niveles L_i. Derecha: cuantización residual, donde r_d es el residuo tras d etapas, Q el cuantizador de una etapa, ẑ_d su salida y ẑ^(d) la aproximación del prefijo tras d etapas."
      />
      <P
        en={<>Two other rows predict instead of tokenizing. The autoencoder predictor follows AE-SZ: the field is cut into blocks, a small convolutional autoencoder maps each block to a few latent values quantized uniformly, and for every block the encoder keeps the cheaper of two ways to code it against the bound, the local Lorenzo predictor or the autoencoder prediction followed by the quantized residual, with one flag per block <Cite id="liu2021" />. The set-field tokenizer works on any two-dimensional domain: a set encoder reads the points of a patch as coordinates and values, the coordinates entering through random Fourier features <Cite id="tancik2020" />, pools them to a short latent vector quantized by finite scalar quantization, and a decoder with sine activations <Cite id="sitzmann2020" /> modulated feature by feature by the patch code <Cite id="perez2018" /> predicts the value at any coordinate of the patch.</>}
        es={<>Otras dos filas predicen en lugar de tokenizar. El predictor con autocodificador sigue a AE-SZ: el campo se corta en bloques, un autocodificador convolucional pequeño mapea cada bloque a unos pocos valores latentes cuantizados de modo uniforme, y para cada bloque el codificador conserva la más barata de dos formas de codificarlo contra la cota, el predictor local de Lorenzo o la predicción del autocodificador seguida del residuo cuantizado, con una marca por bloque <Cite id="liu2021" />. El tokenizador de conjuntos funciona en cualquier dominio bidimensional: un codificador de conjuntos lee los puntos de un parche como coordenadas y valores, y las coordenadas entran por rasgos de Fourier aleatorios <Cite id="tancik2020" />, los agrupa en un vector latente corto cuantizado por cuantización escalar finita, y un decodificador con activaciones seno <Cite id="sitzmann2020" /> modulado rasgo a rasgo por el código del parche <Cite id="perez2018" /> predice el valor en cualquier coordenada del parche.</>}
      />
      <Eq
        tex={tex`\gamma(\mathbf v) = \big[\cos(2\pi \mathbf b_j^{\top}\mathbf v),\ \sin(2\pi \mathbf b_j^{\top}\mathbf v)\big]_{j=1}^{m}, \quad \phi(\mathbf h) = \sin(\omega_0 W \mathbf h + \mathbf b), \quad \operatorname{FiLM}(\mathbf h \mid \mathbf c) = \mathbf s(\mathbf c) \odot \mathbf h + \mathbf o(\mathbf c)`}
        en="The pieces of the set-field network: γ the random Fourier features of a coordinate v with frequencies b_j drawn from a Gaussian, φ a sine layer with weights W, bias b and frequency scale ω0 (30 in the original initialization), and FiLM the feature-wise scale s and shift o computed from the conditioning vector c, here the quantized patch code."
        es="Las piezas de la red del tokenizador de conjuntos: γ los rasgos de Fourier aleatorios de una coordenada v con frecuencias b_j sorteadas de una gaussiana, φ una capa seno con pesos W, sesgo b y escala de frecuencia ω0 (30 en la inicialización original), y FiLM la escala s y el desplazamiento o por rasgo calculados desde el vector de condicionamiento c, aquí el código cuantizado del parche."
      />
      <P
        en={<>None of these networks takes an error bound as a target, and none can promise one; the build gives them one from outside. Whatever a network predicts, the residual of the source against its prediction is quantized at ε, so the reconstruction is the prediction plus a multiple of 2ε and the pointwise error is at most ε for any weights, trained or not. What the network decides is only how many bits the residual then costs. The state of a network is the shared decoder state of the row: its hash is written in every header, its size is reported apart as model bytes, and a row whose model is absent or was trained on another split is recorded as not measured, never filled by another model.</>}
        es={<>Ninguna de estas redes toma una cota de error como objetivo, y ninguna puede prometer una; la versión se la da desde fuera. Sea cual sea la predicción de una red, el residuo de la fuente contra su predicción se cuantiza a ε, de modo que la reconstrucción es la predicción más un múltiplo de 2ε y el error puntual es a lo más ε para cualesquiera pesos, entrenados o no. Lo que decide la red es sólo cuántos bits cuesta entonces el residuo. El estado de una red es el estado compartido del decodificador de la fila: su hash se escribe en cada encabezado, su tamaño se informa aparte como bytes del modelo, y una fila cuyo modelo falta o se entrenó con otra partición se registra como no medida, nunca rellenada con otro modelo.</>}
      />
      <Figure caption={t('A learned row: the network predicts from discrete symbols, and the residual step gives the bound whatever the network does.', 'Una fila aprendida: la red predice desde símbolos discretos, y el paso del residuo da la cota haga lo que haga la red.')}>
        <Diagram
          cols={4}
          label={{ en: 'A learned tokenizer', es: 'Un tokenizador aprendido' }}
          nodes={[
            { id: 'enc', col: 0, row: 0, title: { en: 'Encoder', es: 'Codificador' }, sub: { en: 'field or patch to a latent vector', es: 'campo o parche a un vector latente' } },
            { id: 'qz', col: 1, row: 0, title: { en: 'Quantizer', es: 'Cuantizador' }, sub: { en: 'codebook or scalar levels give the symbols', es: 'libro o niveles escalares dan los símbolos' }, tone: 'good' },
            { id: 'dec', col: 2, row: 0, title: { en: 'Decoder', es: 'Decodificador' }, sub: { en: 'a prediction from the symbols alone', es: 'una predicción sólo desde los símbolos' } },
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
          'Los tokenizadores aprendidos corren en mallas bidimensionales, en la malla de la esfera y en mallas bidimensionales no estructuradas dentro de una GPU de 8 GB; los campos tridimensionales los cubre la capa de recuperación sobre los códecs establecidos, no un tokenizador aprendido. Un decodificador aprendido coincide con su codificador en la máquina y las versiones de biblioteca que lo hicieron y puede diferir por redondeo en otra máquina, así que la matriz registra la plataforma con cada resultado aprendido y la cota se afirma sólo para los decodificadores que se midieron. Un tokenizador puede perder en tasa frente a un códec establecido con una cota estricta, y la página lo informa tal como se midió.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 4. Integral constraints. */
function IntegralConstraints() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Integral constraints', es: 'Restricciones integrales' }} area="method" kind="classical" refs={['hansen2023', 'jiao2023', 'lee2022qoi', 'ainsworth2018', 'zhang2010', 'tesela-report']}>
      <P
        en={<>A pointwise bound says nothing about what a region holds. For a channel u with quadrature weights w, the budget of a region P_k, its mass, energy or flux, is the weighted sum of its values, and the build asks the recovery to keep every such sum within a declared tolerance τ of the source's. Two published ways to keep it are run as comparison rows, because they are what a team would do first. Both start from a base codec that holds the pointwise bound, and both are measured on the same held-out fields as the proposed recovery of the next family.</>}
        es={<>Una cota puntual no dice nada de lo que contiene una región. Para un canal u con pesos de cuadratura w, el presupuesto de una región P_k, su masa, energía o flujo, es la suma ponderada de sus valores, y la versión pide a la recuperación que mantenga cada una de esas sumas a menos de una tolerancia declarada τ de la de la fuente. Se ejecutan como filas de comparación dos formas publicadas de lograrlo, porque son lo que un equipo haría primero. Ambas parten de un códec base que cumple la cota puntual, y ambas se miden en los mismos campos retenidos que la recuperación propuesta de la familia siguiente.</>}
      />
      <Eq
        tex={tex`m_k = \sum_{i \in P_k} w_i\, u_i, \qquad W_k = \sum_{i \in P_k} w_i, \qquad \Big|\sum_{i \in P_k} w_i\, (\hat u_i - u_i)\Big| \le \tau \quad \text{for every region } k`}
        en="The budget of a region: m_k is the integral of the source over region P_k, W_k the weight of the region (its area or volume), w_i the quadrature weight of value i, û the recovered field and τ the tolerance on every region integral."
        es="El presupuesto de una región: m_k es la integral de la fuente sobre la región P_k, W_k el peso de la región (su área o volumen), w_i el peso de cuadratura del valor i, û el campo recuperado y τ la tolerancia sobre cada integral de región."
      />
      <P
        en={<>The first way corrects the decoded field after decoding, by the equality-constrained least-squares update that ProbConserv derives for a learned model and that, with the constraint noise sent to zero, converges to the constrained minimizer of the weighted distance to the model output <Cite id="hansen2023" />. With one integral per region it is a uniform shift of the region's values by the deficit divided by the region's weight. The integrals are restored, but the shift is added on top of a base error that may already sit at the bound, so the pointwise error can reach the bound plus the shift. A comparable study found the same trade: a constrained post-processing kept derived quantities within a small normalized error while the error of the primary data rose by about nine to ten percent <Cite id="lee2022qoi" />.</>}
        es={<>La primera forma corrige el campo decodificado después de decodificar, con la actualización de mínimos cuadrados con restricción de igualdad que ProbConserv deriva para un modelo aprendido y que, con el ruido de la restricción llevado a cero, converge al minimizador restringido de la distancia ponderada a la salida del modelo <Cite id="hansen2023" />. Con una integral por región es un desplazamiento uniforme de los valores de la región por el déficit dividido por el peso de la región. Las integrales se restauran, pero el desplazamiento se suma sobre un error base que ya puede estar en la cota, así que el error puntual puede llegar a la cota más el desplazamiento. Un estudio comparable halló el mismo intercambio: un posprocesamiento con restricciones mantuvo las cantidades derivadas dentro de un error normalizado pequeño mientras el error de los datos primarios subía cerca de nueve a diez por ciento <Cite id="lee2022qoi" />.</>}
      />
      <Eq
        tex={tex`\mathbf x = \mathbf x_0 - W^{-1} G^{\top}\big(G W^{-1} G^{\top}\big)^{-1}(G\mathbf x_0 - \mathbf b), \qquad \hat u_i = v_{0,i} + \frac{\hat m_k - \sum_{j \in P_k} w_j\, v_{0,j}}{W_k} \ \ (i \in P_k)`}
        en="Left: the equality-constrained least-squares correction, where x_0 is the decoded field, G the matrix whose rows are the weighted region sums, b the target values of the constraints, W the diagonal matrix of weights and x the corrected field. Right: its form for one integral per region, where v_0 is the decoded field, m̂_k the transmitted integral of region k and the quotient the uniform shift."
        es="Izquierda: la corrección de mínimos cuadrados con restricción de igualdad, donde x_0 es el campo decodificado, G la matriz cuyas filas son las sumas ponderadas por región, b los valores objetivo de las restricciones, W la matriz diagonal de pesos y x el campo corregido. Derecha: su forma para una integral por región, donde v_0 es el campo decodificado, m̂_k la integral transmitida de la región k y el cociente el desplazamiento uniforme."
      />
      <P
        en={<>The second way tightens the pointwise bound until it implies the integral tolerance: if every value is within ε' of the source, a region's integral is within ε' times the region's weight, so ε' = min(ε, τ divided by the largest region weight), less the decoder tolerance, makes every integral hold by the triangle inequality and needs no side stream. It is the way quantity-of-interest preserving compression derives pointwise bounds from the tolerance of a derived quantity <Cite id="jiao2023" />, and the way MGARD bounds a bounded linear functional by dividing the tolerance by the functional's operator norm <Cite id="ainsworth2018" />. Its cost is rate: the quantization step is 2ε', and the plateau regime of an embedded coder gives about one extra bit per value for every halving of the step <Cite id="li2023" />. A third precedent, the scaling limiter of high-order schemes, keeps a cell average exactly while bringing the values of the cell inside given bounds <Cite id="zhang2010" />, which is the shape of the guarantee the next family aims at.</>}
        es={<>La segunda forma ajusta la cota puntual hasta que implique la tolerancia integral: si todo valor está a menos de ε' de la fuente, la integral de una región está a menos de ε' veces el peso de la región, de modo que ε' = min(ε, τ dividido por el mayor peso de región), menos la tolerancia del decodificador, hace que toda integral se cumpla por la desigualdad triangular y no necesita flujo lateral. Es la forma en que la compresión que preserva cantidades de interés deriva cotas puntuales desde la tolerancia de una cantidad derivada <Cite id="jiao2023" />, y la forma en que MGARD acota un funcional lineal acotado dividiendo la tolerancia por la norma de operador del funcional <Cite id="ainsworth2018" />. Su costo es tasa: el paso de cuantización es 2ε', y el régimen de meseta de un codificador embebido da cerca de un bit extra por valor por cada reducción a la mitad del paso <Cite id="li2023" />. Un tercer precedente, el limitador de escala de los esquemas de alto orden, conserva exactamente el promedio de una celda mientras lleva los valores de la celda dentro de cotas dadas <Cite id="zhang2010" />, que es la forma de la garantía a la que apunta la familia siguiente.</>}
      />
      <Eq
        tex={tex`\varepsilon' = \min\!\Big(\varepsilon,\ \frac{\tau - \delta \max_k W_k}{\max_k W_k}\Big), \qquad \Big|\sum_{i \in P_k} w_i(\hat u_i - u_i)\Big| \le \sum_{i \in P_k} w_i\, |\hat u_i - u_i| \le \varepsilon'\, W_k \le \tau, \qquad \Delta R \approx \log_2\frac{\varepsilon}{\varepsilon'}`}
        en="The tightened pointwise bound: ε' is the bound the base codec is run at, δ the declared decoder tolerance, W_k the weight of region k and τ the integral tolerance. The chain of inequalities is the triangle inequality that makes every region integral hold; ΔR is the extra rate in bits per value at high rate, one bit for every halving of the quantization step."
        es="La cota puntual ajustada: ε' es la cota a la que corre el códec base, δ la tolerancia declarada del decodificador, W_k el peso de la región k y τ la tolerancia integral. La cadena de desigualdades es la desigualdad triangular que hace que toda integral de región se cumpla; ΔR es la tasa extra en bits por valor a tasa alta, un bit por cada reducción a la mitad del paso de cuantización."
      />
      <P
        en={<>The two rows bracket the problem. The projection after decoding is cheap in rate and unsafe for the bound; the tightened bound is safe for both guarantees and expensive in rate. Both use the same regions as the rest of the build, blocks of 16 by 16 values on a grid or the sphere grid and the leaves of a k-d tree of the same size on a mesh or a point cloud, and the same tolerance, one hundredth of what the bound allows over a full block, so that a tolerance is a share of the bound and not an unrelated number. The recovery of the next family is designed to keep the rate of the first and the safety of the second, and the Benchmark page measures whether it does, on every case and at every bound.</>}
        es={<>Las dos filas acotan el problema. La proyección tras decodificar es barata en tasa e insegura para la cota; la cota ajustada es segura para ambas garantías y cara en tasa. Ambas usan las mismas regiones que el resto de la versión, bloques de 16 por 16 valores en una malla regular o en la malla de la esfera y las hojas de un árbol k-d del mismo tamaño en una malla no estructurada o una nube de puntos, y la misma tolerancia, una centésima de lo que permite la cota sobre un bloque completo, de modo que una tolerancia es una fracción de la cota y no un número sin relación. La recuperación de la familia siguiente está diseñada para conservar la tasa de la primera y la seguridad de la segunda, y la página Benchmark mide si lo hace, en cada caso y con cada cota.</>}
      />
      <Figure caption={t('Two ways to keep a region integral, and what each gives up; the recovery of the next family keeps both guarantees.', 'Dos formas de conservar una integral de región, y a qué renuncia cada una; la recuperación de la familia siguiente conserva ambas garantías.')}>
        <Diagram
          cols={3}
          label={{ en: 'Integral constraints', es: 'Restricciones integrales' }}
          nodes={[
            { id: 'base', col: 1, row: 0, title: { en: 'Base codec at the bound', es: 'Códec base a la cota' }, sub: { en: 'pointwise bound, region integrals drift', es: 'cota puntual, las integrales de región se desvían' }, tone: 'plain' },
            { id: 'lsq', col: 0, row: 1, title: { en: 'Projection after decoding', es: 'Proyección tras decodificar' }, sub: { en: 'integrals restored, pointwise bound can be lost', es: 'integrales restauradas, la cota puntual puede perderse' }, tone: 'bad' },
            { id: 'tight', col: 2, row: 1, title: { en: 'Tightened pointwise bound', es: 'Cota puntual ajustada' }, sub: { en: 'both hold, rate grows with every halving', es: 'ambas se cumplen, la tasa crece con cada reducción a la mitad' }, tone: 'warn' },
          ]}
          edges={[
            { from: 'base', to: 'lsq', label: { en: 'shift', es: 'desplazar' } },
            { from: 'base', to: 'tight', label: { en: 'rerun at ε\'', es: 'repetir a ε\'' } },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'Both rows handle linear functionals only, the weighted sum of a channel over a region; a nonlinear derived quantity is not covered. The projection after decoding loses the pointwise bound by design and the page measures how far, and the tightened bound keeps both guarantees at a rate that the Benchmark page reads from the matrix. Neither row has a proof of optimality in rate, and a divergence-free reconstruction of a vector field is outside this build.',
          'Ambas filas tratan sólo funcionales lineales, la suma ponderada de un canal sobre una región; una cantidad derivada no lineal no está cubierta. La proyección tras decodificar pierde la cota puntual por diseño y la página mide cuánto, y la cota ajustada conserva ambas garantías a una tasa que la página Benchmark lee de la matriz. Ninguna de las filas tiene una prueba de optimalidad en tasa, y la reconstrucción de un campo vectorial sin divergencia queda fuera de esta versión.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 5. Certified conservative recovery. */
function CertifiedRecovery() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Certified conservative recovery', es: 'Recuperación conservativa certificada' }} area="method" kind="classical" refs={['tesela-report', 'hansen2023', 'jiao2023', 'tao2017']}>
      <P
        en={<>The certified recovery wraps any error-bounded base codec and keeps both guarantees at once: every value within ε of the source and every region integral within τ, on every decoder platform whose deviation is within a declared tolerance δ. It splits the bound. The base codec runs at ε_q = ε − b − δ, where b = βε is the half-width of a box left to the projection and β the box share; the encoder stores the region integrals, quantized to a step of 2τ' with τ' = τ minus the decoder tolerance times the heaviest region; and the decoder projects the base reconstruction onto the integral constraints inside the box. The method is the product's own and its definitions are those of the engine, recorded in the technical report <Cite id="tesela-report" />.</>}
        es={<>La recuperación certificada envuelve cualquier códec base con cota de error y conserva ambas garantías a la vez: cada valor a menos de ε de la fuente y cada integral de región a menos de τ, en toda plataforma de decodificación cuya desviación esté dentro de una tolerancia declarada δ. Reparte la cota. El códec base corre a ε_q = ε − b − δ, donde b = βε es el semiancho de una caja que se deja a la proyección y β la fracción de caja; el codificador guarda las integrales de región, cuantizadas con un paso de 2τ' con τ' igual a τ menos la tolerancia del decodificador por la región más pesada; y el decodificador proyecta la reconstrucción base sobre las restricciones integrales dentro de la caja. El método es propio del producto y sus definiciones son las del motor, registradas en el informe técnico <Cite id="tesela-report" />.</>}
      />
      <BudgetBar
        label={{ en: 'The budget of the pointwise bound', es: 'El presupuesto de la cota puntual' }}
        total={{ en: 'ε = ε_q + b + δ', es: 'ε = ε_q + b + δ' }}
        parts={[
          { id: 'eq', share: 80, tone: 'accent', symbol: 'ε_q', name: { en: 'what the base codec may use: it runs at ε_q', es: 'lo que puede usar el códec base: corre a ε_q' } },
          { id: 'b', share: 14, tone: 'good', symbol: 'b', name: { en: 'the box b = βε left to the projection, which clips every correction', es: 'la caja b = βε que se deja a la proyección, que recorta toda corrección' } },
          { id: 'd', share: 6, tone: 'warn', symbol: 'δ', name: { en: 'the declared decoder tolerance: the largest difference allowed between two platforms', es: 'la tolerancia declarada del decodificador: la mayor diferencia permitida entre dos plataformas' } },
        ]}
      />
      <Eq
        tex={tex`v_i = v_{0,i} + \operatorname{clip}(\lambda_{k(i)}, -b_i, b_i), \qquad |v_i - u_i| \le |v_i - v_{0,i}| + |v_{0,i} - u_i| \le b + \varepsilon_q + \delta = \varepsilon`}
        en="The projection and why the pointwise bound survives it: v_0 is the base reconstruction, λ_k the multiplier of the region k(i) that holds value i, b_i the half-width of the box of value i (b, or zero for a value stored exactly), and u the source. Whatever multiplier a platform computes, the clip keeps the correction inside the box, so the three terms add up to ε."
        es="La proyección y por qué la cota puntual la sobrevive: v_0 es la reconstrucción base, λ_k el multiplicador de la región k(i) que contiene el valor i, b_i el semiancho de la caja del valor i (b, o cero para un valor guardado exactamente), y u la fuente. Sea cual sea el multiplicador que calcule una plataforma, el recorte mantiene la corrección dentro de la caja, así que los tres términos suman ε."
      />
      <P
        en={<>With one integral per region, the multiplier λ_k solves a monotone piecewise-linear equation, the clipped corrections of the region summing to the residual r_k = m̂_k − Σ w_i v0(i): with equal boxes it is the residual divided by the region's weight, and in general it is found exactly by sorting the breakpoints of the boxes, vectorized over the regions. With three functionals per region, the integral and the two first moments about the weighted centroid, the same clipped form holds with the constraint vector φ = (1, x − x̄, y − ȳ), and the multiplier is found by a semismooth Newton iteration on the dual with backtracking line search; the solution is the Karush-Kuhn-Tucker point of the least-squares correction under the constraints and the box. A region is feasible when its residual is within the box less the decoder tolerance, |r_k| ≤ (b − δ) W_k, and the encoder checks this for every region before it writes anything.</>}
        es={<>Con una integral por región, el multiplicador λ_k resuelve una ecuación lineal por tramos monótona, las correcciones recortadas de la región suman el residuo r_k = m̂_k − Σ w_i v0(i): con cajas iguales es el residuo dividido por el peso de la región, y en general se halla exactamente ordenando los puntos de quiebre de las cajas, vectorizado sobre las regiones. Con tres funcionales por región, la integral y los dos primeros momentos respecto del centroide ponderado, vale la misma forma recortada con el vector de restricción φ = (1, x − x̄, y − ȳ), y el multiplicador se halla por una iteración de Newton semisuave sobre el dual con búsqueda lineal con retroceso; la solución es el punto de Karush-Kuhn-Tucker de la corrección de mínimos cuadrados bajo las restricciones y la caja. Una región es factible cuando su residuo está dentro de la caja menos la tolerancia del decodificador, |r_k| ≤ (b − δ) W_k, y el codificador lo verifica en cada región antes de escribir nada.</>}
      />
      <Eq
        tex={tex`\sum_{i \in P_k} w_i \operatorname{clip}(\lambda_k, -b_i, b_i) = r_k, \qquad G(\boldsymbol\lambda) = \sum_i w_i\, \boldsymbol\phi_i \operatorname{clip}(\boldsymbol\phi_i^{\top}\boldsymbol\lambda, -b_i, b_i) - \mathbf r_k, \qquad J = \sum_{i:\ \text{unclipped}} w_i\, \boldsymbol\phi_i \boldsymbol\phi_i^{\top}`}
        en="Left: the one-functional equation for λ_k. Middle: the dual residual of the three-functional projection, where φ_i is the constraint vector of value i, λ the vector of multipliers of the region and r_k the vector of residuals of its three constraints. Right: the generalized Jacobian J of the Newton step, a sum over the values whose correction is not clipped."
        es="Izquierda: la ecuación de un funcional para λ_k. Centro: el residuo dual de la proyección de tres funcionales, donde φ_i es el vector de restricción del valor i, λ el vector de multiplicadores de la región y r_k el vector de residuos de sus tres restricciones. Derecha: el jacobiano generalizado J del paso de Newton, una suma sobre los valores cuya corrección no está recortada."
      />
      <P
        en={<>When a region is infeasible at the base, the encoder refines it by value, not by region: it picks the fewest values whose base error has the sign of the residual, largest weighted error first, and codes them at a quarter of ε_q with the box kept, then at finer levels, and as a last resort stores the whole region exactly, with a zero box. Before it returns, the encoder decodes in the same process and checks the bound and every integral, and raises an error that names the region if either fails; the check is part of the method, not a test. The box share β is chosen by trying a small grid and keeping the description with the fewest payload bits; the chosen share is written in the header, so the decoder needs nothing else.</>}
        es={<>Cuando una región es infactible en la base, el codificador la refina por valor y no por región: elige los menos valores cuyo error base tiene el signo del residuo, primero el de mayor error ponderado, y los codifica a un cuarto de ε_q conservando la caja, luego a niveles más finos, y como último recurso guarda la región entera exactamente, con caja cero. Antes de devolver, el codificador decodifica en el mismo proceso y verifica la cota y cada integral, y lanza un error que nombra la región si alguna falla; la verificación es parte del método, no una prueba. La fracción de caja β se elige probando una grilla pequeña y conservando la descripción con menos bits de carga; la fracción elegida se escribe en el encabezado, así que el decodificador no necesita nada más.</>}
      />
      <P
        en={<>A base codec can freeze its errors. On a field that is mostly a near-constant background, the Lorenzo predictor starts from zero, the residual of the background falls inside the bound, and the whole background decodes as one constant, so every region integral is off by many tolerances and refinement pays to correct it: this was measured on the first real case of the build and recorded in its technical report <Cite id="tesela-report" />. The mean-anchored base removes the cause. The description first carries the region means quantized with the step of the box, 2b, the base codes the field minus that piecewise-constant anchor in double precision at ε_q, and the decoder adds the anchor back before the projection. The anchor parameter has three settings: none, means, and an automatic choice that tries both for every box share and keeps the description with fewer bits, a tie keeping none.</>}
        es={<>Un códec base puede congelar sus errores. En un campo que es sobre todo un fondo casi constante, el predictor de Lorenzo parte de cero, el residuo del fondo cae dentro de la cota y todo el fondo se decodifica como una constante, así que cada integral de región se desvía muchas tolerancias y el refinamiento paga por corregirlo: esto se midió en el primer caso real de la versión y quedó registrado en su informe técnico <Cite id="tesela-report" />. La base anclada en medias elimina la causa. La descripción lleva primero las medias de región cuantizadas con el paso de la caja, 2b, el códec base codifica el campo menos ese ancla constante por tramos en doble precisión a ε_q, y el decodificador suma el ancla de vuelta antes de la proyección. El parámetro del ancla tiene tres valores: ninguno, medias, y una elección automática que prueba ambos para cada fracción de caja y conserva la descripción con menos bits, y un empate conserva ninguno.</>}
      />
      <Eq
        tex={tex`\mu_k = \frac{\sum_{i \in P_k} w_i\, x_i}{W_k}, \quad a_k = \operatorname{rint}\!\Big(\frac{\mu_k}{2b}\Big), \quad m_i = 2b\, a_{k(i)}, \qquad v_{0} = m + \hat r, \quad r = x - m \ \text{ coded at } \varepsilon_q`}
        en="The mean-anchored base: μ_k is the weighted mean of region k, a_k its integer anchor code with step 2b, m_i the anchor field (piecewise constant, in double precision), r the residual the base codec codes at ε_q, r̂ its decoded value and v_0 the base reconstruction handed to the projection."
        es="La base anclada en medias: μ_k es la media ponderada de la región k, a_k su código de ancla entero con paso 2b, m_i el campo ancla (constante por tramos, en doble precisión), r el residuo que el códec base codifica a ε_q, r̂ su valor decodificado y v_0 la reconstrucción base que se entrega a la proyección."
      />
      <Figure caption={t('The streams of the certified description in the order they are read: the anchor leads, then the base streams, the quantized integrals and the refinement.', 'Los flujos de la descripción certificada en el orden en que se leen: el ancla va primero, luego los flujos de la base, las integrales cuantizadas y el refinamiento.')}>
        <Diagram
          cols={4}
          label={{ en: 'The certified recovery', es: 'La recuperación certificada' }}
          nodes={[
            { id: 'anchor', col: 0, row: 0, title: { en: 'Anchor', es: 'Ancla' }, sub: { en: 'region means at step 2b', es: 'medias de región con paso 2b' }, tone: 'good' },
            { id: 'base', col: 1, row: 0, title: { en: 'Base codec', es: 'Códec base' }, sub: { en: 'field minus anchor, at ε_q', es: 'campo menos ancla, a ε_q' } },
            { id: 'targets', col: 2, row: 0, title: { en: 'Integral targets', es: 'Objetivos integrales' }, sub: { en: 'quantized at 2τ\'', es: 'cuantizados a 2τ\'' } },
            { id: 'refine', col: 3, row: 0, title: { en: 'Refinement', es: 'Refinamiento' }, sub: { en: 'marked values of infeasible regions', es: 'valores marcados de regiones infactibles' }, tone: 'warn' },
            { id: 'proj', col: 1, row: 1, span: 2, title: { en: 'Projection inside the box', es: 'Proyección dentro de la caja' }, sub: { en: 'clip of the multiplier keeps the pointwise bound', es: 'el recorte del multiplicador conserva la cota puntual' }, tone: 'accent' },
            { id: 'out', col: 1, row: 2, span: 2, title: { en: 'Recovered field', es: 'Campo recuperado' }, sub: { en: 'every value within ε, every region integral within τ', es: 'cada valor a menos de ε, cada integral de región a menos de τ' }, tone: 'good' },
          ]}
          edges={[
            { from: 'anchor', to: 'base' },
            { from: 'base', to: 'proj' },
            { from: 'targets', to: 'proj' },
            { from: 'refine', to: 'proj' },
            { from: 'proj', to: 'out' },
          ]}
        />
      </Figure>
      <Callout variant="honest" title={t('Assumptions and limits', 'Supuestos y límites')}>
        {t(
          'The guarantee is claimed for the decoder platforms that were measured, and the matrix lists each one with its own result; a platform that is not yet measured is not claimed. The integral tolerance must exceed the decoder tolerance times the weight of every region, so on a mesh graded toward a far field the tolerance is scaled by the heaviest region and not the mean. The rate the guarantee costs is measured, not promised: the criterion on the rate overhead over the base codec is shown on the Benchmark page with its verdict as the matrix states it, and on the first real case it is not met. The live recovery in the browser projects one integral per region; the three-functional form is the engine\'s.',
          'La garantía se afirma para las plataformas de decodificación que se midieron, y la matriz lista cada una con su propio resultado; una plataforma aún no medida no se afirma. La tolerancia integral debe exceder la tolerancia del decodificador por el peso de cada región, así que en una malla graduada hacia un campo lejano la tolerancia se escala por la región más pesada y no por la media. La tasa que cuesta la garantía se mide, no se promete: el criterio sobre el sobrecosto de tasa respecto del códec base se muestra en la página Benchmark con su veredicto tal como lo declara la matriz, y en el primer caso real no se cumple. La recuperación en vivo en el navegador proyecta una integral por región; la forma de tres funcionales es la del motor.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 6. Bound-targeted tessellation with certified prefixes. */
function Tessellation() {
  const t = useT();
  return (
    <DocSection title={{ en: 'Bound-targeted tessellation with certified prefixes', es: 'Teselación dirigida por la cota con prefijos certificados' }} area="method" kind="learned" refs={['sullivan1998', 'burstedde2011', 'cavoretto2016', 'mentzer2023', 'zeghidour2021', 'tesela-report']}>
      <P
        en={<>A fixed tessellation spends the same description on a flat patch and on a patch full of detail. The bound-targeted tessellation chooses where the description spends its bits. It keeps the representation of the set-field tokenizer, a mean, a gain and a short sequence of residual quantizer levels per patch, and makes two choices per field from the bits actually coded: the shape of the tessellation, a quadtree on grids and the sphere grid and a median-split k-d tree on meshes and point clouds, and the number of residual levels each patch stores. Patches are indexed by their position in the tree, in the Morton order that bit interleaving gives <Cite id="burstedde2011" />, and a node above a maximum size is always split while a node at the minimum size is always a leaf, so only the nodes in between carry a split flag.</>}
        es={<>Una teselación fija gasta la misma descripción en un parche plano y en un parche lleno de detalle. La teselación dirigida por la cota elige dónde gasta sus bits la descripción. Conserva la representación del tokenizador de conjuntos, una media, una ganancia y una secuencia corta de niveles de cuantizador residual por parche, y toma dos decisiones por campo a partir de los bits realmente codificados: la forma de la teselación, un árbol cuaternario en mallas regulares y en la malla de la esfera y un árbol k-d de división por mediana en mallas no estructuradas y nubes de puntos, y el número de niveles residuales que guarda cada parche. Los parches se indexan por su posición en el árbol, en el orden de Morton que da el entrelazado de bits <Cite id="burstedde2011" />, y un nodo sobre un tamaño máximo se divide siempre mientras que un nodo de tamaño mínimo es siempre una hoja, de modo que sólo los nodos intermedios llevan una marca de división.</>}
      />
      <Eq
        tex={tex`J^{\ast}(n) = [\,n \text{ is a decision node}\,] + \min\!\big(J_{\mathrm{leaf}}(n),\ J_{\mathrm{split}}(n)\big), \qquad J_{\mathrm{split}}(n) = \sum_{c \in \operatorname{children}(n)} J^{\ast}(c), \qquad J_{\mathrm{leaf}}(n) = \min_{0 \le l \le 4} J_{\mathrm{leaf}}(n, l)`}
        en="The bottom-up pruning of the candidate tree: J*(n) is the least total of coded bits in the subtree of node n, the bracket is one bit for the split flag of a decision node, J_leaf the cost of coding n as one patch with its best number of levels l, and J_split the sum over the children. A tie keeps the leaf."
        es="La poda de abajo hacia arriba del árbol candidato: J*(n) es el menor total de bits codificados en el subárbol del nodo n, el corchete es un bit por la marca de división de un nodo de decisión, J_leaf el costo de codificar n como un parche con su mejor número de niveles l, y J_split la suma sobre los hijos. Un empate conserva la hoja."
      />
      <P
        en={<>This is the Lagrangian mode decision of operational rate-distortion coding, J = D + λR, with the distortion term gone: the error-bounded residual holds the distortion at the bound for every tessellation, so what differs between trees is the rate alone, and the cost of a leaf is the bits of its streams <Cite id="sullivan1998" />. The cost of a leaf at l levels adds the bits of the level count, of the mean as a difference to the parent, of the gain index, of the bound indices of its prefixes, of the symbols of each quantizer it stores, and of the residual codes against its prediction at l levels, every one priced by a static model of its stream built from symbol counts with add-one smoothing. The models are iterated twice: the first pruning counts every candidate node, the second counts only the streams of the tree the first one chose.</>}
        es={<>Esta es la decisión de modo lagrangiana de la codificación operacional tasa-distorsión, J = D + λR, sin el término de distorsión: el residuo con cota mantiene la distorsión en la cota para toda teselación, así que lo que difiere entre árboles es sólo la tasa, y el costo de una hoja son los bits de sus flujos <Cite id="sullivan1998" />. El costo de una hoja con l niveles suma los bits del número de niveles, de la media como diferencia con el padre, del índice de ganancia, de los índices de cota de sus prefijos, de los símbolos de cada cuantizador que guarda, y de los códigos de residuo contra su predicción con l niveles, cada uno valorado con un modelo estático de su flujo construido con conteos de símbolos con suavizado de suma uno. Los modelos se iteran dos veces: la primera poda cuenta todos los nodos candidatos, la segunda cuenta sólo los flujos del árbol que eligió la primera.</>}
      />
      <Eq
        tex={tex`\operatorname{cost}(a) = -\log_2\frac{c(a) + 1}{\sum_{a'} c(a') + |\mathcal A|}, \qquad \hat m = 2\varepsilon\, i_m, \quad g = \max_{i}|u_i - \hat m|, \quad j_g = \Big\lceil 8 \log_2\frac{g}{\varepsilon} \Big\rceil, \quad \hat g = \varepsilon\, 2^{j_g/8}`}
        en="Left: the cost in bits of a symbol a under the static model of its stream, where c(a) is its count and A the alphabet seen. Right: the normalization of a patch, where m̂ is the mean quantized at 2ε with integer index i_m, g the largest deviation from the mean, j_g the gain index (zero for a flat patch, whose gain is then one) and ĝ the dequantized gain."
        es="Izquierda: el costo en bits de un símbolo a bajo el modelo estático de su flujo, donde c(a) es su conteo y A el alfabeto visto. Derecha: la normalización de un parche, donde m̂ es la media cuantizada a 2ε con índice entero i_m, g la mayor desviación respecto de la media, j_g el índice de ganancia (cero para un parche plano, cuya ganancia entonces es uno) y ĝ la ganancia descuantizada."
      />
      <P
        en={<>The network of the method is the residual form of the set-field network, with finite scalar quantization in several stages <Cite id="mentzer2023" /><Cite id="zeghidour2021" />, and one change: it is conditioned on the scale of the patch, s_k = (log2 n_k − 6) / 6 for n_k points, so that one network serves every patch size of the tree. The prediction of a patch from its first r stages is its quantized mean plus its dequantized gain times the decoder output for the first r codes and the coordinates, and the prediction with no stage is the mean alone, which needs no network call. Every prefix therefore decodes, and the residual coded at the bound is the one against the prediction at the number of levels the patch stores. Overlapping or blended patches would need a partition of unity, whose pointwise error cannot exceed the worst overlapping local error <Cite id="cavoretto2016" />; the build uses disjoint patches and does not blend.</>}
        es={<>La red del método es la forma residual de la red del tokenizador de conjuntos, con cuantización escalar finita en varias etapas <Cite id="mentzer2023" /><Cite id="zeghidour2021" />, y un cambio: está condicionada por la escala del parche, s_k = (log2 n_k − 6) / 6 para n_k puntos, de modo que una sola red sirve todos los tamaños de parche del árbol. La predicción de un parche desde sus primeras r etapas es su media cuantizada más su ganancia descuantizada por la salida del decodificador para los primeros r códigos y las coordenadas, y la predicción sin etapas es la media sola, que no necesita llamar a la red. Así todo prefijo decodifica, y el residuo codificado a la cota es el que va contra la predicción al número de niveles que guarda el parche. Parches superpuestos o mezclados necesitarían una partición de la unidad, cuyo error puntual no puede exceder el peor error local superpuesto <Cite id="cavoretto2016" />; la versión usa parches disjuntos y no mezcla.</>}
      />
      <P
        en={<>Each patch also stores a certified bound for every prefix. For a prefix of r stages the encoder measures the largest deviation of the patch's values from the prediction at r stages, adds a small margin that covers another machine's rounding of the network, and rounds up onto the logarithmic grid B(j) = ε 2^{'{'}j/8{'}'}, writing the index j in one byte. A reader who receives a description truncated after any stage thus gets a field together with a bound for each of its patches, at about one byte per patch and level, and the bound is a measured maximum rounded up, never an estimate. The property is checked on the held-out fields of every case: a violated prefix bound would refute the method.</>}
        es={<>Cada parche guarda además una cota certificada para cada prefijo. Para un prefijo de r etapas el codificador mide la mayor desviación de los valores del parche respecto de la predicción a r etapas, suma un pequeño margen que cubre el redondeo de la red en otra máquina, y redondea hacia arriba sobre la grilla logarítmica B(j) = ε 2^{'{'}j/8{'}'}, escribiendo el índice j en un byte. Un lector que recibe una descripción truncada tras cualquier etapa obtiene así un campo junto con una cota para cada uno de sus parches, a cerca de un byte por parche y nivel, y la cota es un máximo medido redondeado hacia arriba, nunca una estimación. La propiedad se verifica en los campos retenidos de cada caso: una cota de prefijo violada refutaría el método.</>}
      />
      <Eq
        tex={tex`\hat p_k^{(r)} = \hat m_k + \hat g_k\, \operatorname{Dec}\big(\hat z_k^{(r)}, s_k, \mathbf x\big)\ \ (r \ge 1), \quad \hat p_k^{(0)} = \hat m_k, \qquad j_k^{(r)} = \max\!\Big(0,\ \Big\lceil 8 \log_2\frac{\max_{i \in k}|u_i - \hat p_{k,i}^{(r)}| + \delta_{\mathrm{pre}}}{\varepsilon} \Big\rceil\Big)`}
        en="The prefix prediction and its certified bound index: p̂ at r stages is the quantized mean plus the dequantized gain times the decoder Dec applied to the prefix code ẑ^(r), the patch scale s_k and the coordinates x; j is the bound index of patch k at r stages, the logarithm of the largest deviation plus the margin δ_pre relative to ε, rounded up."
        es="La predicción de prefijo y su índice de cota certificada: p̂ a r etapas es la media cuantizada más la ganancia descuantizada por el decodificador Dec aplicado al código de prefijo ẑ^(r), la escala del parche s_k y las coordenadas x; j es el índice de cota del parche k a r etapas, el logaritmo de la mayor desviación más el margen δ_pre relativo a ε, redondeado hacia arriba."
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
          'The pruning minimizes the estimate of the coded bits, not the coded bits, so it is not guaranteed that the pruned tree codes at most what every fixed tree codes: on a localized feature with an untrained network a fixed patch was cheaper, and the build records it. The network is only a predictor, so its gain over the patch mean is measured per case, and where it does not beat the mean the tree and the means carry the result. Training runs per case on a GPU and never in continuous integration, and a learned description is reproducible on the machine and library versions that made it. Three-dimensional grids are not covered. The claim against the fixed-size tokenizer is the criterion shown on the Benchmark page, with its verdict from the matrix.',
          'La poda minimiza la estimación de los bits codificados, no los bits codificados, así que no se garantiza que el árbol podado codifique a lo más lo que codifica cada árbol fijo: en un rasgo localizado con una red sin entrenar un parche fijo resultó más barato, y la versión lo registra. La red es sólo un predictor, así que su ganancia sobre la media del parche se mide por caso, y donde no supera a la media el árbol y las medias llevan el resultado. El entrenamiento corre por caso en una GPU y nunca en integración continua, y una descripción aprendida es reproducible en la máquina y las versiones de biblioteca que la hicieron. Las mallas tridimensionales no están cubiertas. La afirmación frente al tokenizador de tamaño fijo es el criterio que muestra la página Benchmark, con su veredicto de la matriz.',
        )}
      </Callout>
    </DocSection>
  );
}

/** 7. The full codec. */
function FullCodec() {
  const t = useT();
  return (
    <DocSection title={{ en: 'The full codec', es: 'El códec completo' }} area="method" kind="learned" refs={['tesela-report', 'sullivan1998', 'hansen2023', 'angelopoulos2021']}>
      <P
        en={<>The full codec composes the two proposed methods: the certified conservative recovery runs on the bound-targeted tessellation as its base codec. The tessellation is called with the base bound ε_q the recovery passes down, so its residual is coded at ε_q and its prefix bounds are measured against that bound; the recovery adds the anchor, the quantized region integrals, the refinement and the projection. The result is a description that carries all four properties the problem asks for: a rate, a fidelity, a pointwise bound and a conservation of region budgets, in the one container, with the streams of the two methods side by side. It is reported as a row of its own in the matrix and is not a replacement for either method alone.</>}
        es={<>El códec completo compone los dos métodos propuestos: la recuperación conservativa certificada corre sobre la teselación dirigida por la cota como su códec base. La teselación se llama con la cota base ε_q que le pasa la recuperación, así que su residuo se codifica a ε_q y sus cotas de prefijo se miden contra esa cota; la recuperación agrega el ancla, las integrales de región cuantizadas, el refinamiento y la proyección. El resultado es una descripción que lleva las cuatro propiedades que pide el problema: una tasa, una fidelidad, una cota puntual y una conservación de los presupuestos de región, en un solo contenedor, con los flujos de ambos métodos lado a lado. Se informa como una fila propia de la matriz y no reemplaza a ninguno de los dos métodos por separado.</>}
      />
      <Eq
        tex={tex`R_{\mathrm{full}} = R_{\mathrm{anchor}} + R_{\mathrm{tree}} + R_{\mathrm{levels}} + R_{\mathrm{means}} + R_{\mathrm{gains}} + R_{\mathrm{bounds}} + R_{\mathrm{symbols}} + R_{\mathrm{res}} + R_{\mathrm{targets}} + R_{\mathrm{refine}}`}
        en="The rate of the full description as the sum of its streams, in bits: anchor of the certified recovery, then the streams of the tessellation (tree flags, levels, means, gains, prefix bounds, quantizer symbols and the bounded residual), then the quantized integral targets and the refinement of infeasible regions."
        es="La tasa de la descripción completa como la suma de sus flujos, en bits: el ancla de la recuperación certificada, luego los flujos de la teselación (marcas del árbol, niveles, medias, ganancias, cotas de prefijo, símbolos de los cuantizadores y el residuo con cota), luego los objetivos integrales cuantizados y el refinamiento de las regiones infactibles."
      />
      <P
        en={<>Prefixes of the full description are the prefixes of its base with the anchor stream leading, so each prefix needs the anchor and the base streams up to its level and nothing else. A prefix decodes to the base's prediction plus the anchor field, with no residual and no projection, and the bound it carries is the one the tessellation certified for that prefix. The guarantees of the full description apply to its last prefix, the whole description: the pointwise bound and the region integrals hold for the recovered field, and the prefix bounds hold for every truncation. A reader who truncates gets the bound of the prefix and gives up the integrals, which are certified only by the whole description.</>}
        es={<>Los prefijos de la descripción completa son los prefijos de su base con el flujo de ancla al frente, de modo que cada prefijo necesita el ancla y los flujos de la base hasta su nivel y nada más. Un prefijo decodifica a la predicción de la base más el campo ancla, sin residuo y sin proyección, y la cota que lleva es la que la teselación certificó para ese prefijo. Las garantías de la descripción completa se aplican a su último prefijo, la descripción entera: la cota puntual y las integrales de región valen para el campo recuperado, y las cotas de prefijo valen para toda truncación. Un lector que trunca obtiene la cota del prefijo y renuncia a las integrales, que sólo certifica la descripción entera.</>}
      />
      <Eq
        tex={tex`\varepsilon_q = \varepsilon - b - \delta, \qquad \tau' = \tau - \delta\, W_{\max}, \qquad b = \beta\,\varepsilon`}
        en="The budgets the certified recovery passes down to its base: the base bound ε_q is what remains of the bound ε after the box share b = βε of the projection and the decoder tolerance δ, and the integral tolerance τ shrinks by δ times the largest region weight W_max."
        es="Los presupuestos que la recuperación certificada pasa a su base: la cota base ε_q es lo que queda de la cota ε después de la parte de caja b = βε de la proyección y de la tolerancia del decodificador δ, y la tolerancia de integral τ se reduce en δ por el mayor peso de región W_max."
      />
      <P
        en={<>What each guarantee costs can be read stream by stream. The pointwise bound costs the box and the decoder tolerance, which move the base to a slightly finer step. The region integrals cost the quantized targets, the anchor that keeps the base from freezing its errors, and the refinement of the regions the box cannot reach. The certified prefixes cost one byte per patch and level in the bounds stream. The Benchmark page measures the total against the base methods alone, so the price of each guarantee is a measured ratio, shown with the verdict of its criterion, and the ablation tables isolate the share of the tessellation, of the levels and of the bounds stream.</>}
        es={<>Lo que cuesta cada garantía puede leerse flujo por flujo. La cota puntual cuesta la caja y la tolerancia del decodificador, que llevan la base a un paso algo más fino. Las integrales de región cuestan los objetivos cuantizados, el ancla que evita que la base congele sus errores, y el refinamiento de las regiones que la caja no alcanza. Los prefijos certificados cuestan un byte por parche y nivel en el flujo de cotas. La página Benchmark mide el total contra los métodos base solos, así que el precio de cada garantía es una razón medida, mostrada con el veredicto de su criterio, y las tablas de ablación aíslan la parte de la teselación, de los niveles y del flujo de cotas.</>}
      />
      <P
        en={<>Certification here is of a different kind from the statistical bands that conformal prediction gives a surrogate model, whose coverage holds on average over exchangeable data and per cell, not for each value <Cite id="angelopoulos2021" />. A bound of this build is a maximum measured on the field being described, decoded the way a reader would decode it, and it holds for the value and the region it names. The cost of that strength is that the encoder must see the field and run the decoder; the method is a codec and not a predictor of unseen fields. Its encode time is the longest of the build, because the automatic choices of the anchor and of the box share run the base several times, and the matrix reports it.</>}
        es={<>La certificación aquí es de naturaleza distinta a las bandas estadísticas que da la predicción conforme a un modelo sustituto, cuya cobertura vale en promedio sobre datos intercambiables y por celda, no para cada valor <Cite id="angelopoulos2021" />. Una cota de esta versión es un máximo medido en el campo que se describe, decodificado como lo decodificaría un lector, y vale para el valor y la región que nombra. El costo de esa fortaleza es que el codificador debe ver el campo y correr el decodificador; el método es un códec y no un predictor de campos no vistos. Su tiempo de codificación es el mayor de la versión, porque las elecciones automáticas del ancla y de la fracción de caja corren la base varias veces, y la matriz lo informa.</>}
      />
      <Figure caption={t('The full codec: the tessellation is the base of the certified recovery, and the container holds the streams of both.', 'El códec completo: la teselación es la base de la recuperación certificada, y el contenedor guarda los flujos de ambas.')}>
        <Diagram
          cols={3}
          label={{ en: 'The full codec', es: 'El códec completo' }}
          nodes={[
            { id: 'field', col: 0, row: 0, title: { en: 'Field and weights', es: 'Campo y pesos' }, sub: { en: 'bound ε and tolerance τ chosen by the user', es: 'cota ε y tolerancia τ elegidas por el usuario' }, tone: 'plain' },
            { id: 'tess', col: 1, row: 0, title: { en: 'Tessellation at ε_q', es: 'Teselación a ε_q' }, sub: { en: 'tree, levels, symbols, prefix bounds', es: 'árbol, niveles, símbolos, cotas de prefijo' }, tone: 'accent' },
            { id: 'cert', col: 2, row: 0, title: { en: 'Certified recovery', es: 'Recuperación certificada' }, sub: { en: 'anchor, integral targets, refinement, projection', es: 'ancla, objetivos integrales, refinamiento, proyección' }, tone: 'good' },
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
          'The full codec inherits the limits of both methods: it needs a trained network per case, runs on two-dimensional domains, and its guarantees are claimed for the decoder platforms that were measured. A description is not a fixed-rate stream and not a predictor of other fields. The selection of the anchor and of the box share multiplies its encode time. Where the measured rate or the prefix property misses its criterion, the Benchmark page says so with the matrix\'s own sentence, and no row is hidden.',
          'El códec completo hereda los límites de ambos métodos: necesita una red entrenada por caso, corre en dominios bidimensionales, y sus garantías se afirman para las plataformas de decodificación que se midieron. Una descripción no es un flujo de tasa fija ni un predictor de otros campos. La selección del ancla y de la fracción de caja multiplica su tiempo de codificación. Donde la tasa medida o la propiedad de prefijos no cumple su criterio, la página Benchmark lo dice con la frase de la propia matriz, y ninguna fila se oculta.',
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
        'The methods of the build, family by family, with the definitions the engine runs: the established error-bounded codecs, the patch bases, the learned tokenizers, the two ways of keeping region integrals that a team would try first, and the three methods the product proposes, which keep a pointwise bound, the integral of every region and a certified bound for every prefix of the description.',
        'Los métodos de la versión, familia por familia, con las definiciones que ejecuta el motor: los códecs establecidos con cota de error, las bases por parches, los tokenizadores aprendidos, las dos formas de conservar integrales de región que un equipo probaría primero, y los tres métodos que propone el producto, que conservan una cota puntual, la integral de cada región y una cota certificada para cada prefijo de la descripción.',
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
