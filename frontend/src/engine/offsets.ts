// The certified recovery by the offsets of the quantizer, ported from the engine (teselado.offsets): pure functions, no
// DOM. A value is v = p + (s q + o), float64 in that order of operations, where p is the prediction, q its integer code,
// s the quantizer step and o the offset of the value's region, one of the K offsets (j - floor(K/2)) s / K. The decode is
// the engine's to the bit, since both do the same float64 operations in the same order.

/** The K offsets (j - floor(K/2)) step / K, multiplied then divided; one of them is 0. */
export function offsetTable(step: number, k: number): Float64Array {
  const centre = Math.floor(k / 2);
  const out = new Float64Array(k);
  for (let j = 0; j < k; j += 1) out[j] = ((j - centre) * step) / k;
  return out;
}

/** A number of offsets of step 2 epsQ that holds every region of weight at most wMax within tauP. */
export function offsetCount(epsQ: number, wMax: number, tauP: number): number {
  return Math.floor((epsQ * wMax) / tauP) + 1;
}

export interface OffsetInputs {
  prediction: ArrayLike<number>;
  codes: ArrayLike<number>;
  /** The offset index of every region. */
  offsets: ArrayLike<number>;
  step: number;
  offsetCount: number;
  labels: ArrayLike<number>;
}

/** The decoded field. An offset index outside 0..K-1, or a region label without an index, is refused. */
export function decodeOffsets({ prediction, codes, offsets, step, offsetCount: k, labels }: OffsetInputs): Float64Array {
  const table = offsetTable(step, k);
  const byRegion = new Float64Array(offsets.length);
  for (let r = 0; r < offsets.length; r += 1) {
    const j = offsets[r];
    if (!Number.isInteger(j) || j < 0 || j >= k) throw new Error(`region ${r}: the offset index ${j} is outside 0..${k - 1}`);
    byRegion[r] = table[j];
  }
  const v = new Float64Array(prediction.length);
  for (let i = 0; i < v.length; i += 1) {
    const region = labels[i];
    if (region >= byRegion.length) throw new Error(`value ${i}: the region ${region} has no offset index`);
    v[i] = prediction[i] + (step * codes[i] + byRegion[region]);
  }
  return v;
}

/** Round to the nearest integer, a half to the even one (numpy's rint; Math.round takes a half upwards). */
export function rint(x: number): number {
  const r = Math.round(x);
  return r - x === 0.5 && r % 2 !== 0 ? r - 1 : r;
}

export interface RegionInputs {
  truth: ArrayLike<number>;
  prediction: ArrayLike<number>;
  weights: ArrayLike<number>;
  /** The values of the region, as indices into the field. */
  indices: ArrayLike<number>;
}

/** E(j) = sum w (step rint((r - o_j) / step) + o_j - r) of one region over the K offsets, r = truth - prediction. */
export function regionErrors({ truth, prediction, weights, indices }: RegionInputs, step: number, k: number): Float64Array {
  const table = offsetTable(step, k);
  const out = new Float64Array(k);
  for (let n = 0; n < indices.length; n += 1) {
    const i = indices[n];
    const r = truth[i] - prediction[i];
    const w = weights[i];
    for (let j = 0; j < k; j += 1) out[j] += w * (step * rint((r - table[j]) / step) + table[j] - r);
  }
  return out;
}

export interface MarginInputs {
  tau: number;
  /** The decoder tolerance of the bound. */
  delta: number;
  eps: number;
  vmin: number;
  vmax: number;
  /** The largest number of values and the largest weight of a region. */
  nMax: number;
  wMax: number;
}

/**
 * tau' of the engine (teselado.certify): tau less what the decoder tolerance and the float arithmetic of the sums can move an
 * integral, (delta + slack) times the heaviest region. The slack is the engine's for a float32 source, its larger one, since the
 * browser does not know the source type: a smaller tau' only asks for more offsets.
 */
export function tauPrime({ tau, delta, eps, vmin, vmax, nMax, wMax }: MarginInputs): number {
  const mag = Math.max(Math.abs(vmin), Math.abs(vmax)) + eps;
  return tau - (delta + (2 ** -24 + (nMax + 8) * 2 ** -52) * mag) * wMax;
}

/** The code of every value, rint((u - p - o) / step), with the offset of its region: the other half of `decodeOffsets`. */
export function quantizeOffsets({ truth, prediction, offsets, step, offsetCount: k, labels }: Omit<OffsetInputs, 'codes'> & { truth: ArrayLike<number> }): Int32Array {
  const table = offsetTable(step, k);
  const codes = new Int32Array(prediction.length);
  for (let i = 0; i < codes.length; i += 1) codes[i] = rint((truth[i] - prediction[i] - table[offsets[labels[i]]]) / step);
  return codes;
}

export interface Choice {
  /** The offset index taken. */
  j: number;
  /** False when no offset holds |E(j)| <= tauP: j is then the one with the smallest |E(j)|. */
  found: boolean;
}

/**
 * The offset that holds a region within tauP and is nearest in value to `target`, the lower one on a tie: the K offsets are
 * tried outward from the target, so only as many as needed are evaluated.
 */
export function nearestConserving({ truth, prediction, weights, indices }: RegionInputs, step: number, k: number, tauP: number, target: number): Choice {
  const table = offsetTable(step, k);
  // the first offset above the target (k when none is)
  let hi = 0;
  while (hi < k && table[hi] <= target) hi += 1;
  let lo = hi - 1;
  let best = 0;
  let bestError = Infinity;
  while (lo >= 0 || hi < k) {
    const down = lo >= 0 && (hi >= k || target - table[lo] <= table[hi] - target);
    const j = down ? lo-- : hi++;
    const o = table[j];
    let e = 0;
    for (let n = 0; n < indices.length; n += 1) {
      const i = indices[n];
      const r = truth[i] - prediction[i];
      e += weights[i] * (step * rint((r - o) / step) + o - r);
    }
    const size = Math.abs(e);
    if (size <= tauP) return { j, found: true };
    if (size < bestError) {
      bestError = size;
      best = j;
    }
  }
  return { j: best, found: false };
}
