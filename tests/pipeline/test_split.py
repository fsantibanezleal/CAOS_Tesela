"""The split stage: validation, disjointness, counts and the expansion to sample ids."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from pipeline.stages import split

ROOT = Path(__file__).resolve().parents[2]
SOURCE = json.loads((ROOT / "data" / "sources" / "the-well-trl2d.json").read_text(encoding="utf-8"))
SPLIT = json.loads((ROOT / "data" / "splits" / "trl2d.json").read_text(encoding="utf-8"))


def test_the_committed_split_loads_and_expands_to_the_declared_counts() -> None:
    samples = split.sample_ids(SPLIT, SOURCE)
    assert {k: len(v) for k, v in samples.items()} == {"train": 5454, "val": 909, "test": 909, "evaluate": 36}


def test_sample_ids_carry_the_split_the_file_position_and_the_index() -> None:
    samples = split.sample_ids(SPLIT, SOURCE)
    names = [f["name"] for f in SOURCE["files"]]
    first = samples["evaluate"][0]
    k = names.index("test/turbulent_radiative_layer_tcool_0.03.hdf5")
    assert first.sample_id == f"test-{k:02d}-00025" and first.split == "test" and first.index == 25
    assert [s.index for s in samples["evaluate"][:4]] == [25, 50, 75, 100]
    ids = [s.sample_id for s in samples["train"]]
    assert len(set(ids)) == len(ids) and ids[0].startswith("train-")
    assert all(s.sample_id.startswith("test-") for s in samples["evaluate"])


def test_overlapping_selections_are_refused() -> None:
    doc = copy.deepcopy(SPLIT)
    doc["val"][0] = {**doc["test"][0], "start": 0, "stop": 2}
    with pytest.raises(split.SplitError, match="overlap"):
        split.check(doc, SOURCE)


def test_an_evaluate_selection_outside_test_is_refused() -> None:
    doc = copy.deepcopy(SPLIT)
    doc["evaluate"][0] = {**doc["train"][0], "start": 0, "stop": 3, "step": 1}
    with pytest.raises(split.SplitError, match="evaluate"):
        split.check(doc, SOURCE)


def test_counts_that_differ_from_the_expanded_ones_are_refused() -> None:
    doc = copy.deepcopy(SPLIT)
    doc["counts"]["evaluate"] = 35
    with pytest.raises(split.SplitError, match=r"evaluate.*35.*36"):
        split.check(doc, SOURCE)


def test_a_file_that_is_not_in_the_source_manifest_is_refused() -> None:
    doc = copy.deepcopy(SPLIT)
    doc["train"][0]["file"] = "train/absent.hdf5"
    with pytest.raises(split.SplitError, match="absent.hdf5"):
        split.check(doc, SOURCE)


def test_a_case_without_a_split_manifest_is_not_baked(tmp_path) -> None:
    with pytest.raises(split.SplitMissing, match="trl2d"):
        split.load("trl2d", tmp_path)


def test_a_document_that_departs_from_the_schema_is_refused(tmp_path) -> None:
    doc = copy.deepcopy(SPLIT)
    del doc["seed"]
    (tmp_path / "trl2d.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(split.SplitError, match="seed"):
        split.load("trl2d", tmp_path)


def test_loading_the_committed_split() -> None:
    assert split.load("trl2d")["counts"]["test"] == 909
