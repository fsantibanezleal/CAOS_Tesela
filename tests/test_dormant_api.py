"""The dormant app/ serves the committed documents as they are and nothing outside data/derived. The service layer is
stdlib only, so this runs without the API lane installed."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services import content  # noqa: E402


def test_serves_the_index_every_manifest_and_every_artifact_it_names():
    index = content.load_index()
    assert index is not None and index["cases"], "the committed index lists the baked cases"
    for entry in index["cases"]:
        m = content.load_manifest(entry["case_id"])
        assert m is not None and m["case_id"] == entry["case_id"]
        entries = content.artifact_entries(m)
        if len(m["domain"].get("shape") or ()) == 3:
            assert entries == [], f"{entry['case_id']}: a three-dimensional case is measured, not published"
            continue
        assert {a["format"] for a in entries} == {"json", "binary"}, f"{entry['case_id']}: bundles and their binary"
        for art in entries:
            served = content.load_artifact(art["path"])
            assert served is not None, art["path"]
            assert isinstance(served, bytes) == (art["format"] == "binary"), art["path"]


def test_reads_the_artifacts_a_manifest_names():
    assert content.artifact_entries({"artifacts": [{"path": "B/v1.json", "format": "json"}, {"path": "B/v2.bin"}, {"x": 1}]}) == [
        {"path": "B/v1.json", "format": "json"}, {"path": "B/v2.bin"}]
    assert content.artifact_entries({}) == [] and content.artifact_entries({"artifacts": "no"}) == []


def test_nothing_outside_the_derived_root():
    assert content.load_artifact("../../VERSION") is None
    assert content.load_artifact("manifests/../../../pyproject.toml") is None
    assert content.load_artifact("../../package.json") is None
    assert content.load_manifest("../index") is None
    assert content.load_manifest("..\\index") is None


def test_an_absent_index_is_none_not_an_empty_index(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert content.load_index() is None
    assert content.load_readiness() is None
    assert content.load_matrix() is None
    assert content.load_manifest("trl2d") is None


def test_readiness_is_the_committed_document_with_the_api_row_available():
    doc = content.load_readiness()
    assert doc is not None
    api = next(e for e in doc["contracts"] if e["id"] == "api")
    assert (api["state"], api["provenance"], api["reason"], api["missing"]) == ("available", "real", None, [])
    assert [e["state"] for e in doc["contracts"] if e["id"] != "api"]  # the other rows are served unchanged


def test_the_matrix_is_the_committed_document():
    doc = content.load_matrix()
    assert doc is not None and doc["schema"] == "tesela.matrix/v1" and doc["cells"]
