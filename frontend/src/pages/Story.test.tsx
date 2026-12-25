import { describe, expect, it } from 'vitest';
import { PHONE_DRAWING_FLOOR, STORY_STEPS, anchorInDrawing, storyNumbers, storyStageFloor } from './Story';

describe('the story stage maps a callout anchor into the drawing under the measured band', () => {
  it('keeps the anchor before the band is measured', () => {
    expect(anchorInDrawing({ x: 0.55, y: 0.2 }, 0, 620)).toEqual({ x: 0.55, y: 0.2 });
    expect(anchorInDrawing({ x: 0.55, y: 0.2 }, 180, 0)).toEqual({ x: 0.55, y: 0.2 });
  });

  it('puts the top of the drawing at the bottom of the band and keeps x', () => {
    expect(anchorInDrawing({ x: 0.3, y: 0 }, 200, 620)).toEqual({ x: 0.3, y: 200 / 620 });
    expect(anchorInDrawing({ x: 0.3, y: 1 }, 200, 620).y).toBeCloseTo(1, 12);
  });

  it('never lands an anchor inside the band, whatever its fraction', () => {
    for (const band of [86, 130, 212, 300]) for (const y of [0, 0.05, 0.2, 0.5, 0.86]) {
      expect(anchorInDrawing({ x: 0.5, y }, band, 620).y * 620).toBeGreaterThanOrEqual(band);
    }
  });

  it('leaves the anchor alone when the band would take the whole stage', () => {
    expect(anchorInDrawing({ x: 0.5, y: 0.4 }, 700, 620)).toEqual({ x: 0.5, y: 0.4 });
  });

  it('adversarial: an anchor read as a fraction of the whole stage falls under a card; mapped into the drawing it never does', () => {
    // the 0.15.006 candidate: the infected peak at y 0.2 of a 620 px phone stage, under a 212 px band of two card rows
    const stage = 620, band = 212, anchor = { x: 0.55, y: 0.2 };
    expect(anchor.y * stage).toBeLessThan(band);
    expect(anchorInDrawing(anchor, band, stage).y * stage).toBeGreaterThanOrEqual(band);
  });
});

describe('the phone stage floor follows the measured band', () => {
  it('is 620 px before the band is measured and keeps the drawing floor under any band', () => {
    expect(storyStageFloor(0)).toBe(620);
    for (const band of [120, 212, 286, 380]) expect(storyStageFloor(band) - band).toBeGreaterThanOrEqual(PHONE_DRAWING_FLOOR);
  });

  it('stays within the shell bounds of 300 to 900 px', () => {
    expect(storyStageFloor(600)).toBe(900);
    expect(Number.isInteger(storyStageFloor(212.4))).toBe(true);
  });
});

describe('the story numbers come from the artifacts', () => {
  it('names the five steps of the story in order', () => {
    expect(STORY_STEPS).toEqual(['measure', 'describe', 'recover', 'certify', 'decide']);
  });

  it('reads eps, tau, bits and the recovery checks from the bundle and the live lane, not from constants', async () => {
    const { syntheticBundle } = await import('../workbench/synthetic');
    const { computeLive } = await import('../workbench/case-state');
    const { data, matrix } = await syntheticBundle();
    const live = computeLive(data, 0.01);
    const nums = storyNumbers({ tag: data.tag, data: { state: 'ready', data }, manifest: { state: 'ready', data: data.manifest }, matrix: { state: 'ready', data: matrix }, live });
    expect(nums).not.toBeNull();
    expect(nums!.eps).toBe(data.doc.bound.eps);
    expect(nums!.tau).toBe(data.doc.bound.tau);
    expect(nums!.nValues).toBe(data.doc.domain.n_values);
    expect(nums!.bitsPerValue).toBeCloseTo(data.doc.description.streams.reduce((s, x) => s + x.bits, 0) / data.doc.domain.n_values, 12);
    expect(nums!.maxErrOverEps).toBe(live.check.maxErrOverEps);
    expect(nums!.nRegions).toBe(data.bundle.decl('offsets').shape[0]);
    // the certify step: regions certified, offsets tried per region, the median number that conserve
    expect(nums!.nCertified).toBe(nums!.nRegions - live.failed.length);
    expect(nums!.offsetsPerRegion).toBe(live.k);
    expect(nums!.medianConserving).toBeGreaterThan(0);
    expect(nums!.medianConserving).toBeLessThanOrEqual(live.k!);
    // the largest region integral is the source's, from the truth, the weights and the labels
    const truth = data.bundle.values('truth');
    const weights = data.bundle.values('weights');
    const labels = data.bundle.raw('labels');
    const sums = [0, 1, 2, 3].map((r) => Array.from(labels.keys()).filter((i) => labels[i] === r).reduce((t, i) => t + weights[i] * truth[i], 0));
    expect(nums!.largestIntegral).toBeCloseTo(Math.max(...sums.map(Math.abs)), 10);
    // changing the bound in the bundle changes the number the story shows
    const other = { ...data, doc: { ...data.doc, bound: { ...data.doc.bound, eps: 7.5 } } };
    expect(storyNumbers({ tag: data.tag, data: { state: 'ready', data: other }, manifest: { state: 'ready', data: data.manifest }, matrix: { state: 'ready', data: matrix }, live })!.eps).toBe(7.5);
  });

  it('is null while any artifact is still loading', () => {
    expect(storyNumbers({ tag: 'e1e-2', data: { state: 'loading' }, manifest: { state: 'loading' }, matrix: { state: 'loading' }, live: null })).toBeNull();
  });
});
