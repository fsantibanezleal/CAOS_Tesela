// The bundle loader against its contract (case-bundle 1.1.0): size and SHA-256 of the binary file, every array as a typed
// array of its dtype and shape, origin + scale * stored for a scaled integer, and a declared error naming the file or the
// array for every way a binary can be unreadable. The committed bundles are read through the same loader.
import { createHash } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { BundleError, parseBinary } from './bundle';
import { BAKE, committedBundles, PROVIDER, readBundle } from './bundle.disk';
import type { ArrayDecl } from './contract.types';

const decl = (name: string, dtype: ArrayDecl['dtype'], shape: number[], offset: number, bytes: number, scale: number | null = null, origin: number | null = null): ArrayDecl => ({ name, dtype, shape, offset, bytes, scale, origin });
const sha = (b: Uint8Array) => createHash('sha256').update(b).digest('hex');

/** A 40-byte binary: a float64 pair at 0, a uint8 scaled array at 16, an int32 pair at 24, a float32 pair at 32. */
function sample() {
  const buf = new ArrayBuffer(40);
  const dv = new DataView(buf);
  dv.setFloat64(0, 1.5, true);
  dv.setFloat64(8, -2.25, true);
  [0, 1, 255].forEach((x, i) => dv.setUint8(16 + i, x));
  dv.setInt32(24, -7, true);
  dv.setInt32(28, 9, true);
  dv.setFloat32(32, 0.5, true);
  dv.setFloat32(36, 4, true);
  const arrays = [
    decl('a', 'float64', [2], 0, 16),
    decl('b', 'uint8', [3], 16, 3, 0.5, -1),
    decl('c', 'int32', [2, 1], 24, 8),
    decl('d', 'float32', [2], 32, 8),
  ];
  const bytes = new Uint8Array(buf);
  return { buf, arrays, binary: { path: 'x/e1e-3/bundle.bin', bytes: 40, sha256: sha(bytes) } };
}

describe('the bundle loader reads typed arrays', () => {
  it('exposes each array as its dtype with its shape, and a scaled integer as origin + scale * stored', async () => {
    const s = sample();
    const b = await parseBinary(s.binary.path, s.binary, s.arrays, s.buf);
    expect(b.raw('a')).toBeInstanceOf(Float64Array);
    expect([...b.raw('a')]).toEqual([1.5, -2.25]);
    expect(b.raw('b')).toBeInstanceOf(Uint8Array);
    expect([...b.raw('b')]).toEqual([0, 1, 255]);
    expect([...b.values('b')]).toEqual([-1, -0.5, -1 + 0.5 * 255]);
    expect(b.raw('c')).toBeInstanceOf(Int32Array);
    expect([...b.raw('c')]).toEqual([-7, 9]);
    expect(b.decl('c').shape).toEqual([2, 1]);
    expect(b.raw('d')).toBeInstanceOf(Float32Array);
    expect([...b.values('d')]).toEqual([0.5, 4]);
    expect(b.names()).toEqual(['a', 'b', 'c', 'd']);
    expect(b.missing(['a', 'zz', 'd', 'yy'])).toEqual(['zz', 'yy']);
  });
});

describe('the bundle loader raises a declared error naming the file', () => {
  const expectCode = async (promise: Promise<unknown>, code: string, mention: string) => {
    const error = await promise.then(() => null, (e: unknown) => e);
    expect(error).toBeInstanceOf(BundleError);
    expect((error as BundleError).code).toBe(code);
    expect((error as BundleError).file).toBe('x/e1e-3/bundle.bin');
    expect((error as BundleError).message).toContain(mention);
  };

  it('a size that differs from the declared bytes', async () => {
    const s = sample();
    await expectCode(parseBinary(s.binary.path, { ...s.binary, bytes: 48 }, s.arrays, s.buf), 'size', '40');
  });
  it('a SHA-256 that differs from the declared digest', async () => {
    const s = sample();
    new DataView(s.buf).setUint8(39, 1);
    await expectCode(parseBinary(s.binary.path, s.binary, s.arrays, s.buf), 'hash', 'SHA-256');
  });
  it('an array outside the file', async () => {
    const s = sample();
    const arrays = [...s.arrays, decl('e', 'float64', [4], 32, 32)];
    await expectCode(parseBinary(s.binary.path, s.binary, arrays, s.buf), 'bounds', 'e');
  });
  it('a misaligned offset', async () => {
    const s = sample();
    const arrays = [decl('a', 'float64', [1], 4, 8)];
    await expectCode(parseBinary(s.binary.path, s.binary, arrays, s.buf), 'alignment', 'a');
  });
  it('bytes that do not match dtype and shape', async () => {
    const s = sample();
    const arrays = [decl('a', 'float64', [3], 0, 16)];
    await expectCode(parseBinary(s.binary.path, s.binary, arrays, s.buf), 'shape', 'a');
  });
  it('two arrays that overlap', async () => {
    const s = sample();
    const arrays = [decl('a', 'float64', [2], 0, 16), decl('z', 'float64', [1], 8, 8)];
    await expectCode(parseBinary(s.binary.path, s.binary, arrays, s.buf), 'overlap', 'z');
  });
  it('a name the bundle refers to that is absent', async () => {
    const s = sample();
    const b = await parseBinary(s.binary.path, s.binary, s.arrays, s.buf);
    expect(() => b.raw('prefix.0')).toThrow(BundleError);
    try {
      b.raw('prefix.0');
    } catch (e) {
      expect((e as BundleError).code).toBe('missing-array');
      expect((e as BundleError).file).toBe('x/e1e-3/bundle.bin');
      expect((e as BundleError).message).toContain('prefix.0');
    }
  });
});

for (const [label, root] of [['the bake', BAKE], ['the provider tree', PROVIDER]] as const) {
  describe(`every committed bundle of ${label} loads and holds the 1.1.0 rules`, () => {
    for (const c of committedBundles(root)) {
      it(c.label, async () => {
        const { doc, bundle } = await readBundle(c);
        const n = doc.domain.n_values;
        for (const name of ['truth', 'recovered', 'labels']) expect(bundle.raw(name).length).toBe(n);
        // every name the bundle refers to is an array of the binary
        const refs = [...doc.methods.flatMap((m) => (m.error_array ? [m.error_array] : [])), ...doc.prefixes.map((p) => p.array), doc.tessellation.leaves];
        expect(bundle.missing(refs)).toEqual([]);
        // the geometry arrays of the domain kind
        const geometry = { grid: (doc.domain.shape ?? []).map((_, d) => `axis.${d}`), latlon: ['lat', 'lon'], mesh2d: ['points', 'cells'], pointcloud: ['points'] }[doc.domain.kind];
        expect(bundle.missing(geometry)).toEqual([]);
        if (doc.domain.kind === 'grid') (doc.domain.shape ?? []).forEach((len, d) => expect(bundle.decl(`axis.${d}`).shape).toEqual([len]));
        if (doc.domain.kind === 'mesh2d') {
          expect(bundle.decl('points').dtype).toBe('float32');
          expect(bundle.decl('points').shape).toEqual([n, 2]);
          expect(bundle.decl('cells').dtype).toBe('uint32');
          expect(bundle.decl('cells').shape[1]).toBe(3);
          const cells = bundle.raw('cells');
          let top = 0;
          for (let i = 0; i < cells.length; i += 1) if (cells[i] > top) top = cells[i];
          expect(top).toBeLessThan(n);
        }
        // the optional 1.1.0 arrays keep their shapes when present
        if (bundle.has('tess.leaf')) {
          expect(bundle.decl('tess.leaf').dtype).toBe('int32');
          const leaf = bundle.raw('tess.leaf');
          let top = -1;
          for (let i = 0; i < leaf.length; i += 1) if (leaf[i] > top) top = leaf[i];
          expect(top).toBeLessThan(doc.tessellation.n_leaves);
        }
        for (const p of doc.prefixes) expect(bundle.decl(p.array).dtype).toBe('float32');
      });
    }
  });
}
