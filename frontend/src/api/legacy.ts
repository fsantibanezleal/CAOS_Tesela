// The template's SIR example shapes that Benchmark and Experiments still read until the documentation unit (U8b)
// rewrites them with engine/sir.ts. Tesela bakes no SIR trace, so the loader below never fetches one: it reports the page
// as not available yet, with the reason, through the same declared state every artifact reader uses. U8b deletes this file
// and the re-export in artifacts.ts.
import { ArtifactUnavailable } from './artifacts';
import type { CaseParams, GateVerdict, Text, Trace } from '../lib/contract.types';

export interface LegacyManifest {
  case_id: string;
  title: Text;
  category: Text;
  real_or_synthetic: string;
  expected_band: Text;
  engine: { package: string; version: string; model: string };
  params: CaseParams;
  seed: number;
  artifact: { path: string; format: string; trace_schema: string; bytes: number };
  lane: string;
  gate: GateVerdict;
  flags: Record<string, string>[];
  metrics: Record<string, number>;
  models: Record<string, string>;
  expect: Record<string, number[]>;
}

export interface CaseData {
  manifest: LegacyManifest;
  trace: Trace;
}

export interface LegacyCases {
  index: unknown;
  cases: CaseData[];
  absent: { caseId: string; title: Text; reason: Text }[];
}

/** The template's cross-case pages are not available: they are rewritten for Tesela's contracts by U8b. */
export async function loadLegacyCases(_signal?: AbortSignal): Promise<LegacyCases> {
  throw new ArtifactUnavailable('pages/legacy', {
    en: 'This page still reads the template example and is being rewritten for the measured results of this product.',
    es: 'Esta página aún lee el ejemplo de la plantilla y se está reescribiendo con los resultados medidos de este producto.',
  });
}
