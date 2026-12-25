"""Contracts result-record 4.0.0, method-matrix 4.1.0 and case-bundle 2.1.0: the optional ``residual_classes`` block of a record
and of a cell, the two required measures, and the class map of a bundle, whose block and array come together."""
from __future__ import annotations

import copy

import contract_schemas as cs
import pytest

from pipeline.io import formats

BLOCK = {"differences": True, "n_classes": 4, "n_leaves": 12, "map_bits": 96, "symbol_bits": 640}
CELL_BLOCK = {"share_with_classes": 0.5, "differences_share": 0.5, "n_classes": {"min": 1, "max": 4}, "n_leaves": 6.0, "map_share": 0.05}


def record(world) -> dict:
    return copy.deepcopy(world.results[("lorenzo", "e1e-3")][0])


def cell(world) -> dict:
    return copy.deepcopy(next(c for c in world.matrix["cells"] if c["method_id"] == "lorenzo"))


def matrix_with(world, c: dict) -> list[str]:
    doc = copy.deepcopy(world.matrix)
    doc["cells"] = [c] + [x for x in doc["cells"] if x["method_id"] != "lorenzo"]
    return cs.errors("method-matrix", doc)


def test_a_record_is_valid_with_and_without_the_block(world) -> None:
    base = record(world)
    assert "residual_classes" not in base and cs.errors("result-record", base) == []
    assert cs.errors("result-record", {**base, "residual_classes": BLOCK}) == []
    written = world.results[("lorenzo-classes", "e1e-3")][0]
    assert written["residual_classes"]["n_classes"] >= 1
    for bad in ({**BLOCK, "n_classes": 0}, {**BLOCK, "map_bits": -1}, {k: v for k, v in BLOCK.items() if k != "n_leaves"},
                {**BLOCK, "other": 1}):
        assert cs.errors("result-record", {**base, "residual_classes": bad}), bad


@pytest.mark.parametrize("name", ["rel_l2_weighted", "spectrum_kept"])
def test_the_two_measures_are_required_in_records_and_cells(world, name) -> None:
    assert cs.errors("result-record", {k: v for k, v in record(world).items() if k != name})
    c = cell(world)
    assert matrix_with(world, c) == []
    del c[name]
    assert matrix_with(world, c)


def test_the_measures_hold_their_ranges(world) -> None:
    assert cs.errors("result-record", {**record(world), "spectrum_kept": None}) == []
    for bad in ({"spectrum_kept": 1.5}, {"spectrum_kept": -0.1}, {"rel_l2_weighted": None}, {"rel_l2_weighted": -1}):
        assert cs.errors("result-record", {**record(world), **bad}), bad


def test_a_cell_is_valid_with_and_without_the_block(world) -> None:
    c = cell(world)
    assert "residual_classes" not in c and matrix_with(world, c) == []
    assert matrix_with(world, {**c, "residual_classes": CELL_BLOCK}) == []
    for bad in ({**CELL_BLOCK, "share_with_classes": 2}, {k: v for k, v in CELL_BLOCK.items() if k != "map_share"}):
        assert matrix_with(world, {**c, "residual_classes": bad}), bad


def test_a_cell_is_valid_with_and_without_the_share_of_descriptions_with_symbols(world) -> None:
    c = cell(world)
    assert "symbols_share" not in c and matrix_with(world, {**c, "symbols_share": 0.25}) == []
    for bad in (1.5, -0.1, None, "0.5"):
        assert matrix_with(world, {**c, "symbols_share": bad}), bad


def test_a_bundle_holds_the_block_and_the_array_together(world) -> None:
    tag = world.case.default_bound
    base = formats.read_json(world.derived / world.case.id / tag / "bundle.json")
    classes = {**BLOCK, "bits": [160, 160, 160, 160]}
    array = {"name": "residual.class", "dtype": "uint8", "shape": [32, 32], "offset": 0, "bytes": 1024, "scale": None,
             "origin": None}
    base.pop("classes", None)
    base["arrays"] = [a for a in base["arrays"] if a["name"] != "residual.class"]
    assert cs.errors("case-bundle", base) == []
    assert cs.errors("case-bundle", {**base, "classes": classes, "arrays": base["arrays"] + [array]}) == []
    assert cs.errors("case-bundle", {**base, "classes": classes}), "the block without its array"
    assert cs.errors("case-bundle", {**base, "arrays": base["arrays"] + [array]}), "the array without its block"
    assert cs.errors("case-bundle", {**base, "classes": {**classes, "n_classes": 1}, "arrays": base["arrays"] + [array]}), \
        "one table is not a class map"
