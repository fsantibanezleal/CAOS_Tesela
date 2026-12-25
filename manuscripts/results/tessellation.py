"""The outputs of the manuscript on the bound-targeted tessellation: one function per table and figure, each reading only
what it names. A table returns its LaTeX, a figure returns the matplotlib figure; a source that is absent raises
``Missing``."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle
from pipeline.stages import export
from pipeline.stats import bootstrap_ci, compare

from . import certified, figures, numbers, report, tables
from .sources import Missing, Sources

CLASSES, SET_FIELD = export.CLASSES, export.SET_FIELD
CRITERIA = ("tessellation-rate", "tessellation-prefix-bounds", "tessellation-bound-tightness")
HYPOTHESES = tuple((f"H{i + 1}", cid) for i, cid in enumerate(CRITERIA + ("residual-coding-share", "learned-symbols-rare")))
PREFIX_ROWS = ("tessellation", "tessellation-plain-residual", "tessellation-fixed-levels")
ATTRIBUTION = (SET_FIELD, "set-field-classes", "tessellation-plain-residual", "tessellation-no-symbols", "tessellation",
               CLASSES)
PUBLISHED = ("vqvae", "fsq", "rfsq", "ae-predictor", "sz3", "zfp", "sperr", "tessellation", SET_FIELD, CLASSES)
RD_METHODS = ("tessellation", SET_FIELD, "lorenzo", CLASSES, "tesela")


def counted(src: Sources) -> list[str]:
    return src.focus(export.COUNTED)


def _variants(src: Sources, case: str, bound: str) -> list[str]:
    """The set-field rows measured: the selected one and each fixed patch or token size."""
    return [m for m in src.methods
            if (m == SET_FIELD or re.fullmatch(SET_FIELD + r"-[pl][0-9]+", m)) and src.measured(case, m, bound)]


def _ci_of(rows: list[dict], value) -> str:
    runs = [r["run"] for r in rows]
    return tables.interval_cell(bootstrap_ci([value(r) for r in rows], runs), len(rows), len(set(runs)))


def _ratio_cell(src: Sources, case: str, bound: str, method: str, base: str) -> str:
    """The matrix's median ratio with the interval of the per-field ratios of the records behind it."""
    found = src.comparison(case, bound, method, base)
    if found is None:
        return "not compared"
    pairs = report._paired_records(src, case, method, base, bound)
    values = [a["payload_bits"] / b["payload_bits"] for a, b in pairs]
    if not np.isclose(float(np.median(values)), found["median_ratio"], rtol=1e-9):
        raise Missing(f"result records of {case} at {bound}: their ratio is not the matrix's")
    runs = [a["run"] for a, _ in pairs]
    return tables.interval_cell(bootstrap_ci(values, runs), len(values), len(set(runs)))


# ---- tables --------------------------------------------------------------------------------------------------------------

def tab_main(src: Sources) -> str:
    body = []
    for case in counted(src):
        for bound in src.bounds:
            if not src.measured(case, "tessellation", bound):
                continue
            tree = src.records(case, "tessellation", bound)
            for method in _variants(src, case, bound):
                other = src.records(case, method, bound)
                found = compare(case, bound, "tessellation", tree, method, other)
                p = "no Wilcoxon test" if found["wilcoxon_p"] is None else tables.p_value(found["wilcoxon_p"])
                body.append([tables.esc(case), tables.esc(bound), tables.esc(src.name(method)), tables.counts(found),
                             _ci_of(other, lambda r: float(r["payload_bits"])),
                             _ci_of(tree, lambda r: float(r["payload_bits"])), tables.fmt(found["median_ratio"]), p])
    if not body:
        raise Missing("the tessellation and the set-field tokenizer measured together")
    head = [["Case", "Bound", "Set-field row", "Fields (runs)", "Set-field bits", "Tessellation bits", "Ratio", "Wilcoxon p"]]
    return tables.longtable("lllrllrl", [(head, body)],
                            ("Median total bits of a field with its 95\\% interval; the ratio is tessellation over set-field.",))


def tab_criteria(src: Sources) -> str:
    rows: list = [["Method", "Criterion", "Met", "Measured"], r"\midrule"]
    for cid in CRITERIA:
        k = certified._criterion(src, cid)
        rows.append([tables.esc(src.label(k["method_id"])), tables.esc(k["statement"]["en"]), "yes" if k["met"] else "no",
                     tables.esc(k["measured"]["en"])])
    return tables.tabular("p{2.6cm}p{5cm}cp{7cm}", rows)


def tab_ablation(src: Sources) -> str:
    body = certified.ablation_rows(src, (("tessellation", "tessellation"), ("set-field", SET_FIELD)), {})
    head = [["Case", "Row", "Fields (runs)", r"Bits [95\% interval]", "Compared as", "Median ratio", "Wilcoxon p"]]
    return tables.longtable("llrllrl", [(head, body)], (rf"Total bits of a field at {export.methods_mod.ABLATION_BOUND}.",))


def guard_summary(rows: list[dict]) -> dict:
    """Of the fields whose description records what the tree guard kept: the share kept fixed, the patch sizes, the share
    priced on the integers and on their differences and the pruned tree's bits over the kept one's (1 where it was kept,
    None where the record holds no candidates)."""
    have = [r for r in rows if r.get("guard")]
    if not have:
        return {}
    sizes = Counter(r["guard"]["patch"] for r in have if r["guard"]["kept"] == "fixed")
    over, priced = [], Counter()
    for r in have:
        guard = r["guard"]
        candidates = guard["candidates"] or []
        kept = [c for c in candidates if c["tree"] == guard["kept"]
                and (guard["kept"] == "pruned" or c["patch"] == guard["patch"])]
        best = min(kept, key=lambda c: c["payload_bits"], default=None)
        if best is not None and best.get("priced_on"):
            priced[best["priced_on"]] += 1
        pruned = [c["payload_bits"] for c in candidates if c["tree"] == "pruned"]
        if guard["kept"] == "pruned" and candidates:
            over.append(1.0)
        elif pruned and best is not None:
            over.append(min(pruned) / best["payload_bits"])
    return {"n": len(have), "fixed": sum(sizes.values()) / len(have), "sizes": sizes,
            "over": float(np.median(over)) if over else None,
            "codes": priced["codes"] / len(have) if priced else None,
            "differences": priced["differences"] / len(have) if priced else None}


def tab_guard(src: Sources) -> str:
    rows: list = [["Case", "Bound", "Method", "Fields (runs)", "Share kept fixed", "Patch sizes kept (fields)",
                   "Pruned bits over kept"], r"\midrule"]
    found = False
    for case in counted(src):
        for bound in src.bounds:
            for method in ("tessellation", "tesela"):
                if not src.measured(case, method, bound):
                    continue
                s = guard_summary(src.records(case, method, bound))
                if not s:
                    continue
                found = True
                sizes = ", ".join(f"{k}: {v}" for k, v in sorted(s["sizes"].items(), key=lambda kv: kv[0] or 0)) or "none"
                rows.append([tables.esc(case), tables.esc(bound), tables.esc(src.name(method)),
                             tables.counts(src.cell(case, method, bound)), tables.fmt(s["fixed"]), sizes,
                             tables.number_cell(s["over"], "not recorded")])
    if not found:
        raise Missing("the tree guard in the result records of the tessellation")
    return tables.tabular("lllrrlr", rows)


def tab_prefix(src: Sources) -> str:
    rows: list = [["Case", "Bound", "Method", "Fields (runs)", "Violations", "Tightness", "Share with a learned symbol"],
                  r"\midrule"]
    for case in src.cases:
        for bound in src.bounds:
            for method in PREFIX_ROWS:
                cell = src.cell(case, method, bound)
                if cell is None or cell["status"] != "measured" or not cell.get("prefixes"):
                    continue
                violations = [p["violations"] for p in cell["prefixes"] if p["violations"] is not None]
                tight = [p["tightness"] for p in cell["prefixes"] if p["tightness"] is not None]
                rows.append([tables.esc(case), tables.esc(bound), tables.esc(src.name(method)), tables.counts(cell),
                             str(sum(violations)) if violations else "not measured",
                             tables.number_cell(float(np.median(tight)) if tight else None),
                             tables.number_cell(cell.get("symbols_share"))])
    if len(rows) == 2:
        raise Missing("prefixes in the cells of the tessellation")
    return tables.tabular("lllrrrr", rows, ("Tightness: the median over the prefix levels of the median certified over "
                                            "measured error.",))


def tab_attribution(src: Sources) -> str:
    bound = src.main_bound
    present = [m for m in ATTRIBUTION if m in src.methods]
    rows: list = [["Case", "Fields (runs)"] + [tables.esc(src.name(m)) for m in present], r"\midrule"]
    for case in counted(src):
        first = next((c for m in present if (c := src.comparison(case, bound, m, "lorenzo"))), None)
        if first is None:
            continue
        rows.append([tables.esc(case), tables.counts(first)]
                    + [_ratio_cell(src, case, bound, m, "lorenzo") for m in present])
    if len(rows) == 2:
        raise Missing("comparisons with the Lorenzo predictor")
    note = f"Median bits over those of the Lorenzo predictor at {bound}, with the 95\\% interval."
    return tables.tabular("lr" + "l" * len(present), rows, (note,))


def tab_kept(src: Sources) -> str:
    rows: list = [["Case", "Bound", "Fields (runs)", "Share with a learned symbol", "Share priced on integers",
                   "Share priced on differences", "Ratio over Lorenzo coded by regions"], r"\midrule"]
    for case in counted(src):
        for bound in src.bounds:
            if not src.measured(case, "tessellation", bound):
                continue
            cell = src.cell(case, "tessellation", bound)
            s = guard_summary(src.records(case, "tessellation", bound))
            found = src.comparison(case, bound, "tessellation", CLASSES)
            rows.append([tables.esc(case), tables.esc(bound), tables.counts(cell),
                         tables.number_cell(cell.get("symbols_share")),
                         tables.number_cell(s.get("codes"), "not recorded"),
                         tables.number_cell(s.get("differences"), "not recorded"),
                         "not compared" if found is None else tables.fmt(found["median_ratio"])])
    if len(rows) == 2:
        raise Missing("measured cells of the tessellation on a counted case")
    return tables.tabular("llrrrrr", rows)


def tab_contexts(src: Sources) -> str:
    rows: list = [["Case", "Bound", "Fields (runs)", "Contexts over one table", "Class tree over one table",
                   "Contexts over class tree"], r"\midrule"]
    for e in src.contexts()["cases"]:
        rows.append([tables.esc(e["case_id"]), tables.esc(e["bound"]), tables.counts(e)]
                    + [tables.interval_cell(e[k], e["n"], e["n_runs"])
                       for k in ("contexts_over_plain", "tree_over_plain", "contexts_over_tree")])
    note = "Bytes of the residual of the Lorenzo predictor, the tables and the class map counted; median with its 95\\% interval."
    return tables.tabular("llrlll", rows, (note,))


def gain_rows(src: Sources) -> list[tuple[str, str, float, float]]:
    """``(case, bound, rho_r, rho_t)`` of the counted cases at the bounds of the fourth hypothesis."""
    out = []
    for case in counted(src):
        for bound in (b for b in src.bounds if b in export.GAIN_BOUNDS):
            coding = src.comparison(case, bound, CLASSES, "lorenzo")
            whole = src.comparison(case, bound, "tessellation", "lorenzo")
            if coding and whole:
                out.append((case, bound, coding["median_ratio"], whole["median_ratio"]))
    return out


def _gain(rho_r: float, rho_t: float) -> str:
    return "no gain" if rho_t >= 1.0 else tables.fmt((1.0 - rho_r) / (1.0 - rho_t))


def tab_hypotheses(src: Sources) -> str:
    rows: list = [["Hypothesis", "Statement and limit", "Measured", "Outcome"], r"\midrule"]
    for label, cid in HYPOTHESES:
        k = certified._criterion(src, cid)
        rows.append([label, tables.esc(k["statement"]["en"]), tables.esc(k["measured"]["en"]),
                     "met" if k["met"] else "not met"])
    shares: list = [["Case", "Bound", r"$\rho_{\mathrm{r}}$", r"$\rho_{\mathrm{t}}$", "$G$"], r"\midrule"]
    shares += [[tables.esc(c), tables.esc(b), tables.fmt(r), tables.fmt(t), _gain(r, t)] for c, b, r, t in gain_rows(src)]
    return tables.tabular("lp{5cm}p{8cm}l", rows) + "\\medskip\n" + tables.tabular("llrrr", shares)


def tab_published(src: Sources) -> str:
    methods = [m for m in PUBLISHED if m in src.methods]
    parts, marked = [], False
    for bound in src.bounds:
        for start in range(0, len(src.cases), 4):
            panel = src.cases[start:start + 4]
            pad = [""] * (4 - len(panel))
            body = []
            for method in methods:
                values = [tables.rate_cell(src.cell(case, method, bound)) for case in panel]
                marked = marked or any(tables.ONE_RUN_MARK in v for v in values)
                body.append([tables.esc(src.name(method))] + values + pad)
            head = [[rf"\multicolumn{{5}}{{l}}{{Median bits per value [95\% interval] at {bound}}}"],
                    ["Method"] + [tables.case_counts(src, c) for c in panel] + pad]
            parts.append((head, body))
    return tables.longtable("lrrrr", parts, (tables.ONE_RUN_NOTE,) if marked else ())


# ---- figures -----------------------------------------------------------------------------------------------------------

def fig_ratio(src: Sources):
    return report.fig_tess_ratio(src, counted(src))


def leaf_boundaries(bundle) -> np.ndarray:
    """The display edges of a mesh whose two points lie in different leaves, as segments."""
    points, leaf = bundle.array("points"), bundle.array("tess.leaf").reshape(-1)
    cells = bundle.array("cells").astype(np.int64)
    edges = np.sort(np.concatenate([cells[:, [0, 1]], cells[:, [1, 2]], cells[:, [2, 0]]]), axis=1)
    edges = np.unique(edges, axis=0)
    return points[edges[leaf[edges[:, 0]] != leaf[edges[:, 1]]]]


def _draw_tree(ax, src: Sources, case: str) -> None:
    bundle = src.bundle(case, src.main_bound)
    image = report._image(ax, bundle, bundle.array("truth"))
    if "tess.rect" in bundle:
        for row, col, height, width in bundle.array("tess.rect"):
            ax.add_patch(Rectangle((col - 0.5, row - 0.5), width, height, fill=False, edgecolor="white", linewidth=0.4))
    else:
        ax.add_collection(LineCollection(leaf_boundaries(bundle), colors="white", linewidths=0.3))
    variable = bundle.doc["variable"]
    ax.figure.colorbar(image, ax=ax, label=f"{variable['name']} [{variable['unit']}]")


def fig_tree(src: Sources):
    cases = src.focus(("trl2d", "darcy", "airfrans"))
    fig, axes = figures.new(6.5, 2.6 * len(cases), len(cases), 1)
    for ax, case in zip(axes.flat, cases):
        _draw_tree(ax, src, case)
    return fig


def fig_levels(src: Sources):
    fig, axes = figures.new(6.5, 3.5)
    ax = axes[0, 0]
    drawn = 0
    for case in counted(src):
        if not src.measured(case, "tessellation", src.main_bound) and not src.measured(case, "tesela", src.main_bound):
            continue
        try:
            bundle = src.bundle(case, src.main_bound)
            leaf = bundle.array("tess.leaf").reshape(-1)
            mean, levels = bundle.array("tess.mean"), bundle.array("tess.levels")
        except Missing:
            continue
        truth = bundle.array("truth").astype(np.float64).reshape(-1)
        energy = np.bincount(leaf, (truth - mean[leaf]) ** 2, len(levels)) / np.maximum(np.bincount(leaf, minlength=len(levels)), 1)
        ax.plot(energy, levels, label=figures.case_label(case), **figures.style(drawn, line=False))
        drawn += 1
    if not drawn:
        raise Missing("case bundles with the leaves of a tessellation")
    ax.set_xscale("symlog", linthresh=1e-12)
    ax.set_xlabel("mean square of (value - patch mean) over the patch (squared units of the field)")
    ax.set_ylabel("symbol levels chosen for the patch")
    figures.legend(ax)
    return fig


def fig_prefix(src: Sources):
    panels = []
    for method in ("tessellation", "tesela"):
        points: dict[int, list[tuple[float, float]]] = {}
        for case in src.cases:
            for bound in src.bounds:
                if not src.measured(case, method, bound):
                    continue
                for row in src.records(case, method, bound):
                    for p in row.get("prefixes") or []:
                        if p["bound_over_eps"] is not None and p["max_err_over_eps"] > 0:
                            points.setdefault(p["level"], []).append((p["max_err_over_eps"], p["bound_over_eps"]))
        if points:
            panels.append((method, points))
    if not panels:
        raise Missing("certified prefixes in the result records of the tessellation")
    fig, axes = figures.new(6.5, 3.4, 1, len(panels))
    for ax, (method, points) in zip(axes.flat, panels):
        for i, level in enumerate(sorted(points)):
            ax.plot(*zip(*points[level]), label=f"prefix level {level}", **figures.style(i, line=False))
        values = [v for own in points.values() for pair in own for v in pair]
        low, high = min(values) / 1.1, max(values) * 1.1
        ax.plot([low, high], [low, high], color="black", linewidth=0.8, label="_equal")
        for k in range(int(np.ceil(8 * np.log2(low))), int(np.floor(8 * np.log2(high))) + 1):
            ax.axhline(2 ** (k / 8), color="0.85", linewidth=0.2, zorder=0, label="_grid")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(low, high)
        ax.set_ylim(low, high)
        ax.grid(False)
        ax.set_xlabel(f"{src.name(method)}: largest measured error over the bound", fontsize=6)
        ax.set_ylabel("largest certified bound over the bound", fontsize=6)
        figures.legend(ax)
    return fig


def _rate_lines(src: Sources, ax, case: str, suffix: str = "") -> int:
    drawn = 0
    for i, method in enumerate(RD_METHODS):
        points = sorted((src.bound_rel[b], float(np.median([r["payload_bits"] for r in src.records(case, method, b)])))
                        for b in src.bounds if src.measured(case, method, b))
        if points:
            ax.plot(*zip(*points), label=src.name(method) + suffix, **figures.style(i))
            drawn += 1
    if drawn:
        ax.set_xscale("log")
        figures.plain_log_y(ax)
        ax.set_xlabel(f"{case}: pointwise bound over the value range", fontsize=6)
        ax.set_ylabel("median total bits of a field", fontsize=6)
        figures.legend(ax, fontsize=4)
    return drawn


def fig_rd(src: Sources):
    cases = [c for c in counted(src) if any(src.measured(c, m, b) for m in RD_METHODS for b in src.bounds)]
    if not cases:
        raise Missing("measured cells of the rows of the rate figure")
    cols = 2 if len(cases) > 1 else 1
    rows = -(-len(cases) // cols)
    fig, axes = figures.new(6.5, 2.4 * rows, rows, cols)
    for ax in axes.flat[len(cases):]:
        ax.set_axis_off()
    for ax, case in zip(axes.flat, cases):
        _rate_lines(src, ax, case)
    return fig


def fig_era5(src: Sources):
    case = src.focus(("era5",))[0]
    fig, axes = figures.new(6.5, 3.0, 1, 2)
    _draw_tree(axes[0, 0], src, case)
    if not _rate_lines(src, axes[0, 1], case, f", {figures.case_label(case)}"):
        raise Missing(f"measured rows of {case}")
    return fig


def fig_classes(src: Sources):
    cases = src.focus(("trl2d", "swe", "airfrans"))
    bundles = []
    for case in cases:
        bundle = src.bundle(case, src.main_bound)
        if "classes" not in bundle.doc:
            raise Missing(f"residual classes in the case bundle of {case} at {src.main_bound}")
        bundles.append(bundle)
    fig, axes = figures.new(7.0, 2.6 * len(bundles), len(bundles), 2)
    for row, bundle in zip(axes, bundles):
        image = report._image(row[0], bundle, bundle.array("residual.class"), "cividis")
        fig.colorbar(image, ax=row[0], label="entropy class (index)")
        bits = bundle.doc["classes"]["bits"]
        row[1].bar(range(len(bits)), bits, color="0.7", edgecolor="black", hatch="//")
        row[1].set_xticks(range(len(bits)))
        row[1].set_xlabel(f"{bundle.doc['case_id']}: entropy class (index)")
        row[1].set_ylabel("bits of the class's symbols")
    return fig


# ---- the numbers and the list -------------------------------------------------------------------------------------------

def manuscript_numbers(src: Sources) -> str:
    extra = report.precision_numbers(src, lambda codec, entry: codec in ("tessellation", "tesela"))
    for case, bound, rho_r, rho_t in gain_rows(src):
        tail = numbers.camel(case) + numbers.camel(bound)
        where = f"gain share of comparisons over lorenzo[case={case},bound={bound}] | value"
        extra.append((f"tslGainShare{tail}", where, _gain(rho_r, rho_t)))
    try:
        for case in counted(src):
            for bound in src.bounds:
                for method in ("tessellation", "tesela"):
                    s = guard_summary(src.records(case, method, bound)) if src.measured(case, method, bound) else {}
                    if s:
                        extra.append((f"tslGuardFixedShare{numbers.camel(method)}{numbers.camel(case)}{numbers.camel(bound)}",
                                      f"result records[case={case},method={method},bound={bound}].guard | value",
                                      tables.fmt(s["fixed"])))
    except Missing:
        pass  # the table that needs them is skipped by name
    try:
        for e in src.contexts()["cases"]:
            tail = numbers.camel(e["case_id"]) + numbers.camel(e["bound"])
            for key, short in (("contexts_over_plain", "OverPlain"), ("tree_over_plain", "TreeOverPlain"),
                               ("contexts_over_tree", "OverTree")):
                name = f"tslContexts{short}" if key != "tree_over_plain" else "tslClassTreeOverPlain"
                extra.append((f"{name}{tail}", f"contexts.json[case={e['case_id']},bound={e['bound']}].{key} | value",
                              tables.fmt(e[key]["median"])))
    except Missing:
        pass
    return numbers.write(src, extra)


def outputs(src: Sources) -> list[tuple[str, str, object]]:
    """``(id, kind, function)`` of every output of the manuscript."""
    made = [(name, "table", make) for name, make in (
        ("tab-main", tab_main), ("tab-criteria", tab_criteria), ("tab-ablation", tab_ablation), ("tab-guard", tab_guard),
        ("tab-prefix", tab_prefix), ("tab-attribution", tab_attribution), ("tab-kept", tab_kept),
        ("tab-contexts", tab_contexts), ("tab-hypotheses", tab_hypotheses), ("tab-published", tab_published))]
    made += [(name, "figure", make) for name, make in (
        ("fig-ratio", fig_ratio), ("fig-tree", fig_tree), ("fig-levels", fig_levels), ("fig-prefix", fig_prefix),
        ("fig-era5", fig_era5), ("fig-rd", fig_rd), ("fig-classes", fig_classes))]
    return made + [("numbers", "numbers", manuscript_numbers)]
