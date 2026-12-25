// CONTRACT 2 mirror (the web side of the committed documents) and the readiness document. The types are GENERATED:
// contract.gen.ts comes from docs/contracts/api.openapi.json, whose components are the schema files of
// docs/contracts/schemas/ (ADR-0080 decision 2; `npm run contracts:types`, checked by `npm run build`). The names below
// are aliases of the generated types, never hand-written interfaces. The descriptors below describe the same keys at run
// time, and `satisfies` ties each descriptor to its generated type (a key added to or removed from a schema and not here
// fails `tsc`). contract.test.ts reads the committed artifacts and the provider tree against the descriptors in both
// directions, types included, so the pipeline cannot ship a shape the web does not read, and the web cannot read a key
// the pipeline does not write (T11). Consumed: case-index 3.0.0, case-manifest 5.2.0, case-bundle 2.2.0,
// recovery-fixture 2.0.0, method-matrix 4.2.0, tolerance-sweep 1.0.0, readiness 2.0.0.
import type { components } from './contract.gen';

type Schemas = components['schemas'];

/** Every reader-facing string is bilingual at the source. */
export type Text = Schemas['text'];

export type CaseManifest = Schemas['CaseManifest'];
export type CaseIndex = Schemas['CaseIndex'];
export type CaseIndexEntry = CaseIndex['cases'][number];
export type CaseBundle = Schemas['CaseBundle'];
export type RecoveryFixture = Schemas['RecoveryFixture'];
export type MethodMatrix = Schemas['MethodMatrix'];
export type ToleranceSweep = Schemas['ToleranceSweep'];
export type TolerancePoint = ToleranceSweep['points'][number];
export type MatrixCell = MethodMatrix['cells'][number];
export type MatrixMethod = MethodMatrix['methods'][number];
export type Readiness = Schemas['Readiness'];
export type ReadinessEntry = Readiness['contracts'][number];
export type ArrayDecl = CaseBundle['arrays'][number];
export type GateVerdict = CaseManifest['artifacts'][number]['gate'];
export type BoundDecl = CaseManifest['bounds'][number];
export type DomainKind = Schemas['kind'];

/** The declared state of a catalog row (docs/contracts/catalog.md, Missing-data states). */
export type ContractState = ReadinessEntry['state'];

/** What served a catalog row in this build; null when nothing did. */
export type Provenance = NonNullable<ReadinessEntry['provenance']>;

/** The 503 body (state missing, with the reason) and the 404 body of the API (catalog row api). */
export type UnavailableBody = Schemas['UnavailableBody'];
export type NotFoundBody = Schemas['NotFoundBody'];

export const SCHEMAS = {
  index: 'tesela.index/v1',
  manifest: 'tesela.manifest/v1',
  bundle: 'tesela.bundle/v1',
  recovery: 'tesela.recovery/v1',
  matrix: 'tesela.matrix/v1',
  readiness: 'tesela.readiness/v1',
  tolerance: 'tesela.tolerance/v1',
} as const satisfies {
  index: CaseIndex['schema'];
  manifest: CaseManifest['schema'];
  bundle: CaseBundle['schema'];
  recovery: RecoveryFixture['schema'];
  matrix: MethodMatrix['schema'];
  readiness: Readiness['schema'];
  tolerance: ToleranceSweep['schema'];
};

/** A run-time description of a value: a primitive, a bilingual text, an array of a kind, an object, a map, a kind that may
 * also be null, a key that may be absent, one of a list of strings, or a fixed-length list. */
export type Kind =
  | 'string'
  | 'number'
  | 'integer'
  | 'boolean'
  | 'text'
  | { array: Kind }
  | { object: Record<string, Kind> }
  | { map: Kind }
  | { nullable: Kind }
  | { optional: Kind }
  | { enum: readonly string[] }
  | { tuple: Kind[] };

const KINDS = ['grid', 'latlon', 'mesh2d', 'pointcloud'] as const;
const interval = { nullable: { object: { median: 'number', ci_low: 'number', ci_high: 'number' } } } as const;

export const INDEX = {
  schema: 'string',
  engine_version: 'string',
  teselado_version: 'string',
  n_cases: 'integer',
  default_case: 'string',
  cases: {
    array: {
      object: {
        case_id: 'string',
        title: 'text',
        category: 'text',
        manifest_path: 'string',
        domain_kind: { enum: KINDS },
        n_bounds: 'integer',
      } satisfies Record<keyof CaseIndexEntry, Kind>,
    },
  },
  files: { array: 'string' },
} satisfies Record<keyof CaseIndex, Kind>;

const GATE = {
  object: {
    lane: { enum: ['live', 'precompute'] },
    pure_python: 'boolean',
    wheels: { array: 'string' },
    trace_bytes: 'integer',
    run_ms_budget: 'number',
    trace_bytes_budget: 'integer',
    reasons: { array: 'string' },
  },
} as const;

export const MANIFEST = {
  schema: 'string',
  case_id: 'string',
  title: 'text',
  category: 'text',
  real_or_synthetic: { enum: ['real', 'synthetic'] },
  source: {
    object: {
      dataset_id: 'string',
      title: 'text',
      licence_id: 'string',
      licence_url: { nullable: 'string' },
      attribution: 'string',
      share_alike: 'boolean',
      citation: 'string',
      doi: { nullable: 'string' },
      url: 'string',
    } satisfies Record<keyof CaseManifest['source'], Kind>,
  },
  domain: {
    object: {
      kind: { enum: KINDS },
      shape: { nullable: { array: 'integer' } },
      n_values: 'integer',
      sha256: 'string',
      weights: { enum: ['cell-volume', 'cos-latitude', 'lumped-area', 'given'] },
      per_sample: 'boolean',
    } satisfies Record<keyof CaseManifest['domain'], Kind>,
  },
  variable: { object: { name: 'string', unit: 'string', range: { tuple: ['number', 'number'] } } satisfies Record<keyof CaseManifest['variable'], Kind> },
  split: {
    object: {
      policy: { enum: ['official', 'contiguous', 'interleaved', 'spatial', 'seeded-random', 'temporal'] },
      train: 'integer',
      val: 'integer',
      test: 'integer',
      evaluate: 'integer',
    } satisfies Record<keyof CaseManifest['split'], Kind>,
  },
  bounds: { array: { object: { tag: 'string', bound_rel: 'number', eps: 'number', tau: 'number' } satisfies Record<keyof BoundDecl, Kind> } },
  default_bound: 'string',
  engine: { object: { package: { enum: ['teselado'] }, version: 'string', pipeline: 'string' } satisfies Record<keyof CaseManifest['engine'], Kind> },
  seed: 'integer',
  artifacts: {
    array: {
      object: {
        path: 'string',
        bytes: 'integer',
        format: { enum: ['json', 'binary'] },
        schema: { enum: ['tesela.bundle/v1', 'tesela.recovery/v1', 'binary'] },
        bound: 'string',
        lane: { enum: ['live', 'precompute'] },
        gate: GATE,
      } satisfies Record<keyof CaseManifest['artifacts'][number], Kind>,
    },
  },
  metrics: { map: 'number' },
  models: { map: { enum: ['real', 'baseline'] } },
  expect: { map: { tuple: ['number', 'number'] } },
  publish: { optional: { object: { mode: { enum: ['bundle', 'metrics'] }, reason: { optional: 'text' } } } },
} satisfies Record<keyof CaseManifest, Kind>;

const ARRAY_DECL = {
  object: {
    name: 'string',
    dtype: { enum: ['float64', 'float32', 'int32', 'uint32', 'uint16', 'uint8'] },
    shape: { array: 'integer' },
    offset: 'integer',
    bytes: 'integer',
    scale: { nullable: 'number' },
    origin: { nullable: 'number' },
  } satisfies Record<keyof ArrayDecl, Kind>,
} as const;
const BINARY = { object: { path: 'string', bytes: 'integer', sha256: 'string' } } as const;

export const BUNDLE = {
  schema: 'string',
  case_id: 'string',
  sample_id: 'string',
  bound: { object: { tag: 'string', bound_rel: 'number', eps: 'number', eps_q: 'number', tau: 'number', delta: 'number' } satisfies Record<keyof CaseBundle['bound'], Kind> },
  domain: { object: { kind: { enum: KINDS }, shape: { nullable: { array: 'integer' } }, n_values: 'integer', sha256: 'string' } },
  variable: { object: { name: 'string', unit: 'string', min: 'number', max: 'number' } satisfies Record<keyof CaseBundle['variable'], Kind> },
  binary: BINARY,
  arrays: { array: ARRAY_DECL },
  tessellation: {
    object: {
      kind: { enum: ['uniform', 'quadtree', 'octree', 'kdtree'] },
      n_leaves: 'integer',
      leaves: 'string',
      guard: {
        optional: {
          object: {
            kept: { enum: ['pruned', 'fixed'] },
            patch: { nullable: 'integer' },
            candidates: {
              nullable: {
                array: {
                  object: {
                    tree: { enum: ['pruned', 'fixed'] },
                    patch: { nullable: 'integer' },
                    payload_bits: 'integer',
                    priced_on: { optional: { enum: ['codes', 'differences'] } },
                  },
                },
              },
            },
          } satisfies Record<keyof NonNullable<CaseBundle['tessellation']['guard']>, Kind>,
        },
      },
    } satisfies Record<keyof CaseBundle['tessellation'], Kind>,
  },
  prefixes: { array: { object: { level: 'integer', bits: 'number', bound: 'number', array: 'string' } satisfies Record<keyof CaseBundle['prefixes'][number], Kind> } },
  methods: {
    array: {
      object: {
        method_id: 'string',
        payload_bits: 'number',
        bpv: 'number',
        max_err_over_eps: 'number',
        error_array: { nullable: 'string' },
      } satisfies Record<keyof CaseBundle['methods'][number], Kind>,
    },
  },
  description: {
    object: {
      codec_id: 'string',
      payload_bits: 'number',
      streams: { array: { object: { name: 'string', role: 'string', bits: 'number' } } },
    } satisfies Record<keyof CaseBundle['description'], Kind>,
  },
  classes: {
    optional: {
      object: {
        n_classes: 'integer',
        differences: 'boolean',
        n_leaves: 'integer',
        map_bits: 'integer',
        symbol_bits: 'integer',
        bits: { array: 'number' },
      } satisfies Record<keyof NonNullable<CaseBundle['classes']>, Kind>,
    },
  },
} satisfies Record<keyof CaseBundle, Kind>;

export const RECOVERY = {
  schema: 'string',
  mechanism: { enum: ['offset', 'projection'] },
  case_id: 'string',
  sample_id: 'string',
  bound: { object: { tag: 'string', eps: 'number', eps_q: 'number', delta: 'number', tau: 'number' } satisfies Record<keyof RecoveryFixture['bound'], Kind> },
  n_values: 'integer',
  n_regions: 'integer',
  functionals: 'integer',
  step: { optional: 'number' },
  offset_count: { optional: 'integer' },
  solver: { optional: { object: { method: { enum: ['closed-form', 'bisection', 'semismooth-newton'] }, tol: 'number', max_iter: 'integer' } satisfies Record<keyof NonNullable<RecoveryFixture['solver']>, Kind> } },
  binary: BINARY,
  arrays: { array: ARRAY_DECL },
  expected: { object: { max_err_over_eps: 'number', integral_err_over_tau: 'number', iterations: { optional: 'integer' } } satisfies Record<keyof RecoveryFixture['expected'], Kind> },
  tolerance: 'number',
} satisfies Record<keyof RecoveryFixture, Kind>;

export const MATRIX = {
  schema: 'string',
  engine_version: 'string',
  teselado_version: 'string',
  bounds: { array: { object: { tag: 'string', bound_rel: 'number' } } },
  methods: {
    array: {
      object: {
        method_id: 'string',
        name: 'text',
        family: { enum: ['lossless', 'predictive', 'transform', 'patch', 'learned', 'constraint', 'certified', 'tessellation'] },
        domains: { array: { enum: KINDS } },
        conservation: 'boolean',
        model_bytes: { nullable: 'number' },
        reference: { object: { text: 'string', doi: { nullable: 'string' }, url: { nullable: 'string' } } },
      } satisfies Record<keyof MatrixMethod, Kind>,
    },
  },
  cases: {
    array: {
      object: { case_id: 'string', title: 'text', domain_kind: { enum: KINDS }, n_evaluate: 'integer', publish: { enum: ['fields', 'metrics-only'] } } satisfies Record<keyof MethodMatrix['cases'][number], Kind>,
    },
  },
  cells: {
    array: {
      object: {
        case_id: 'string',
        method_id: 'string',
        bound: 'string',
        status: { enum: ['measured', 'not-applicable', 'failed', 'not-measured'] },
        reason: { nullable: 'text' },
        n: 'integer',
        n_runs: 'integer',
        bpv: interval,
        max_err_over_eps: { nullable: 'number' },
        rel_l2: interval,
        rel_l2_weighted: interval,
        spectrum_kept: interval,
        residual_classes: {
          optional: {
            object: { share_with_classes: 'number', differences_share: 'number', n_classes: { object: { min: 'integer', max: 'integer' } }, n_leaves: 'number', map_share: 'number' },
          },
        },
        cuda_difference: { optional: { nullable: 'number' } },
        symbols_share: { optional: 'number' },
        header_bytes: { optional: 'number' },
        psnr: interval,
        integral_err_over_tau: { nullable: 'number' },
        bound_violations: { nullable: 'integer' },
        encode_ms: interval,
        decode_ms: interval,
        model: { optional: { nullable: { object: { key: 'string', weights_sha256: 'string', bytes: 'integer' } } } },
        units_violations: { optional: { object: { out_of_range: 'integer', constant: 'integer' } } },
        decoders: { optional: { object: { cpu: { nullable: 'number' }, cuda: { nullable: 'number' }, browser: { nullable: 'number' } } } },
        decoders_integral: { optional: { object: { cpu: { nullable: 'number' }, cuda: { nullable: 'number' }, browser: { nullable: 'number' } } } },
        prefixes: {
          optional: {
            array: {
              object: { level: 'integer', bits: 'number', max_err_over_eps: 'number', bound_over_eps: { nullable: 'number' }, violations: { nullable: 'integer' }, tightness: { nullable: 'number' } },
            },
          },
        },
        learned_stats: { optional: { nullable: { object: { codebook_size: 'integer', codebook_usage: interval, perplexity: interval } } } },
        interval_reason: { optional: { nullable: 'text' } },
        conservation: {
          nullable: {
            object: {
              mechanism: { enum: ['offset', 'projection'] },
              offset_count: { nullable: { object: { min: 'integer', max: 'integer' } } },
              offset_share: { nullable: 'number' },
              distinct_offsets: { nullable: 'number' },
              conserving_share: { nullable: 'number' },
            },
          },
        },
      } satisfies Record<keyof MatrixCell, Kind>,
    },
  },
  comparisons: {
    array: {
      object: { case_id: 'string', bound: 'string', method_a: 'string', method_b: 'string', n: 'integer', n_runs: 'integer', median_ratio: 'number', max_ratio: { optional: { nullable: 'number' } }, wilcoxon_p: { nullable: 'number' }, reason: { optional: { nullable: 'text' } } } satisfies Record<keyof MethodMatrix['comparisons'][number], Kind>,
    },
  },
  ablation: {
    optional: {
      array: {
        object: {
          case_id: 'string',
          bound: 'string',
          group: { enum: ['tessellation', 'set-field', 'certified', 'projection', 'residual'] },
          rows: {
            array: {
              object: { method_id: 'string', n: 'integer', n_runs: 'integer', bits: interval, refine_share: { nullable: 'number' } },
            },
          },
        },
      },
    },
  },
  criteria: {
    array: {
      object: { id: 'string', method_id: 'string', statement: 'text', measured: 'text', met: 'boolean' } satisfies Record<keyof MethodMatrix['criteria'][number], Kind>,
    },
  },
} satisfies Record<keyof MethodMatrix, Kind>;

export const TOLERANCE = {
  schema: 'string',
  engine_version: 'string',
  teselado_version: 'string',
  bound: 'string',
  bound_rel: 'number',
  shares: { array: 'number' },
  methods: { array: 'string' },
  reference: 'string',
  cases: { array: 'string' },
  points: {
    array: {
      object: {
        case_id: 'string',
        share: { nullable: 'number' },
        method_id: 'string',
        n: 'integer',
        n_runs: 'integer',
        status: { enum: ['measured', 'not-measured'] },
        reason: { nullable: 'text' },
        bpv: interval,
        ratio_vs_lorenzo: { nullable: 'number' },
        max_err_over_eps: { nullable: 'number' },
        integral_err_over_tau: { nullable: 'number' },
        offset_count: { nullable: { object: { min: 'integer', max: 'integer' } } },
      } satisfies Record<keyof TolerancePoint, Kind>,
    },
  },
} satisfies Record<keyof ToleranceSweep, Kind>;

/** The 503 body of the API: the state and the bilingual reason. */
export const UNAVAILABLE = { detail: { object: { state: 'string', reason: 'text' } } } satisfies Record<keyof UnavailableBody, Kind>;

export const READINESS = {
  schema: 'string',
  product_version: 'string',
  catalog_sha256: 'string',
  contracts: {
    array: {
      object: {
        id: 'string',
        version: 'string',
        status: { enum: ['real', 'active'] },
        provenance: { nullable: { enum: ['real', 'stub', 'simulator', 'fixture', 'baseline'] } },
        state: { enum: ['available', 'partial', 'stale', 'provider', 'training', 'missing'] },
        reason: { nullable: 'text' },
        missing: { array: 'string' },
      } satisfies Record<keyof ReadinessEntry, Kind>,
    },
  },
} satisfies Record<keyof Readiness, Kind>;

/** What the schema cannot state of the class map: the `classes` block and the array `residual.class` come together, the array
 * covers every value, its indices are below n_classes and the symbol counts are one per class. */
export function classErrors(bundle: CaseBundle, bin: Uint8Array): string[] {
  const array = bundle.arrays.find((a) => a.name === 'residual.class');
  const classes = bundle.classes;
  if (!classes) return array ? ['residual.class without classes'] : [];
  if (!array) return ['classes without residual.class'];
  const errors: string[] = [];
  const values = array.shape.reduce((a, b) => a * b, 1);
  if (values !== bundle.domain.n_values) errors.push(`residual.class: ${values} values for ${bundle.domain.n_values}`);
  const top = bin.subarray(array.offset, array.offset + array.bytes).reduce((a, b) => Math.max(a, b), 0);
  if (top >= classes.n_classes) errors.push(`residual.class: class ${top} of ${classes.n_classes}`);
  if (classes.bits.length !== classes.n_classes) errors.push(`classes: ${classes.bits.length} symbol counts for ${classes.n_classes} classes`);
  return errors;
}

const isOptional = (k: Kind): boolean => typeof k === 'object' && 'optional' in k;

/** Every way `value` departs from `kind`, with its path; empty when it conforms. Booleans are not numbers. */
export function conform(value: unknown, kind: Kind, path = '$'): string[] {
  if (kind === 'string') return typeof value === 'string' ? [] : [`${path}: expected a string`];
  if (kind === 'number') return typeof value === 'number' && Number.isFinite(value) ? [] : [`${path}: expected a finite number`];
  if (kind === 'integer') return Number.isInteger(value) ? [] : [`${path}: expected an integer`];
  if (kind === 'boolean') return typeof value === 'boolean' ? [] : [`${path}: expected a boolean`];
  if (kind === 'text') return conform(value, { object: { en: 'string', es: 'string' } }, path);
  if ('nullable' in kind) return value === null ? [] : conform(value, kind.nullable, path);
  if ('optional' in kind) return value === undefined ? [] : conform(value, kind.optional, path);
  if ('enum' in kind) return typeof value === 'string' && kind.enum.includes(value) ? [] : [`${path}: expected one of ${kind.enum.join(', ')}`];
  if ('tuple' in kind) {
    if (!Array.isArray(value) || value.length !== kind.tuple.length) return [`${path}: expected a list of ${kind.tuple.length}`];
    return value.flatMap((v, i) => conform(v, kind.tuple[i], `${path}[${i}]`));
  }
  if ('array' in kind) {
    if (!Array.isArray(value)) return [`${path}: expected an array`];
    return value.flatMap((v, i) => conform(v, kind.array, `${path}[${i}]`));
  }
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return [`${path}: expected an object`];
  const obj = value as Record<string, unknown>;
  if ('map' in kind) return Object.entries(obj).flatMap(([k, v]) => conform(v, kind.map, `${path}.${k}`));
  const want = Object.keys(kind.object);
  const out = [
    ...want.filter((k) => !(k in obj) && !isOptional(kind.object[k])).map((k) => `${path}.${k}: declared by the web, not written by the pipeline`),
    ...Object.keys(obj).filter((k) => !want.includes(k)).map((k) => `${path}.${k}: written by the pipeline, not declared by the web`),
  ];
  for (const k of want) if (k in obj) out.push(...conform(obj[k], kind.object[k], `${path}.${k}`));
  return out;
}
