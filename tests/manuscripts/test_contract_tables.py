"""The contract tables of the technical report are written from the schema files: every field is there once, every number has a
unit, and a keyword, a pattern or a field the writer does not know stops it instead of leaving a gap in the table."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "manuscripts"), str(ROOT / "data-pipeline")]

from results import contracts  # noqa: E402

LOCK = json.loads((ROOT / "docs" / "contracts" / "versions.lock.json").read_text(encoding="utf-8"))
SCHEMAS = ROOT / "docs" / "contracts" / "schemas"


def names_of(schema: object) -> set[str]:
    """Every property name anywhere in a schema file, read without the writer's own walk."""
    out: set[str] = set()
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key == "properties" and isinstance(value, dict):
                out |= set(value)
            out |= names_of(value)
    elif isinstance(schema, list):
        for value in schema:
            out |= names_of(value)
    return out


def test_there_is_one_table_per_contract_of_the_catalog() -> None:
    assert len(contracts.TITLES) == 14
    assert {i for i, _, _ in contracts.catalog()} == set(contracts.TITLES)
    for cid, version, _ in contracts.catalog():
        assert LOCK[cid]["version"] == version, cid
        assert f"version {version}" in contracts.table(cid)


@pytest.mark.parametrize("cid", [i for i, _, p in contracts.catalog() if p.endswith(".schema.json")])
def test_every_property_of_the_schema_is_in_its_table(cid) -> None:
    path = next(p for i, _, p in contracts.catalog() if i == cid)
    schema = json.loads((ROOT / path).read_text(encoding="utf-8"))
    rows = contracts.fields(cid)
    seen = {part for r in rows for part in re.split(r"[.\[\]]+", r.path) if part} | {m for r in rows for m in r.members}
    assert names_of(schema) - seen == set()
    paths = [r.path for r in rows]
    assert len(paths) == len(set(paths)), "a field is listed once"
    assert {r.path for r in rows if r.required and "." not in r.path and "[" not in r.path} == set(schema["required"])


@pytest.mark.parametrize("cid", [i for i, _, p in contracts.catalog() if p.endswith(".schema.json")])
def test_every_number_has_a_unit(cid) -> None:
    for row in contracts.fields(cid):
        if row.numeric:
            assert row.unit, f"{cid}: {row.path} has no unit in results/contracts.py"


def test_a_few_rows_read_as_the_schemas_state_them() -> None:
    record = {r.path: r for r in contracts.fields("result-record")}
    assert (record["eps"].kind, record["eps"].unit, record["eps"].values) == ("number", "$[u]$", "above 0")
    assert (record["tau"].kind, record["tau"].unit) == ("number or null", "$[u][w]$")
    assert record["decoders.cuda"].unit == r"of $\varepsilon$" and record["decoders_integral.cuda"].unit == r"of $\tau$"
    assert record["seed"].required and not record["guard"].required
    matrix = {r.path: r for r in contracts.fields("method-matrix")}
    assert matrix["cells[].bpv"].members == ("median", "ci_low", "ci_high") and matrix["cells[].bpv"].unit == "bit per value"
    assert "cells[].bpv.median" not in matrix, "an interval is one row"
    split = {r.path: r for r in contracts.fields("split-manifest")}
    assert split["train[].step"].unit == "samples"
    assert "evaluate[].step" not in split and split["evaluate"].values.endswith(r"as in \path{train}"), "a repeated block is named"
    entry = {r.path: r for r in contracts.fields("readiness")}
    assert entry["contracts[].provenance"].kind == "string or null" and "None" not in entry["contracts[].provenance"].values
    assert entry["contracts"].values.endswith(contracts.RULE), "the rules between the members of an entry are flagged"
    fixture = {r.path: r for r in contracts.fields("recovery-fixture")}
    assert fixture["step"].unit == "$[u]$"


def test_a_number_without_a_unit_a_pattern_without_words_and_an_unknown_keyword_stop_the_writer() -> None:
    base = {"type": "object", "required": [], "properties": {}}
    with pytest.raises(contracts.Undeclared, match="furlongs"):
        contracts.walk("result-record", {**base, "properties": {"furlongs": {"type": "number"}}})
    with pytest.raises(contracts.Undeclared, match="pattern"):
        contracts.walk("result-record", {**base, "properties": {"x": {"type": "string", "pattern": "^q$"}}})
    with pytest.raises(contracts.Undeclared, match="multipleOf"):
        contracts.walk("result-record", {**base, "properties": {"eps": {"type": "number", "multipleOf": 2}}})


def test_the_tables_are_latex_the_report_can_input() -> None:
    for cid, _, _ in contracts.catalog():
        text = contracts.table(cid)
        assert text.count(r"\begin{longtable}") == text.count(r"\end{longtable}") == 1
        assert rf"\label{{tab:contract-{cid}}}" in text
        caption = re.search(r"\\caption\{(.*?)\}\\label", text, re.S)
        assert caption and len(caption.group(1).split()) >= 15
        body = [line for line in text.splitlines() if line.endswith(r"\\") and r"\path" in line]
        assert body and all(line.count(" & ") == 4 for line in body), cid
        assert "\u2014" not in text and "\u2192" not in text


def test_the_command_writes_the_fourteen_files(tmp_path) -> None:
    assert contracts.main(["--out-root", str(tmp_path)]) == 0
    folder = tmp_path / "tesela-technical-report" / "generated" / "tables"
    assert sorted(p.name for p in folder.iterdir()) == sorted(f"tab-contract-{i}.tex" for i in contracts.TITLES)
    first = (folder / "tab-contract-api.tex").read_bytes()
    assert contracts.main(["--out-root", str(tmp_path)]) == 0
    assert (folder / "tab-contract-api.tex").read_bytes() == first and b"\r" not in first
