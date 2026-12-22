// The registry of case write-ups. A case whose id is absent here has no write-up and the Context slot says so.
import type { CaseWriteup } from './types';
import { airfrans } from './airfrans';
import { cavity } from './cavity';
import { darcy } from './darcy';
import { diffreact } from './diffreact';
import { era5 } from './era5';
import { isabel } from './isabel';
import { miranda } from './miranda';
import { nyx } from './nyx';
import { swe } from './swe';
import { trl2d } from './trl2d';

const ALL: CaseWriteup[] = [trl2d, darcy, swe, diffreact, cavity, era5, airfrans, nyx, miranda, isabel];

export const WRITEUPS: Record<string, CaseWriteup> = Object.fromEntries(ALL.map((w) => [w.caseId, w]));

export const writeupOf = (caseId: string): CaseWriteup | null => WRITEUPS[caseId] ?? null;
