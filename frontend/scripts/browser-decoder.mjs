// The browser decoder platform, run by node: for every recovery fixture under a directory (the layout of recovery-fixture
// 2.0.0: <sample>.json, its arrays in the <sample>.bin it names, plus the field's `truth` array) it recovers the field with the
// SAME code the web ships, by the mechanism of the document: `decodeOffsets` (src/engine/offsets.ts) or `projectK1`
// (src/engine/recovery.ts), loaded through node's own type stripping (this file defines neither), measures the result against the truth with the web's `checkRecovery`, and prints one JSON document:
//
//   { "results": [{ "key": "<method>/<bound>/<sample>", "mechanism": "offset" or "projection", "max_err_over_eps": x, "integral_err_over_tau": y,
//                   "max_diff_expected": d, "tolerance": delta }, ...],
//     "failures": [{ "key": "...", "error": "..." }, ...] }
//
// A fixture that cannot be decoded is a failure of the platform, named in `failures` and in the exit code (1); it is never skipped.
// Usage: node frontend/scripts/browser-decoder.mjs <directory>
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const { projectK1, checkRecovery } = await import(pathToFileURL(join(here, '..', 'src', 'engine', 'recovery.ts')).href);
const { decodeOffsets } = await import(pathToFileURL(join(here, '..', 'src', 'engine', 'offsets.ts')).href);

const DTYPES = { float64: Float64Array, float32: Float32Array, int32: Int32Array, uint32: Uint32Array, uint16: Uint16Array, uint8: Uint8Array };

function* fixtures(dir) {
  for (const name of readdirSync(dir).sort()) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* fixtures(path);
    else if (name.endsWith('.json')) yield path;
  }
}

/** One named array of the binary file, decoded (origin + scale * stored for a scaled integer array) as float64 or its own type. */
function readArray(bin, decl, scaled) {
  const T = DTYPES[decl.dtype];
  if (!T) throw new Error(`array ${decl.name}: unsupported dtype ${decl.dtype}`);
  const raw = new T(bin.buffer.slice(bin.byteOffset + decl.offset, bin.byteOffset + decl.offset + decl.bytes));
  if (!scaled || decl.scale === null) return raw;
  const out = new Float64Array(raw.length);
  const origin = decl.origin ?? 0;
  for (let i = 0; i < raw.length; i += 1) out[i] = origin + decl.scale * raw[i];
  return out;
}

function decode(jsonPath) {
  const fx = JSON.parse(readFileSync(jsonPath, 'utf8'));
  const bin = readFileSync(join(dirname(jsonPath), fx.binary.path));
  if (bin.length !== fx.binary.bytes) throw new Error(`the binary file has ${bin.length} bytes, the fixture says ${fx.binary.bytes}`);
  const digest = createHash('sha256').update(bin).digest('hex');
  if (digest !== fx.binary.sha256) throw new Error(`the SHA-256 of the binary file is ${digest}, the fixture says ${fx.binary.sha256}`);
  const decl = Object.fromEntries(fx.arrays.map((a) => [a.name, a]));
  if (fx.mechanism !== 'offset' && fx.mechanism !== 'projection') throw new Error(`unknown mechanism ${fx.mechanism}`);
  const offset = fx.mechanism === 'offset';
  const needed = offset ? ['prediction', 'residual.codes', 'offsets'] : ['v0', 'box', 'targets'];
  for (const need of [...needed, 'weights', 'labels', 'expected_v', 'truth']) {
    if (!decl[need]) throw new Error(`the fixture has no array ${need}`);
  }
  const get = (name, scaled = false) => readArray(bin, decl[name], scaled);
  const weights = get('weights', true);
  const labels = get('labels');
  let v;
  let targets;
  if (offset) {
    v = decodeOffsets({ prediction: get('prediction'), codes: get('residual.codes'), offsets: get('offsets'), labels, step: fx.step, offsetCount: fx.offset_count });
    targets = new Float64Array(fx.n_regions); // no target is transmitted: the integrals are checked against the truth
  } else {
    targets = get('targets');
    ({ v } = projectK1({ v0: get('v0'), box: get('box', true), weights, labels, targets, nRegions: fx.n_regions }));
  }
  const truth = get('truth');
  const check = checkRecovery(v, truth, fx.bound.eps, weights, labels, targets, fx.bound.tau);
  if (!Number.isFinite(check.maxErrOverEps) || !Number.isFinite(check.integralErrOverTau)) throw new Error('the decoded field holds a value that is not finite');
  const expected = get('expected_v');
  let diff = 0;
  for (let i = 0; i < v.length; i += 1) diff = Math.max(diff, Math.abs(v[i] - expected[i]));
  return { mechanism: fx.mechanism, max_err_over_eps: check.maxErrOverEps, integral_err_over_tau: check.integralErrOverTau, max_diff_expected: diff, tolerance: fx.tolerance };
}

const dir = process.argv[2];
if (!dir) {
  console.error('usage: node browser-decoder.mjs <directory>');
  process.exit(2);
}
const results = [];
const failures = [];
for (const path of fixtures(dir)) {
  const key = relative(dir, path).split(sep).join('/').replace(/\.json$/, '');
  try {
    results.push({ key, ...decode(path) });
  } catch (err) {
    failures.push({ key, error: String(err && err.message ? err.message : err) });
  }
}
process.stdout.write(`${JSON.stringify({ results, failures })}\n`);
process.exit(failures.length ? 1 : 0);
