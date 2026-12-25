"""LaTeX ``tabular`` blocks with booktabs rules (no float, no caption) and the cells every document prints the same way."""
from __future__ import annotations

import math
import re

from pipeline.stats import ONE_FIELD, ONE_RUN, sig3

from .sources import Sources

PLATFORMS = ("cpu", "cuda", "browser")
STATUS = {"not-applicable": "not applicable", "not-measured": "not measured", "failed": "failed"}
ONE_RUN_MARK = r"$^{\dagger}$"
ONE_RUN_NOTE = r"$^{\dagger}$ interval over the fields of one run; it describes that run only."
_ESCAPES = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{",
            "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "<": r"\textless{}", ">": r"\textgreater{}"}


def esc(text: object) -> str:
    out = "".join(_ESCAPES.get(ch, ch) for ch in str(text))
    return out.replace("\u2264", r"$\le$").replace("\u2265", r"$\ge$")


def fmt(x: float) -> str:
    """Three significant digits."""
    v = sig3(float(x))
    if v == 0:
        return "0"
    exponent = math.floor(math.log10(abs(v)))
    if exponent < -4 or exponent >= 6:
        return rf"${v / 10 ** exponent:.2f}\times10^{{{exponent}}}$"
    return f"{v:.{max(0, 2 - exponent)}f}"


def limit_ratio(x: float) -> str:
    """A ratio to a limit of one: three digits, or as many as it takes for a value above the limit to print above 1.00."""
    out = fmt(x)
    if x <= 1.0 or out != "1.00":
        return out
    digits = 3
    while digits < 17 and float(f"{x:.{digits}f}") <= 1.0:
        digits += 1
    return f"{x:.{digits}f}"


def interval(value: dict, scale: float = 1.0) -> str:
    return f"[{fmt(value['ci_low'] * scale)}, {fmt(value['ci_high'] * scale)}]"


def has_no_interval(cell: dict) -> bool:
    return cell.get("interval_reason") == ONE_FIELD


def rate_cell(cell: dict | None, key: str = "bpv", scale: float = 1.0, absent: str = "not run") -> str:
    """A median with its interval as the matrix stores them, or the status of the cell; never a zero for an absent value."""
    if cell is None:
        return absent
    if cell["status"] != "measured":
        return STATUS[cell["status"]]
    value = cell.get(key)
    if value is None:
        return "not measured"
    median = fmt(value["median"] * scale)
    if has_no_interval(cell):
        return f"{median} (no interval)"
    mark = ONE_RUN_MARK if cell.get("interval_reason") == ONE_RUN else ""
    return f"{median} {interval(value, scale)}{mark}"


def number_cell(value: float | None, status: str = "not measured") -> str:
    return status if value is None else fmt(value)


def p_value(p: float) -> str:
    mantissa, exponent = f"{p:.2e}".split("e")
    return rf"${mantissa}\times10^{{{int(exponent)}}}$"


def p_cell(comparison: dict | None) -> str:
    """The Wilcoxon p with the fields and independent runs behind it."""
    if comparison is None:
        return "not compared"
    counts = rf"$n={comparison['n']}$, $n_{{\mathrm{{runs}}}}={comparison['n_runs']}$"
    if comparison["wilcoxon_p"] is None:
        return f"no Wilcoxon test ({counts})"
    return f"{p_value(comparison['wilcoxon_p'])} ({counts})"


def case_counts(src: Sources, case: str) -> str:
    """The head of a case column: the case with the fields and runs its measured cells hold, when they all agree."""
    pairs = {(c["n"], c["n_runs"]) for c in src.matrix["cells"] if c["case_id"] == case and c["status"] == "measured"}
    if len(pairs) != 1:
        return esc(case)
    n, runs = pairs.pop()
    return rf"{esc(case)} ($n={n}$, $n_{{\mathrm{{runs}}}}={runs}$)"


def tabular(spec: str, rows: list[list[str] | str], notes: tuple[str, ...] = ()) -> str:
    """A tabular; a row is a list of cells or a literal line (``\\midrule``)."""
    lines = [rf"\begin{{tabular}}{{{spec}}}", r"\toprule"]
    for row in rows:
        lines.append(row if isinstance(row, str) else " & ".join(row) + r" \\")
    lines.append(r"\bottomrule")
    width = len(re.sub(r"p\{[^}]*\}", "p", spec))
    for note in notes:
        lines.append(rf"\multicolumn{{{width}}}{{l}}{{\footnotesize {note}}} \\")
    lines.append(r"\end{tabular}")
    return "\n".join(lines) + "\n"


def interval_cell(found: dict, n: int, n_runs: int) -> str:
    """A median and interval computed from records, in the words of a matrix cell: no interval for one field, a mark for
    fields of one run."""
    if n == 1:
        return f"{fmt(found['median'])} (no interval)"
    return f"{fmt(found['median'])} {interval(found)}" + (ONE_RUN_MARK if n_runs == 1 else "")


def counts(entry: dict | None) -> str:
    """The fields and independent runs behind a cell, a comparison or a row."""
    return "" if entry is None else f"{entry['n']} ({entry['n_runs']})"


def longtable(spec: str, parts: list[tuple[list[list[str]], list]], notes: tuple[str, ...] = ()) -> str:
    """One ``longtable`` a part ``(head rows, body rows)``, each with its head repeated on every page. The first takes the
    document's caption and label through ``\\tslcaption``; the others do not step the table counter."""
    width = len(re.sub(r"p\{[^}]*\}", "p", spec))
    out = []
    for k, (head, body) in enumerate(parts):
        top = [r"\toprule"] + [" & ".join(row) + r" \\" for row in head] + [r"\midrule"]
        lines = [r"\addtocounter{table}{-1}"] if k else []
        lines.append(rf"\begin{{longtable}}{{{spec}}}")
        lines += ([r"\tslcaption \\"] if not k else []) + top + [r"\endfirsthead"] + top + [r"\endhead", r"\bottomrule",
                                                                                   r"\endlastfoot"]
        lines += [row if isinstance(row, str) else " & ".join(row) + r" \\" for row in body]
        if k == len(parts) - 1:
            lines += [rf"\multicolumn{{{width}}}{{l}}{{\footnotesize {note}}} \\" for note in notes]
        lines.append(r"\end{longtable}")
        out.append("\n".join(lines) + "\n")
    return "".join(out)


def methods_by_case(src: Sources, bound: str, key: str, cases: list[str] | None = None, per_panel: int = 4,
                    cell_text=None, methods: list[str] | None = None, notes: tuple[str, ...] = ()) -> str:
    """Rows of methods by columns of cases, one ``longtable`` a panel of ``per_panel`` cases."""
    cases = cases or src.cases
    methods = list(src.methods) if methods is None else methods
    text = cell_text or (lambda case, method: rate_cell(src.cell(case, method, bound), key))
    parts = []
    marked = False
    for start in range(0, len(cases), per_panel):
        panel = cases[start:start + per_panel]
        pad = [""] * (per_panel - len(panel))
        body = []
        for method in methods:
            values = [text(c, method) for c in panel]
            marked = marked or any(ONE_RUN_MARK in v for v in values)
            body.append([esc(src.name(method))] + values + pad)
        parts.append(([["Method"] + [case_counts(src, c) for c in panel] + pad], body))
    return longtable("l" + "r" * per_panel, parts, notes + ((ONE_RUN_NOTE,) if marked else ()))


def platform_table(src: Sources, methods: list[str], decoded: bool = False) -> str:
    """The worst error over the pointwise bound and over the integral tolerance on each decoder platform, over every
    measured cell of each method."""
    head = ["Method", "Cells"] + [f"{p} {u}" for p in ("CPU", "CUDA", "browser")
                                  for u in (r"$\max|e|/\varepsilon$", r"integral$/\tau$")]
    if decoded:
        head += [f"{p} fields decoded" for p in ("CPU", "CUDA", "browser")]
    rows: list = [head, r"\midrule"]
    for method in methods:
        cells = [c for c in src.matrix["cells"] if c["method_id"] == method and c["status"] == "measured"]
        row = [esc(src.name(method)), str(len(cells))]
        for platform in PLATFORMS:
            for key in ("decoders", "decoders_integral"):
                values = [c[key][platform] for c in cells]
                have = [v for v in values if v is not None]
                if not have:
                    row.append("not measured")
                else:
                    gap = len(values) - len(have)
                    row.append(limit_ratio(max(have)) + (f" ({gap} cells not measured)" if gap else ""))
        if decoded:
            row += [str(sum(c["n"] for c in cells if c["decoders"][p] is not None)) for p in PLATFORMS]
        rows.append(row)
    return tabular("lr" + "r" * (9 if decoded else 6), rows)
