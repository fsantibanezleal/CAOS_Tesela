"""The ingestion contract (source and split manifests, field records): good documents validate, bad ones are rejected with
the reason and never coerced, and a split that is not a partition is refused."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pipeline.io import contract
from pipeline.stages import split

ROOT = Path(__file__).resolve().parents[1]
SOURCE = json.loads((ROOT / "data" / "sources" / "the-well-trl2d.json").read_text(encoding="utf-8"))
SPLIT = json.loads((ROOT / "data" / "splits" / "trl2d.json").read_text(encoding="utf-8"))


def test_good_documents_are_accepted():
    assert contract.validate(SOURCE, "source-manifest") == [] and contract.validate(SPLIT, "split-manifest") == []
    assert split.check(SPLIT, SOURCE)["evaluate"]


def test_adversarial_bad_source_manifests_are_rejected_not_coerced():
    cases = {
        "bytes": lambda d: d["files"][0].update(bytes="109051904"),     # a string for a number
        "sha256": lambda d: d["files"][0].update(sha256="7cfc"),        # a short hash
        "url": lambda d: d["files"][0].update(url="ftp://host/x"),      # not https
        "role": lambda d: d["files"][0].update(role="holdout"),         # not in the vocabulary
        "licence": lambda d: d.pop("licence"),                          # no licence
        "name": lambda d: d["files"][0].update(name="../escape.hdf5"),  # a path that leaves the dataset folder
    }
    for field, mutate in cases.items():
        bad = copy.deepcopy(SOURCE)
        mutate(bad)
        errs = contract.validate(bad, "source-manifest")
        assert errs and any(field in e for e in errs), (field, errs)
        with pytest.raises(contract.ContractError, match=field):
            contract.require(bad, "source-manifest", "test")


def test_adversarial_a_split_that_is_not_a_partition_is_refused_with_its_reason():
    bad = copy.deepcopy(SPLIT)
    bad["val"] = [dict(bad["test"][0])]
    with pytest.raises(split.SplitError, match="overlap"):
        split.check(bad, SOURCE)
    bad = copy.deepcopy(SPLIT)
    bad["counts"]["test"] = 1
    with pytest.raises(split.SplitError, match="test"):
        split.check(bad, SOURCE)
    bad = copy.deepcopy(SPLIT)
    bad["dataset_id"] = "another"
    with pytest.raises(split.SplitError, match="another"):
        split.check(bad, SOURCE)
