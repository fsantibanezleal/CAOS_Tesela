"""Contracts result-record 4.1.0 and method-matrix 4.2.0: the optional ``header_bytes`` of a record and of a cell, the bytes of
the stored description that are no stream payload. A document of the version before stays valid; a zero or a string is refused."""
from __future__ import annotations

import copy

import contract_schemas as cs


def test_a_record_is_valid_with_and_without_the_header_size(world) -> None:
    written = world.results[("lorenzo", "e1e-3")][0]
    before = {k: v for k, v in written.items() if k != "header_bytes"}
    assert written["header_bytes"] >= 1 and cs.errors("result-record", written) == [] and cs.errors("result-record", before) == []
    for bad in (0, -1, "312", 1.5, None):
        assert cs.errors("result-record", {**before, "header_bytes": bad}), bad


def test_a_cell_is_valid_with_and_without_the_header_size(world) -> None:
    matrix = copy.deepcopy(world.matrix)
    cell = next(c for c in matrix["cells"] if c["status"] == "measured")
    assert cell["header_bytes"] >= 1 and cs.errors("method-matrix", matrix) == []
    del cell["header_bytes"]
    assert cs.errors("method-matrix", matrix) == []
    for bad in (0, "312", None):
        cell["header_bytes"] = bad
        assert cs.errors("method-matrix", matrix), bad


def test_the_history_names_both_minor_steps() -> None:
    catalog = (cs.CONTRACTS / "catalog.md").read_text(encoding="utf-8")
    lock = cs.load_json(cs.CONTRACTS / "versions.lock.json")
    for cid, version in (("result-record", "4.1.0"), ("method-matrix", "4.2.0")):
        assert lock[cid]["version"] == version and f"| {cid} | {version} |" in catalog
        assert any(line.startswith(f"| {cid} | {version} |") and line.rstrip().endswith("| minor |") for line in catalog.splitlines())
