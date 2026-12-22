// The live lane's recovery: a TypeScript port of the certified projection of the engine (teselado.certify `_solve_k1` and
// `project`, one functional per region), reproducing the engine's reference within the fixture's decoder tolerance, and the
// checks the browser makes of its own result. Per region r = target - sum w v0; for r >= 0 the multiplier mu solves
// sum w min(mu, b) = |r|, a piecewise linear function whose breakpoints are the sorted boxes, found in one pass over the
// values sorted by box within the region; it saturates at the largest box when the target is out of reach; the sign of r
// gives the sign of lambda. Then v = v0 + clip(lambda, -b, b), in float64. Whatever lambda is, the clip keeps
// |v - v0| <= b, so the bound |v - u| <= eps_q + b + delta <= eps holds at any box share b' <= b.
import type { LoadedBundle } from '../lib/bundle';

export interface RecoveryInputs {
  v0: Float64Array;
  /** The half-width of each value's box (decoded: origin + scale * stored). */
  box: Float64Array;
  weights: Float64Array;
  labels: ArrayLike<number>;
  /** One target integral per region. */
  targets: Float64Array;
  nRegions: number;
}

export interface Projection {
  v: Float64Array;
  /** One multiplier per region. */
  lambda: Float64Array;
}

/** The inputs of the recovery from a loaded bundle (or the recovery fixture's arrays). */
export function recoveryInputs(bundle: LoadedBundle, nRegions: number): RecoveryInputs {
  return {
    v0: bundle.values('v0'),
    box: bundle.values('box'),
    weights: bundle.values('weights'),
    labels: bundle.raw('labels'),
    targets: bundle.values('targets'),
    nRegions,
  };
}

/** The index of every value of each region, ascending, and the start of each region in that order. */
export function groupByRegion(labels: ArrayLike<number>, nRegions: number): { order: Uint32Array; starts: Uint32Array } {
  const starts = new Uint32Array(nRegions + 1);
  for (let i = 0; i < labels.length; i += 1) starts[labels[i] + 1] += 1;
  for (let k = 0; k < nRegions; k += 1) starts[k + 1] += starts[k];
  const fill = starts.slice(0, nRegions);
  const order = new Uint32Array(labels.length);
  for (let i = 0; i < labels.length; i += 1) order[fill[labels[i]]++] = i;
  return { order, starts };
}

/** The indices of the values of one region. */
export function regionIndices(inp: RecoveryInputs, region: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < inp.labels.length; i += 1) if (inp.labels[i] === region) out.push(i);
  return out;
}

/** Box at share `s` of its encoded half-width: b' = s * b, per value. */
const scaled = (b: number, share: number): number => b * share;

/** The exact multiplier of one region, `idx` its value indices; the port of `_solve_k1` on the values sorted by box. */
function solveRegion(inp: RecoveryInputs, idx: ArrayLike<number>, share: number): number {
  const n = idx.length;
  if (n === 0) return 0;
  const { v0, weights, targets } = inp;
  let wtot = 0;
  let r = 0;
  for (let j = 0; j < n; j += 1) {
    const i = idx[j];
    wtot += weights[i];
    r -= weights[i] * v0[i];
  }
  r += targets[inp.labels[idx[0]]];
  const sign = r < 0 ? -1 : 1;
  const t = Math.abs(r);
  const sorted = Array.from(idx as ArrayLike<number> & Iterable<number>).sort((a, b) => inp.box[a] - inp.box[b] || a - b);
  let cw = 0;
  let cwb = 0;
  let fPrev = 0;
  let bPrev = 0;
  let wcPrev = 0;
  for (let j = 0; j < n; j += 1) {
    const i = sorted[j];
    const b = scaled(inp.box[i], share);
    cw += weights[i];
    cwb += weights[i] * b;
    const f = cwb + b * (wtot - cw); // f(mu) at the breakpoint b_j
    if (f >= t) {
      const slope = wtot - wcPrev;
      const step = slope > 0 ? (t - fPrev) / slope : 0;
      return sign * Math.min(bPrev + Math.max(step, 0), b);
    }
    fPrev = f;
    bPrev = b;
    wcPrev = cw;
  }
  return sign * scaled(inp.box[sorted[n - 1]], share); // out of reach: the largest box of the region
}

/** The recovery v = v0 + clip(lambda_k, -b', b') with the box at `boxShare` of its encoded half-width (1 is the engine's). */
export function projectK1(inp: RecoveryInputs, boxShare = 1): Projection {
  const { order, starts } = groupByRegion(inp.labels, inp.nRegions);
  const lambda = new Float64Array(inp.nRegions);
  for (let k = 0; k < inp.nRegions; k += 1) lambda[k] = solveRegion(inp, order.subarray(starts[k], starts[k + 1]), boxShare);
  const v = new Float64Array(inp.v0.length);
  for (let i = 0; i < v.length; i += 1) {
    const b = scaled(inp.box[i], boxShare);
    const lam = lambda[inp.labels[i]];
    v[i] = inp.v0[i] + Math.max(-b, Math.min(b, lam));
  }
  return { v, lambda };
}

/** The regions whose target the projection cannot reach at this box share: |r| > sum w b' (the saturated ones). */
export function infeasibleRegions(inp: RecoveryInputs, boxShare = 1): number[] {
  const cap = new Float64Array(inp.nRegions);
  const r = Float64Array.from(inp.targets);
  for (let i = 0; i < inp.v0.length; i += 1) {
    const k = inp.labels[i];
    cap[k] += inp.weights[i] * scaled(inp.box[i], boxShare);
    r[k] -= inp.weights[i] * inp.v0[i];
  }
  const out: number[] = [];
  for (let k = 0; k < inp.nRegions; k += 1) if (Math.abs(r[k]) > cap[k] * (1 + 1e-12)) out.push(k);
  return out;
}

export interface BisectionTrace {
  region: number;
  /** The values of the region, as indices into the field. */
  indices: number[];
  /** The iterate of every step, 0 to `steps`: the midpoint of the bracket before it is cut. */
  lambdas: number[];
  /** The bracket [lo, hi] at the start of every step; the last entry is the bracket after the final cut. */
  brackets: [number, number][];
  /** The values v of the region at each iterate. */
  values: Float64Array[];
  /** The exact multiplier of the solver the iterates converge to. */
  exact: number;
  /** r = target - sum w v0 of the region. */
  residual: number;
}

/**
 * The teaching trace of the projection of one region: bisection on the monotone phi(lambda) = sum w clip(lambda, -b, b) - r
 * over [-max b, max b], and the values at each iterate. After `steps` cuts the iterate is within max b / 2^steps of the
 * exact lambda (a region out of reach converges to the box edge, which is the solver's saturation).
 */
export function bisectionTrace(inp: RecoveryInputs, region: number, steps: number, boxShare = 1): BisectionTrace {
  const indices = regionIndices(inp, region);
  let r = inp.targets[region];
  let top = 0;
  for (const i of indices) {
    r -= inp.weights[i] * inp.v0[i];
    top = Math.max(top, scaled(inp.box[i], boxShare));
  }
  const phi = (lam: number) => {
    let s = -r;
    for (const i of indices) {
      const b = scaled(inp.box[i], boxShare);
      s += inp.weights[i] * Math.max(-b, Math.min(b, lam));
    }
    return s;
  };
  const at = (lam: number) => Float64Array.from(indices, (i) => {
    const b = scaled(inp.box[i], boxShare);
    return inp.v0[i] + Math.max(-b, Math.min(b, lam));
  });
  let lo = -top;
  let hi = top;
  const lambdas: number[] = [];
  const brackets: [number, number][] = [];
  const values: Float64Array[] = [];
  for (let s = 0; s <= steps; s += 1) {
    const mid = (lo + hi) / 2;
    brackets.push([lo, hi]);
    lambdas.push(mid);
    values.push(at(mid));
    if (phi(mid) < 0) lo = mid;
    else hi = mid;
  }
  const { order, starts } = groupByRegion(inp.labels, inp.nRegions);
  return { region, indices, lambdas, brackets, values, exact: solveRegion(inp, order.subarray(starts[region], starts[region + 1]), boxShare), residual: r };
}

export interface RecoveryCheck {
  /** max |v - truth| */
  maxErr: number;
  maxErrOverEps: number;
  /** max over regions of |sum w v - sum w truth|, and over tau. */
  maxIntErr: number;
  integralErrOverTau: number;
  /** max over regions of |sum w v - target| over tau: how far the projection is from the encoded integrals. */
  targetResidualOverTau: number;
  violatingValues: number;
  violatingRegions: number;
}

/** The checks of a recovered field: the pointwise bound against the truth and every region integral against tau. */
export function checkRecovery(
  v: ArrayLike<number>,
  truth: ArrayLike<number>,
  eps: number,
  weights: ArrayLike<number>,
  labels: ArrayLike<number>,
  targets: ArrayLike<number>,
  tau: number,
): RecoveryCheck {
  const nRegions = targets.length;
  const sumV = new Float64Array(nRegions);
  const sumU = new Float64Array(nRegions);
  let maxErr = 0;
  let violatingValues = 0;
  for (let i = 0; i < v.length; i += 1) {
    const e = Math.abs(v[i] - truth[i]);
    if (e > maxErr) maxErr = e;
    if (e > eps) violatingValues += 1;
    sumV[labels[i]] += weights[i] * v[i];
    sumU[labels[i]] += weights[i] * truth[i];
  }
  let maxInt = 0;
  let maxTarget = 0;
  let violatingRegions = 0;
  for (let k = 0; k < nRegions; k += 1) {
    const e = Math.abs(sumV[k] - sumU[k]);
    if (e > maxInt) maxInt = e;
    if (e > tau) violatingRegions += 1;
    maxTarget = Math.max(maxTarget, Math.abs(sumV[k] - targets[k]));
  }
  return { maxErr, maxErrOverEps: maxErr / eps, maxIntErr: maxInt, integralErrOverTau: maxInt / tau, targetResidualOverTau: maxTarget / tau, violatingValues, violatingRegions };
}
