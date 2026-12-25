"""Contract case-bundle 2.2.0: the optional ``tessellation.guard`` block, the tree the tree guard kept and the payload bits of every
candidate it tried. A bundle of the version before, without the block, still validates."""
from __future__ import annotations

import copy

import contract_schemas as cs
import pytest

from pipeline.io import formats

CANDIDATES = [{"tree": "pruned", "patch": None, "priced_on": "codes", "payload_bits": 3416},
              {"tree": "fixed", "patch": 16, "priced_on": "differences", "payload_bits": 2728},
              {"tree": "fixed", "patch": 32, "payload_bits": 4336}]
SHAPES = {"pruned": {"kept": "pruned", "patch": None, "candidates": CANDIDATES},
          "fixed": {"kept": "fixed", "patch": 16, "candidates": CANDIDATES},
          "fixed without candidates": {"kept": "fixed", "patch": 16, "candidates": None}}


def bundle(guard: dict | None) -> dict:
    doc = copy.deepcopy(formats.read_json(cs.DERIVED_ROOTS["fixture"] / "fx-grid" / "e1e-3" / "bundle.json"))
    doc["tessellation"].pop("guard", None)
    if guard is not None:
        doc["tessellation"]["guard"] = guard
    return doc


def test_a_bundle_of_the_version_before_without_the_block_validates() -> None:
    assert cs.errors("case-bundle", bundle(None)) == []


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_a_bundle_with_the_block_validates(shape) -> None:
    assert cs.errors("case-bundle", bundle(SHAPES[shape])) == []


@pytest.mark.parametrize("bad", [
    {**SHAPES["fixed"], "kept": "both"},
    {**SHAPES["fixed"], "candidates": [{**CANDIDATES[0], "payload_bits": -1}]},
    {**SHAPES["fixed"], "other": 1},
    {**SHAPES["fixed"], "candidates": [{**CANDIDATES[0], "other": 1}]},
    {**SHAPES["fixed"], "candidates": [{**CANDIDATES[0], "priced_on": "bits"}]},
    {**SHAPES["fixed"], "patch": 0},
    {"kept": "fixed", "patch": 16},
], ids=["kept", "payload_bits", "unknown key", "unknown candidate key", "priced_on", "patch", "no candidates key"])
def test_a_wrong_block_is_refused(bad) -> None:
    assert cs.errors("case-bundle", bundle(bad))


def test_the_tessellation_block_takes_no_other_key() -> None:
    doc = bundle(SHAPES["fixed"])
    doc["tessellation"]["extra"] = 1
    assert cs.errors("case-bundle", doc)
