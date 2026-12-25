// The live lane against the engine's own recovery (the provider tree, recovery-fixture 2.0.0): at the published tolerance the
// browser reproduces expected_v with no difference; at every other tolerance both guarantees hold and the offset of a region is
// the conserving one nearest to the encoder's own; without a fixture the committed field is a labelled replay.
import { describe, expect, it } from 'vitest';
import type { BundleData } from '../api/artifacts';
import { offsetTable, regionErrors, tauPrime } from '../engine/offsets';
import { PROVIDER, readBundle, readJson } from '../lib/bundle.disk';
import type { CaseManifest } from '../lib/contract.types';
import { computeLive, conservingCounts, parseTolerance, PUBLISHED_SHARE, TOLERANCE_SHARES } from './case-state';
import { syntheticBundle } from './synthetic';

async function provider(): Promise<BundleData> {
  const { doc, fixture, bundle } = await readBundle({ label: 'fx-grid/e1e-3', caseId: 'fx-grid', tag: 'e1e-3', root: PROVIDER });
  return { manifest: readJson<CaseManifest>(PROVIDER, 'manifests/fx-grid.json'), tag: 'e1e-3', doc, bundle, fixture, fixtureReason: null };
}

const maxDiff = (a: ArrayLike<number>, b: ArrayLike<number>) => Array.from(a).reduce((m, x, i) => Math.max(m, Math.abs(x - b[i])), 0);
const published = PUBLISHED_SHARE;

describe('the tolerance of the deep link', () => {
  it('is one of the five shares, and an unknown value falls back to the published one', () => {
    expect(TOLERANCE_SHARES).toEqual([0.3, 0.1, 0.03, 0.01, 0.003]);
    expect(published).toBe(0.01);
    expect(parseTolerance('0.003')).toBe(0.003);
    for (const bad of [null, '', '0.5', 'x']) expect(parseTolerance(bad)).toBe(0.01);
  });
});

describe.each([['the engine fixture', provider], ['the synthetic bundle', async () => (await syntheticBundle()).data]] as const)('the live lane on %s', (_name, load) => {
  it('at the published tolerance equals expected_v bit for bit and says so', async () => {
    const data = await load();
    const live = computeLive(data, published);
    expect(live.replayed).toBe(false);
    expect(maxDiff(live.v, data.bundle.values('expected_v'))).toBe(0);
    expect(live.engine).toBe(true);
    expect(live.k).toBe(data.fixture!.offset_count);
    expect(Array.from(live.offsets!)).toEqual(Array.from(data.bundle.raw('offsets')));
    expect(live.tau).toBe(data.doc.bound.tau);
  });

  it.each(TOLERANCE_SHARES)('at the share %f both guarantees hold', async (share) => {
    const data = await load();
    const live = computeLive(data, share);
    expect(live.share).toBe(share);
    expect(live.tau).toBeCloseTo((data.doc.bound.tau * share) / published, 14);
    expect(live.failed).toEqual([]);
    expect(live.check.maxErrOverEps).toBeLessThanOrEqual(1);
    expect(live.check.integralErrOverTau).toBeLessThanOrEqual(1);
    expect(live.check.violatingValues).toBe(0);
    expect(live.check.violatingRegions).toBe(0);
    if (share !== published) expect(live.engine).toBeNull();
  });

  it('at another share takes, in each region, the conserving offset nearest to the encoder own', async () => {
    const data = await load();
    const live = computeLive(data, 0.003);
    const fx = data.fixture!;
    const own = offsetTable(fx.step!, fx.offset_count!);
    const table = offsetTable(fx.step!, live.k!);
    const truth = data.bundle.values('truth');
    const prediction = data.bundle.values('prediction');
    const weights = data.bundle.values('weights');
    const labels = data.bundle.raw('labels');
    const nRegions = live.offsets!.length;
    const wk = new Array<number>(nRegions).fill(0);
    const count = new Array<number>(nRegions).fill(0);
    for (let i = 0; i < labels.length; i += 1) { wk[labels[i]] += weights[i]; count[labels[i]] += 1; }
    const tauP = tauPrime({ tau: live.tau, delta: data.doc.bound.delta, eps: data.doc.bound.eps, vmin: data.doc.variable.min, vmax: data.doc.variable.max, nMax: Math.max(...count), wMax: Math.max(...wk) });
    expect(live.k).toBe(Math.floor((data.doc.bound.eps_q * Math.max(...wk)) / tauP) + 1);
    for (let r = 0; r < nRegions; r += 1) {
      const indices = Array.from(labels.keys()).filter((i) => labels[i] === r);
      const e = regionErrors({ truth, prediction, weights, indices }, fx.step!, live.k!);
      const target = own[data.bundle.raw('offsets')[r]];
      const conserving = Array.from(e.keys()).filter((j) => Math.abs(e[j]) <= tauP);
      const nearest = conserving.reduce((a, j) => (Math.abs(table[j] - target) < Math.abs(table[a] - target) ? j : a), conserving[0]);
      expect(live.offsets![r]).toBe(nearest);
    }
  });

  it('counts, per region, the offsets that conserve it', async () => {
    const live = computeLive(await load(), published);
    const counts = conservingCounts(live);
    expect(counts).toHaveLength(live.offsets!.length);
    expect(Math.min(...counts!)).toBeGreaterThan(0);
    expect(Math.max(...counts!)).toBeLessThanOrEqual(live.k!);
    expect(conservingCounts(live)).toBe(counts);
  });
});

describe('the replay lane', () => {
  it('without the recovery fixture shows the committed field at the published tolerance, labelled as replayed', async () => {
    const data = await provider();
    const live = computeLive({ ...data, fixture: null }, 0.3);
    expect(live.replayed).toBe(true);
    expect(live.share).toBe(published);
    expect(live.k).toBeNull();
    expect(live.engine).toBeNull();
    expect(maxDiff(live.v, data.bundle.values('recovered'))).toBe(0);
    expect(live.check.maxErrOverEps).toBeLessThanOrEqual(1);
  });
});
