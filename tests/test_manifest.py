"""CONTRACT 2 (artifact) tests: the manifest names real artifacts with the recorded byte sizes, the lane verdict of each is
consistent with the gate, and the bake is deterministic apart from the timings."""
from __future__ import annotations

import pytest
from pipeline import fixtures
from pipeline.core import gate
from pipeline.io import formats


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return fixtures.sandbox(tmp_path_factory.mktemp("manifest-world"))


def test_manifest_matches_artifacts_and_gate(world):
    m = world.manifest
    assert m["schema"] == "tesela.manifest/v1" and m["case_id"] == "fx-grid"
    for art in m["artifacts"]:
        path = world.derived / art["path"]
        assert path.is_file() and path.stat().st_size == art["bytes"], art["path"]
        assert art["lane"] in ("live", "precompute") and art["gate"]["lane"] == art["lane"], art["path"]
    by = {a["schema"]: a for a in m["artifacts"]}
    assert by["tesela.bundle/v1"]["lane"] == "precompute" and by["binary"]["lane"] == "precompute"
    assert by["tesela.bundle/v1"]["gate"]["reasons"] == ["the encoders run offline"]
    # a recovery fixture of this size and speed is live: the gate agrees with its own rule
    rec = by["tesela.recovery/v1"]
    assert rec["lane"] == "live", rec["gate"]["reasons"]
    assert rec["gate"] == gate.classify_recovery(binary_bytes=rec["gate"]["trace_bytes"], run_ms=0.0)


def test_the_index_lists_the_case_and_the_matrix(world):
    idx = world.index
    assert [c["case_id"] for c in idx["cases"]] == ["fx-grid"] and idx["files"] == ["matrix.json"]
    assert formats.read_json(world.derived / "manifests" / "index.json") == idx


def test_the_manifest_records_the_source_and_its_licence(world):
    src = world.manifest["source"]
    assert src["dataset_id"] == "fx-grid" and src["licence_id"] == "MIT" and src["attribution"]
    assert world.manifest["domain"]["weights"] == "cell-volume" and world.manifest["real_or_synthetic"] == "synthetic"


def test_the_same_inputs_bake_the_same_documents_apart_from_the_timings(world, tmp_path):
    again = fixtures.sandbox(tmp_path)
    assert again.manifest == world.manifest and again.index == world.index
    for tag in ("e1e-3",):
        for name in ("bundle.json", "bundle.bin", "recovery.json"):
            assert (again.derived / "fx-grid" / tag / name).read_bytes() == (world.derived / "fx-grid" / tag / name).read_bytes()
