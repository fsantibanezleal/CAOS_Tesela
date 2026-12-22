// Test support: the committed bundles and recovery fixtures read from the working tree (node only; no component imports it).
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { parseBinary, type LoadedBundle } from './bundle';
import type { CaseBundle, RecoveryFixture } from './contract.types';

export const BAKE = new URL('../../../data/derived/', import.meta.url);
export const PROVIDER = new URL('../../../docs/contracts/fixtures/data/derived/', import.meta.url);

export interface DiskCase {
  label: string;
  caseId: string;
  tag: string;
  root: URL;
}

/** Every `<case>/<tag>/bundle.json` under a derived root, in name order. */
export function committedBundles(root: URL): DiskCase[] {
  const out: DiskCase[] = [];
  const dir = (rel: string) => new URL(rel, root);
  for (const caseId of readdirSync(dir('.')).sort()) {
    if (caseId === 'manifests' || !existsSync(dir(`${caseId}/`)) || caseId.endsWith('.json')) continue;
    for (const tag of readdirSync(dir(`${caseId}/`)).sort()) {
      if (existsSync(dir(`${caseId}/${tag}/bundle.json`))) out.push({ label: `${caseId}/${tag}`, caseId, tag, root });
    }
  }
  return out;
}

export const readJson = <T>(root: URL, rel: string): T => JSON.parse(readFileSync(new URL(rel, root), 'utf8')) as T;

export function toArrayBuffer(buf: Buffer): ArrayBuffer {
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer;
}

export async function readBundle(c: DiskCase): Promise<{ doc: CaseBundle; fixture: RecoveryFixture; bundle: LoadedBundle }> {
  const doc = readJson<CaseBundle>(c.root, `${c.caseId}/${c.tag}/bundle.json`);
  const fixture = readJson<RecoveryFixture>(c.root, `${c.caseId}/${c.tag}/recovery.json`);
  const bin = toArrayBuffer(readFileSync(new URL(doc.binary.path, c.root)));
  const bundle = await parseBinary(doc.binary.path, doc.binary, doc.arrays, bin);
  return { doc, fixture, bundle };
}
