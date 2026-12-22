// The pure rules behind the views, against hand-computed numbers on the synthetic bundle (every 1.1.0 array, built here)
// and against the committed trl2d bundle (which lacks the arrays the export stage writes later).
import { describe, expect, it } from 'vitest';
import { BAKE, readBundle } from '../lib/bundle.disk';
import type { BundleData } from '../api/artifacts';
import { PREFIX_ERRORS, syntheticBundle, syntheticMatrix } from './synthetic';
import {
  availability,
  decisionRows,
  formatSelection,
  parseSelection,
  patchLayers,
  prefixBand,
  prefixMeasured,
  pruneNodes,
  rdCurves,
  regionStats,
  sortRows,
  spectrumRatios,
  streamBreakdown,
  type Requirement,
} from './logic';

const names = (rows: { method_id: string }[]) => rows.map((r) => r.method_id);

describe('V6: the requirement decides who qualifies, the lowest median bits per value is recommended', () => {
  const matrix = syntheticMatrix();
  const rec = (caseId: string, req: Requirement) => decisionRows(matrix, caseId, 'e1e-2', req);

  it('bound only: max error over eps at most 1', () => {
    const r = rec('a', 'bound');
    expect(names(r.rows.filter((x) => x.meets))).toEqual(['lorenzo', 'certified', 'tess']);
    expect(r.recommended).toBe('lorenzo');
  });
  it('bound and integrals: also integral error over tau at most 1', () => {
    const r = rec('a', 'integrals');
    expect(names(r.rows.filter((x) => x.meets))).toEqual(['certified', 'tess']);
    expect(r.recommended).toBe('tess');
  });
  it('prefix bounds: only methods whose descriptions carry certified prefixes', () => {
    const r = rec('a', 'prefixes');
    expect(names(r.rows.filter((x) => x.meets))).toEqual(['tess']);
    expect(r.recommended).toBe('tess');
  });
  it('a method that misses the bound is not recommended however few bits it spends', () => {
    const r = rec('a', 'bound');
    expect(r.rows.find((x) => x.method_id === 'lsq-projection')?.meets).toBe(false);
    expect(r.recommended).not.toBe('lsq-projection');
  });
  it('a metrics-only case is decided like any other, and no method meeting the requirement gives no recommendation', () => {
    expect(rec('m', 'bound').recommended).toBe('lorenzo');
    expect(rec('m', 'integrals').recommended).toBe('certified');
    const none = rec('m', 'prefixes');
    expect(none.recommended).toBeNull();
    expect(none.rows.every((x) => !x.meets)).toBe(true);
  });
  it('a not-applicable cell is not a row; the interval is the matrix interval', () => {
    const r = rec('m', 'bound');
    expect(names(r.rows)).not.toContain('tess');
    const l = rec('a', 'bound').rows.find((x) => x.method_id === 'lorenzo')!;
    expect([l.bpv.ci_low, l.bpv.median, l.bpv.ci_high]).toEqual([0.9, 1.0, 1.1]);
  });
  it('sorts by bits or by name', () => {
    const rows = rec('a', 'bound').rows;
    expect(names(sortRows(rows, 'bits', 'en'))).toEqual(['lsq-projection', 'lorenzo', 'tess', 'certified']);
    expect(names(sortRows(rows, 'name', 'en'))).toEqual(['certified', 'lsq-projection', 'lorenzo', 'tess']);
  });
});

describe('V3: one curve per method across the bounds', () => {
  it('reads bits per value and the distortion of the measured cells, by bound from loosest to tightest', () => {
    const m = syntheticMatrix();
    m.bounds.push({ tag: 'e1e-3', bound_rel: 0.001 });
    m.cells.push({ ...m.cells[0], bound: 'e1e-3', bpv: { median: 2, ci_low: 1.9, ci_high: 2.1 }, max_err_over_eps: 0.5 });
    const curves = rdCurves(m, 'a', 'max-err');
    const lorenzo = curves.find((c) => c.method_id === 'lorenzo')!;
    expect(lorenzo.points.map((p) => [p.tag, p.x, p.y])).toEqual([['e1e-2', 1, 0.99], ['e1e-3', 2, 0.5]]);
    expect(rdCurves(m, 'a', 'rel-l2').find((c) => c.method_id === 'lorenzo')!.points[0].y).toBeCloseTo(0.01, 12);
    expect(names(curves)).toEqual(['lorenzo', 'lsq-projection', 'certified', 'tess']);
  });
});

describe('V4: the measured error of each prefix, computed live from the prefix arrays', () => {
  it('equals the hand-computed error of the construction, with the bits of the prefix and the field bound', async () => {
    const { data } = await syntheticBundle();
    const rows = prefixMeasured(data);
    expect(rows.map((r) => r.level)).toEqual([1, 2, 3]);
    rows.forEach((r, q) => {
      expect(r.measured).toBeCloseTo(PREFIX_ERRORS[q], 5);
      expect(r.bound).toBeCloseTo(PREFIX_ERRORS[q] * 1.2, 12);
      expect(r.bitsPerValue).toBeCloseTo(r.bits / 256, 12);
      expect(r.measured).toBeLessThanOrEqual(r.bound);
    });
  });
  it('the band of a selected patch is its tess.bounds row, and the field band without a patch', async () => {
    const { data } = await syntheticBundle();
    expect(prefixBand(data, null)).toEqual(data.doc.prefixes.map((p) => p.bound));
    expect(prefixBand(data, 5).map((b) => +b.toFixed(9))).toEqual(PREFIX_ERRORS.map((e) => +(e * 1.2).toFixed(9)));
  });
  it('the measured error inside one patch is at most the field error', async () => {
    const { data } = await syntheticBundle();
    const patch = prefixMeasured(data, { kind: 'leaf', id: 5 });
    patch.forEach((r, q) => expect(r.measured).toBeCloseTo(PREFIX_ERRORS[q], 5));
  });
});

describe('the declared state of a view names the arrays it lacks', () => {
  it('the committed trl2d bundle has no prefixes, tessellation, pruning, residual codes or spectra', async () => {
    const { doc, bundle, fixture } = await readBundle({ label: 'trl2d/e1e-3', caseId: 'trl2d', tag: 'e1e-3', root: BAKE });
    const data = { manifest: {} as BundleData['manifest'], tag: 'e1e-3', doc, bundle, fixture, fixtureReason: null } as BundleData;
    expect(availability('prefixes', data)).toEqual({ ok: false, missing: ['prefix.<q>'] });
    expect(availability('tessellation', data).missing).toEqual(['tess.rect', 'tess.bits']);
    expect(availability('pruning', data)).toEqual({ ok: false, missing: ['prune.parent', 'prune.depth', 'prune.j_leaf', 'prune.j_split', 'prune.leaf'] });
    expect(availability('spectrum', data).missing).toEqual(['spectrum.k', 'spectrum.truth', 'spectrum.certified']);
    expect(availability('geometry', data)).toEqual({ ok: true, missing: [] });
    expect(spectrumRatios(data)).toBeNull();
    expect(pruneNodes(data)).toBeNull();
  });
  it('the synthetic bundle holds every array, so every view is ready', async () => {
    const { data } = await syntheticBundle();
    for (const view of ['prefixes', 'tessellation', 'pruning', 'spectrum', 'geometry', 'patch'] as const) expect(availability(view, data)).toEqual({ ok: true, missing: [] });
  });
  it('removing one array names exactly it', async () => {
    const { data } = await syntheticBundle({ without: ['prefix.1', 'tess.bits'] });
    expect(availability('prefixes', data)).toEqual({ ok: false, missing: ['prefix.1'] });
    expect(availability('tessellation', data)).toEqual({ ok: false, missing: ['tess.bits'] });
  });
});

describe('V2: one patch in layers, each with its numbers', () => {
  it('lists the six layers in order, with the numbers of the patch', async () => {
    const { data } = await syntheticBundle();
    const layers = patchLayers(data, { kind: 'leaf', id: 5 }, null);
    expect(layers.map((l) => l.id)).toEqual(['gain', 'prefixes', 'residual', 'base', 'projected', 'integral']);
    expect(layers.every((l) => l.missing.length === 0)).toBe(true);
    const gain = layers[0].numbers;
    expect(gain[0].value).toBeCloseTo(10.5, 12);
    expect(gain[1].value).toBeCloseTo(0.55, 12);
    const base = layers[3].numbers.find((n) => n.id === 'box')!;
    expect(base.value).toBeCloseTo(0.05, 12);
    const integral = layers[5].numbers;
    expect(integral[0].id).toBe('target');
    expect(Math.abs(integral[0].value! - integral[1].value!)).toBeLessThan(1e-9);
  });
  it('a bundle without prefixes and tessellation lists those layers as absent, by name, and keeps the others', async () => {
    const { data } = await syntheticBundle({ without: ['prefix.*', 'tess.*', 'residual.codes'] });
    const layers = patchLayers(data, { kind: 'region', id: 0 }, null);
    const byId = Object.fromEntries(layers.map((l) => [l.id, l]));
    expect(byId.gain.missing).toEqual(['tess.mean', 'tess.gain']);
    expect(byId.prefixes.missing).toEqual(['prefix.<q>']);
    expect(byId.residual.missing).toEqual(['residual.codes']);
    expect(byId.base.missing).toEqual([]);
    expect(byId.projected.numbers.length).toBeGreaterThan(0);
  });
  it('the region of a patch holds its values: stats are over the region for a region and over the leaf for a leaf', async () => {
    const { data } = await syntheticBundle();
    expect(regionStats(data, { kind: 'region', id: 0 }).count).toBe(64);
    expect(regionStats(data, { kind: 'leaf', id: 5 }).count).toBe(16);
  });
  it('the selection round-trips through the URL form', () => {
    expect(formatSelection({ kind: 'leaf', id: 12 })).toBe('l12');
    expect(parseSelection('r3')).toEqual({ kind: 'region', id: 3 });
    expect(parseSelection('l12')).toEqual({ kind: 'leaf', id: 12 });
    expect(parseSelection('x1')).toBeNull();
    expect(parseSelection(null)).toBeNull();
  });
});

describe('V3 spectrum and V5 pruning read their arrays', () => {
  it('the spectrum ratio of each method is its power over the truth power', async () => {
    const { data } = await syntheticBundle();
    const s = spectrumRatios(data)!;
    expect(s.k).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    const certified = s.series.find((x) => x.method_id === 'certified')!;
    expect(certified.ratio[0]).toBeCloseTo(1.01, 12);
    expect(certified.ratio[7]).toBeCloseTo(1.5, 12);
    expect(s.series.find((x) => x.method_id === 'lorenzo')!.ratio[4]).toBeCloseTo(0.5, 12);
  });
  it('the pruning record is a tree with the two costs and the choice per node', async () => {
    const { data } = await syntheticBundle();
    const nodes = pruneNodes(data)!;
    expect(nodes.length).toBe(5);
    expect(nodes[0]).toMatchObject({ id: 0, parent: -1, depth: 0, jLeaf: 900, jSplit: 880, leaf: false });
    expect(nodes[2]).toMatchObject({ parent: 0, jLeaf: 220, jSplit: 190, leaf: false });
    expect(nodes.filter((n) => n.leaf).map((n) => n.id)).toEqual([1, 3, 4]);
  });
  it('the stream breakdown sums to the payload', async () => {
    const { data } = await syntheticBundle();
    const b = streamBreakdown(data.doc);
    expect(b.reduce((s, x) => s + x.bits, 0)).toBe(data.doc.description.payload_bits);
    expect(b[0].bitsPerValue).toBeCloseTo(700 / 256, 12);
  });
});
