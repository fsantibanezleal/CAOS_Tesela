// The registry of case write-ups. A case whose id is absent here has no write-up and the Context slot says so.
import type { CaseWriteup } from './types';
import { trl2d } from './trl2d';

export const WRITEUPS: Record<string, CaseWriteup> = { [trl2d.caseId]: trl2d };

export const writeupOf = (caseId: string): CaseWriteup | null => WRITEUPS[caseId] ?? null;
