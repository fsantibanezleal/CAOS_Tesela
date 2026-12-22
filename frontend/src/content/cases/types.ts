// The write-up of one case, shown in the workbench's Context slot: what the data is, its variables, the formalization of what
// is coded, the scope and assumptions, what each view shows on it and how to read and use them. Every case with a write-up
// registers a module in ./index; a case without one is declared unavailable in the slot, naming the missing module.
import type { ReactNode } from 'react';
import type { CaseManifest } from '../../lib/contract.types';

export type Lang = 'en' | 'es';

export interface CaseSection {
  id: 'problem' | 'variables' | 'formalization' | 'scope' | 'variants' | 'reading';
  title: { en: string; es: string };
  /** The body in each language; it may read numbers of the case from its manifest, never hold them as constants. */
  body: (manifest: CaseManifest, lang: Lang) => ReactNode;
}

export interface CaseWriteup {
  caseId: string;
  sections: CaseSection[];
}

/** The six sections every write-up carries, in order. */
export const SECTION_IDS: CaseSection['id'][] = ['problem', 'variables', 'formalization', 'scope', 'variants', 'reading'];
