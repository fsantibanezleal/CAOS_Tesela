// Write-up of the case era5, the ERA5 2 m temperature on the WeatherBench 2 grid of 64 by 32 values. The variable is the ECMWF
// parameter the reanalysis documents (paramId 167, short name 2t), the weights are those WeatherBench 2 defines for latitude-longitude
// grids; counts, range, bounds and licence come from the manifest.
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
          La temperatura del aire a dos metros sobre el suelo es la variable que más se consulta de un reanálisis: combina observaciones de todo el mundo con un modelo de pronóstico para dar, cada hora, un estado coherente de la atmósfera. ERA5, el reanálisis del ECMWF, es la referencia de WeatherBench 2, un banco de pruebas para modelos de pronóstico del tiempo basados en datos <Cite id="hersbach2020" /> <Cite id="rasp2024" />. El caso toma la temperatura a 2 m en la malla de {shapeText(m, lang)} valores de WeatherBench 2, un campo sobre la esfera.
        </p>
        <p>
          Quien entrena o evalúa modelos de clima y tiempo maneja décadas de campos globales cada seis horas, y necesita copias reducidas que no desvíen la temperatura de ningún punto más de una cota y que mantengan los promedios por zona, ponderados por área, dentro de una tolerancia, porque una media regional sesgada contamina un diagnóstico climático.
        </p>
      </>
    ) : (
      <>
        <p>
          The air temperature two metres above the ground is the most consulted variable of a reanalysis: it blends observations from all over the world with a forecast model to give, every hour, a coherent state of the atmosphere. ERA5, the ECMWF reanalysis, is the reference of WeatherBench 2, a benchmark for data-driven weather forecast models <Cite id="hersbach2020" /> <Cite id="rasp2024" />. The case takes the 2 m temperature on the WeatherBench 2 grid of {shapeText(m, lang)} values, a field on the sphere.
        </p>
        <p>
          Whoever trains or evaluates weather and climate models handles decades of global fields every six hours, and needs reduced copies that do not move the temperature of any point beyond a bound and that keep the area-weighted means per zone within a tolerance, because a biased regional mean contaminates a climate diagnostic.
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
          La variable codificada es la {m.variable.name} ({m.variable.unit}), con valores entre {n(m.variable.range[0], lang)} y {n(m.variable.range[1], lang)}, sobre una malla de latitud-longitud equiangular de {shapeText(m, lang)} valores (latitud por longitud; {count(m.domain.n_values, lang)} en total) sin los polos. En el reanálisis es el parámetro 2t del ECMWF, con identificador 167, en kelvin <Cite id="ecmwfera5" />. WeatherBench 2 la entrega remuestreada de forma conservativa desde la malla original, cada seis horas desde el 1 de enero de 1959 <Cite id="weatherbench2" />.
        </p>
        <p>
          El eje de muestras es el tiempo. Cada valor pesa en proporción al coseno de su latitud, que es el área relativa de su celda en la esfera; esos son los pesos del manifiesto. La integral de una región es entonces una suma de temperatura ponderada por área: un promedio regional que se mantiene, y no una energía ni un contenido de calor, que además exigirían la densidad y el calor específico del aire. El caso no usa unidades de área reales: los pesos son relativos, y las razones que mide el banco no cambian.
        </p>
      </>
    ) : (
      <>
        <p>
          The coded variable is the {m.variable.name} ({m.variable.unit}), with values from {n(m.variable.range[0], lang)} to {n(m.variable.range[1], lang)}, on an equiangular latitude-longitude grid of {shapeText(m, lang)} values (latitude by longitude; {count(m.domain.n_values, lang)} in all) without the poles. In the reanalysis it is the ECMWF parameter 2t, identifier 167, in kelvin <Cite id="ecmwfera5" />. WeatherBench 2 delivers it conservatively regridded from the original grid, every six hours from 1 January 1959 <Cite id="weatherbench2" />.
        </p>
        <p>
          The sample axis is time. Each value weighs in proportion to the cosine of its latitude, which is the relative area of its cell on the sphere; those are the weights of the manifest. The integral of a region is then an area-weighted sum of temperature: a regional mean that is kept, and not an energy or a heat content, which would also need the density and the specific heat of air. The case uses no real area units: the weights are relative, and the ratios the benchmark measures are unaffected.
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
          ? 'La variable no sale de una ecuación que el caso resuelva: es una salida de un reanálisis, que asimila observaciones en un modelo de pronóstico. Su definición, tal como la documenta ERA5, es la temperatura del aire a 2 m sobre la superficie, un parámetro analizado (instantáneo) y no acumulado '
          : 'The variable does not come from an equation the case solves: it is an output of a reanalysis, which assimilates observations into a forecast model. Its definition, as ERA5 documents it, is the air temperature at 2 m above the surface, an analysed (instantaneous) parameter and not an accumulation '}
        <Cite id="ecmwfera5" /> <Cite id="hersbach2020" />.
        {lang === 'es'
          ? ' Lo que sí se define con una fórmula es el peso de cada celda. WeatherBench 2 pondera por el área de la celda, a partir de sus límites de latitud:'
          : ' What is defined by a formula is the weight of each cell. WeatherBench 2 weights by cell area, from its latitude bounds:'}{' '}
        <Cite id="rasp2024" />
      </p>
      <Equation
        tex="w(i)=\frac{\sin\theta_i^{u}-\sin\theta_i^{l}}{\frac{1}{I}\sum_{i'=1}^{I}\bigl(\sin\theta_{i'}^{u}-\sin\theta_{i'}^{l}\bigr)}"
        caption={lang === 'es' ? 'Peso de latitud de WeatherBench 2 (Rasp et al. 2024, ecuación 1): i indexa las latitudes, I es su número, y theta^u y theta^l son los límites superior e inferior de latitud de la celda i; la fórmula es el área de la franja de la esfera, normalizada para que el peso medio sea uno.' : 'Latitude weight of WeatherBench 2 (Rasp et al. 2024, equation 1): i indexes the latitudes, I is their number, and theta^u and theta^l are the upper and lower latitude bounds of cell i; the formula is the area of the strip of the sphere, normalized so that the mean weight is one.'}
      />
      <p>
        {lang === 'es'
          ? `Para una franja angosta, ese peso es proporcional al coseno de la latitud, y es el peso que declara el manifiesto de este caso. Lo que el caso mantiene del campo recuperado v es la cota puntual y la media ponderada por área de cada región R. Las cotas son ${bounds(m, lang)}.`
          : `For a narrow strip, that weight is proportional to the cosine of the latitude, and it is the weight the manifest of this case declares. What the case keeps of the recovered field v is the pointwise bound and the area-weighted mean of each region R. The bounds are ${bounds(m, lang)}.`}
      </p>
      <Equation
        tex="\bar T_R(v)=\sum_{i\in R} w_i\,v_i, \qquad w_i\propto\cos\varphi_i, \qquad \bigl|\bar T_R(v)-\bar T_R(T)\bigr|\le\tau, \qquad \max_i|v_i-T_i|\le\varepsilon"
        caption={lang === 'es' ? 'T es la temperatura original a 2 m, v la recuperada, phi_i la latitud de la celda i, w_i su peso, tau la tolerancia de la región R y eps la cota puntual; la suma ponderada es una media regional salvo un factor constante.' : 'T is the original 2 m temperature, v the recovered one, phi_i the latitude of cell i, w_i its weight, tau the tolerance of region R and eps the pointwise bound; the weighted sum is a regional mean up to a constant factor.'}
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
          ? 'La partición es temporal: 1979 a 2015 para entrenamiento, 2016 y 2017 para validación y 2018 a 2022 para prueba, de modo que ningún año de prueba aparece antes de un año de entrenamiento y que el campo de prueba es siempre posterior. La temperatura tiene estacionalidad, y una partición al azar filtraría años vecinos entre los lados.'
          : 'The split is temporal: 1979 to 2015 for training, 2016 and 2017 for validation and 2018 to 2022 for test, so no test year comes before a training year and the test field is always later. Temperature has a seasonal cycle, and a random split would leak neighbouring times between the sides.'}
      </p>
      <LicenceParagraph
        m={m}
        lang={lang}
        extra={{ en: <>The Copernicus licence allows reproduction, distribution and adaptation with the attribution notice above and its disclaimer <Cite id="copernicus" />, which is why the bundle is published with that notice.</>, es: <>La licencia de Copernicus permite reproducir, distribuir y adaptar con el aviso de atribución de arriba y su descargo <Cite id="copernicus" />, y por eso se publica el paquete con ese aviso.</> }}
      />
      <p>
        {lang === 'es'
          ? 'Lo que el caso no prueba: otras variables del reanálisis ni niveles de presión; resoluciones más finas que 64 por 32; la región de los polos, que esta malla no tiene; ni una magnitud física integrada sobre la esfera, porque los pesos son relativos; ni pronóstico alguno. Los modelos de WeatherBench 2 se evalúan sobre una malla de 1,5 grados y el caso usa otra, más gruesa.'
          : 'What the case does not test: other variables of the reanalysis or pressure levels; resolutions finer than 64 by 32; the polar regions, which this grid does not have; a physical quantity integrated over the sphere, because the weights are relative; nor any forecast. The models of WeatherBench 2 are evaluated on a 1.5 degree grid and the case uses another, coarser one.'}
      </p>
    </>
  ),
};

const variants = variantsSection({
  en: (
    <p>
      The temperature field is smooth at large scales and carries fine structure along coasts, mountains and the edge of sea ice. The bounds are fractions of the whole range of the temperature, from its coldest to its hottest value, so each tenfold step in the bound divides the allowed error in kelvin by ten, as the eps column shows. The area-weighted means are the strict part: they sum errors over many cells, and the tolerance of a region falls in step with the bound.
    </p>
  ),
  es: (
    <p>
      El campo de temperatura es suave en las escalas grandes y trae estructura fina a lo largo de costas, montañas y el borde del hielo marino. Las cotas son fracciones del rango completo de la temperatura, de su valor más frío al más cálido, de modo que cada paso de diez en la cota divide por diez el error permitido en kelvin, como muestra la columna de eps. Las medias ponderadas por área son la parte estricta: suman errores de muchas celdas, y la tolerancia de una región baja a la par de la cota.
    </p>
  ),
});

const reading = readingSection(
  {
    en: 'Look first at the field view on the land-sea contrast and the mountain ranges, where the temperature changes fastest, and then at the error colour map to see whether the errors gather there. Because the grid has no poles, the first and last rows are near 90 degrees but not at them.',
    es: 'Mire primero la vista del campo en el contraste entre tierra y mar y en las cordilleras, donde la temperatura cambia más rápido, y luego el mapa de color del error para ver si los errores se juntan allí. Como la malla no tiene polos, la primera y la última fila están cerca de los 90 grados, pero no en ellos.',
  },
  ['hersbach2020', 'rasp2024', 'weatherbench2', 'ecmwfera5', 'copernicus'],
);

export const era5: CaseWriteup = { caseId: 'era5', sections: [problem, variables, formalization, scope, variants, reading] };
