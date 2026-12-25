// V1: the field on its own domain. A grid is an image at its physical aspect, the sphere grid an orthographic globe in the
// shell's Scene3DFrame (drag to rotate), a mesh its triangles, a point cloud its points; each is painted by a software
// rasterizer at the size of the stage (raster.ts), so a mesh of 180,000 points paints in one pass. Original and recovered use a
// sequential colour map, the signed error (recovered minus original, over eps) a diverging one, each with its legend. The
// overlay is the tessellation, each patch shaded by its bits per value, or while the tessellation arrays are absent the
// integral regions, named as such. A click selects the patch or region under the pointer and publishes it to V2, V4 and V5.
// A fourth layer colours every value by the class of its residual (each class has its own entropy table) and reads under the
// field what each class and the map that places them cost.
import { PlotCard, Scene3DFrame, Stage, formatNumber, useShellLang, useThemeTokens, useWorkbenchState, type Provenance } from '@fasl-work/caos-app-shell';
import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent, type ReactNode } from 'react';
import type { BundleData } from '../api/artifacts';
import { LoadFailure, Loading, Unavailable, useCase, type CaseState } from './case-state';
import { BAR_MAP, CLASS_LUT, DIVERGING, DIVERGING_STOPS, VIRIDIS, VIRIDIS_STOPS, classCss, cssGradient, makeLut, pack } from './colors';
import { availability, classesOf, type Classes, type Selection } from './logic';
import { drawBoundaries, fitView, gridExtent, idAt, leafKeyFromRects, outlineKey, pointsExtent, rasterGlobe, rasterGrid, rasterMesh, rasterPoints, tintByKey, toWorld, scaleOf, type Extent, type Globe, type Raster, type View } from './raster';

export type Channel = 'original' | 'recovered' | 'error' | 'classes';

const BITS_LUT = makeLut(['#f0f0f0', '#cbb9e8', '#8a63c6', '#4a2a8c']);
const EDGE = pack(255, 255, 255);
const PICK = pack(255, 61, 245);

/** The keys that group values: the integral region of each value, and the leaf of the tessellation when it is in the bundle. */
export function patchKeys(data: BundleData): { region: ArrayLike<number>; leaf: ArrayLike<number> | null; bitsPerValue: Float64Array | null } {
  const { bundle, doc } = data;
  const region = bundle.raw('labels');
  let leaf: ArrayLike<number> | null = null;
  const shape = doc.domain.shape;
  if (bundle.has('tess.leaf')) leaf = bundle.raw('tess.leaf');
  else if (bundle.has('tess.rect') && shape && shape.length === 2) leaf = leafKeyFromRects(bundle.raw('tess.rect'), shape[0], shape[1]);
  let bitsPerValue: Float64Array | null = null;
  if (leaf && bundle.has('tess.bits')) {
    const bits = bundle.values('tess.bits');
    const counts = new Float64Array(bits.length);
    for (let i = 0; i < leaf.length; i += 1) if (leaf[i] >= 0) counts[leaf[i]] += 1;
    bitsPerValue = Float64Array.from(bits, (b, k) => (counts[k] > 0 ? b / counts[k] : 0));
  }
  return { region, leaf, bitsPerValue };
}

/** The patch under a value: its leaf when the tessellation is present, else its integral region. */
export function patchOfValue(data: BundleData, index: number): Selection {
  const keys = patchKeys(data);
  if (keys.leaf && keys.leaf[index] >= 0) return { kind: 'leaf', id: keys.leaf[index] };
  return { kind: 'region', id: keys.region[index] };
}

export interface FieldGeometry {
  kind: BundleData['doc']['domain']['kind'];
  rowAxis?: ArrayLike<number>;
  colAxis?: ArrayLike<number>;
  lat?: ArrayLike<number>;
  lon?: ArrayLike<number>;
  points?: ArrayLike<number>;
  cells?: ArrayLike<number>;
  extent: Extent | null;
}

export function geometryOf(data: BundleData): FieldGeometry | null {
  const { bundle, doc } = data;
  const kind = doc.domain.kind;
  if (kind === 'grid') {
    if ((doc.domain.shape ?? []).length !== 2) return null;
    const rowAxis = bundle.values('axis.0');
    const colAxis = bundle.values('axis.1');
    return { kind, rowAxis, colAxis, extent: gridExtent(rowAxis, colAxis) };
  }
  if (kind === 'latlon') return { kind, lat: bundle.values('lat'), lon: bundle.values('lon'), extent: null };
  const points = bundle.raw('points');
  return { kind, points, cells: kind === 'mesh2d' ? bundle.raw('cells') : undefined, extent: pointsExtent(points) };
}

function paintRaster(geo: FieldGeometry, values: ArrayLike<number>, lut: Uint32Array, lo: number, hi: number, view: View, globe: Globe, w: number, h: number): Raster {
  const paint = { values, lut, lo, hi };
  switch (geo.kind) {
    case 'grid':
      return rasterGrid(geo.rowAxis!, geo.colAxis!, paint, view, w, h);
    case 'latlon':
      return rasterGlobe(geo.lat!, geo.lon!, paint, globe, w, h);
    case 'mesh2d':
      return rasterMesh(geo.points!, geo.cells!, paint, geo.extent!, view, w, h);
    default:
      return rasterPoints(geo.points!, paint, geo.extent!, view, w, h);
  }
}

/** The value of each channel at every point, in field units (error in units of eps). */
export function channelValues(channel: Channel, data: BundleData, live: Float64Array, prefix: Float64Array | null): { values: ArrayLike<number>; lut: Uint32Array; lo: number; hi: number } {
  const { bundle, doc } = data;
  const truth = bundle.values('truth');
  if (channel === 'classes') {  // the class index itself, in value order; one table is class 0 everywhere
    const values = doc.classes && bundle.has('residual.class') ? bundle.raw('residual.class') : new Uint8Array(truth.length);
    return { values, lut: CLASS_LUT, lo: 0, hi: 255 };
  }
  if (channel === 'error') {
    const shown = prefix ?? live;
    const e = new Float64Array(truth.length);
    for (let i = 0; i < e.length; i += 1) e[i] = (shown[i] - truth[i]) / doc.bound.eps;
    return { values: e, lut: DIVERGING, lo: -1, hi: 1 };
  }
  const values = channel === 'original' ? truth : (prefix ?? live);
  return { values, lut: VIRIDIS, lo: doc.variable.min, hi: doc.variable.max };
}

export function FieldView({ compact = false, followPrefix = false, extra, initialChannel = 'recovered' }: { compact?: boolean; followPrefix?: boolean; extra?: ReactNode; initialChannel?: Channel }) {
  const c = useCase();
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const manifest = c.manifest.state === 'ready' ? c.manifest.data : null;
  const prov: Provenance = manifest?.real_or_synthetic === 'synthetic' ? 'synthetic' : 'real';
  const title = followPrefix ? { en: 'The field at the selected prefix', es: 'El campo en el prefijo elegido' } : { en: 'The field on its domain', es: 'El campo en su dominio' };
  let body;
  if (c.data.state !== 'ready') body = c.manifest.state === 'ready' && c.data.state === 'loading' ? <Loading /> : <LoadFailure state={c.data.state === 'loading' && c.manifest.state !== 'ready' ? c.manifest : c.data} />;
  else {
    const missing = availability('geometry', c.data.data);
    body = !missing.ok ? <Unavailable reason={{ en: 'The geometry of the domain is not in the bundle.', es: 'La geometría del dominio no está en el paquete.' }} missing={missing.missing} /> : <FieldBody c={c} data={c.data.data} compact={compact} followPrefix={followPrefix} lang={lang} extra={extra} initialChannel={initialChannel} />;
  }
  return (
    <PlotCard fill title={title} lane={c.live?.replayed === false ? 'live' : 'replay'} provenance={prov} dataKey={stateKey}>
      {body}
    </PlotCard>
  );
}

const SEG = (on: boolean) => ({ 'aria-pressed': on, className: `wb-seg${on ? ' on' : ''}` });

function FieldBody({ c, data, compact, followPrefix, lang, extra, initialChannel }: { c: CaseState; data: BundleData; compact: boolean; followPrefix: boolean; lang: 'en' | 'es'; extra?: ReactNode; initialChannel: Channel }) {
  const geo = useMemo(() => geometryOf(data), [data]);
  const keys = useMemo(() => patchKeys(data), [data]);
  const tess = availability('tessellation', data);
  const [channel, setChannel] = useState<Channel>(initialChannel);
  const classes = useMemo(() => classesOf(data), [data]);
  const [overlay, setOverlay] = useState(true);
  const [view, setView] = useState<View>({ cx: 0, cy: 0, zoom: 1 });
  const [globe, setGlobe] = useState<Globe>({ lon0: 0, lat0: 20, zoom: 1 });
  const [hover, setHover] = useState<{ id: number; x: number; y: number } | null>(null);
  const live = c.live;
  const prefixValues = useMemo(() => (followPrefix && data.doc.prefixes[c.prefix] && data.bundle.has(data.doc.prefixes[c.prefix].array) ? data.bundle.values(data.doc.prefixes[c.prefix].array) : null), [followPrefix, c.prefix, data]);
  const shown = useMemo(() => (live ? channelValues(channel, data, live.v, prefixValues) : null), [channel, data, live, prefixValues]);
  const unit = data.doc.variable.unit;
  const baseView = useMemo(() => (geo?.extent ? fitView(geo.extent) : { cx: 0, cy: 0, zoom: 1 }), [geo]);
  useEffect(() => setView(baseView), [baseView]);
  useEffect(() => setGlobe({ lon0: geo?.lon ? (geo.lon[0] + geo.lon[geo.lon.length - 1]) / 2 : 0, lat0: 20, zoom: 1 }), [geo]);
  if (!geo || !shown || !live) return <Unavailable reason={{ en: 'This domain is not drawn by the field view.', es: 'Este dominio no lo dibuja la vista del campo.' }} />;

  const sel = c.selection;
  const overlayTitle = tess.ok ? { en: 'Tessellation', es: 'Teselación' } : { en: 'Integral regions', es: 'Regiones de integral' };
  const channels: [Channel, string][] = [
    ['original', lang === 'es' ? 'Original' : 'Original'],
    ['recovered', lang === 'es' ? 'Recuperado' : 'Recovered'],
    ['error', lang === 'es' ? 'Error' : 'Error'],
    ['classes', lang === 'es' ? 'Clases del residuo' : 'Classes of the residual'],
  ];
  const isClasses = channel === 'classes';
  const legend = isClasses ? (
    classes ? <ClassLegend classes={classes} lang={lang} /> : null
  ) : (
    <div className="wb-legend" data-legend={channel}>
      <span>{formatNumber(shown.lo, lang, { digits: 4 })}</span>
      <span className="wb-legend-bar" style={{ background: cssGradient(channel === 'error' ? DIVERGING_STOPS : VIRIDIS_STOPS) }} aria-hidden="true" />
      <span>{formatNumber(shown.hi, lang, { digits: 4 })}</span>
      <span className="wb-legend-unit">{channel === 'error' ? (lang === 'es' ? '(recuperado - original) / ε, ε = ' : '(recovered - original) / ε, ε = ') + formatNumber(data.doc.bound.eps, lang, { digits: 3 }) + ` ${unit}` : unit}</span>
    </div>
  );
  const toolbar = (
    <div className="wb-toolbar" role="group" aria-label={lang === 'es' ? 'Canal del campo' : 'Field channel'}>
      {channels.map(([id, label]) => (
        <button key={id} type="button" onClick={() => setChannel(id)} {...SEG(channel === id)}>{label}</button>
      ))}
      <button type="button" onClick={() => setOverlay((o) => !o)} {...SEG(overlay && !isClasses)} disabled={isClasses} title={overlayTitle[lang]}>{overlayTitle[lang]}</button>
      <button type="button" className="wb-seg" onClick={() => { setView(baseView); setGlobe((g) => ({ ...g, zoom: 1 })); }}>{lang === 'es' ? 'Restablecer vista' : 'Reset view'}</button>
    </div>
  );
  const info = (() => {
    const id = hover?.id ?? -1;
    if (id < 0) return lang === 'es' ? 'Pase el puntero sobre el campo; haga clic para elegir un parche.' : 'Hover the field; click to pick a patch.';
    const truth = data.bundle.values('truth')[id];
    const v = live.v[id];
    const p = patchOfValue(data, id);
    if (isClasses && classes) {
      const row = classes.rows[shown.values[id]];
      return `${lang === 'es' ? 'Valor' : 'Value'} ${id}: ${classLine(row, lang)}`;
    }
    return `${lang === 'es' ? 'Valor' : 'Value'} ${id}: ${lang === 'es' ? 'original' : 'original'} ${formatNumber(truth, lang, { digits: 5 })}, ${lang === 'es' ? 'recuperado' : 'recovered'} ${formatNumber(v, lang, { digits: 5 })} ${unit}; ${p.kind === 'leaf' ? (lang === 'es' ? 'parche' : 'patch') : lang === 'es' ? 'región' : 'region'} ${p.id}`;
  })();

  const canvas = (w: number, h: number) => (
    <FieldCanvas geo={geo} data={data} keys={keys} shown={shown} classes={isClasses} overlay={overlay} tess={tess.ok} sel={sel} view={view} setView={setView} globe={globe} setGlobe={setGlobe} w={w} h={h} onPick={(idx) => c.select(patchOfValue(data, idx))} onHover={setHover} />
  );
  const note = !tess.ok ? (lang === 'es' ? `Parches de la teselación aún no disponibles (${tess.missing.join(', ')}); se dibujan las regiones de integral.` : `Tessellation patches not available yet (${tess.missing.join(', ')}); the integral regions are drawn.`) : null;

  return (
    <div className="wb-field" data-state="ready" data-kind={geo.kind} data-channel={channel} data-compact={compact || undefined}>
      {toolbar}
      <div className="wb-field-stage">
        {geo.kind === 'latlon' ? (
          <Scene3DFrame label={lang === 'es' ? 'Globo con el campo' : 'Globe with the field'} controls={<span className="wb-note">{lang === 'es' ? 'Arrastre para girar el globo' : 'Drag to rotate the globe'}</span>} legend={legend} status={note ? <span className="wb-note">{note}</span> : undefined}>
            <Stage label={{ en: 'Globe', es: 'Globo' }}>{({ width, height }) => canvas(width, height)}</Stage>
          </Scene3DFrame>
        ) : (
          <>
            <Stage label={{ en: 'Field', es: 'Campo' }}>{({ width, height }) => canvas(width, height)}</Stage>
          </>
        )}
      </div>
      {geo.kind !== 'latlon' && legend}
      {isClasses && <ClassCost classes={classes} lang={lang} />}
      {geo.kind !== 'latlon' && note && <p className="wb-note">{note}</p>}
      <p className="wb-readline" aria-live="polite">{info}</p>
      {extra}
    </div>
  );
}

type ClassRow = Classes['rows'][number];

/** What one class is, for its tooltip: its number of values and its bits per value. */
const classLine = (row: ClassRow, lang: 'en' | 'es'): string => {
  const n = formatNumber(row.values, lang, { decimals: 0 });
  const b = formatNumber(row.bitsPerValue, lang, { digits: 3 });
  return lang === 'es' ? `clase ${row.k}: ${n} valores, ${b} bits por valor` : `class ${row.k}: ${n} values, ${b} bits per value`;
};

function ClassLegend({ classes, lang }: { classes: Classes; lang: 'en' | 'es' }) {
  return (
    <ul className="wb-legend wb-class-legend" data-legend="classes">
      {classes.rows.map((r) => (
        <li key={r.k} data-class={r.k} data-values={r.values} title={classLine(r, lang)}>
          <span className="wb-swatch" style={{ background: classCss(r.k) }} aria-hidden="true" />
          {lang === 'es' ? 'clase' : 'class'} {r.k}
        </li>
      ))}
    </ul>
  );
}

/** One stacked bar, the bits of every class and of the map, and the sentence that reads it; one table says so in words. */
function ClassCost({ classes, lang }: { classes: Classes | null; lang: 'en' | 'es' }) {
  if (!classes) {
    return <p className="wb-note" data-note="one-table">{lang === 'es' ? 'Una sola tabla sirve a todo el campo: aquí ningún mapa de clases ahorró más de lo que cuesta.' : 'One table serves the whole field: here no map of classes saved more than it costs.'}</p>;
  }
  const n = (v: number) => formatNumber(v, lang, { decimals: 0 });
  const parts = [
    ...classes.rows.map((r) => ({ id: `class-${r.k}`, bits: r.bits, color: classCss(r.k), tip: `${classLine(r, lang)}; ${n(r.bits)} bits` })),
    { id: 'map', bits: classes.mapBits, color: BAR_MAP, tip: `${lang === 'es' ? 'mapa de clases' : 'class map'}: ${n(classes.mapBits)} bits` },
  ];
  const share = formatNumber(100 * classes.mapShare, lang, { digits: 3 });
  return (
    <>
      <div className="wb-classbar" role="group" aria-label={lang === 'es' ? 'Bits del residuo por clase y del mapa' : 'Bits of the residual by class and of the map'}>
        {parts.map((p) => (
          <span key={p.id} data-part={p.id} data-bits={p.bits} title={p.tip} aria-label={p.tip} role="img" tabIndex={0} style={{ flexGrow: p.bits, background: p.color }} />
        ))}
      </div>
      <p className="wb-readline" data-readout="classes">
        {lang === 'es'
          ? `${n(classes.rows.length)} tablas en vez de una: el mapa que las ubica cuesta ${share} % del residuo.`
          : `${n(classes.rows.length)} tables instead of one: the map that places them costs ${share} % of the residual.`}
      </p>
    </>
  );
}

function FieldCanvas(props: {
  geo: FieldGeometry;
  data: BundleData;
  keys: ReturnType<typeof patchKeys>;
  shown: ReturnType<typeof channelValues>;
  classes: boolean;
  overlay: boolean;
  tess: boolean;
  sel: Selection | null;
  view: View;
  setView: (v: View) => void;
  globe: Globe;
  setGlobe: (g: Globe) => void;
  w: number;
  h: number;
  onPick: (index: number) => void;
  onHover: (h: { id: number; x: number; y: number } | null) => void;
}) {
  const { geo, keys, shown, classes, overlay, tess, sel, view, setView, globe, setGlobe, w, h } = props;
  const ref = useRef<HTMLCanvasElement>(null);
  const raster = useRef<Raster | null>(null);
  const drag = useRef<{ x: number; y: number; moved: boolean; view: View; globe: Globe } | null>(null);
  const tokens = useThemeTokens();
  const lang = useShellLang();
  const [paintMs, setPaintMs] = useState<number | null>(null);
  const key = tess && keys.leaf ? keys.leaf : keys.region;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || w < 2 || h < 2) return;
    const t0 = performance.now();
    const r = paintRaster(geo, shown.values, shown.lut, shown.lo, shown.hi, view, globe, w, h);
    if (classes) {
      // a class is not interpolated across a triangle: every pixel takes the class of its value, and grids draw the borders
      for (let q = 0; q < r.ids.length; q += 1) if (r.ids[q] >= 0) r.pixels[q] = shown.lut[shown.values[r.ids[q]]];
      if (geo.kind === 'grid' || geo.kind === 'latlon') drawBoundaries(r, shown.values, EDGE);
    } else if (overlay) {
      if (tess && keys.leaf && keys.bitsPerValue) {
        const bits = keys.bitsPerValue;
        const top = bits.reduce((m, x) => Math.max(m, x), 0);
        tintByKey(r, keys.leaf, bits, BITS_LUT, 0, top || 1, 0.38);
      }
      drawBoundaries(r, key, EDGE);
    }
    if (sel) outlineKey(r, sel.kind === 'leaf' && keys.leaf ? keys.leaf : keys.region, sel.id, PICK, 2);
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.putImageData(new ImageData(new Uint8ClampedArray(r.pixels.buffer as ArrayBuffer, r.pixels.byteOffset, r.pixels.byteLength), w, h), 0, 0);
    raster.current = r;
    setPaintMs(Math.round(performance.now() - t0));
  }, [geo, shown, classes, view, globe, w, h, overlay, tess, keys, key, sel, tokens]);

  const at = (e: ReactPointerEvent<HTMLCanvasElement>): [number, number] => {
    const rect = e.currentTarget.getBoundingClientRect();
    return [((e.clientX - rect.left) * w) / rect.width, ((e.clientY - rect.top) * h) / rect.height];
  };
  const down = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    const [x, y] = at(e);
    drag.current = { x, y, moved: false, view, globe };
  };
  const move = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    const [x, y] = at(e);
    const d = drag.current;
    if (d) {
      const dx = x - d.x;
      const dy = y - d.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true;
      if (d.moved) {
        if (geo.kind === 'latlon') setGlobe({ ...d.globe, lon0: d.globe.lon0 - dx * (90 / (Math.min(w, h) / 2 * d.globe.zoom)), lat0: Math.max(-89, Math.min(89, d.globe.lat0 + dy * (90 / (Math.min(w, h) / 2 * d.globe.zoom)))) });
        else {
          const s = scaleOf(geo.extent!, d.view, w, h);
          setView({ ...d.view, cx: d.view.cx - dx / s, cy: d.view.cy + dy / s });
        }
      }
    }
    if (raster.current) props.onHover({ id: idAt(raster.current, x, y), x, y });
  };
  const up = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    const d = drag.current;
    drag.current = null;
    if (d && !d.moved && raster.current) {
      const [x, y] = at(e);
      const id = idAt(raster.current, x, y);
      if (id >= 0) props.onPick(id);
    }
  };
  const zoomBy = (factor: number, px?: number, py?: number) => {
    if (geo.kind === 'latlon') setGlobe({ ...globe, zoom: Math.max(0.6, Math.min(8, globe.zoom * factor)) });
    else {
      const next = Math.max(1, Math.min(2000, view.zoom * factor));
      if (px === undefined || py === undefined) return setView({ ...view, zoom: next });
      const s = scaleOf(geo.extent!, view, w, h);
      const [wx, wy] = toWorld(view, s, w, h, px, py);
      const s2 = scaleOf(geo.extent!, { ...view, zoom: next }, w, h);
      setView({ zoom: next, cx: wx - (px - w / 2) / s2, cy: wy + (py - h / 2) / s2 });
    }
  };
  // the wheel must not scroll the page: a non-passive listener
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const rect = el.getBoundingClientRect();
      zoomBy(e.deltaY < 0 ? 1.25 : 0.8, ((e.clientX - rect.left) * w) / rect.width, ((e.clientY - rect.top) * h) / rect.height);
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  });
  const keyDown = (e: React.KeyboardEvent) => {
    const step = geo.kind === 'latlon' ? 10 : 0.1 / view.zoom;
    if (e.key === '+' || e.key === '=') zoomBy(1.25);
    else if (e.key === '-') zoomBy(0.8);
    else if (e.key.startsWith('Arrow')) {
      e.preventDefault();
      const dx = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
      const dy = e.key === 'ArrowUp' ? 1 : e.key === 'ArrowDown' ? -1 : 0;
      if (geo.kind === 'latlon') setGlobe({ ...globe, lon0: globe.lon0 + dx * step, lat0: Math.max(-89, Math.min(89, globe.lat0 + dy * step)) });
      else {
        const ext = geo.extent!;
        setView({ ...view, cx: view.cx + dx * step * (ext.maxX - ext.minX), cy: view.cy + dy * step * (ext.maxY - ext.minY) });
      }
    }
  };
  return (
    <canvas
      ref={ref}
      className="wb-canvas"
      width={w}
      height={h}
      style={{ width: w, height: h, touchAction: 'none', cursor: 'crosshair' }}
      tabIndex={0}
      role="img"
      aria-label={lang === 'es' ? 'Campo sobre su dominio' : 'Field on its domain'}
      data-paint-ms={paintMs ?? undefined}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerLeave={() => props.onHover(null)}
      onKeyDown={keyDown}
    />
  );
}
