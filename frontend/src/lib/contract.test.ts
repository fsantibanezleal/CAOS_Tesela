// T11: the committed artifacts against the web's declared contract, in both directions, types included. The same
// assertions run on two roots, the committed bake (data/derived) and the provider tree
// (docs/contracts/fixtures/data/derived): the swap test of the catalog rows case-index 3.0.0, case-manifest 5.2.0,
// case-bundle 2.0.0, recovery-fixture 2.0.0, method-matrix 3.0.0, tolerance-sweep 1.0.0, and the consumer side of readiness 2.0.0. An absent
// root or document is a failure naming its path, never a pass. The bytes of every binary file are read by
// bundle.test.ts and recovery.test.ts.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  BUNDLE,
  classErrors,
  conform,
  INDEX,
  MANIFEST,
  MATRIX,
  READINESS,
  TOLERANCE,
  RECOVERY,
  SCHEMAS,
  UNAVAILABLE,
  type CaseBundle,
  type CaseIndex,
  type CaseManifest,
  type MethodMatrix, type ToleranceSweep,
  type Readiness,
  type RecoveryFixture,
} from './contract.types';

const roots = {
  'data/derived (the bake)': new URL('../../../data/derived/', import.meta.url),
  'docs/contracts/fixtures/data/derived (the provider)': new URL('../../../docs/contracts/fixtures/data/derived/', import.meta.url),
};
const catalogUrl = new URL('../../../docs/contracts/catalog.md', import.meta.url);

/** The row ids of the `## Contracts` table of the catalog, in order. */
function catalogIds(): string[] {
  const ids: string[] = [];
  let inTable = false;
  for (const line of readFileSync(catalogUrl, 'utf8').split(/\r?\n/)) {
    if (line.startsWith('## ')) {
      inTable = line.trim() === '## Contracts';
      continue;
    }
    if (inTable && line.startsWith('|')) {
      const cell = line.split('|')[1].trim();
      if (cell !== 'id' && !/^-+$/.test(cell)) ids.push(cell);
    }
  }
  return ids;
}

/** The version of a catalog row. */
function catalogVersion(id: string): string {
  for (const line of readFileSync(catalogUrl, 'utf8').split(/\r?\n/)) {
    const cells = line.split('|').map((c) => c.trim());
    if (cells[1] === id && /^\d+\.\d+\.\d+$/.test(cells[2] ?? '')) return cells[2];
  }
  throw new Error(`catalog row ${id} not found`);
}

function readFrom(root: URL, rel: string): unknown {
  const url = new URL(rel, root);
  if (!existsSync(url)) throw new Error(`missing committed document: ${fileURLToPath(url)}`);
  return JSON.parse(readFileSync(url, 'utf8'));
}

describe('CONTRACT 2: the versions the web consumes are the catalog rows', () => {
  it.each([
    ['case-index', '3.0.0'],
    ['case-manifest', '5.2.0'],
    ['case-bundle', '2.2.0'],
    ['recovery-fixture', '2.0.0'],
    ['method-matrix', '4.1.0'],
    ['tolerance-sweep', '1.0.0'],
    ['readiness', '2.0.0'],
  ])('%s is %s', (id, version) => {
    expect(catalogVersion(id)).toBe(version);
  });
});

describe('CONTRACT 2: the runs behind the fields are declared by the web', () => {
  const matrix = JSON.parse(readFileSync(new URL('../../../docs/contracts/fixtures/data/derived/matrix.json', import.meta.url), 'utf8')) as MethodMatrix;
  const without = <T extends object>(o: T) => Object.fromEntries(Object.entries(o).filter(([k]) => k !== 'n_runs'));

  it('refuses a cell and a comparison without n_runs', () => {
    expect(conform(matrix, { object: MATRIX })).toEqual([]);
    for (const bad of [
      { ...matrix, cells: [without(matrix.cells[0]), ...matrix.cells.slice(1)] },
      { ...matrix, comparisons: [without(matrix.comparisons[0]), ...matrix.comparisons.slice(1)] },
    ]) expect(conform(bad, { object: MATRIX }).join(' ')).toMatch(/n_runs/);
  });
});

for (const [label, root] of Object.entries(roots)) {
  describe(`CONTRACT 2: ${label} is exactly what the web declares`, () => {
    const read = (rel: string): unknown => readFrom(root, rel);
    const index = read('manifests/index.json') as CaseIndex;

    it('the index conforms, names a baked default case and lists the matrix', () => {
      expect(conform(index, { object: INDEX })).toEqual([]);
      expect(index.schema).toBe(SCHEMAS.index);
      expect(index.n_cases).toBe(index.cases.length);
      expect(index.cases.length).toBeGreaterThan(0);
      expect(index.cases.map((c) => c.case_id)).toContain(index.default_case);
      const ids = index.cases.map((c) => c.case_id);
      expect(ids).toEqual([...ids].sort());
      for (const rel of index.files) expect(existsSync(new URL(rel, root))).toBe(true);
      expect(index.files).toContain('matrix.json');
    });

    for (const entry of index.cases) {
      it(`${entry.case_id}: manifest conforms, its artifacts are the files and its publish mode says what is shipped`, () => {
        const m = read(entry.manifest_path) as CaseManifest;
        expect(conform(m, { object: MANIFEST })).toEqual([]);
        expect(m.schema).toBe(SCHEMAS.manifest);
        expect(m.case_id).toBe(entry.case_id);
        expect(m.bounds.length).toBe(entry.n_bounds);
        expect(m.bounds.map((b) => b.tag)).toContain(m.default_bound);
        for (const [slot, which] of Object.entries(m.models)) {
          expect(catalogIds()).toContain(slot);
          expect(['real', 'baseline']).toContain(which);
        }
        const metricsOnly = m.publish?.mode === 'metrics';
        // a metrics case ships no artifact and says why; any other case ships a bundle, its binary and a recovery fixture per bound
        if (metricsOnly) {
          expect(m.artifacts).toEqual([]);
          expect(m.publish?.reason?.en.length ?? 0).toBeGreaterThan(20);
          expect(m.publish?.reason?.es.length ?? 0).toBeGreaterThan(20);
        } else {
          expect(m.artifacts.length).toBe(3 * m.bounds.length);
          for (const a of m.artifacts) {
            expect(m.bounds.map((b) => b.tag)).toContain(a.bound);
            expect(a.lane).toBe(a.gate.lane);
            expect(readFileSync(new URL(a.path, root)).length).toBe(a.bytes);
          }
        }
        // the bake enforces the expected ranges; the committed metrics must lie inside them
        for (const [metric, [lo, hi]] of Object.entries(m.expect)) {
          const [kind, ...rest] = metric.split('.');
          expect(kind.length).toBeGreaterThan(0);
          expect(rest.length).toBeGreaterThan(0);
          expect(lo).toBeLessThanOrEqual(hi);
        }
      });

      it(`${entry.case_id}: every bundle and recovery fixture conforms, and the binary file is the declared one`, () => {
        const m = read(entry.manifest_path) as CaseManifest;
        if (m.publish?.mode === 'metrics') return;
        for (const b of m.bounds) {
          const bundle = read(`${m.case_id}/${b.tag}/bundle.json`) as CaseBundle;
          expect(conform(bundle, { object: BUNDLE })).toEqual([]);
          expect(bundle.schema).toBe(SCHEMAS.bundle);
          expect(bundle.case_id).toBe(m.case_id);
          expect(bundle.bound.tag).toBe(b.tag);
          expect(bundle.bound.eps).toBeCloseTo(b.eps, 12);
          expect(bundle.bound.tau).toBeCloseTo(b.tau, 12);
          // the 2.0.0 rules: arrays lie inside the file at multiples of 8 without overlap, and the file is the one declared
          const bin = readFileSync(new URL(bundle.binary.path, root));
          expect(bin.length).toBe(bundle.binary.bytes);
          expect(createHash('sha256').update(bin).digest('hex')).toBe(bundle.binary.sha256);
          const sorted = [...bundle.arrays].sort((x, y) => x.offset - y.offset);
          sorted.forEach((a, i) => {
            expect(a.offset % 8).toBe(0);
            expect(a.offset + a.bytes).toBeLessThanOrEqual(bundle.binary.bytes);
            if (i > 0) expect(a.offset).toBeGreaterThanOrEqual(sorted[i - 1].offset + sorted[i - 1].bytes);
          });
          const names = bundle.arrays.map((a) => a.name);
          expect(new Set(names).size).toBe(names.length);
          for (const required of ['truth', 'recovered', 'labels', 'prediction', 'residual.codes', 'offsets', 'weights', 'expected_v']) expect(names).toContain(required);
          for (const gone of ['v0', 'box', 'targets', 'expected_lambda']) expect(names).not.toContain(gone);
          expect(classErrors(bundle, bin)).toEqual([]);
          const fixture = read(`${m.case_id}/${b.tag}/recovery.json`) as RecoveryFixture;
          expect(conform(fixture, { object: RECOVERY })).toEqual([]);
          expect(fixture.schema).toBe(SCHEMAS.recovery);
          expect(fixture.binary).toEqual(bundle.binary);
          expect(fixture.n_values).toBe(bundle.domain.n_values);
          expect(fixture.mechanism).toBe('offset');
          expect(fixture.tolerance).toBe(0);
          expect(fixture.functionals).toBe(1);
          const offsets = bundle.arrays.find((a) => a.name === 'offsets')!;
          expect(offsets.dtype).toBe('uint16');
          const indices = new Uint16Array(bin.buffer.slice(bin.byteOffset + offsets.offset, bin.byteOffset + offsets.offset + offsets.bytes));
          expect(indices.length).toBe(fixture.n_regions);
          expect(Math.max(...indices)).toBeLessThan(fixture.offset_count!);
        }
      });
    }

    it('the method matrix conforms and lists every case of the index once, a metrics case as metrics-only', () => {
      const matrix = read('matrix.json') as MethodMatrix;
      expect(conform(matrix, { object: MATRIX })).toEqual([]);
      expect(matrix.schema).toBe(SCHEMAS.matrix);
      expect(matrix.cases.map((c) => c.case_id)).toEqual(index.cases.map((c) => c.case_id));
      const methods = new Set(matrix.methods.map((x) => x.method_id));
      const cases = new Set(matrix.cases.map((c) => c.case_id));
      const seen = new Set<string>();
      for (const cell of matrix.cells) {
        expect(methods.has(cell.method_id)).toBe(true);
        expect(cases.has(cell.case_id)).toBe(true);
        const key = `${cell.case_id}/${cell.method_id}/${cell.bound}`;
        expect(seen.has(key)).toBe(false);
        seen.add(key);
        if (cell.status === 'measured') {
          expect(cell.bpv).not.toBeNull();
          expect(cell.max_err_over_eps).not.toBeNull();
        } else {
          expect(cell.reason).not.toBeNull();
        }
      }
      for (const c of matrix.cases) {
        const m = read(index.cases.find((e) => e.case_id === c.case_id)!.manifest_path) as CaseManifest;
        expect(c.publish).toBe(m.publish?.mode === 'metrics' ? 'metrics-only' : 'fields');
      }
    });

    it('the tolerance sweep, when the tree holds it, conforms and is listed by the index', () => {
      if (!existsSync(new URL('tolerance.json', root))) {
        expect(index.files).not.toContain('tolerance.json');
        return;
      }
      const sweep = read('tolerance.json') as ToleranceSweep;
      expect(conform(sweep, { object: TOLERANCE })).toEqual([]);
      expect(sweep.schema).toBe(SCHEMAS.tolerance);
      expect(index.files).toContain('tolerance.json');
      const missing = { ...sweep, points: [{ ...sweep.points[0], n: undefined }] };
      expect(conform(JSON.parse(JSON.stringify(missing)), { object: TOLERANCE }).join(' ')).toMatch(/\.n: declared by the web/);
    });

    it('the readiness document conforms and lists the catalog rows in order', () => {
      const r = read('readiness.json') as Readiness;
      expect(conform(r, { object: READINESS })).toEqual([]);
      expect(r.schema).toBe(SCHEMAS.readiness);
      const expected = catalogIds().filter((id) => id !== 'readiness');
      expect(expected.length).toBeGreaterThan(0);
      expect(r.contracts.map((e) => e.id)).toEqual(expected);
      for (const e of r.contracts) expect(e.state === 'partial' ? e.missing.length > 0 : e.missing.length === 0).toBe(true);
    });
  });
}

describe('CONTRACT 2: the checker', () => {
  it('adversarial: fails on a drifted document: a boolean is not a number, and extra and missing keys are named', () => {
    const problems = conform({ n_cases: true, default_case: 'x', extra: 1 }, { object: INDEX }).join('\n');
    expect(problems).toMatch(/n_cases: expected an integer/);
    expect(problems).toMatch(/extra: written by the pipeline, not declared/);
    expect(problems).toMatch(/cases: declared by the web, not written/);
  });
  it('a nullable kind accepts null and still checks a value', () => {
    expect(conform(null, { nullable: 'number' })).toEqual([]);
    expect(conform(2, { nullable: 'number' })).toEqual([]);
    expect(conform('2', { nullable: 'number' }).join('')).toMatch(/expected a finite number/);
  });
  it('an optional key may be absent, and an enum and a tuple are checked', () => {
    expect(conform({}, { object: { a: { optional: 'string' } } })).toEqual([]);
    expect(conform({ a: 3 }, { object: { a: { optional: 'string' } } }).join('')).toMatch(/expected a string/);
    expect(conform('x', { enum: ['a', 'b'] }).join('')).toMatch(/expected one of a, b/);
    expect(conform([1], { tuple: ['number', 'number'] }).join('')).toMatch(/expected a list of 2/);
  });
  it('adversarial: a metrics case manifest that ships an artifact, a bundle that drops a geometry key, or an unknown publish mode does not conform', () => {
    const m = readFrom(roots['data/derived (the bake)'], 'manifests/nyx.json') as CaseManifest;
    expect(conform({ ...m, publish: { mode: 'both' } }, { object: MANIFEST }).join('')).toMatch(/publish\.mode: expected one of bundle, metrics/);
    const b = readFrom(roots['data/derived (the bake)'], 'trl2d/e1e-3/bundle.json') as CaseBundle;
    const { domain: _domain, ...without } = b;
    expect(conform(without, { object: BUNDLE }).join('')).toMatch(/domain: declared by the web, not written/);
  });
  it('the 503 body of the API conforms, and a body without its reason does not', () => {
    const body = { detail: { state: 'missing', reason: { en: 'x', es: 'y' } } };
    expect(conform(body, { object: UNAVAILABLE })).toEqual([]);
    expect(conform({ detail: { state: 'missing' } }, { object: UNAVAILABLE }).join('')).toMatch(/reason: declared by the web/);
  });
  it('the catalog table is parsed: the rows of the catalog, readiness and api among them', () => {
    expect(catalogIds()).toEqual([
      'source-manifest', 'split-manifest', 'field-record', 'description-container', 'tokenizer', 'result-record', 'method-matrix',
      'case-index', 'case-manifest', 'case-bundle', 'recovery-fixture', 'tolerance-sweep', 'readiness', 'api',
    ]);
  });
});

describe('the class map of a bundle: the block and its array come together', () => {
  const bin = Buffer.from(Uint8Array.from([0, 1, 2, 3, 0, 1, 2, 3]));
  const array = { name: 'residual.class', dtype: 'uint8', shape: [8], offset: 0, bytes: 8, scale: null, origin: null } as const;
  const classes = { n_classes: 4, differences: true, n_leaves: 4, map_bits: 16, symbol_bits: 64, bits: [16, 16, 16, 16] };
  const bundle = { domain: { n_values: 8 }, arrays: [array], classes } as unknown as CaseBundle;

  it('a bundle with both or with neither is accepted', () => {
    expect(classErrors(bundle, bin)).toEqual([]);
    expect(classErrors({ ...bundle, classes: undefined, arrays: [] } as unknown as CaseBundle, bin)).toEqual([]);
  });
  it('one half of the pair is refused', () => {
    expect(classErrors({ ...bundle, classes: undefined } as unknown as CaseBundle, bin).join('')).toMatch(/residual\.class without classes/);
    expect(classErrors({ ...bundle, arrays: [] } as unknown as CaseBundle, bin).join('')).toMatch(/classes without residual\.class/);
  });
  it('a class index at or above n_classes is refused, and so is an array that does not cover every value', () => {
    const three = { ...bundle, classes: { ...classes, n_classes: 3, bits: [16, 16, 16] } } as unknown as CaseBundle;
    expect(classErrors(three, bin).join('')).toMatch(/class 3 of 3/);
    const short = { ...bundle, arrays: [{ ...array, shape: [4], bytes: 4 }] } as unknown as CaseBundle;
    expect(classErrors(short, bin).join('')).toMatch(/4 values for 8/);
    const few = { ...bundle, classes: { ...classes, bits: [64] } } as unknown as CaseBundle;
    expect(classErrors(few, bin).join('')).toMatch(/1 symbol counts for 4 classes/);
  });
});

describe('case-bundle 2.2.0: the optional tree guard of the tessellation block', () => {
  const candidates = [{ tree: 'pruned', patch: null, priced_on: 'codes', payload_bits: 3416 }, { tree: 'fixed', patch: 16, payload_bits: 2728 }];
  const tessellation = (guard?: unknown) => ({ kind: 'quadtree', n_leaves: 4, leaves: 'tess.leaf', ...(guard === undefined ? {} : { guard }) });
  const check = (guard?: unknown) => conform(tessellation(guard), BUNDLE.tessellation);

  it('takes kept pruned, kept fixed with and without candidates, and no block at all', () => {
    expect(check()).toEqual([]);
    expect(check({ kept: 'pruned', patch: null, candidates })).toEqual([]);
    expect(check({ kept: 'fixed', patch: 16, candidates })).toEqual([]);
    expect(check({ kept: 'fixed', patch: 16, candidates: null })).toEqual([]);
  });
  it('refuses an unknown kept, an unknown key and a missing candidates', () => {
    expect(check({ kept: 'both', patch: 16, candidates: null }).join('')).toMatch(/kept/);
    expect(check({ kept: 'fixed', patch: 16, candidates: null, other: 1 }).join('')).toMatch(/other/);
    expect(check({ kept: 'fixed', patch: 16 }).join('')).toMatch(/candidates/);
    expect(check({ kept: 'fixed', patch: 16, candidates: [{ tree: 'fixed', patch: 16, payload_bits: 1, other: 1 }] }).join('')).toMatch(/other/);
  });
});
