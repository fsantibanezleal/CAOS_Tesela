// Grouping by region, the checks a recovered field must pass, and the certified projection of the engine (teselado.certify
// `_solve_k1` and `project`, one functional per region), ported for the bases without a quantizer grid: no bundle holds it, and
// the node runner of the browser decoder platform (scripts/browser-decoder.mjs) decodes its fixtures with it. Per region
// r = target - sum w v0; the multiplier solves sum w min(mu, b) = |r|, found in one pass over the values sorted by box; then
// v = v0 + clip(lambda, -b, b), in float64. Whatever lambda is, the clip keeps |v - v0| <= b.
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

/** The exact multiplier of one region, `idx` its value indices; the port of `_solve_k1` on the values sorted by box. */
function solveRegion(inp: RecoveryInputs, idx: ArrayLike<number>): number {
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
    const b = inp.box[i];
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
  return sign * inp.box[sorted[n - 1]]; // out of reach: the largest box of the region
}

/** The recovery v = v0 + clip(lambda_k, -b, b), b the encoded half-width of each value's box. */
export function projectK1(inp: RecoveryInputs): Projection {
  if (inp.targets.length !== inp.nRegions) throw new Error(`${inp.targets.length} targets for ${inp.nRegions} regions: this projection solves one functional per region`);
  const { order, starts } = groupByRegion(inp.labels, inp.nRegions);
  const lambda = new Float64Array(inp.nRegions);
  for (let k = 0; k < inp.nRegions; k += 1) lambda[k] = solveRegion(inp, order.subarray(starts[k], starts[k + 1]));
  const v = new Float64Array(inp.v0.length);
  for (let i = 0; i < v.length; i += 1) {
    const b = inp.box[i];
    const lam = lambda[inp.labels[i]];
    v[i] = inp.v0[i] + Math.max(-b, Math.min(b, lam));
  }
  return { v, lambda };
}

export interface RecoveryCheck {
  /** max |v - truth| */
  maxErr: number;
  maxErrOverEps: number;
  /** max over regions of |sum w v - sum w truth|, and over tau. */
  maxIntErr: number;
  integralErrOverTau: number;
  violatingValues: number;
  violatingRegions: number;
}

/**
 * The checks of a recovered field: the pointwise bound against the truth and every region integral against tau. `regions` is
 * the number of regions, or an array with one entry per region. A value that is not a number breaks the bound: its error counts
 * as infinite, and so does that of its region.
 */
export function checkRecovery(
  v: ArrayLike<number>,
  truth: ArrayLike<number>,
  eps: number,
  weights: ArrayLike<number>,
  labels: ArrayLike<number>,
  regions: ArrayLike<number> | number,
  tau: number,
): RecoveryCheck {
  if (v.length !== truth.length) throw new Error(`the field has ${v.length} values and its truth ${truth.length}`);
  const nRegions = typeof regions === 'number' ? regions : regions.length;
  const sumV = new Float64Array(nRegions);
  const sumU = new Float64Array(nRegions);
  let maxErr = 0;
  let violatingValues = 0;
  for (let i = 0; i < v.length; i += 1) {
    const e = Math.abs(v[i] - truth[i]);
    if (!(e <= maxErr)) maxErr = Number.isNaN(e) ? Infinity : e;
    if (!(e <= eps)) violatingValues += 1;
    sumV[labels[i]] += weights[i] * v[i];
    sumU[labels[i]] += weights[i] * truth[i];
  }
  let maxInt = 0;
  let violatingRegions = 0;
  for (let k = 0; k < nRegions; k += 1) {
    const e = Math.abs(sumV[k] - sumU[k]);
    if (!(e <= maxInt)) maxInt = Number.isNaN(e) ? Infinity : e;
    if (!(e <= tau)) violatingRegions += 1;
  }
  return { maxErr, maxErrOverEps: maxErr / eps, maxIntErr: maxInt, integralErrOverTau: maxInt / tau, violatingValues, violatingRegions };
}
