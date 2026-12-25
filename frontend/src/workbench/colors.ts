// The two colour maps of the field views, built once as 256-entry tables of packed pixels (0xAABBGGRR, little endian, the
// layout of an ImageData's Uint32Array). The field is drawn with a perceptually uniform sequential map (viridis, which holds
// in both themes, interactive-visualization-rubric s4), the error with a diverging map that is neutral at zero (the
// blue-orange map of ColorBrewer's RdBu family, safe for the common colour-vision deficiencies). Both come with their stops so
// the legend of a view is drawn from the same numbers as the field.
export const VIRIDIS_STOPS = ['#440154', '#482878', '#3e4989', '#31688e', '#26828e', '#1f9e89', '#35b779', '#6ece58', '#b5de2b', '#fde725'];
export const DIVERGING_STOPS = ['#2166ac', '#67a9cf', '#d1e5f0', '#f7f7f7', '#fddbc7', '#ef8a62', '#b2182b'];

const rgb = (hex: string): [number, number, number] => [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];

export const pack = (r: number, g: number, b: number, a = 255): number => ((a << 24) | (b << 16) | (g << 8) | r) >>> 0;

/** A 256-entry table interpolated linearly between the stops. */
export function makeLut(stops: string[]): Uint32Array {
  const colors = stops.map(rgb);
  const lut = new Uint32Array(256);
  for (let i = 0; i < 256; i += 1) {
    const x = (i / 255) * (colors.length - 1);
    const k = Math.min(colors.length - 2, Math.floor(x));
    const f = x - k;
    const [r0, g0, b0] = colors[k];
    const [r1, g1, b1] = colors[k + 1];
    lut[i] = pack(Math.round(r0 + (r1 - r0) * f), Math.round(g0 + (g1 - g0) * f), Math.round(b0 + (b1 - b0) * f));
  }
  return lut;
}

export const VIRIDIS = makeLut(VIRIDIS_STOPS);
export const DIVERGING = makeLut(DIVERGING_STOPS);

/** The table index of a value on [lo, hi]; out of range clamps, NaN is the middle. */
export function lutIndex(v: number, lo: number, hi: number): number {
  if (!(hi > lo) || Number.isNaN(v)) return 127;
  const x = Math.round(((v - lo) / (hi - lo)) * 255);
  return x < 0 ? 0 : x > 255 ? 255 : x;
}

/** The CSS gradient of a map, for the legend bar beside a view. */
export const cssGradient = (stops: string[]): string => `linear-gradient(to right, ${stops.join(', ')})`;

// The candidates of the tree guard: the kept bar stands out, the others are quiet; both follow the theme.
export const BAR_KEPT = 'var(--color-accent)';
export const BAR_OTHER = 'var(--color-fg-faint)';
export const BAR_MAP = 'var(--color-fg-subtle)';

// Categorical colours of the classes of the residual (the Okabe-Ito set, safe for the common colour-vision deficiencies, and a
// brown). A published field has at most 8 classes; the format allows 64, which repeat the set in seven further shades.
export const CLASS_COLORS = ['#0072b2', '#e69f00', '#009e73', '#cc79a7', '#56b4e9', '#d55e00', '#f0e442', '#8c564b'];
const SHADES: [number, number][] = [[0, 0], [0, 0.4], [255, 0.4], [0, 0.6], [255, 0.6], [0, 0.2], [255, 0.2], [0, 0.75]];

/** The colour of class k as red, green and blue. */
export function classRgb(k: number): [number, number, number] {
  const [toward, share] = SHADES[Math.floor(k / CLASS_COLORS.length) % SHADES.length];
  return rgb(CLASS_COLORS[k % CLASS_COLORS.length]).map((c) => Math.round(c + (toward - c) * share)) as [number, number, number];
}

export const classCss = (k: number): string => `rgb(${classRgb(k).join(', ')})`;

/** A table whose entry k is the colour of class k: paint with lo = 0 and hi = 255. */
export const CLASS_LUT = Uint32Array.from({ length: 256 }, (_, k) => pack(...classRgb(k % 64)));
