// The bundle loader (case-bundle 1.1.0, recovery-fixture 1.0.0): the binary file of a case at one bound, read as named
// typed arrays. The file's byte size and SHA-256 are checked against the bundle document before any array is exposed; an
// array outside the file, a misaligned offset, bytes that do not match dtype and shape, two arrays that overlap, or a name
// the bundle refers to that is absent raise a BundleError naming the file (and the array). An integer array with a scale
// reads as origin + scale * stored through values(); raw() is the stored typed array.
import type { ArrayDecl } from './contract.types';

export type BundleErrorCode = 'size' | 'hash' | 'bounds' | 'alignment' | 'shape' | 'overlap' | 'missing-array' | 'fetch' | 'duplicate';

export class BundleError extends Error {
  constructor(
    readonly file: string,
    readonly code: BundleErrorCode,
    detail: string,
  ) {
    super(`${file}: ${detail}`);
    this.name = 'BundleError';
  }
}

export type TypedArr = Float64Array | Float32Array | Int32Array | Uint32Array | Uint16Array | Uint8Array;

const ITEM_BYTES: Record<ArrayDecl['dtype'], number> = { float64: 8, float32: 4, int32: 4, uint32: 4, uint16: 2, uint8: 1 };
const CTOR = { float64: Float64Array, float32: Float32Array, int32: Int32Array, uint32: Uint32Array, uint16: Uint16Array, uint8: Uint8Array } as const;

export class LoadedBundle {
  private readonly cache = new Map<string, Float64Array>();

  constructor(
    readonly file: string,
    private readonly arrays: Map<string, { decl: ArrayDecl; data: TypedArr }>,
  ) {}

  has(name: string): boolean {
    return this.arrays.has(name);
  }

  names(): string[] {
    return [...this.arrays.keys()];
  }

  /** The names among `names` that the bundle does not hold, in the order given. */
  missing(names: string[]): string[] {
    return names.filter((n) => !this.arrays.has(n));
  }

  private get(name: string) {
    const found = this.arrays.get(name);
    if (!found) throw new BundleError(this.file, 'missing-array', `the array ${name} is not in the file`);
    return found;
  }

  decl(name: string): ArrayDecl {
    return this.get(name).decl;
  }

  /** The stored values, typed as the array's dtype. */
  raw(name: string): TypedArr {
    return this.get(name).data;
  }

  /** The values of the quantity: origin + scale * stored for a scaled integer, otherwise the stored values as float64. */
  values(name: string): Float64Array {
    const hit = this.cache.get(name);
    if (hit) return hit;
    const { decl, data } = this.get(name);
    let out: Float64Array;
    if (decl.scale !== null && decl.dtype !== 'float64' && decl.dtype !== 'float32') {
      const origin = decl.origin ?? 0;
      out = new Float64Array(data.length);
      for (let i = 0; i < data.length; i += 1) out[i] = origin + decl.scale * data[i];
    } else if (data instanceof Float64Array) {
      out = data;
    } else {
      out = Float64Array.from(data);
    }
    this.cache.set(name, out);
    return out;
  }
}

async function sha256Hex(buffer: ArrayBuffer): Promise<string> {
  const digest = await globalThis.crypto.subtle.digest('SHA-256', buffer);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/**
 * The arrays of a binary file as the document declares them. Checks, in this order: the byte size, the SHA-256, then per array
 * (in offset order) alignment to 8, the bytes against dtype and shape, the extent against the file, and overlap with the
 * array before it.
 */
export async function parseBinary(
  file: string,
  binary: { bytes: number; sha256: string },
  decls: ArrayDecl[],
  buffer: ArrayBuffer,
): Promise<LoadedBundle> {
  if (buffer.byteLength !== binary.bytes) throw new BundleError(file, 'size', `the file has ${buffer.byteLength} bytes, the bundle declares ${binary.bytes}`);
  const digest = await sha256Hex(buffer);
  if (digest !== binary.sha256) throw new BundleError(file, 'hash', `the SHA-256 of the file is ${digest}, the bundle declares ${binary.sha256}`);
  const arrays = new Map<string, { decl: ArrayDecl; data: TypedArr }>();
  let previousEnd = 0;
  for (const decl of [...decls].sort((a, b) => a.offset - b.offset)) {
    if (arrays.has(decl.name)) throw new BundleError(file, 'duplicate', `the array ${decl.name} is declared twice`);
    if (decl.offset % 8 !== 0) throw new BundleError(file, 'alignment', `the array ${decl.name} starts at byte ${decl.offset}, not a multiple of 8`);
    const count = decl.shape.reduce((p, n) => p * n, 1);
    if (decl.bytes !== count * ITEM_BYTES[decl.dtype]) throw new BundleError(file, 'shape', `the array ${decl.name} declares ${decl.bytes} bytes for ${count} ${decl.dtype} values`);
    if (decl.offset < 0 || decl.offset + decl.bytes > buffer.byteLength) throw new BundleError(file, 'bounds', `the array ${decl.name} (bytes ${decl.offset} to ${decl.offset + decl.bytes}) lies outside the ${buffer.byteLength} bytes of the file`);
    if (decl.offset < previousEnd) throw new BundleError(file, 'overlap', `the array ${decl.name} starts at byte ${decl.offset}, inside the array before it`);
    previousEnd = decl.offset + decl.bytes;
    arrays.set(decl.name, { decl, data: new CTOR[decl.dtype](buffer, decl.offset, count) });
  }
  // names in the order the document gives them
  const ordered = new Map<string, { decl: ArrayDecl; data: TypedArr }>();
  for (const decl of decls) ordered.set(decl.name, arrays.get(decl.name)!);
  return new LoadedBundle(file, ordered);
}
