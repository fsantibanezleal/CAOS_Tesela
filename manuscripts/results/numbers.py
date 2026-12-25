"""``numbers.tex``: one command per number a sentence quotes, each preceded by a comment that names its matrix path and
the form it is printed in. No number is typed by hand in a document."""
from __future__ import annotations

import re
from statistics import median

from . import tables
from .sources import Missing, Sources

DIGITS = ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")
OVERHEADS = (("certified", "lorenzo"), ("certified-classes", "lorenzo-classes"), ("certified-sz3", "sz3"),
             ("certified-sperr", "sperr"), ("certified-set-field", "set-field"), ("certified-projection", "lorenzo"),
             ("certified", "tightened-bound"), ("tesela", "tessellation"))


def camel(identifier: str) -> str:
    """Letters only: every run of letters capitalised, every digit spelled (``e1e-3`` is ``EOneEThree``)."""
    parts = re.findall(r"[A-Za-z]+|[0-9]", identifier)
    return "".join(DIGITS[int(p)] if p.isdigit() else p[0].upper() + p[1:] for p in parts)


def whole_sizes(src: Sources, case: str, method: str, bound: str) -> dict[str, int] | None:
    """The bits of every description of a cell, streams and header together, by sample; none when the records are not at hand or do
    not state their header."""
    try:
        rows = src.records(case, method, bound)
    except Missing:
        return None
    if any(r.get("header_bytes") is None for r in rows):
        return None
    return {r["sample_id"]: r["payload_bits"] + 8 * r["header_bytes"] for r in rows}


def write(src: Sources, extra: tuple[tuple[str, str, str], ...] | list = ()) -> str:
    """``extra`` are a document's own numbers as ``(command, path and form, value)``."""
    out: dict[str, tuple[str, str]] = {}

    def add(name: str, path: str, value: str) -> None:
        if name in out:
            raise ValueError(f"two numbers share the command {name}")
        out[name] = (path, value)

    for c in src.matrix["cells"]:
        if c["status"] != "measured":
            continue
        where = f"cells[case={c['case_id']},method={c['method_id']},bound={c['bound']}]"
        tail = camel(c["method_id"]) + camel(c["case_id"]) + camel(c["bound"])
        for key, short in (("bpv", "Bpv"), ("rel_l2_weighted", "RelError"), ("spectrum_kept", "SpectrumKept")):
            value = c.get(key)
            if value is None:
                continue
            add(f"tsl{short}{tail}", f"{where}.{key}.median | value", tables.fmt(value["median"]))
            none = tables.has_no_interval(c)
            add(f"tsl{short}Interval{tail}", f"{where}.{key} | interval",
                "no interval" if none else tables.interval(value))
        if c.get("header_bytes") is not None:
            add(f"tslHeader{tail}", f"{where}.header_bytes | value", tables.fmt(c["header_bytes"]))
    for m in src.matrix["comparisons"]:
        key = (m["method_a"], m["method_b"])
        where = f"comparisons[case={m['case_id']},bound={m['bound']},a={key[0]},b={key[1]}]"
        tail = f"{camel(key[0])}Over{camel(key[1])}{camel(m['case_id'])}{camel(m['bound'])}"
        add(f"tslRatio{tail}", f"{where}.median_ratio | value", tables.fmt(m["median_ratio"]))
        add(f"tslPvalue{tail}", f"{where} | pvalue", tables.p_cell(m))
        if key in OVERHEADS:
            add(f"tslOverhead{tail}", f"{where}.median_ratio | percent",
                tables.fmt(100.0 * (m["median_ratio"] - 1.0)) + r"\,\%")
            first, second = (whole_sizes(src, m["case_id"], method, m["bound"]) for method in key)
            if first and second:
                ratios = [first[s] / second[s] for s in sorted(first) if s in second]
                add(f"tslWholeRatio{tail}", f"result records[case={m['case_id']},bound={m['bound']},a={key[0]},b={key[1]}], median "
                    "over the fields of streams plus header over streams plus header | whole", tables.fmt(median(ratios)))
    for a in src.matrix["ablation"]:
        for row in a["rows"]:
            if row["bits"] is None:
                continue
            where = (f"ablation[case={a['case_id']},group={a['group']},bound={a['bound']}].rows[method="
                     f"{row['method_id']}].bits.median | value")
            add(f"tslAblationBits{camel(a['group'])}{camel(row['method_id'])}{camel(a['case_id'])}{camel(a['bound'])}",
                where, tables.fmt(row["bits"]["median"]))
    for k in src.matrix["criteria"]:
        where = f"criteria[id={k['id']}]"
        add(f"tslCriterion{camel(k['id'])}", f"{where}.measured.en | text", tables.esc(k["measured"]["en"]))
        add(f"tslCriterionMet{camel(k['id'])}", f"{where}.met | met", "met" if k["met"] else "not met")
    for name, path, value in extra:
        add(name, path, value)
    head = "% Written by manuscripts/build_results.py from the method matrix. Do not edit.\n"
    return head + "".join(f"% {path}\n\\newcommand{{\\{name}}}{{{value}}}\n" for name, (path, value) in out.items())
