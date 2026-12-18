"""Catalog row split-manifest 1.0.0 (boundary B3, the split): the committed manifests validate against their sources, the
selections are disjoint, the selectors expand to the declared counts, and the provider tree's split is swappable."""
from __future__ import annotations

import copy

import pytest
from pipeline.stages import split

from contract_schemas import ROOT, errors, load_json

SPLITS = sorted((ROOT / "data" / "splits").glob("*.json"))
FIXTURES = ROOT / "docs" / "contracts" / "fixtures" / "data"


def source_of(doc: dict, base=ROOT / "data") -> dict:
    return load_json(base / "sources" / f"{doc['dataset_id']}.json")


def test_committed_splits_validate_and_are_disjoint():
    assert SPLITS
    for path in SPLITS:
        doc = load_json(path)
        assert errors("split-manifest", doc) == [], path.name
        samples = split.check(doc, source_of(doc))
        keys = [(s.file, s.index) for k in ("train", "val", "test") for s in samples[k]]
        assert len(keys) == len(set(keys)), f"{path.name}: a sample is in two selections"
        assert doc["case_id"] == path.stem


def test_selectors_expand_to_the_declared_counts():
    for path in SPLITS:
        doc = load_json(path)
        samples = split.sample_ids(doc, source_of(doc))
        assert {k: len(v) for k, v in samples.items()} == doc["counts"], path.name
        for k, v in samples.items():
            ids = [s.sample_id for s in v]
            assert len(ids) == len(set(ids)), f"{path.name}: {k} repeats a sample id"
    ev = load_json(ROOT / "data" / "splits" / "trl2d.json")
    assert ev["counts"]["evaluate"] == 36


def test_adversarial_a_selector_that_overlaps_or_miscounts_is_refused():
    doc = load_json(SPLITS[0])
    src = source_of(doc)
    bad = copy.deepcopy(doc)
    bad["train"].append(dict(bad["test"][0]))
    with pytest.raises(split.SplitError, match="overlap"):
        split.check(bad, src)
    bad = copy.deepcopy(doc)
    bad["counts"]["train"] += 1
    with pytest.raises(split.SplitError, match="train"):
        split.check(bad, src)
    bad = copy.deepcopy(doc)
    bad["test"][0]["step"] = 0
    with pytest.raises(split.SplitError):
        split.check(bad, src)


def test_swap_fixture_and_committed_splits():
    fixture = load_json(FIXTURES / "splits" / "fx-grid.json")
    assert errors("split-manifest", fixture) == []
    samples = split.check(fixture, source_of(fixture, FIXTURES))
    assert [s.sample_id for s in samples["evaluate"]] == ["test-0000"]
    committed = load_json(SPLITS[0])
    assert set(fixture) == set(committed)
