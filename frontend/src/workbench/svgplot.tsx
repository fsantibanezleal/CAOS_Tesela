// A small SVG plane for the two views the shell's line chart does not draw: points with horizontal intervals on log axes (V3)
// and one dot-and-whisker row per method (V6). The viewBox is fixed, so the drawing scales with its card and its text keeps
// its proportions; ticks come from the shell's own rules (niceTicks, formatTicks), colours from the shell tokens.
import { formatTicks, niceTicks, type ShellColorToken } from '@fasl-work/caos-app-shell';

export type Lang = 'en' | 'es';

export interface Scale {
  (v: number): number;
  domain: [number, number];
  log: boolean;
}

export function makeScale(domain: [number, number], range: [number, number], log: boolean): Scale {
  const f = log ? Math.log10 : (x: number) => x;
  const [d0, d1] = [f(domain[0]), f(domain[1])];
  const k = (range[1] - range[0]) / (d1 - d0 || 1);
  const scale = ((v: number) => range[0] + (f(Math.max(v, log ? 1e-300 : -Infinity)) - d0) * k) as Scale;
  scale.domain = domain;
  scale.log = log;
  return scale;
}

/** Ticks of an axis: powers of ten (with 2 and 5 when the axis spans under two decades) on a log axis, round numbers otherwise. */
export function axisTicks(domain: [number, number], room: number, log: boolean): number[] {
  if (!log) return niceTicks(domain[0], domain[1], room, 46, 8).filter((t) => t >= domain[0] - 1e-12 && t <= domain[1] + 1e-12);
  const lo = Math.floor(Math.log10(domain[0]));
  const hi = Math.ceil(Math.log10(domain[1]));
  const out: number[] = [];
  const mult = hi - lo < 2 ? [1, 2, 5] : [1];
  for (let e = lo; e <= hi; e += 1) for (const m of mult) out.push(m * 10 ** e);
  const inside = out.filter((t) => t >= domain[0] * 0.999999 && t <= domain[1] * 1.000001);
  return inside.length >= 2 ? inside : [domain[0], domain[1]];
}

/** The padded domain of positive values, so a point never sits on the frame. */
export function paddedDomain(values: number[], log: boolean, include: number[] = []): [number, number] {
  const all = [...values, ...include].filter((v) => Number.isFinite(v) && (!log || v > 0));
  if (!all.length) return log ? [0.1, 10] : [0, 1];
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  if (log) return [lo / 1.6, hi * 1.6];
  const pad = (hi - lo || Math.abs(hi) || 1) * 0.08;
  return [Math.min(lo - pad, 0 > lo ? lo - pad : 0), hi + pad];
}

export interface AxisProps {
  scale: Scale;
  ticks: number[];
  lang: Lang;
  /** x: bottom axis at y; y: left axis at x. */
  orient: 'x' | 'y';
  at: number;
  from: number;
  to: number;
  title: string;
  /** The far side of the plot, for the grid lines. */
  far: number;
}

export function Axis({ scale, ticks, lang, orient, at, from, to, title, far }: AxisProps) {
  const labels = formatTicks(ticks, lang, { digits: 3 });
  const mid = (from + to) / 2;
  return (
    <g className="wb-axis" data-axis={orient}>
      {ticks.map((t, i) => {
        const p = scale(t);
        return orient === 'x' ? (
          <g key={t}>
            <line x1={p} x2={p} y1={at} y2={far} stroke="var(--color-border)" strokeWidth={0.6} />
            <text x={p} y={at + 14} textAnchor="middle" fontSize={11} fill="var(--color-fg-subtle)">{labels[i]}</text>
          </g>
        ) : (
          <g key={t}>
            <line x1={at} x2={far} y1={p} y2={p} stroke="var(--color-border)" strokeWidth={0.6} />
            <text x={at - 6} y={p + 4} textAnchor="end" fontSize={11} fill="var(--color-fg-subtle)">{labels[i]}</text>
          </g>
        );
      })}
      <line x1={orient === 'x' ? from : at} x2={orient === 'x' ? to : at} y1={orient === 'x' ? at : from} y2={orient === 'x' ? at : to} stroke="var(--color-fg-subtle)" strokeWidth={1} />
      {orient === 'x' ? (
        <text x={mid} y={at + 30} textAnchor="middle" fontSize={12} fill="var(--color-fg)">{title}</text>
      ) : (
        <text transform={`translate(${at - 44} ${mid}) rotate(-90)`} textAnchor="middle" fontSize={12} fill="var(--color-fg)">{title}</text>
      )}
    </g>
  );
}

/** The token each method takes in a drawing, and its marker, so no two methods share both. */
export const METHOD_TOKENS: ShellColorToken[] = ['--color-accent', '--color-good', '--color-warn', '--color-bad', '--color-fg', '--color-fg-subtle', '--color-accent-fg', '--color-fg-faint'];

export function Marker({ x, y, shape, size = 5, color, filled = true }: { x: number; y: number; shape: number; size?: number; color: string; filled?: boolean }) {
  const fill = filled ? color : 'var(--color-surface)';
  switch (shape % 4) {
    case 0:
      return <circle cx={x} cy={y} r={size} fill={fill} stroke={color} strokeWidth={1.5} />;
    case 1:
      return <rect x={x - size} y={y - size} width={size * 2} height={size * 2} fill={fill} stroke={color} strokeWidth={1.5} />;
    case 2:
      return <polygon points={`${x},${y - size - 1} ${x + size + 1},${y + size} ${x - size - 1},${y + size}`} fill={fill} stroke={color} strokeWidth={1.5} />;
    default:
      return <polygon points={`${x},${y - size - 1} ${x + size + 1},${y} ${x},${y + size + 1} ${x - size - 1},${y}`} fill={fill} stroke={color} strokeWidth={1.5} />;
  }
}
