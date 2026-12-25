// The architecture modal (ADR-0058): five tabs, each an inline SVG (imported with ?raw, so it reads the page's
// theme tokens) that carries both languages, and a body in both languages. The shell validates this on mount: at
// least five tabs, inline SVG only, only defined tokens, no hex colours, both languages.
import type { ArchitectureConfig } from '@fasl-work/caos-app-shell';
import app from './01-the-app.svg?raw';
import lanes from './02-lanes.svg?raw';
import flow from './03-web-flow.svg?raw';
import science from './04-the-science.svg?raw';
import contracts from './05-data-contracts.svg?raw';

export const architecture: ArchitectureConfig = {
  tabs: [
    {
      id: 'app',
      en: 'The app',
      es: 'La app',
      svg: app,
      body_en:
        'One site with a workbench and five documentation pages. The workbench lets the reader choose a case, a bound and a method and see the recovery; the Introduction, Methodology, Implementation, Experiments and Benchmark pages explain and report. Every number a page shows is read at render time from a committed artifact, and a page whose artifact is missing says so instead of showing a blank.',
      body_es:
        'Un sitio con un banco de trabajo y cinco páginas de documentación. El banco de trabajo permite elegir un caso, una cota y un método y ver la recuperación; las páginas Introducción, Metodología, Implementación, Experimentos y Benchmark explican e informan. Cada número que muestra una página se lee al renderizar desde un artefacto versionado, y una página cuyo artefacto falta lo dice en lugar de mostrar un espacio en blanco.',
    },
    {
      id: 'lanes',
      en: 'Lanes',
      es: 'Carriles',
      svg: lanes,
      body_en:
        'Offline, the pipeline bakes every case on a workstation, measures every method and checks each result against its expected range. Replay reads the committed artifacts by version from a static site with no server. Live, a TypeScript port of the offset decode recovers a field in the browser, and a parity test requires it to reproduce the reference exactly. A view says which lane its numbers come from.',
      body_es:
        'Fuera de línea, el pipeline compila cada caso en una estación de trabajo, mide cada método y verifica cada resultado contra su rango esperado. La reproducción lee los artefactos versionados por versión desde un sitio estático sin servidor. En vivo, un port en TypeScript de la decodificación por desplazamientos recupera un campo en el navegador, y una prueba de paridad exige que reproduzca exactamente la referencia. Una vista dice de qué carril vienen sus números.',
    },
    {
      id: 'flow',
      en: 'Web flow',
      es: 'Flujo web',
      svg: flow,
      body_en:
        'The case index names the cases the site offers; a case loads its manifest, which states its domain, source, licence and what it publishes; a case that publishes fields has a bundle, the values the recovery starts from. The recovery adds one offset per region at the tolerance the reader chooses and checks the bound and the integrals of its own result, against a reference fixture that the port must match.',
      body_es:
        'El índice de casos nombra los casos que ofrece el sitio; un caso carga su manifiesto, que declara su dominio, fuente, licencia y qué publica; un caso que publica campos tiene un paquete, los valores desde los que parte la recuperación. La recuperación, a la tolerancia que elige el lector, suma un desplazamiento por región y verifica la cota y las integrales de su propio resultado, contra un fixture de referencia que el port debe igualar.',
    },
    {
      id: 'science',
      en: 'The science',
      es: 'La ciencia',
      svg: science,
      body_en:
        'Values are predicted from decoded neighbours and quantized into bins of twice the bound, so the pointwise bound holds by construction. The tessellation prunes patches by the total coded bits under the bound, and the certified recovery moves the quantizer grid of each region by one offset that keeps its integral, so the bound and the integrals hold together. For a base without that grid the values are projected instead, and a mean-anchored base can let region means lead the stream. The Methodology page gives each definition with its source.',
      body_es:
        'Los valores se predicen desde vecinos decodificados y se cuantizan en intervalos del doble de la cota, de modo que la cota puntual se cumple por construcción. La teselación poda parches por los bits totales codificados bajo la cota, y la recuperación certificada mueve la grilla de cuantización de cada región con un desplazamiento que conserva su integral, de modo que la cota y las integrales se cumplen juntas. Para una base sin esa grilla, en cambio, los valores se proyectan, y una base anclada en la media puede dejar que las medias de región abran el flujo. La página Metodología da cada definición con su fuente.',
    },
    {
      id: 'contracts',
      en: 'Data contracts',
      es: 'Contratos de datos',
      svg: contracts,
      body_en:
        'Every boundary has a versioned contract with a schema, an example and a test on each side: the source and split manifests, the field record, the description, the result record, the method matrix, the case manifests and bundles, and the readiness document that reports the state of every contract. The producer and the consumer validate against the same schema, and the site types are generated from it.',
      body_es:
        'Cada frontera tiene un contrato versionado con un esquema, un ejemplo y una prueba en cada lado: los manifiestos de fuente y partición, el registro de campo, la descripción, el registro de resultado, la matriz de métodos, los manifiestos y paquetes de casos, y el documento de disponibilidad que informa el estado de cada contrato. El productor y el consumidor validan contra el mismo esquema, y los tipos del sitio se generan desde él.',
    },
  ],
};
