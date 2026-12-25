// The offset recovery against the fixture the engine wrote (the provider tree, recovery-fixture 2.0.0): the decode equals the
// engine's with no difference at all, every region's chosen offset holds its integral, and a wrong offset index is refused.
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { RecoveryFixture } from '../lib/contract.types';
import { decodeOffsets, nearestConserving, offsetCount, offsetTable, quantizeOffsets, regionErrors, tauPrime } from './offsets';

const root = new URL('../../../docs/contracts/fixtures/data/derived/', import.meta.url);
const fx = JSON.parse(readFileSync(new URL('fx-grid/e1e-3/recovery.json', root), 'utf8')) as RecoveryFixture;
const bundle = JSON.parse(readFileSync(new URL('fx-grid/e1e-3/bundle.json', root), 'utf8')) as { arrays: { name: string; dtype: string; offset: number; bytes: number; scale: number | null; origin: number | null }[] };
const bin = readFileSync(new URL(fx.binary.path, root));
const TYPES = { float64: Float64Array, float32: Float32Array, int32: Int32Array, uint32: Uint32Array, uint16: Uint16Array, uint8: Uint8Array } as const;

function read(name: string): Float64Array {
  const a = bundle.arrays.find((x) => x.name === name)!;
  const T = TYPES[a.dtype as keyof typeof TYPES];
  const raw = new T(bin.buffer.slice(bin.byteOffset + a.offset, bin.byteOffset + a.offset + a.bytes));
  return Float64Array.from(raw, (x) => (a.scale === null ? x : (a.origin ?? 0) + a.scale * x));
}

const inputs = () => ({ prediction: read('prediction'), codes: read('residual.codes'), offsets: read('offsets'), labels: read('labels'), step: fx.step!, offsetCount: fx.offset_count! });
const regions = (labels: Float64Array, n: number) => Array.from({ length: n }, (_, r) => Array.from(labels.keys()).filter((i) => labels[i] === r));

describe('the offset recovery on the engine fixture', () => {
  it('is an offset fixture', () => expect(fx.mechanism).toBe('offset'));

  it('centres the table so that one offset is zero', () => {
    const t = offsetTable(1, 5);
    expect(Array.from(t)).toEqual([-0.4, -0.2, 0, 0.2, 0.4]);
    expect(Array.from(offsetTable(0.5, 1))).toEqual([0]);
  });

  it('decodes the engine values with a difference of exactly 0', () => {
    const v = decodeOffsets(inputs());
    const expected = read('expected_v');
    let diff = 0;
    for (let i = 0; i < v.length; i += 1) diff = Math.max(diff, Math.abs(v[i] - expected[i]));
    expect(diff).toBe(0);
  });

  it('holds every region within tau at the chosen offset, with the count of the engine', () => {
    const inp = inputs();
    const truth = read('truth');
    const weights = read('weights');
    const groups = regions(inp.labels, inp.offsets.length);
    const wMax = Math.max(...groups.map((g) => g.reduce((s, i) => s + weights[i], 0)));
    // The engine counts with tau less the decoder tolerance and a float slack of the sums, times the largest weight; the
    // fixture carries the tolerance and not the slack, which moves the count by one at most.
    const count = offsetCount(fx.bound.eps_q, wMax, fx.bound.tau - fx.bound.delta * wMax);
    expect([0, 1]).toContain(fx.offset_count! - count);
    expect(offsetCount(1, 10, 3)).toBe(4);
    for (const [r, indices] of groups.entries()) {
      const e = regionErrors({ truth, prediction: inp.prediction, weights, indices }, inp.step, inp.offsetCount);
      expect(e).toHaveLength(inp.offsetCount);
      expect(Math.abs(e[inp.offsets[r]])).toBeLessThanOrEqual(fx.bound.tau);
    }
  });

  it('refuses an offset index outside 0..K-1', () => {
    const inp = inputs();
    for (const bad of [inp.offsetCount, -1]) {
      const offsets = Float64Array.from(inp.offsets);
      offsets[0] = bad;
      expect(() => decodeOffsets({ ...inp, offsets })).toThrow(/outside 0\.\./);
    }
  });
});

describe('the choice the browser makes at another tolerance', () => {
  it('tau less the margins of the engine: the decoder tolerance and the float slack of the sums, times the heaviest region', () => {
    const t = tauPrime({ tau: 1, delta: 0.01, eps: 0.5, vmin: -2, vmax: 3, nMax: 4, wMax: 10 });
    const mag = 3.5;
    expect(t).toBe(1 - (0.01 + (2 ** -24 + 12 * 2 ** -52) * mag) * 10);
    expect(t).toBeLessThan(1 - 0.01 * 10);
  });

  it('codes are rint((u - p - o) / s), half to even, per region', () => {
    const codes = quantizeOffsets({ truth: [2.5, 3.5, -2.5, 1.4], prediction: [0, 0, 0, 0], offsets: [0, 1], step: 1, offsetCount: 2, labels: [0, 0, 1, 1] });
    // K = 2: the offsets are -0.5 and 0
    expect(Array.from(codes)).toEqual([3, 4, -2, 1]);
  });

  it('takes the conserving offset nearest in value to the encoder own one, the lower one on a tie', () => {
    const inp = { truth: [0, 0], prediction: [0, 0], weights: [1, 1], indices: [0, 1] };
    // K = 4 offsets of step 1: -0.5, -0.25, 0, 0.25; a value of residual 0 has error o when |o| < 0.5, 0.5 at -0.5
    const wide = nearestConserving(inp, 1, 4, 10, 0.25);
    expect(wide).toMatchObject({ j: 3, found: true });
    // the target sits between two offsets: the lower index wins the tie
    expect(nearestConserving(inp, 1, 4, 10, 0.125).j).toBe(2);
    // only the zero offset conserves: searched outward until it is reached
    expect(nearestConserving(inp, 1, 4, 0.1, 0.25)).toMatchObject({ j: 2, found: true });
  });

  it('a region no offset conserves is reported, with its smallest error', () => {
    const r = nearestConserving({ truth: [0.5], prediction: [0], weights: [1], indices: [0] }, 1, 1, 0.1, 0);
    expect(r).toMatchObject({ j: 0, found: false });
  });
});
