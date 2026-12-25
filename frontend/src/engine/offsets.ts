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
function rint(x: number): number {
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
