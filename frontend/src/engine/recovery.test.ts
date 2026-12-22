// The consumer test of catalog row recovery-fixture 1.0.0: on every committed recovery fixture the browser's recovery
// reproduces expected_v within the fixture's tolerance, the pointwise bound and the region integrals hold, the bisection
// trace converges to the exact multiplier, and the bound survives every box share. Edge cases (single-value regions, a
// target out of reach, zero boxes, float32 truth against float64 recovery) run on arrays built here.
import { writeFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { BAKE, committedBundles, PROVIDER, readBundle } from '../lib/bundle.disk';
import { bisectionTrace, checkRecovery, infeasibleRegions, projectK1, recoveryInputs, regionIndices, type RecoveryInputs } from './recovery';

const BOX_SHARES = [0.02, 0.1, 0.25, 0.5, 0.75, 0.9, 1];

function maxAbsDiff(a: ArrayLike<number>, b: ArrayLike<number>): number {
  let m = 0;
  for (let i = 0; i < a.length; i += 1) m = Math.max(m, Math.abs(a[i] - b[i]));
  return m;
}

/** The parity numbers of every fixture, printed once for the report. */
const parity: Record<string, { maxDiff: number; tolerance: number; ratio: number }> = {};

for (const [label, root] of [['the bake', BAKE], ['the provider tree', PROVIDER]] as const) {
  describe(`the browser recovery on every committed fixture of ${label}`, () => {
    for (const c of committedBundles(root)) {
      it(`${c.label}: reproduces expected_v within the tolerance, keeps the bound and the integrals`, async () => {
        const { doc, fixture, bundle } = await readBundle(c);
        const inp = recoveryInputs(bundle, fixture.n_regions);
        const { v, lambda } = projectK1(inp);
        const diff = maxAbsDiff(v, bundle.values('expected_v'));
        parity[c.label] = { maxDiff: diff, tolerance: fixture.tolerance, ratio: diff / fixture.tolerance };
        expect(diff).toBeLessThanOrEqual(fixture.tolerance);
        expect(maxAbsDiff(lambda, bundle.values('expected_lambda'))).toBeLessThanOrEqual(fixture.tolerance);
        const check = checkRecovery(v, bundle.values('truth'), doc.bound.eps, inp.weights, inp.labels, inp.targets, doc.bound.tau);
        expect(check.violatingValues).toBe(0);
        expect(check.violatingRegions).toBe(0);
        expect(check.maxErrOverEps).toBeLessThanOrEqual(1);
        expect(check.integralErrOverTau).toBeLessThanOrEqual(1);
        // the checks the engine recorded: float32 truth moves them only in the sixth digit
        const truth = bundle.values('truth');
        const f32 = 2 ** -23 * truth.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
        expect(Math.abs(check.maxErrOverEps - fixture.expected.max_err_over_eps)).toBeLessThan(f32 / doc.bound.eps + 1e-6);
        // a region integral of float32 truth differs from the float64 original by at most (the region's weight) x f32
        const wRegion = new Float64Array(inp.nRegions);
        for (let i = 0; i < inp.weights.length; i += 1) wRegion[inp.labels[i]] += inp.weights[i];
        const wMax = wRegion.reduce((m, x) => Math.max(m, x), 0);
        expect(Math.abs(check.integralErrOverTau - fixture.expected.integral_err_over_tau)).toBeLessThan((f32 * wMax) / doc.bound.tau + 1e-6);
      });

      it(`${c.label}: the bound holds at every box share and a region that cannot be reached is marked`, async () => {
        const { doc, fixture, bundle } = await readBundle(c);
        const inp = recoveryInputs(bundle, fixture.n_regions);
        const truth = bundle.values('truth');
        for (const share of BOX_SHARES) {
          const { v } = projectK1(inp, share);
          const check = checkRecovery(v, truth, doc.bound.eps, inp.weights, inp.labels, inp.targets, doc.bound.tau);
          expect(check.maxErrOverEps).toBeLessThanOrEqual(1);
          expect(check.violatingValues).toBe(0);
          const infeasible = new Set(infeasibleRegions(inp, share));
          // a region not marked infeasible reaches its target to rounding
          const residual = regionResidual(inp, v);
          for (let k = 0; k < inp.nRegions; k += 1) if (!infeasible.has(k)) expect(residual[k]).toBeLessThanOrEqual(1e-9 * Math.max(1, Math.abs(inp.targets[k])) + 1e-12);
        }
      });

      it(`${c.label}: the bisection trace converges to the exact multiplier`, async () => {
        const { fixture, bundle } = await readBundle(c);
        const inp = recoveryInputs(bundle, fixture.n_regions);
        const { lambda, v } = projectK1(inp);
        const pick = [0, Math.floor(inp.nRegions / 2), inp.nRegions - 1];
        for (const k of pick) {
          const trace = bisectionTrace(inp, k, 70);
          expect(trace.lambdas.length).toBe(71);
          expect(trace.exact).toBe(lambda[k]);
          expect(Math.abs(trace.lambdas[70] - lambda[k])).toBeLessThanOrEqual(fixture.tolerance);
          const last = trace.values[70];
          expect(last.length).toBe(trace.indices.length);
          trace.indices.forEach((idx, j) => expect(Math.abs(last[j] - v[idx])).toBeLessThanOrEqual(fixture.tolerance));
          // the bracket halves at every step
          const widths = trace.lambdas.map((_, i) => trace.brackets[i][1] - trace.brackets[i][0]);
          for (let i = 1; i < widths.length; i += 1) expect(widths[i]).toBeLessThanOrEqual(widths[i - 1] / 2 + 4e-16 * trace.brackets[0][1]);
        }
      });
    }
  });
}

it('records the parity numbers of every fixture when TESELA_PARITY_OUT names a file', () => {
  expect(Object.keys(parity).length).toBeGreaterThan(20);
  if (!process.env.TESELA_PARITY_OUT) return;
  writeFileSync(process.env.TESELA_PARITY_OUT, JSON.stringify(parity, null, 1));
});

/** Per region |sum w v - target|. */
function regionResidual(inp: RecoveryInputs, v: Float64Array): number[] {
  const sum = new Array<number>(inp.nRegions).fill(0);
  for (let i = 0; i < v.length; i += 1) sum[inp.labels[i]] += inp.weights[i] * v[i];
  return sum.map((s, k) => Math.abs(s - inp.targets[k]));
}

function build(box: number[], weights: number[], v0: number[], labels: number[], targets: number[]): RecoveryInputs {
  return {
    v0: Float64Array.from(v0),
    box: Float64Array.from(box),
    weights: Float64Array.from(weights),
    labels: Uint16Array.from(labels),
    targets: Float64Array.from(targets),
    nRegions: targets.length,
  };
}

/** Brute force: bisection of the monotone sum w clip(lam, -b, b) = r on [-max b, max b]. */
function brute(inp: RecoveryInputs, k: number): number {
  const idx = regionIndices(inp, k);
  if (!idx.length) return 0;
  let r = inp.targets[k];
  let top = 0;
  for (const i of idx) {
    r -= inp.weights[i] * inp.v0[i];
    top = Math.max(top, inp.box[i]);
  }
  let lo = -top;
  let hi = top;
  const phi = (lam: number) => idx.reduce((s, i) => s + inp.weights[i] * Math.max(-inp.box[i], Math.min(inp.box[i], lam)), 0) - r;
  for (let it = 0; it < 200; it += 1) {
    const mid = (lo + hi) / 2;
    if (phi(mid) < 0) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

describe('edge cases of the exact solver', () => {
  it('a single-value region reaches its target when the box allows it', () => {
    const inp = build([0.5, 0.5], [2, 3], [1, 1], [0, 1], [2 * 1.2, 3 * 0.9]);
    const { v, lambda } = projectK1(inp);
    expect(v[0]).toBeCloseTo(1.2, 12);
    expect(v[1]).toBeCloseTo(0.9, 12);
    expect(lambda[0]).toBeCloseTo(0.2, 12);
    expect(lambda[1]).toBeCloseTo(-0.1, 12);
  });

  it('a target out of reach saturates at the box edge, in both directions', () => {
    const inp = build([0.1, 0.1, 0.2, 0.2], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 1, 1], [5, -5]);
    const { v, lambda } = projectK1(inp);
    expect([...v]).toEqual([0.1, 0.1, -0.2, -0.2]);
    expect(lambda[0]).toBe(0.1);
    expect(lambda[1]).toBe(-0.2);
    expect(infeasibleRegions(inp, 1)).toEqual([0, 1]);
  });

  it('zero boxes keep the exact base values and the multiplier is zero', () => {
    const inp = build([0, 0, 0], [1, 1, 1], [3, 4, 5], [0, 0, 0], [12]);
    const { v, lambda } = projectK1(inp);
    expect([...v]).toEqual([3, 4, 5]);
    expect(lambda[0]).toBe(0);
    const s = projectK1(inp, 0.5);
    expect([...s.v]).toEqual([3, 4, 5]);
  });

  it('a mixed region, with zero boxes among positive ones, matches the brute-force bisection', () => {
    const inp = build([0, 0.3, 0.1, 0, 0.2], [1, 2, 1, 5, 0.5], [1, 1, 1, 1, 1], [0, 0, 0, 0, 0], [5 + 0.25]);
    const { lambda } = projectK1(inp);
    expect(lambda[0]).toBeCloseTo(brute(inp, 0), 12);
  });

  it('a region with no value has multiplier zero and does not disturb the others', () => {
    const inp = build([0.2, 0.2], [1, 1], [0, 0], [0, 2], [0.1, 7, 0.3]);
    const { lambda, v } = projectK1(inp);
    expect(lambda[1]).toBe(0);
    expect(v[0]).toBeCloseTo(0.1, 12);
    expect(v[1]).toBeCloseTo(0.2, 12);
  });

  it('random regions with random boxes agree with the brute-force bisection', () => {
    let seed = 12345;
    const rnd = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
    for (let trial = 0; trial < 40; trial += 1) {
      const n = 1 + Math.floor(rnd() * 12);
      const box = Array.from({ length: n }, () => (rnd() < 0.2 ? 0 : rnd()));
      const weights = Array.from({ length: n }, () => 0.1 + rnd());
      const v0 = Array.from({ length: n }, () => rnd());
      const reach = weights.reduce((s, w, i) => s + w * box[i], 0);
      const target = weights.reduce((s, w, i) => s + w * v0[i], 0) + (rnd() * 2 - 1) * 1.3 * reach;
      const inp = build(box, weights, v0, new Array<number>(n).fill(0), [target]);
      const { lambda } = projectK1(inp);
      expect(Math.abs(lambda[0] - brute(inp, 0))).toBeLessThan(1e-9);
    }
  });

  it('float32 truth against float64 recovery: the error is taken in float64 on the promoted truth', () => {
    const truth = Float32Array.from([0.1, 0.2, 0.3]);
    const v = Float64Array.from([0.1 + 0.05, 0.2, 0.3 - 0.05]);
    const check = checkRecovery(v, truth, 0.06, Float64Array.from([1, 1, 1]), Uint16Array.from([0, 0, 0]), Float64Array.from([0.6]), 0.01);
    expect(check.maxErr).toBeCloseTo(0.05, 6);
    expect(check.violatingValues).toBe(0);
    expect(check.integralErrOverTau).toBeLessThan(1e-3);
    const tight = checkRecovery(v, truth, 0.04, Float64Array.from([1, 1, 1]), Uint16Array.from([0, 0, 0]), Float64Array.from([0.6]), 0.01);
    expect(tight.violatingValues).toBe(2);
    expect(tight.violatingRegions).toBe(0);
    const loose = checkRecovery(Float64Array.from([0.2, 0.2, 0.3]), truth, 1, Float64Array.from([1, 1, 1]), Uint16Array.from([0, 0, 0]), Float64Array.from([0.6]), 0.01);
    expect(loose.violatingRegions).toBe(1);
  });
});
