"""The outputs of the technical report: one function per table and figure, each reading only what it names.

A table returns its LaTeX, a figure returns the matplotlib figure; a source that is absent raises ``Missing``."""
from __future__ import annotations

import numpy as np
from matplotlib.patches import Rectangle
from pipeline import methods as methods_mod
from pipeline.stats import bootstrap_ci

from . import figures, numbers, tables
from .sources import Missing, Sources, engine_modules

CERTIFIED_ROWS = ("certified", "certified-classes", "certified-projection", "certified-sz3", "certified-sperr",
                  "certified-set-field", "tesela")
SPECTRUM_METHODS = ("lorenzo", "sz3", "sperr", "certified", "tessellation")
SPECTRUM_BAND = 0.01
TESSELLATION_LIMIT = 0.90
CLASSES, SET_FIELD = "lorenzo-classes", "set-field"
# who reads each contract, after the boundaries of docs/contracts/catalog.md and the schema descriptions
CONSUMERS = {
    "source-manifest": "ingest", "split-manifest": "train, infer, evaluate", "field-record": "features, train, infer",
    "description-container": "evaluate, export", "tokenizer": "infer", "result-record": "method matrix, documents",
    "method-matrix": "web", "case-index": "web, API", "case-manifest": "web, API", "case-bundle": "web",
    "recovery-fixture": "web recovery", "tolerance-sweep": "web, documents", "readiness": "web, API", "api": "web",
}


# ---- tables --------------------------------------------------------------------------------------------------------------

def tab_cases(src: Sources) -> str:
    rows: list = [["Case", "Source", "Licence", "Field", "Domain", "Shape", "Train/val/test", "Held out", "Publish"],
                  r"\midrule"]
    for case in src.matrix["cases"]:
        cid = case["case_id"]
        man, split = src.manifest(cid), src.split(cid)
        source = src.source(man["source"]["dataset_id"])
        domain, counts = man["domain"], split["counts"]
        shape = (r"$\times$".join(str(n) for n in domain["shape"]) if domain["shape"] else f"{domain['n_values']} points")
        mode = (man.get("publish") or {}).get("mode", case["publish"])
        rows.append([tables.esc(cid), tables.esc(source["title"]["en"]), tables.esc(source["licence"]["id"]),
                     tables.esc(f"{man['variable']['name']} ({man['variable']['unit']})"), tables.esc(domain["kind"]), shape,
                     f"{counts['train']}/{counts['val']}/{counts['test']}", str(counts["evaluate"]), tables.esc(mode)])
    return tables.tabular("lp{3.5cm}llllrrl", rows)


def tab_contracts(src: Sources) -> str:
    rows: list = [["Contract", "Version", "Producer", "Consumers", "When the input is missing"], r"\midrule"]
    for row in src.catalog_rows():
        cid = row["id"]
        if cid not in CONSUMERS:
            raise ValueError(f"contract {cid} has no consumer named in results/report.py")
        behaviour = row["missing-data behavior"].replace("`", "").split("; ")[0]
        producer = row["owner"].replace("data-pipeline/pipeline/", "")
        rows.append([tables.esc(cid), tables.esc(row["version"]), tables.esc(producer), tables.esc(CONSUMERS[cid]),
                     tables.esc(behaviour)])
    return tables.tabular("llp{3cm}p{2.5cm}p{6cm}", rows)


def codec_of(method_id: str, modules: dict[str, str]) -> str:
    """The codec id behind a row of the ladder."""
    if method_id == "lorenzo-offsets":
        return "offset-grid"
    if method_id == CLASSES:
        return "lorenzo"
    found = [c for c in modules if method_id == c or method_id.startswith(c + "-")]
    if not found:
        raise ValueError(f"no engine codec for the row {method_id}")
    return max(found, key=len)


def tab_ladder(src: Sources) -> str:
    modules = engine_modules()
    chosen = src.selection["cases"]
    rows: list = [["Method", "Family", "Selected parameters", "Engine module"], r"\midrule"]
    for method, entry in src.methods.items():
        tuned = methods_mod.get(method).tuned
        parts = []
        if tuned:
            for case in src.cases:
                value = chosen.get(case, {}).get("rows", {}).get(tuned, {}).get("chosen")
                if value:
                    parts.append(case + " " + ", ".join(f"{k}={v}" for k, v in sorted(value.items())))
        params = "; ".join(parts) if parts else ("no validated choice" if tuned else "none selected")
        rows.append([tables.esc(src.name(method)), tables.esc(entry["family"]), tables.esc(params),
                     tables.esc(modules[codec_of(method, modules)])])
    return tables.tabular("p{4cm}lp{6cm}l", rows)


def tab_rate_main(src: Sources) -> str:
    return tables.methods_by_case(src, src.main_bound, "bpv")


def _other_bounds(src: Sources) -> list[str]:
    others = [b for b in src.bounds if b != src.main_bound]
    if not others:
        raise Missing("matrix cells at the bounds other than " + src.main_bound)
    return others


def _stack(blocks: list[tuple[str, str]]) -> str:
    """Several tabulars of one layout under one another, each after a line that names it."""
    return "\n".join(rf"\textbf{{{name}}}\par" + "\n" + block + r"\medskip" + "\n" for name, block in blocks)


def tab_rate_all(src: Sources) -> str:
    return _stack([(f"Bits per value at {b}", tables.methods_by_case(src, b, "bpv")) for b in _other_bounds(src)])


def _worst_over_bounds(src: Sources, case: str, method: str, key: str) -> tuple[list[dict], str | None]:
    cells = [c for b in src.bounds if (c := src.cell(case, method, b)) is not None]
    have = [c for c in cells if c["status"] == "measured" and c[key] is not None]
    status = None
    if cells and len(have) < len(cells):
        other = next(c for c in cells if c not in have)
        status = tables.STATUS.get(other["status"], "not measured")
    return have, status if cells else "not run"


def tab_bound(src: Sources) -> str:
    def text(case: str, method: str) -> str:
        have, status = _worst_over_bounds(src, case, method, "max_err_over_eps")
        if not have:
            return status or "not run"
        out = sum(c["units_violations"]["out_of_range"] for c in have)
        constant = sum(c["units_violations"]["constant"] for c in have)
        value = f"{tables.fmt(max(c['max_err_over_eps'] for c in have))} ({out}/{constant})"
        return value + (f", some bounds {status}" if status else "")

    body = tables.methods_by_case(src, src.main_bound, "max_err_over_eps", cell_text=text)
    note = ("Each cell: worst $\\max|e|/\\varepsilon$ over the bounds, then the units-gate counts "
            "(fields out of range / constant fields).")
    return body + "\n\\par{\\footnotesize " + note + "}\n"


def tab_integrals(src: Sources) -> str:
    def text(case: str, method: str) -> str:
        have, status = _worst_over_bounds(src, case, method, "integral_err_over_tau")
        if not have:
            return status or "not run"
        value = tables.fmt(max(c["integral_err_over_tau"] for c in have))
        return value + (f", some bounds {status}" if status else "")

    body = tables.methods_by_case(src, src.main_bound, "integral_err_over_tau", cell_text=text)

    def excess(case: str, method: str) -> str:
        have, status = _worst_over_bounds(src, case, method, "max_err_over_eps")
        return tables.fmt(max(c["max_err_over_eps"] for c in have)) if have else (status or "not run")

    lsq = "lsq-projection"
    rows: list = [["Least-squares projection", r"worst $\max|e|/\varepsilon$"], r"\midrule"]
    rows += [[tables.esc(c), excess(c, lsq)] for c in src.cases]
    return _stack([(r"Worst region integral error over $\tau$", body),
                   ("Pointwise error of the least-squares projection over the bound", tables.tabular("lr", rows))])


def _spectrum_text(src: Sources, bound: str):
    kinds = {c["case_id"]: c["domain_kind"] for c in src.matrix["cases"]}

    def text(case: str, method: str) -> str:
        cell = src.cell(case, method, bound)
        if cell is not None and cell["status"] == "measured" and kinds[case] in ("mesh2d", "pointcloud"):
            return "no index grid"
        return tables.rate_cell(cell, "spectrum_kept")

    return text


def _accuracy_blocks(src: Sources, bound: str) -> list[tuple[str, str]]:
    return [(rf"Weighted relative $L_2$ error at {bound}", tables.methods_by_case(src, bound, "rel_l2_weighted")),
            (f"Share of the wavenumbers kept within 1\\,\\% at {bound}",
             tables.methods_by_case(src, bound, "spectrum_kept", cell_text=_spectrum_text(src, bound)))]


def tab_accuracy(src: Sources) -> str:
    return _stack(_accuracy_blocks(src, src.main_bound))


def tab_accuracy_all(src: Sources) -> str:
    blocks = [block for b in _other_bounds(src) for block in _accuracy_blocks(src, b)]
    for b in src.bounds:
        blocks.append((rf"Relative $L_2$ error at {b}", tables.methods_by_case(src, b, "rel_l2")))
        blocks.append((f"PSNR in decibels at {b}", tables.methods_by_case(src, b, "psnr")))
    return _stack(blocks)


def tab_criteria(src: Sources) -> str:
    rows: list = [["Method", "Criterion", "Met", "Measured"], r"\midrule"]
    for k in src.matrix["criteria"]:
        name = src.name(k["method_id"]) if k["method_id"] in src.methods else methods_mod.get(k["method_id"]).name["en"]
        rows.append([tables.esc(name), tables.esc(k["statement"]["en"]), "yes" if k["met"] else "no",
                     tables.esc(k["measured"]["en"])])
    return tables.tabular("p{2.6cm}p{5cm}cp{7cm}", rows)


def tab_platforms(src: Sources) -> str:
    present = [m for m in CERTIFIED_ROWS if m in src.methods]
    if not present:
        raise Missing("certified rows in the matrix")
    return tables.platform_table(src, present)


def tab_timing(src: Sources) -> str:
    grids = []
    for case in src.cases:
        domain = src.manifest(case)["domain"]
        if domain["kind"] == "grid" and len(domain["shape"]) == 2:
            grids.append(case)
    if not grids:
        raise Missing("two-dimensional grid cases in the matrix")

    def block(key: str) -> str:
        return tables.methods_by_case(
            src, src.main_bound, key, cases=grids,
            cell_text=lambda c, m: tables.rate_cell(src.cell(c, m, src.main_bound), key, scale=1e-3))

    return _stack([(f"Encode time in seconds at {src.main_bound}", block("encode_ms")),
                   (f"Decode time in seconds at {src.main_bound}", block("decode_ms"))])


def tab_learned(src: Sources) -> str:
    rows: list = [["Case", "Model", "Bytes", "Steps", r"Validation rel. $L_2$", "Codebook usage", "Perplexity"], r"\midrule"]
    for doc in src.checkpoints():
        case, key, method = doc["case_id"], doc["key"], doc["method_id"]
        cell = src.cell(case, method, src.main_bound)
        if cell is None or not cell.get("model") or cell["model"]["key"] != key:
            cell = None
        size = cell["model"]["bytes"] if cell else doc["weights"]["bytes"]
        stats = cell.get("learned_stats") if cell else None
        if stats:
            usage, perplexity = (tables.rate_cell(cell | {"v": stats[k]}, "v") for k in ("codebook_usage", "perplexity"))
        else:
            usage = perplexity = "not measured" if method == "vqvae" else "not applicable"
        rows.append([tables.esc(case), tables.esc(key), str(size), str(doc["training"]["steps"]),
                     tables.fmt(doc["metrics"]["val_rel_l2"]), usage, perplexity])
    return tables.tabular("llrrrll", rows)


def residual_ratios(src: Sources, case: str, bound: str) -> tuple[dict, dict]:
    """The comparison of the classed coding with the plain one, and the bootstrap interval of its per-field ratios (the
    matrix stores the median only), by the pipeline's own resampling of runs."""
    comparison = src.comparison(case, bound, CLASSES, "lorenzo")
    plain = {r["sample_id"]: r["payload_bits"] for r in src.records(case, "lorenzo", bound)}
    pairs = [(r["run"], r["payload_bits"] / plain[r["sample_id"]]) for r in src.records(case, CLASSES, bound)
             if r["sample_id"] in plain]
    found = bootstrap_ci([p[1] for p in pairs], [p[0] for p in pairs])
    if not np.isclose(found["median"], comparison["median_ratio"], rtol=1e-9):
        raise Missing(f"result records of {case} at {bound}: their ratio is not the matrix's")
    return comparison, found


def tab_residual(src: Sources) -> str:
    rows: list = [["Case", "Bound", "Fields (runs)", "Ratio [95\\% interval]", "Share with classes", "Leaves", "Map share"],
                  r"\midrule"]
    for case in src.cases:
        for bound in src.bounds:
            if src.comparison(case, bound, CLASSES, "lorenzo") is None:
                continue
            comparison, found = residual_ratios(src, case, bound)
            cell = src.cell(case, CLASSES, bound)
            block = cell.get("residual_classes")
            extra = ([tables.fmt(block["share_with_classes"]), tables.fmt(block["n_leaves"]), tables.fmt(block["map_share"])]
                     if block else ["not measured"] * 3)
            ratio = tables.rate_cell(cell | {"v": found}, "v")
            rows.append([tables.esc(case), tables.esc(bound), f"{comparison['n']} ({comparison['n_runs']})", ratio] + extra)
    if len(rows) == 2:
        raise Missing("comparisons of lorenzo-classes with lorenzo in the matrix")
    return tables.tabular("llllrrr", rows)


# ---- figures -----------------------------------------------------------------------------------------------------------

def _image(ax, bundle, values: np.ndarray, cmap: str = "viridis"):
    """One value per point of the bundle's domain, drawn on that domain."""
    kind = bundle.doc["domain"]["kind"]
    flat = np.asarray(values).reshape(-1)
    if kind in ("grid", "latlon"):
        image = ax.imshow(flat.reshape(bundle.doc["domain"]["shape"]), origin="lower", aspect="auto", cmap=cmap,
                          interpolation="nearest")
        ax.set_xlabel(f"{bundle.doc['case_id']}: column (grid index)")
        ax.set_ylabel("row (grid index)")
    else:
        points = bundle.array("points")
        if kind == "mesh2d":
            image = ax.tripcolor(points[:, 0], points[:, 1], bundle.array("cells").astype(np.int64), flat,
                                 cmap=cmap, shading="gouraud", rasterized=True)
        else:
            image = ax.scatter(points[:, 0], points[:, 1], c=flat, s=2, cmap=cmap, rasterized=True)
        ax.set_xlabel(f"{bundle.doc['case_id']}: x (domain coordinate)")
        ax.set_ylabel("y (domain coordinate)")
    ax.grid(False)
    return image


def fig_fields(src: Sources):
    published = [c["case_id"] for c in src.matrix["cases"] if c["publish"] == "fields"]
    if not published:
        raise Missing("cases that publish fields")
    shown = []
    for case in published:
        bundle = src.bundle(case, src.manifest(case)["default_bound"])
        record, values = src.field(case, bundle.doc["sample_id"])
        shown.append((bundle, record, values))
    rows = (len(shown) + 1) // 2
    fig, axes = figures.new(6.5, 2.2 * rows, rows, 2)
    for ax in axes.flat[len(shown):]:
        ax.set_axis_off()
    for ax, (bundle, record, values) in zip(axes.flat, shown):
        image = _image(ax, bundle, values)
        fig.colorbar(image, ax=ax, label=f"{record['variable']['name']} [{record['variable']['unit']}]")
    return fig


def fig_rd(src: Sources, case: str):
    src.manifest(case)
    fig, axes = figures.new(6.0, 5.0)
    ax = axes[0, 0]
    drawn = 0
    for i, method in enumerate(src.methods):
        points = [(src.bound_rel[b], src.cell(case, method, b)["bpv"]["median"]) for b in src.bounds
                  if src.measured(case, method, b)]
        if not points:
            continue
        label = src.name(method) + (" (era5, not counted)" if case == "era5" else "")
        ax.plot(*zip(*sorted(points)), label=label, **figures.style(i))
        drawn += 1
    if not drawn:
        raise Missing(f"measured cells of {case}")
    ax.set_xscale("log")
    figures.plain_log_y(ax)
    ax.set_xlabel(f"{case}: pointwise bound over the value range (dimensionless)")
    ax.set_ylabel("median rate (bits per value)")
    fig.legend(loc="outside lower center", ncols=2, fontsize=5)
    return fig


def fig_pareto(src: Sources):
    cases = src.focus(("trl2d", "darcy"))
    bound = src.main_bound
    fig, axes = figures.new(6.5, 6.0, 1, len(cases))
    handles: dict = {}
    for ax, case in zip(axes.flat, cases):
        for i, method in enumerate(src.methods):
            if not src.measured(case, method, bound):
                continue
            cell = src.cell(case, method, bound)
            (line,) = ax.plot([cell["integral_err_over_tau"]], [cell["bpv"]["median"]], label=src.name(method),
                              **figures.style(i, line=False))
            handles.setdefault(src.name(method), line)
        ax.axvline(1.0, color="black", linestyle="--", linewidth=0.8, label="_tolerance")
        ax.set_xscale("symlog", linthresh=0.1)
        worst = max((line.get_xdata()[0] for line in ax.lines if not str(line.get_label()).startswith("_")), default=1.0)
        ax.set_xlim(-0.02, 2.0 * max(1.0, worst))
        figures.plain_log_y(ax)
        ax.set_xlabel(f"{case} at {bound}: worst integral error over tolerance")
        ax.set_ylabel("median rate (bits per value)")
    if not handles:
        raise Missing("measured cells for the rate against the integral error")
    fig.legend(handles.values(), handles.keys(), loc="outside lower center", ncols=2, fontsize=5)
    return fig


def fig_spectrum(src: Sources):
    case = src.focus(("trl2d",))[0]
    bounds = [b for b in ("e1e-2", "e1e-3") if b in src.bounds] or [src.main_bound]
    fig, axes = figures.new(6.5, 3.2, 1, len(bounds))
    for ax, bound in zip(axes.flat, bounds):
        methods = [m for m in SPECTRUM_METHODS if src.measured(case, m, bound)]
        bundle = src.bundle(case, bound)
        k, truth = bundle.array("spectrum.k"), bundle.array("spectrum.truth")
        if not methods:
            raise Missing(f"measured rows of the spectrum figure for {case} at {bound}")
        for i, method in enumerate(methods):
            ratio = bundle.array(f"spectrum.{method}")[1:] / truth[1:]
            ax.plot(k[1:], ratio, label=src.name(method), markevery=max(1, ratio.size // 12), **figures.style(i))
            holds = np.abs(ratio - 1.0) <= SPECTRUM_BAND
            kept = ratio.size if holds.all() else int(np.argmin(holds))
            if kept:
                ax.plot([k[kept]], [ratio[kept - 1]], linestyle="none", marker="|", markersize=14,
                        color=figures.style(i)["color"], label="_last kept")
        ax.axhspan(1 - SPECTRUM_BAND, 1 + SPECTRUM_BAND, color="0.85", zorder=0, label="_band")
        ax.set_ylim(0.9, 1.1)
        ax.set_xlabel(f"{case} at {bound}: wavenumber (cycles per domain)")
        ax.set_ylabel("power of the recovery over the source")
        figures.legend(ax)
    return fig


def _paired_records(src: Sources, case: str, a: str, b: str, bound: str) -> list[tuple[dict, dict]]:
    other = {r["sample_id"]: r for r in src.records(case, b, bound)}
    return [(r, other[r["sample_id"]]) for r in src.records(case, a, bound) if r["sample_id"] in other]


def fig_cert_overhead(src: Sources):
    bound = src.main_bound
    series = []
    for method, base in numbers.OVERHEADS[:5]:
        values = {}
        for case in src.cases:
            if src.measured(case, method, bound) and src.measured(case, base, bound):
                values[case] = [100.0 * (a["payload_bits"] / b["payload_bits"] - 1.0)
                                for a, b in _paired_records(src, case, method, base, bound)]
        if values:
            series.append((f"over {src.name(base)}", values))
    if not series:
        raise Missing("certified rows measured with their base")
    fig, axes = figures.new(6.5, 3.5)
    figures.paired_distribution(axes[0, 0], src.cases, series, "rate overhead of the certified recovery (%)",
                                f"case, at {bound}", line=0.0)
    return fig


def fig_lsq_excess(src: Sources):
    method = "lsq-projection"
    series = []
    for bound in src.bounds:
        values = {c: [r["max_err_over_eps"] for r in src.records(c, method, bound)]
                  for c in src.cases if src.measured(c, method, bound)}
        if values:
            series.append((bound, values))
    if not series:
        raise Missing("measured cells of the least-squares projection")
    fig, axes = figures.new(6.5, 3.5)
    figures.paired_distribution(axes[0, 0], src.cases, series, "largest error over the bound (dimensionless)",
                                "case", line=1.0)
    axes[0, 0].set_yscale("log")
    return fig


def fig_tess_tree(src: Sources):
    case = src.focus(("trl2d",))[0]
    bundle = src.bundle(case, src.main_bound)
    rects = bundle.array("tess.rect")
    fig, axes = figures.new(6.5, 3.0)
    ax = axes[0, 0]
    image = _image(ax, bundle, bundle.array("truth"))
    for row, col, height, width in rects:
        ax.add_patch(Rectangle((col - 0.5, row - 0.5), width, height, fill=False, edgecolor="white", linewidth=0.4))
    variable = bundle.doc["variable"]
    fig.colorbar(image, ax=ax, label=f"{variable['name']} [{variable['unit']}]")
    return fig


def _leaf_values(src: Sources, bound: str) -> list[tuple[str, dict[str, list[float]]]]:
    """Per case, the certified bound over the largest measured error of every leaf at every prefix of its bundle's field
    (leaves with no error excluded, as the evaluate stage does for its medians)."""
    series = []
    for case in src.matrix["cases"]:
        cid = case["case_id"]
        if case["publish"] != "fields" or not (src.measured(cid, "tessellation", bound) or src.measured(cid, "tesela", bound)):
            continue
        bundle = src.bundle(cid, bound)
        leaf = bundle.array("tess.leaf").reshape(-1)
        certified = bundle.array("tess.bounds")  # leaves by prefixes
        truth = bundle.array("truth").astype(np.float64).reshape(-1)
        values: dict[str, list[float]] = {}
        for column, entry in enumerate(bundle.doc["prefixes"]):
            worst = np.zeros(len(certified))
            np.maximum.at(worst, leaf, np.abs(truth - bundle.array(entry["array"]).reshape(-1)))
            values[str(entry["level"])] = list(certified[worst > 0, column] / worst[worst > 0])
        if not values:
            raise Missing(f"prefixes in the case bundle of {cid} at {bound}")
        series.append((figures.case_label(cid), values))
    return series


def fig_prefix_tightness(src: Sources):
    """Every leaf of each case's bundled field, then the result records' median over leaves of every held-out field."""
    bound = src.main_bound
    panels = []
    for method in ("tessellation", "tesela"):
        series, levels = [], set()
        for case in src.cases:
            if not src.measured(case, method, bound):
                continue
            values: dict[str, list[float]] = {}
            for row in src.records(case, method, bound):
                for p in row.get("prefixes") or []:
                    if p["tightness"] is not None:
                        values.setdefault(str(p["level"]), []).append(p["tightness"])
            if values:
                series.append((figures.case_label(case), values))
                levels |= set(values)
        if series:
            panels.append((f"{src.name(method)} at {bound}: prefix level (median over leaves, one point a field)",
                           sorted(levels, key=int), series))
    if not panels:
        raise Missing("prefix tightness in the records of the tessellation")
    leaves = _leaf_values(src, bound)
    levels = sorted({level for _, values in leaves for level in values}, key=int)
    panels.insert(0, (f"tessellation of one held-out field a case at {bound}: prefix level (one point a leaf)", levels, leaves))
    fig, axes = figures.new(6.5, 3.0 * len(panels), len(panels), 1)
    for ax, (xlabel, levels, series) in zip(axes.flat, panels):
        figures.paired_distribution(ax, levels, series, "certified over measured error", xlabel, line=1.0,
                                    group_labels=levels)
    return fig


def fig_tess_ratio(src: Sources):
    a, b = "tessellation", SET_FIELD
    series, notes = [], []
    for i, bound in enumerate(src.bounds):
        values = {}
        for g, case in enumerate(src.cases):
            comparison = src.comparison(case, bound, a, b)
            if comparison is None:
                continue
            values[case] = [x["payload_bits"] / y["payload_bits"] for x, y in _paired_records(src, case, a, b, bound)]
            notes.append((g, i, max(values[case]), comparison["wilcoxon_p"]))
        if values:
            series.append((bound, values))
    if not series:
        raise Missing("comparisons of the tessellation with the set-field tokenizer")
    fig, axes = figures.new(7.0, 3.8)
    ax = axes[0, 0]
    figures.paired_distribution(ax, src.cases, series, "bits of the tessellation over set-field", "case",
                                line=TESSELLATION_LIMIT)
    step = 0.8 / len(series)
    for g, i, top, p in notes:
        text = "no test" if p is None else f"p={p:.1e}"
        ax.annotate(text, (g + (i - (len(series) - 1) / 2) * step, top), textcoords="offset points", xytext=(0, 4),
                    ha="center", rotation=90, fontsize=5)
    ax.margins(y=0.25)
    return fig


def fig_streams(src: Sources):
    case = src.focus(("trl2d",))[0]
    bound = src.main_bound
    rows = {m: src.records(case, m, bound) for m in ("certified", "tessellation", "tesela") if src.measured(case, m, bound)}
    if not rows:
        raise Missing(f"measured rows for the streams of {case}")
    names = sorted({k for records in rows.values() for r in records for k in r["stream_bits"]})
    fig, axes = figures.new(6.0, 0.25 * len(names) + 1.5)
    ax = axes[0, 0]
    for i, (method, records) in enumerate(rows.items()):
        have = [(float(np.median([r["stream_bits"][n] for r in records if n in r["stream_bits"]])), y)
                for y, n in enumerate(names) if any(n in r["stream_bits"] for r in records)]
        ax.plot(*zip(*have), label=src.name(method), **figures.style(i, line=False))
    ax.set_yticks(range(len(names)), names)
    ax.set_xscale("symlog")
    ax.set_xlabel(f"{case} at {bound}: median length of the stream (bits)")
    ax.set_ylabel("stream of the description")
    figures.legend(ax)
    return fig


def fig_classes(src: Sources):
    cases = src.focus(("trl2d", "airfrans"))
    bundles = []
    for case in cases:
        bundle = src.bundle(case, src.main_bound)
        if "classes" not in bundle.doc:
            raise Missing(f"residual classes in the case bundle of {case} at {src.main_bound}")
        bundles.append(bundle)
    fig, axes = figures.new(7.0, 2.6 * len(bundles), len(bundles), 2)
    for row, bundle in zip(axes, bundles):
        image = _image(row[0], bundle, bundle.array("residual.codes"), "RdBu_r")
        fig.colorbar(image, ax=row[0], label="residual (quantizer steps)")
        image = _image(row[1], bundle, bundle.array("residual.class"), "cividis")
        fig.colorbar(image, ax=row[1], label="entropy class (index)")
    return fig


def fig_training(src: Sources):
    log = src.train_log()
    cases = src.focus(("trl2d", "airfrans"))
    latest = {(r["case"], r["key"]): r for r in log if r.get("status") == "trained" and r.get("curve")}
    panels = [(c, sorted((key, r) for (case, key), r in latest.items() if case == c)) for c in cases]
    panels = [(c, runs) for c, runs in panels if runs]
    if not panels:
        raise Missing("trained curves of " + ", ".join(cases) + " in the train log")
    keys = sorted({key for _, runs in panels for key, _ in runs})
    fig, axes = figures.new(6.5, 3.2, 1, len(panels))
    for ax, (case, runs) in zip(axes.flat, panels):
        for key, run in runs:
            steps, errors = zip(*run["curve"])
            ax.plot(steps, errors, label=key, markevery=max(1, len(steps) // 8), **figures.style(keys.index(key)))
        ax.set_yscale("log")
        ax.set_xlabel(f"{case}: training step")
        ax.set_ylabel("validation relative L2 error (dimensionless)")
        figures.legend(ax)
    return fig


# ---- the list ------------------------------------------------------------------------------------------------------------

def _rd(case: str):
    return lambda src: fig_rd(src, case)


def outputs(src: Sources) -> list[tuple[str, str, object]]:
    """``(id, kind, function)`` of every output of the report."""
    out: list[tuple[str, str, object]] = [("tab-cases", "table", tab_cases), ("tab-contracts", "table", tab_contracts),
                                         ("tab-ladder", "table", tab_ladder),
                                         ("tab-rate-e1e-3", "table", tab_rate_main),
                                         ("tab-rate-all", "table", tab_rate_all), ("tab-bound", "table", tab_bound),
                                         ("tab-integrals", "table", tab_integrals),
                                         ("tab-accuracy", "table", tab_accuracy),
                                         ("tab-accuracy-all", "table", tab_accuracy_all),
                                         ("tab-criteria", "table", tab_criteria),
                                         ("tab-platforms", "table", tab_platforms), ("tab-timing", "table", tab_timing),
                                         ("tab-learned", "table", tab_learned), ("tab-residual", "table", tab_residual),
                                         ("fig-fields", "figure", fig_fields)]
    for case in src.cases:
        try:
            flat = src.is_2d(case)
        except Missing:
            flat = True  # listed, so that the absent manifest is reported
        if flat:
            out.append((f"fig-rd-{case}", "figure", _rd(case)))
    out += [("fig-pareto", "figure", fig_pareto), ("fig-spectrum", "figure", fig_spectrum),
            ("fig-cert-overhead", "figure", fig_cert_overhead), ("fig-lsq-excess", "figure", fig_lsq_excess),
            ("fig-tess-tree", "figure", fig_tess_tree), ("fig-prefix-tightness", "figure", fig_prefix_tightness),
            ("fig-tess-ratio", "figure", fig_tess_ratio), ("fig-streams", "figure", fig_streams),
            ("fig-classes", "figure", fig_classes), ("fig-training", "figure", fig_training),
            ("numbers", "numbers", numbers.write)]
    return out
