#!/usr/bin/env python3
"""The mathematics of the wiki is written in the two forms GitHub hands to its renderer unchanged (ADR-0056).

GitHub renders a formula from the text its Markdown pipeline leaves. Inside a dollar block or a dollar span Markdown's
backslash escapes and its emphasis still act, so a thin space arrives as a comma and a row break as one backslash. Two
forms arrive as written: a fenced block with the info string `math`, and the inline form of a dollar sign, a backtick,
the formula, a backtick and a dollar sign. In every Markdown page under `docs/` and in `README.md` this guard refuses:

  - a dollar block, and a dollar span or a bare dollar sign outside code (money is written with its currency code);
  - a less-than or greater-than sign inside a formula (`\\lt`, `\\gt`);
  - a vertical bar inside an inline formula on a table row (`\\vert`, `\\lvert`, `\\rvert`, `\\mid`);
  - a row break as the last thing on a line of a fenced formula (GitHub appends a third backslash to it);
  - a macro of the manuscripts' preamble, which a page is not compiled with, and `\\label`, `\\ref`, `\\eqref`, `\\cite`.

`frontend/src/content/wiki-math.test.ts` parses every formula; this guard reads only their form. Exit 1 on any finding
and when no page is found.
Usage: python scripts/check_wiki_math.py [repo_root]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

FENCE = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})\s*([A-Za-z0-9_+-]*)")
QUOTE = re.compile(r"^\s*(?:>\s*)*")
# leftmost first: a formula in the backtick form (group 1), or an ordinary code span, which is not read
SPAN = re.compile(r"\$`([^`\n]+)`\$|(`+)(?!`).+?(?<!`)\2(?!`)", re.S)
MACRO = re.compile(r"\\(R|pos|norm|prox|diag|median|argmin|label|ref|eqref|cite[a-z]*)(?![A-Za-z])")


def in_formula(formula: str, table_row: bool) -> list[str]:
    found = []
    if re.search(r"[<>]", formula):
        found.append("a bare < or > inside a formula; write \\lt or \\gt")
    if table_row and "|" in formula:
        found.append("a bare | inside a formula on a table row; write \\vert, \\lvert, \\rvert or \\mid")
    found += [f"\\{m} is not defined on a page" for m in sorted({m.group(1) for m in MACRO.finditer(formula)})]
    return found


def page_findings(text: str) -> tuple[list[tuple[int, str]], int]:
    """The findings of one page with their line numbers, and the number of formulas it writes."""
    findings: list[tuple[int, str]] = []
    formulas = 0
    closer = kind = ""
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        body = QUOTE.sub("", line).rstrip()
        fence = FENCE.match(line)
        if closer:
            if body.startswith(closer) and not body.strip(closer[0] + " "):
                closer = ""
            elif kind == "math":
                findings += [(number, f) for f in in_formula(body, False)]
                if body.endswith("\\\\"):
                    findings.append((number, "a row break ends the line; start the next line with it"))
            continue
        if fence:
            closer, kind = fence.group(1), fence.group(2)
            formulas += kind == "math"
            continue
        rest, last = "", 0
        for span in SPAN.finditer(line):
            rest += line[last:span.start()]
            last = span.end()
            if span.group(1) is not None:
                formulas += 1
                findings += [(number, f) for f in in_formula(span.group(1), body.startswith("|"))]
        rest = (rest + line[last:]).replace("\\$", "")
        if "$$" in rest:
            findings.append((number, "a dollar block; write a fenced block with the info string math"))
        elif "$" in rest:
            findings.append((number, "a dollar sign outside code; write an inline formula in the backtick form"))
    if closer:
        findings.append((number, "a fenced block that never closes"))
    return findings, formulas


def pages(root: Path) -> list[Path]:
    found = sorted((root / "docs").rglob("*.md")) if (root / "docs").is_dir() else []
    return found + [p for p in [root / "README.md"] if p.is_file()]


def main(argv: list[str]) -> int:
    root = Path(argv[0]).resolve() if argv else Path(__file__).resolve().parent.parent
    files = pages(root)
    if not files:
        print("wiki math: no Markdown page under docs/ to check")
        return 1
    bad = total = 0
    for path in files:
        findings, formulas = page_findings(path.read_text(encoding="utf-8"))
        total += formulas
        bad += len(findings)
        for number, message in findings:
            print(f"wiki math: {path.relative_to(root).as_posix()}:{number}: {message}")
    if bad:
        return 1
    print(f"wiki math: OK, {total} formulas on {len(files)} pages in the forms GitHub leaves intact")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
