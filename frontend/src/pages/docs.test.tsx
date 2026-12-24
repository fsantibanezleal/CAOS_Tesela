import type React from 'react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToString } from 'react-dom/server';
import { setTestLang, shellWithLang } from '../test-lang';
import { Coverage, Metrics, Protocol, Questions, Statistics } from './Experiments';
import { Architecture, Contracts, CONTRACTS, Deployment, Engine, LiveRecovery, Lanes, PipelineStages, Reproducibility, STAGES } from './Implementation';
import { TechnicalView } from './Introduction';
import { METHOD_SECTIONS } from './Methodology';
import { FIXTURE_MATRIX } from './matrix.fixture';

vi.mock('@fasl-work/caos-app-shell', async (orig) => shellWithLang(orig as never));

const root = resolve(__dirname, '../../..');
const read = (p: string) => readFileSync(resolve(root, p), 'utf8');
const strip = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&[a-z#0-9]+;/g, ' ');
const TIER = /\b(classical|state of the art|state-of-the-art|SOTA|BS-\d|estado del arte|cl[aá]sic[oa]s?)\b/i;
const PATHISH = /(\b[\w-]+\/[\w-]+\.(py|ts|tsx|json|md)\b|data-pipeline|frontend\/|\.\.\/)/;

const ready = (data: unknown) => ({ state: 'ready', data }) as never;
const sections = (): [string, () => React.ReactElement][] => [
  ...Object.entries(METHOD_SECTIONS).map(([k, C]) => [`Methodology ${k}`, () => <C />] as [string, () => React.ReactElement]),
  ['Introduction technical view', () => <TechnicalView />],
  ['Implementation architecture', () => <Architecture />],
  ['Implementation stages', () => <PipelineStages />],
  ['Implementation engine', () => <Engine />],
  ['Implementation lanes', () => <Lanes />],
  ['Implementation contracts', () => <Contracts />],
  ['Implementation live recovery', () => <LiveRecovery />],
  ['Implementation reproducibility', () => <Reproducibility />],
  ['Implementation deployment', () => <Deployment />],
  ['Experiments questions', () => <Questions />],
  ['Experiments metrics', () => <Metrics />],
  ['Experiments protocol', () => <Protocol />],
  ['Experiments statistics', () => <Statistics />],
  ['Experiments coverage', () => <Coverage matrix={ready(FIXTURE_MATRIX)} />],
];

describe.each(['en', 'es'] as const)('the documentation sections (%s)', (lang) => {
  beforeEach(() => setTestLang(lang));

  it.each(sections())('%s renders with text, no tier word, no path, no dash or arrow', (_name, render) => {
    const html = renderToString(render());
    const text = strip(html);
    expect(text.split(/\s+/).length).toBeGreaterThan(60);
    expect(text).not.toMatch(TIER);
    expect(text).not.toMatch(PATHISH);
    expect(html).not.toMatch(/#[0-9a-fA-F]{6}\b/);
  });
});

describe.each(['en', 'es'] as const)('the statistics section states the run rule (%s)', (lang) => {
  beforeEach(() => setTestLang(lang));

  it('says what a run is, why it is the unit, the run bootstrap, one pair per run and the single volume', () => {
    const text = strip(renderToString(<Statistics />));
    const phrases = lang === 'es'
      ? ['Una corrida es', 'se parecen entre sí', 'remuestrea corridas', 'un par por corrida', 'un solo volumen']
      : ['A run is', 'resemble each other', 'resamples runs', 'one pair per run', 'one volume'];
    for (const p of phrases) expect(text).toContain(p);
    expect(text).not.toMatch(/resample[s]? (the )?fields|remuestre[a-z]* (los )?campos/i);
  });
});

describe('the sources carry no em-dash, arrow or emoji in their prose', () => {
  it.each(['Introduction', 'Methodology', 'Implementation', 'Experiments', 'Benchmark', 'matrix'])('%s', (name) => {
    expect(read(`frontend/src/pages/${name}.tsx`)).not.toMatch(/[\u2014\u2192\u2190\u21d2\u{1F300}-\u{1FAFF}]/u);
  });
});

describe('the numbers the prose types are the numbers of the code', () => {
  const bounds = read('data-pipeline/pipeline/bounds.py');
  const stats = read('data-pipeline/pipeline/stats.py');
  const experiments = read('frontend/src/pages/Experiments.tsx');
  it('the region block, the tolerance share, the bootstrap size and the seed', () => {
    const block = Number(/^BLOCK = (\d+)/m.exec(bounds)?.[1]);
    const share = Number(/^TAU_SHARE = ([\d.]+)/m.exec(bounds)?.[1]);
    const resamples = Number(/^N_RESAMPLES = (\d+)/m.exec(stats)?.[1]);
    expect(block).toBe(16);
    expect(share).toBe(0.01);
    expect(resamples).toBe(2000);
    expect(Number(/^BOOTSTRAP_SEED = (\d+)/m.exec(stats)?.[1])).toBe(0);
    expect(experiments).toContain(`${block} by ${block}`);
    expect(experiments).toContain(`${resamples} bootstrap resamples`);
    expect(experiments).toContain(String(share));
  });
});

describe('the contracts listed on the Implementation page are the catalog', () => {
  const catalog = read('docs/contracts/catalog.md');
  const table = catalog.slice(catalog.indexOf('## Contracts'), catalog.indexOf('## Missing-data states'));
  const rows = [...table.matchAll(/^\| ([a-z-]+) \| (\d+\.\d+\.\d+) \|/gm)].map((m) => [m[1], m[2]]);
  it('lists the same ids and versions, in the same order', () => {
    expect(CONTRACTS.map((c) => [c.id, c.version])).toEqual(rows);
  });
  it('lists the stages of the pipeline run', () => {
    expect(STAGES.map((s) => s.id)).toEqual(['ingest', 'preprocess', 'split', 'train', 'infer', 'evaluate', 'export', 'validate']);
  });
});

describe('the architecture modal', () => {
  it('has five tabs, each with both languages and no hex colour', async () => {
    const { architecture } = await import('../architecture/index');
    expect(architecture.tabs.length).toBeGreaterThanOrEqual(5);
    for (const tab of architecture.tabs) {
      expect(tab.svg).toContain('l-en');
      expect(tab.svg).toContain('l-es');
      expect(tab.svg).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
      expect(tab.body_en.length).toBeGreaterThan(100);
      expect(tab.body_es.length).toBeGreaterThan(100);
      expect(tab.svg + tab.body_en + tab.body_es).not.toMatch(TIER);
    }
  });
});
