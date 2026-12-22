#!/usr/bin/env python3
"""Units gate at author time (CONTRACT 3b, GUIDE R-B3): every float literal in the pipeline's modules has a reviewed justification.

The pipeline compares and thresholds quantities that carry units (a density, a pressure, a water depth, a velocity). A float literal
written into a method or a stage is a magic number until someone says what quantity it is. This script walks the AST of every module
under ``data-pipeline/pipeline/``, collects the float literals (integers and strings, docstrings included, are not literals of this
kind), and requires each to appear in ``scripts/unit_constants_baseline.json`` with a justification that names its quantity.

An entry is keyed by (module, enclosing scope, value): a literal that moves inside its function, or a second use of the same value in
the same function, is the same entry. ``--update`` adds the entries that are new with an empty justification, drops the ones that no
longer exist, and keeps every justification already written; an entry with an empty justification fails the check, so ``--update``
is followed by the review. A literal that is a defect (a number standing for a measured quantity on a path several cases reach) is
not justified: it is listed in the baseline's ``defects`` section, printed on every run, and the report names it. Standard library only. The teselado engine is not walked: its constants are dimensionless and documented
in its own docstrings.

    python scripts/check_unit_constants.py            # exit 0 when every literal is justified
    python scripts/check_unit_constants.py --update   # write new entries (empty justification) and drop stale ones
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "data-pipeline" / "pipeline"
BASELINE = Path(__file__).resolve().with_name("unit_constants_baseline.json")
SCHEMA = "tesela.unit-constants/v1"
EMPTY = {"", "n/a", "na", "none", "tbd", "todo", "-"}


def scope_of(stack: list[str]) -> str:
    return ".".join(stack) if stack else "<module>"


class Collector(ast.NodeVisitor):
    """The float literals of one module with their enclosing scope (class and function names, outermost first)."""

    def __init__(self) -> None:
        self.stack: list[str] = []
        self.found: set[tuple[str, str]] = set()

    def _scoped(self, node: ast.AST, name: str) -> None:
        self.stack.append(name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._scoped(node, node.name)

    visit_AsyncFunctionDef = visit_FunctionDef  # noqa: N815

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scoped(node, node.name)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> None:
        if isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant) and isinstance(node.operand.value, float):
            self.found.add((scope_of(self.stack), repr(-node.operand.value)))
            return
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, float):
            self.found.add((scope_of(self.stack), repr(node.value)))


def literals(root: Path = PIPELINE, base: Path = ROOT) -> list[dict]:
    """Every (module, scope, value) float literal under ``root``, sorted."""
    out: list[dict] = []
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        collector = Collector()
        collector.visit(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        rel = path.relative_to(base).as_posix()
        out += [{"file": rel, "scope": scope, "value": value} for scope, value in collector.found]
    return sorted(out, key=lambda e: (e["file"], e["scope"], float(e["value"]), e["value"]))


def key(entry: dict) -> tuple[str, str, str]:
    return entry["file"], entry["scope"], entry["value"]


def load(path: Path = BASELINE) -> list[dict]:
    if not path.is_file():
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    return list(doc["constants"])


def defects(path: Path = BASELINE) -> list[dict]:
    """The literals reviewed and found to be a defect (a number that stands for a measured quantity on a path several cases reach):
    listed in the baseline's ``defects`` section, printed on every run, never counted as justified."""
    return json.loads(path.read_text(encoding="utf-8")).get("defects", []) if path.is_file() else []


def write(entries: list[dict], path: Path = BASELINE) -> None:
    doc = {"schema": SCHEMA, "constants": sorted(entries, key=lambda e: (e["file"], e["scope"], float(e["value"]), e["value"])),
           "defects": defects(path)}
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def problems(found: list[dict], baseline: list[dict]) -> list[str]:
    """What fails the gate: a literal not in the baseline, an entry with no justification, a baseline entry with no literal."""
    known = {key(e): e for e in baseline}
    here = {key(e) for e in found}
    out = []
    for e in found:
        entry = known.get(key(e))
        if entry is None:
            out.append(f"{e['file']} {e['scope']}: the float literal {e['value']} is not in the baseline (name its quantity, then run --update)")
        elif str(entry.get("justification", "")).strip().lower() in EMPTY:
            out.append(f"{e['file']} {e['scope']}: the float literal {e['value']} has no justification naming its quantity")
    for k in sorted(set(known) - here):
        out.append(f"{k[0]} {k[1]}: the baseline holds {k[2]}, which is no longer in the code (run --update)")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--update", action="store_true", help="write new entries with an empty justification and drop stale ones")
    ap.add_argument("--root", type=Path, default=PIPELINE, help="the directory to walk (default data-pipeline/pipeline)")
    ap.add_argument("--baseline", type=Path, default=BASELINE)
    args = ap.parse_args(argv)
    found = literals(args.root, ROOT if args.root.is_relative_to(ROOT) else args.root)
    baseline = load(args.baseline)
    if args.update:
        kept = {key(e): e for e in baseline}
        entries = [{**e, "justification": kept[key(e)]["justification"] if key(e) in kept else ""} for e in found]
        write(entries, args.baseline)
        blank = sum(1 for e in entries if not e["justification"].strip())
        print(f"unit constants: {len(entries)} entries written, {blank} awaiting a justification")
        return 0
    bad = problems(found, baseline)
    for line in bad:
        print(f"FAIL {line}")
    for d in defects(args.baseline):
        print(f"DEFECT {d['file']} {d['scope']} {d['value']} ({d['quantity']}): {d['statement']}")
    print(f"unit constants: {len(found)} float literals, {len(bad)} problems, {len(defects(args.baseline))} recorded defects")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
