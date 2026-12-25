"""The outputs of the manuscript on certified conservative recovery: one function per table and figure, each reading only
what it names. A table returns its LaTeX, a figure returns the matplotlib figure; a source that is absent raises
``Missing``."""
from __future__ import annotations

import numpy as np
from pipeline import bounds as bounds_mod
from pipeline.stages import export
from pipeline.stats import compare
from teselado.offsets import region_errors

from . import figures, numbers, report, tables
from .sources import Missing, Sources

MAIN_ROWS = ("certified", "lsq-projection", "tightened-bound", "running-budget", "restore", "lorenzo")
BASES = (("certified", "lorenzo"), ("certified-classes", "lorenzo-classes"), ("certified-sz3", "sz3"),
         ("certified-sperr", "sperr"), ("certified-set-field", export.SET_FIELD))
# the hypothesis of the manuscript and the criterion of the matrix that states it, with its limit
HYPOTHESES = (("H1", "certified-bound-cpu"), ("H1", "certified-bound-cuda"), ("H1", "certified-bound-browser"),
              ("H2", "certified-integrals"), ("H3", "certified-overhead"), ("H4", "certified-rate-vs-tightened"),
              ("H5", "certified-classes-below-lorenzo"), ("H6", "certified-price-of-integrals"),
              ("H6", "certified-offsets-below-projection"))
# the two relations that hold by construction: (label, the row, the row it may never code more than)
RELATIONS = (("Cheapest conserving offset", "certified", "certified-smallest-error"),) + tuple(
    ("Automatic choice in the projection", export.PROJECTION, other) for other in export.PROJECTION_ABLATIONS)
NO_LIMIT = "reported, no limit"


def _has(src: Sources, *methods: str) -> list[str]:
    return [m for m in methods if m in src.methods]


def _status(cell: dict | None, absent: str = "not run") -> str:
    return absent if cell is None else tables.STATUS.get(cell["status"], "")


def _value(cell: dict | None, key: str) -> str:
    """A worst ratio to a limit of one of a cell."""
    if cell is None or cell["status"] != "measured":
        return _status(cell)
    return "not measured" if cell[key] is None else tables.limit_ratio(cell[key])


def n_regions(kind: str, shape: list[int] | None, n_values: int) -> int:
    """The regions of a domain: blocks of the pipeline's size on a grid, the leaves of a median-split tree on points."""
    if kind in ("grid", "latlon"):
        return int(np.prod([-(-n // bounds_mod.BLOCK) for n in shape]))
    size, leaf = n_values, bounds_mod.BLOCK ** 2

    def leaves(n: int) -> int:
        return 1 if n <= leaf else leaves(n // 2) + leaves(n - n // 2)

    return leaves(size)


# ---- tables --------------------------------------------------------------------------------------------------------------

def tab_main(src: Sources) -> str:
    bound = src.main_bound
    methods = _has(src, *MAIN_ROWS)
    if not methods:
        raise Missing("the certified rows in the matrix")
    body = []
    for case in src.cases:
        for method in methods:
            cell = src.cell(case, method, bound)
            body.append([tables.esc(case), tables.esc(src.name(method)),
                         tables.counts(cell) if cell and cell["status"] == "measured" else "",
                         tables.rate_cell(cell), _value(cell, "max_err_over_eps"), _value(cell, "integral_err_over_tau")])
    head = [["Case", "Method", "Fields (runs)", r"Bits per value [95\% interval]", r"$\max|e|/\varepsilon$",
             r"integral$/\tau$"]]
    return tables.longtable("llrlrr", [(head, body)], (rf"At {bound}; the errors are the worst over the fields.",))


def tab_bases(src: Sources) -> str:
    body = []
    for case in src.cases:
        for bound in src.bounds:
            for method, base in BASES:
                if method not in src.methods:
                    continue
                cell = src.cell(case, method, bound)
                status = "not compared" if cell and cell["status"] == "measured" else _status(cell)
                row = [tables.esc(case), tables.esc(bound), tables.esc(src.name(method))]
                for other in (base, "lorenzo"):
                    found = src.comparison(case, bound, method, other)
                    row += [status, status] if found is None else [tables.fmt(found["median_ratio"]), tables.p_cell(found)]
                body.append(row)
    if not body:
        raise Missing("the certified rows in the matrix")
    head = [["Case", "Bound", "Certified recovery", "Ratio over its base", "Wilcoxon p", "Ratio over Lorenzo", "Wilcoxon p"]]
    return tables.longtable("lllrlrl", [(head, body)], ("Median over the fields of the ratio of payload bits.",))


def tab_platforms(src: Sources) -> str:
    present = _has(src, *report.CERTIFIED_ROWS)
    if not present:
        raise Missing("certified rows in the matrix")
    return tables.platform_table(src, present, decoded=True)


def _bits(row: dict) -> str:
    return "not measured" if row["bits"] is None else tables.interval_cell(row["bits"], row["n"], row["n_runs"])


def ablation_rows(src: Sources, groups: tuple[tuple[str, str], ...], pairs: dict[str, tuple[str, str]]) -> list:
    """The rows of the ablation groups named, ``(group, reference row)``, per case at the ablation bound: the median bits
    of the matrix and the paired comparison ``pairs`` names for the variant."""
    body: list = []
    for case in src.cases:
        for group, reference in groups:
            for block in src.matrix["ablation"]:
                if (block["case_id"], block["group"]) != (case, group):
                    continue
                for row in block["rows"]:
                    method = row["method_id"]
                    if method not in src.methods or (method == reference and any(
                            r[0] == tables.esc(case) and r[1] == tables.esc(src.name(method)) for r in body)):
                        continue
                    a, b = pairs.get(method, (method, reference))
                    found = None if a == b else src.comparison(case, block["bound"], a, b)
                    if a == b:
                        compared, ratio, p = "reference", "", ""
                    else:
                        compared = f"{tables.esc(src.name(a))} over {tables.esc(src.name(b))}"
                        ratio, p = (("not compared", "not compared") if found is None
                                    else (tables.fmt(found["median_ratio"]), tables.p_cell(found)))
                    body.append([tables.esc(case), tables.esc(src.name(method)), tables.counts(row), _bits(row), compared,
                                 ratio, p])
    if not body:
        raise Missing("the ablation section of the matrix")
    return body


def _offsets_stream(src: Sources, case: str, bound: str) -> list[float]:
    """Bits a region of the offsets stream of every field of the certified recovery."""
    domain = src.manifest(case)["domain"]
    out = []
    for r in src.records(case, "certified", bound):
        block = r.get("conservation")
        if block and block["offset_bits"] is not None:
            out.append(block["offset_bits"] / n_regions(domain["kind"], domain["shape"], r["n_values"]))
    if not out:
        raise Missing(f"the offsets stream in the result records of certified on {case} at {bound}")
    return out


def tab_ablation(src: Sources) -> str:
    bound = src.main_bound
    head = [["Case", "Row", "Fields (runs)", r"Bits [95\% interval]", "Compared as", "Median ratio", "Wilcoxon p"]]
    pairs = {"certified": ("certified", "certified"), "certified-smallest-error": ("certified-smallest-error", "certified"),
             "lorenzo-offsets": ("certified", "lorenzo-offsets"), export.PROJECTION: ("certified", export.PROJECTION)}
    pairs |= {m: (m, export.PROJECTION) for m in export.PROJECTION_ABLATIONS}
    body = ablation_rows(src, (("certified", "certified"), ("projection", export.PROJECTION)), pairs)
    table = tables.longtable("llrllrl", [(head, body)], (rf"Total bits of a field at {export.methods_mod.ABLATION_BOUND}.",))
    rows: list = [["Case", "Offsets stream, bits a region", "Share of the payload"], r"\midrule"]
    for case in src.cases:
        cell = src.cell(case, "certified", bound)
        if cell is None or cell["status"] != "measured":
            continue
        share = (cell.get("conservation") or {}).get("offset_share")
        rows.append([tables.esc(case), tables.fmt(float(np.median(_offsets_stream(src, case, bound)))),
                     tables.number_cell(share)])
    return table + "\\medskip\n" + tables.tabular("lrr", rows)


def tab_tolerance(src: Sources) -> str:
    sweep = src.tolerance()
    shares = sorted(sweep["shares"], reverse=True)
    points = {(p["case_id"], p["method_id"], p["share"]): p for p in sweep["points"]}
    rows: list = [["Case", "Method", "Fields (runs)"] + [rf"$\tau/(\varepsilon W)={s:g}$" for s in shares], r"\midrule"]
    for case in sweep["cases"]:
        for method in sweep["methods"]:
            own = [points.get((case, method, s)) for s in shares]
            measured = [p for p in own if p and p["status"] == "measured"]
            rows.append([tables.esc(case), tables.esc(src.label(method)), tables.counts(measured[0]) if measured else ""]
                        + [tables.number_cell(p and p["ratio_vs_lorenzo"]) for p in own])
    note = (f"Median over the fields of the bits over those of {tables.esc(src.label(sweep['reference']))} at "
            f"{sweep['bound']}.")
    return tables.tabular("llr" + "r" * len(shares), rows, (note,))


def _criterion(src: Sources, cid: str) -> dict:
    for k in src.matrix["criteria"]:
        if k["id"] == cid:
            return k
    raise Missing(f"criterion {cid} in the matrix")


def _worst_cell(src: Sources, cid: str) -> str:
    """The case and bound behind the worst value of a criterion, from the matrix."""
    measured = [c for c in src.matrix["cells"] if c["status"] == "measured"]
    values: list[tuple[float, str, str]] = []
    counted = src.focus(export.COUNTED)
    if cid.startswith("certified-bound-") or cid == "certified-integrals":
        for c in measured:
            if c["method_id"] != "certified":
                continue
            if cid == "certified-integrals":
                have = [v for v in c["decoders_integral"].values() if v is not None]
            else:
                have = [v for v in [c["decoders"][cid.rsplit("-", 1)[1]]] if v is not None]
            values += [(max(have), c["case_id"], c["bound"])] if have else []
    else:
        pair = {"certified-overhead": ("certified", "lorenzo"), "certified-rate-vs-tightened": ("certified", "tightened-bound"),
                "certified-classes-below-lorenzo": ("certified-classes", "lorenzo"),
                "certified-price-of-integrals": ("certified", "lorenzo-offsets"),
                "certified-offsets-below-projection": ("certified", export.PROJECTION)}[cid]
        for c in src.matrix["comparisons"]:
            if (c["method_a"], c["method_b"]) != pair:
                continue
            if cid == "certified-price-of-integrals" and not (c["case_id"] in counted and c["bound"] in export.PRICE_BOUNDS):
                continue
            values.append((c["median_ratio"], c["case_id"], c["bound"]))
    if not values:
        return "not measured"
    worst, case, bound = max(values)
    of_limit = cid.startswith("certified-bound-") or cid == "certified-integrals"  # the other criteria print a ratio of rates
    return f"{tables.esc(case)} at {tables.esc(bound)}: {(tables.limit_ratio if of_limit else tables.fmt)(worst)}"


def tab_hypotheses(src: Sources) -> str:
    rows: list = [["Hypothesis", "Statement and limit", "Measured", "Outcome", "Worst cell"], r"\midrule"]
    for label, cid in HYPOTHESES:
        k = _criterion(src, cid)
        rows.append([label, tables.esc(k["statement"]["en"]), tables.esc(k["measured"]["en"]),
                     "met" if k["met"] else "not met", _worst_cell(src, cid)])
    return tables.tabular("lp{4.5cm}p{6cm}lp{3cm}", rows)


def smallest_ratios(src: Sources) -> dict[tuple[str, str], dict]:
    """``(case, bound)`` to the pipeline's own comparison of certified over its smallest-error choice, from the records:
    the matrix holds the pair the other way round, and the median of the inverse ratios is not the inverse of the median."""
    out = {}
    for case in src.cases:
        for bound in src.bounds:
            if src.measured(case, "certified", bound) and src.measured(case, "certified-smallest-error", bound):
                out[(case, bound)] = compare(case, bound, "certified", src.records(case, "certified", bound),
                                             "certified-smallest-error", src.records(case, "certified-smallest-error", bound))
    if not out:
        raise Missing("certified and its smallest-error choice measured together")
    return out


def tab_price(src: Sources) -> str:
    smallest = smallest_ratios(src)
    counted = src.focus(export.COUNTED)
    rows: list = [["Case", "Bound", "Fields (runs)", "Over the offsets chosen for rate", "Over the smallest-error offset"],
                  r"\midrule"]
    for case in src.cases:
        for bound in src.bounds:
            free = src.comparison(case, bound, "certified", "lorenzo-offsets")
            small = smallest.get((case, bound))
            if free is None and small is None:
                continue
            first = "not compared"
            if free is not None:
                first = tables.fmt(free["median_ratio"])
                if not (case in counted and bound in export.PRICE_BOUNDS):
                    first += f" ({NO_LIMIT})"
            rows.append([tables.esc(case), tables.esc(bound), tables.counts(free or small), first,
                         "not compared" if small is None else tables.fmt(small["median_ratio"])])
    return tables.tabular("lllll", rows, ("Median over the fields of the ratio of payload bits.",))


def checks(src: Sources) -> list[tuple[str, str, str, int, int]]:
    """``(label, row, alternative, fields compared, violations)`` of the relations that hold by construction."""
    out = []
    for label, method, other in RELATIONS:
        compared = violations = 0
        for case in src.cases:
            for bound in src.bounds:
                if src.measured(case, method, bound) and src.measured(case, other, bound):
                    pairs = report._paired_records(src, case, method, other, bound)
                    compared += len(pairs)
                    violations += sum(a["payload_bits"] > b["payload_bits"] for a, b in pairs)
        out.append((label, method, other, compared, violations))
    if not any(c for *_, c, _ in out):
        raise Missing("the rows of the relations that hold by construction, measured")
    return out


def tab_checks(src: Sources) -> str:
    rows: list = [["Relation", "Never codes more than", "Fields compared", "Violations"], r"\midrule"]
    for label, _, other, compared, violations in checks(src):
        rows.append([label, tables.esc(src.label(other)), str(compared), str(violations)])
    return tables.tabular("llrr", rows, ("Field by field, over every case and bound where both rows are measured.",))


# ---- figures -----------------------------------------------------------------------------------------------------------

def _per_field(src: Sources, method: str, base: str, value) -> list[tuple[str, dict[str, list[float]]]]:
    series = []
    for bound in src.bounds:
        values = {case: [value(a["payload_bits"] / b["payload_bits"])
                         for a, b in report._paired_records(src, case, method, base, bound)]
                  for case in src.cases if src.measured(case, method, bound) and src.measured(case, base, bound)}
        if values:
            series.append((bound, values))
    if not series:
        raise Missing(f"{method} and {base} measured together")
    return series


def fig_overhead(src: Sources):
    series = _per_field(src, "certified", "lorenzo", lambda r: 100.0 * (r - 1.0))
    fig, axes = figures.new(6.5, 3.5)
    figures.paired_distribution(axes[0, 0], src.cases, series, "rate overhead of the certified recovery over Lorenzo (%)",
                                "case", line=0.0)
    return fig


def fig_ratio_tightened(src: Sources):
    series = _per_field(src, "certified", "tightened-bound", float)
    fig, axes = figures.new(6.5, 3.5)
    figures.paired_distribution(axes[0, 0], src.cases, series, "bits of the certified recovery over the tightened bound",
                                "case", line=export.TIGHTENED_LIMIT)
    return fig


def fig_lsq_excess(src: Sources):
    return report.fig_lsq_excess(src)


def _recovery_bundle(src: Sources):
    case = src.focus(("trl2d",))[0]
    bundle = src.bundle(case, src.main_bound)
    if "offsets" not in bundle:
        raise Missing(f"the offsets in the case bundle of {case} at {src.main_bound}")
    return case, bundle


def _parts(bundle):
    truth = bundle.array("truth").astype(np.float64).reshape(-1)
    prediction = bundle.array("prediction").reshape(-1)
    weights = bundle.array("weights").astype(np.float64).reshape(-1)
    labels = bundle.array("labels").astype(np.int64).reshape(-1)
    return truth, prediction, weights, labels, len(bundle.array("offsets"))


def region_errors_of(bundle) -> tuple[np.ndarray, np.ndarray]:
    """Per region of the bundled field, the integral error over the tolerance with no offset and with the offsets the
    description holds."""
    truth, prediction, weights, labels, regions = _parts(bundle)
    step, tau = 2.0 * bundle.doc["bound"]["eps_q"], bundle.doc["bound"]["tau"]
    plain = step * np.rint((truth - prediction) / step) + prediction
    taken = bundle.array("expected_v").reshape(-1)
    return tuple(np.abs(np.bincount(labels, weights * (v - truth), regions)) / tau for v in (plain, taken))


def fig_integral_errors(src: Sources):
    case, bundle = _recovery_bundle(src)
    at_zero, taken = region_errors_of(bundle)
    order = np.argsort(at_zero, kind="stable")
    fig, axes = figures.new(6.5, 3.2)
    ax = axes[0, 0]
    x = np.arange(order.size)
    for i, (label, values) in enumerate((("the base at the same step, no offset", at_zero),
                                         ("with the conserving offsets", taken))):
        ax.plot(x, values[order], label=label, markevery=max(1, x.size // 30), **figures.style(i))
    ax.axhline(1.0, color="black", linestyle="--", linewidth=0.8, label="_tolerance")
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_xlabel(f"{case} at {src.main_bound}: region, ordered by the error with no offset")
    ax.set_ylabel("region integral error over the tolerance")
    figures.legend(ax)
    return fig


def fig_offset_sweep(src: Sources):
    case, bundle = _recovery_bundle(src)
    fixture = src.recovery(case, src.main_bound)
    if fixture["mechanism"] != "offset":
        raise Missing(f"an offsets recovery for {case}")
    truth, prediction, weights, labels, regions = _parts(bundle)
    k, step, tau = fixture["offset_count"], fixture["step"], fixture["bound"]["tau"]
    at_zero, _ = region_errors_of(bundle)
    region = int(np.argmax(at_zero))
    errors = region_errors(truth - prediction, weights, labels, regions, step, k)[region] / tau
    offsets = (np.arange(k) - k // 2) / k  # in quantizer steps
    taken = int(bundle.array("offsets")[region])
    keep = np.abs(errors) <= 1.0
    fig, axes = figures.new(6.5, 3.2)
    ax = axes[0, 0]
    ax.plot(offsets, errors, label="every offset", **figures.style(0))
    ax.plot(offsets[keep], errors[keep], label="conserving offsets", **figures.style(1, line=False))
    ax.plot([offsets[taken]], [errors[taken]], label="the offset taken", **(figures.style(7, line=False) | {"markersize": 12}))
    for level in (-1.0, 1.0):
        ax.axhline(level, color="black", linestyle="--", linewidth=0.8, label="_tolerance")
    ax.set_xlabel(f"{case} at {src.main_bound}, region {region}: offset (quantizer steps)")
    ax.set_ylabel("region integral error over the tolerance")
    figures.legend(ax)
    return fig


def fig_tolerance(src: Sources):
    sweep = src.tolerance()
    cases, cols = sweep["cases"], 2
    rows = -(-len(cases) // cols)
    fig, axes = figures.new(6.5, 2.3 * rows, rows, cols)
    for ax in axes.flat[len(cases):]:
        ax.set_axis_off()
    for ax, case in zip(axes.flat, cases):
        for i, method in enumerate(sweep["methods"]):
            own = sorted((p["share"], p["ratio_vs_lorenzo"]) for p in sweep["points"]
                         if (p["case_id"], p["method_id"]) == (case, method) and p["ratio_vs_lorenzo"] is not None
                         and p["share"] is not None)
            if own:
                ax.plot(*zip(*own), label=src.label(method), **figures.style(i))
        ax.axhline(1.0, color="black", linestyle="--", linewidth=0.8, label="_base")
        ax.set_xscale("log")
        ax.invert_xaxis()
        ax.set_xlabel(rf"{case}: tolerance over $\varepsilon W$ (tighter to the right)", fontsize=6)
        ax.set_ylabel(f"bits over {src.label(sweep['reference'])}", fontsize=6)
        figures.legend(ax, fontsize=4)
    return fig


def fig_conserving_share(src: Sources):
    shares, bits = [], []
    for bound in src.bounds:
        share, per_region = {}, {}
        for case in src.cases:
            if not src.measured(case, "certified", bound):
                continue
            values = [r["conservation"]["conserving_share"] for r in src.records(case, "certified", bound)
                      if r.get("conservation") and r["conservation"]["conserving_share"] is not None]
            if values:
                share[case], per_region[case] = values, _offsets_stream(src, case, bound)
        if share:
            shares.append((bound, share))
            bits.append((bound, per_region))
    if not shares:
        raise Missing("the conservation block in the result records of certified")
    fig, axes = figures.new(6.5, 6.0, 2, 1)
    figures.paired_distribution(axes[0, 0], src.cases, shares, "share of the offsets that conserve a region", "case")
    figures.paired_distribution(axes[1, 0], src.cases, bits, "offsets stream (bits a region)", "case")
    return fig


# ---- the numbers and the list -------------------------------------------------------------------------------------------

def manuscript_numbers(src: Sources) -> str:
    extra = report.precision_numbers(src, lambda codec, entry: codec == export.SET_FIELD or entry["integrals"])
    try:
        for _, _, other, compared, violations in checks(src):
            tail, where = numbers.camel(other.removeprefix("certified-")), f"result records[relation={other}]"
            extra.append((f"tslCheckFields{numbers.camel('certified-' + other.removeprefix('certified-'))}",
                          f"{where}.compared | count", str(compared)))
            extra.append((f"tslCheckViolationsCertified{tail}", f"{where}.violations | count", str(violations)))
    except Missing:
        pass  # the table that needs them is skipped by name
    try:
        for (case, bound), found in smallest_ratios(src).items():
            extra.append((f"tslRatioCertifiedOverSmallestError{numbers.camel(case)}{numbers.camel(bound)}",
                          f"result records[case={case},bound={bound}].median_ratio | value", tables.fmt(found["median_ratio"])))
    except Missing:
        pass
    return numbers.write(src, extra)


def outputs(src: Sources) -> list[tuple[str, str, object]]:
    """``(id, kind, function)`` of every output of the manuscript."""
    made = [(name, "table", make) for name, make in (
        ("tab-main", tab_main), ("tab-bases", tab_bases), ("tab-platforms", tab_platforms), ("tab-ablation", tab_ablation),
        ("tab-tolerance", tab_tolerance), ("tab-hypotheses", tab_hypotheses), ("tab-price", tab_price),
        ("tab-checks", tab_checks))]
    made += [(name, "figure", make) for name, make in (
        ("fig-overhead", fig_overhead), ("fig-ratio-tightened", fig_ratio_tightened), ("fig-lsq-excess", fig_lsq_excess),
        ("fig-integral-errors", fig_integral_errors), ("fig-offset-sweep", fig_offset_sweep),
        ("fig-tolerance", fig_tolerance), ("fig-conserving-share", fig_conserving_share))]
    return made + [("numbers", "numbers", manuscript_numbers)]
