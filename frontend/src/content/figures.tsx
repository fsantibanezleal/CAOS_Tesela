// The documentation figures of the product: a box-and-arrow diagram and a budget bar, both drawn as inline SVG on the shell
// tokens (no colour of their own), with every label in both languages. The diagram measures its text with the shell's text kit
// and wraps it inside its boxes, so a label is never cut; below a narrow width it stacks its boxes in the order given.
import { textWidth } from '@fasl-work/caos-app-shell';
import { useEffect, useId, useRef, useState } from 'react';
import { useT } from './bi';
import './figures.css';

export type Bi = { en: string; es: string };
export type Tone = 'accent' | 'good' | 'warn' | 'bad' | 'plain';

export interface DiagramNode {
  id: string;
  col: number;
  row: number;
  /** Columns the box spans (default 1). */
  span?: number;
  title: Bi;
  sub?: Bi;
  tone?: Tone;
}
export interface DiagramEdge {
  from: string;
  to: string;
  label?: Bi;
  dashed?: boolean;
}

const PAD = 16;
const GAP_X = 48;
const GAP_Y = 44;
const TITLE_PX = 15;
const SUB_PX = 13;
/** A label is wrapped as if it were this much wider than measured, so a wider fallback font still fits (gate G10). */
const SLACK = 1.3;
export const NARROW = 620;

/** Greedy wrap of `text` into lines at most `room` px wide (measured with slack). */
export function wrap(text: string, room: number, px: number, weight: number): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = '';
  for (const w of words) {
    const next = line ? `${line} ${w}` : w;
    if (line && textWidth(next, px, weight) * SLACK > room) {
      lines.push(line);
      line = w;
    } else line = next;
  }
  if (line) lines.push(line);
  return lines.length ? lines : [''];
}

interface Placed {
  node: DiagramNode;
  x: number;
  y: number;
  w: number;
  h: number;
  title: string[];
  sub: string[];
}

function layout(nodes: DiagramNode[], cols: number, width: number, pick: (b: Bi) => string): { placed: Placed[]; height: number } {
  const narrow = width < NARROW;
  const nCols = narrow ? 1 : cols;
  const colW = (width - 2 * PAD - (nCols - 1) * GAP_X) / nCols;
  const order = narrow ? nodes.map((n, i) => ({ ...n, col: 0, row: i, span: 1 })) : nodes;
  const sized = order.map((n) => {
    const span = Math.min(n.span ?? 1, nCols);
    const w = colW * span + GAP_X * (span - 1);
    const title = wrap(pick(n.title), w - 36, TITLE_PX, 700);
    const sub = n.sub ? wrap(pick(n.sub), w - 36, SUB_PX, 400) : [];
    const h = 18 + title.length * 20 + (sub.length ? 6 + sub.length * 17 : 0) + 12;
    return { n, w, title, sub, h };
  });
  const rows = Math.max(...sized.map((s) => s.n.row)) + 1;
  const rowH = Array.from({ length: rows }, (_, r) => Math.max(0, ...sized.filter((s) => s.n.row === r).map((s) => s.h)));
  const rowY: number[] = [];
  let y = PAD;
  for (let r = 0; r < rows; r += 1) {
    rowY.push(y);
    y += rowH[r] + GAP_Y;
  }
  const placed = sized.map((s) => ({ node: s.n, x: PAD + s.n.col * (colW + GAP_X), y: rowY[s.n.row], w: s.w, h: rowH[s.n.row], title: s.title, sub: s.sub }));
  return { placed, height: y - GAP_Y + PAD };
}

function useWidth(initial: number): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement | null>(null);
  const [w, setW] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => setW(Math.max(280, Math.round(el.clientWidth || initial)));
    read();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, [initial]);
  return [ref, w];
}

/** The path of an arrow between two boxes, and where its label sits. */
function route(a: Placed, b: Placed, narrow: boolean): { d: string; lx: number; ly: number } {
  const ax = a.x + a.w / 2;
  const ay = a.y + a.h / 2;
  const bx = b.x + b.w / 2;
  const by = b.y + b.h / 2;
  const horizontal = !narrow && Math.abs(bx - ax) - (a.w + b.w) / 2 > -1 && (b.x >= a.x + a.w - 1 || b.x + b.w <= a.x + 1);
  if (horizontal) {
    const right = b.x > a.x;
    const x1 = right ? a.x + a.w : a.x;
    const x2 = right ? b.x : b.x + b.w;
    const xm = (x1 + x2) / 2;
    return { d: `M${x1},${ay} H${xm} V${by} H${x2}`, lx: xm, ly: Math.min(ay, by) + Math.abs(by - ay) / 2 };
  }
  const down = b.y > a.y;
  const y1 = down ? a.y + a.h : a.y;
  const y2 = down ? b.y : b.y + b.h;
  const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);
  const x1 = clamp(bx, a.x + 14, a.x + a.w - 14);
  const x2 = clamp(x1, b.x + 14, b.x + b.w - 14);
  const ym = (y1 + y2) / 2;
  return { d: `M${x1},${y1} V${ym} H${x2} V${y2}`, lx: (x1 + x2) / 2, ly: ym };
}

/** A box-and-arrow figure. `cols` is the number of columns of its wide layout; below NARROW px the boxes stack in the order given. */
export function Diagram({ nodes, edges = [], cols, label }: { nodes: DiagramNode[]; edges?: DiagramEdge[]; cols: number; label: Bi }) {
  const t = useT();
  const pick = (b: Bi) => t(b.en, b.es);
  const [ref, width] = useWidth(960);
  const narrow = width < NARROW;
  const { placed, height } = layout(nodes, cols, width, pick);
  const byId = new Map(placed.map((p) => [p.node.id, p]));
  const sequence = narrow ? nodes.slice(1).map((n, i) => ({ from: nodes[i].id, to: n.id, label: undefined, dashed: false })) : edges;
  const marker = useId().replace(/:/g, '');
  return (
    <div className="tfig" ref={ref} data-figure-diagram="">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={pick(label)} data-diagram-width={width}>
        <defs>
          <marker id={`${marker}-a`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" className="tfig-arrow" />
          </marker>
        </defs>
        {sequence.map((e, i) => {
          const a = byId.get(e.from);
          const b = byId.get(e.to);
          if (!a || !b) return null;
          const r = route(a, b, narrow);
          const text = e.label ? pick(e.label) : '';
          const tw = text ? textWidth(text, 12, 400) * SLACK + 12 : 0;
          return (
            <g key={`${e.from}-${e.to}-${i}`}>
              <path className="tfig-edge" data-dashed={e.dashed ? 'true' : 'false'} d={r.d} markerEnd={`url(#${marker}-a)`} />
              {text && (
                <>
                  <rect className="tfig-elabel-bg" x={r.lx - tw / 2} y={r.ly - 10} width={tw} height={20} rx={4} />
                  <text className="tfig-elabel" x={r.lx} y={r.ly + 4} textAnchor="middle">{text}</text>
                </>
              )}
            </g>
          );
        })}
        {placed.map((p) => {
          let y = p.y + 18;
          return (
            <g key={p.node.id} data-node={p.node.id}>
              <rect className="tfig-node" x={p.x} y={p.y} width={p.w} height={p.h} rx={8} />
              <rect className="tfig-bar" data-tone={p.node.tone ?? 'accent'} x={p.x} y={p.y} width={6} height={p.h} rx={3} />
              {p.title.map((line, i) => {
                const yy = y + i * 20;
                return <text key={`t${i}`} className="tfig-title" x={p.x + p.w / 2 + 3} y={yy} textAnchor="middle">{line}</text>;
              })}
              {(() => {
                const y0 = y + p.title.length * 20 + 2;
                return p.sub.map((line, i) => <text key={`s${i}`} className="tfig-sub" x={p.x + p.w / 2 + 3} y={y0 + i * 17} textAnchor="middle">{line}</text>);
              })()}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export interface BarPart {
  id: string;
  /** Relative width of the part (any positive unit). */
  share: number;
  tone: Tone;
  symbol: string;
  name: Bi;
}

/** A stacked bar: one quantity split into named parts, each part named under the bar (the budget of the bound, the streams of the description). */
export function BudgetBar({ parts, total, label }: { parts: BarPart[]; total: Bi; label: Bi }) {
  const t = useT();
  const pick = (b: Bi) => t(b.en, b.es);
  const [ref, width] = useWidth(960);
  const sum = parts.reduce((a, p) => a + p.share, 0);
  const barW = width - 2 * PAD;
  let x = PAD;
  const segs = parts.map((p) => {
    const w = (p.share / sum) * barW;
    const seg = { p, x, w };
    x += w;
    return seg;
  });
  const barY = 44;
  const barH = 40;
  const legendLines = parts.map((p) => wrap(`${p.symbol}: ${pick(p.name)}`, barW - 28, 13, 400));
  const rowH = (n: number) => 8 + n * 17;
  const legendY0 = barY + barH + 28;
  const legend: { y: number; i: number }[] = [];
  let ly = legendY0;
  legendLines.forEach((l, i) => {
    legend.push({ y: ly, i });
    ly += rowH(l.length);
  });
  const height = ly + 4;
  return (
    <div className="tfig" ref={ref} data-figure-bar="">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={pick(label)}>
        <text className="tfig-title" x={PAD} y={22}>{pick(total)}</text>
        {segs.map(({ p, x: sx, w }) => (
          <g key={p.id} data-part={p.id}>
            <rect className="tfig-seg" data-tone={p.tone} x={sx} y={barY} width={Math.max(w - 2, 1)} height={barH} rx={4} />
            {w > textWidth(p.symbol, 13, 700) * SLACK + 10 && <text className="tfig-seg-text" x={sx + w / 2} y={barY + barH / 2 + 5} textAnchor="middle">{p.symbol}</text>}
          </g>
        ))}
        {legend.map(({ y, i }) => (
          <g key={parts[i].id}>
            <rect className="tfig-seg" data-tone={parts[i].tone} x={PAD} y={y - 12} width={12} height={12} rx={2} />
            {legendLines[i].map((line, k) => (
              <text key={k} className="tfig-sub" x={PAD + 22} y={y - 2 + k * 17} style={{ fill: 'var(--color-fg)' }}>{line}</text>
            ))}
          </g>
        ))}
      </svg>
    </div>
  );
}
