"""Catalog row source-manifest 1.0.0 (boundary B1, public dataset hosts to ingest): the committed manifests validate, ingest
plans any valid manifest, and the provider tree's manifest is swappable for a committed one."""
from __future__ import annotations

import json
import shutil

import pytest
from pipeline.stages import ingest

from contract_schemas import ROOT, errors, load_json

SOURCES = sorted((ROOT / "data" / "sources").glob("*.json"))
FIXTURE = ROOT / "docs" / "contracts" / "fixtures" / "data" / "sources" / "fx-grid.json"
EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "source-manifest.json"


def test_committed_source_manifests_validate():
    assert SOURCES, "no source manifest is committed"
    for path in SOURCES:
        doc = load_json(path)
        assert errors("source-manifest", doc) == [], path.name
        names = [f["name"] for f in doc["files"]]
        assert len(names) == len(set(names)), f"{path.name}: duplicate file names"
        assert doc["dataset_id"] == path.stem, path.name
        if doc["access"] == "https":
            assert all(f["bytes"] and f["sha256"] for f in doc["files"]), f"{path.name}: an https file without size or hash"
        assert doc["licence"]["id"] and doc["licence"]["attribution"], path.name


def test_the_example_is_a_committed_manifest():
    assert errors("source-manifest", load_json(EXAMPLE)) == []


def test_ingest_plans_any_valid_manifest(tmp_path):
    for path in (*SOURCES, FIXTURE):
        doc = load_json(path)
        plan = ingest.plan(doc, None, tmp_path / path.stem)
        assert [f.name for f in plan.files] == [f["name"] for f in doc["files"]]
        assert len(plan.absent) == len(doc["files"]) and not plan.complete, path.name
        assert plan.total_bytes == sum(f["bytes"] or 0 for f in doc["files"])


def test_a_present_file_of_the_right_size_is_not_fetched_again(tmp_path):
    doc = load_json(FIXTURE)
    f = doc["files"][0]
    target = tmp_path / f["name"]
    target.write_bytes(b"x" * f["bytes"])
    assert ingest.plan(doc, None, tmp_path).complete
    assert not ingest.plan(doc, None, tmp_path, verify=True).complete  # the hash tells it apart


def test_adversarial_a_manifest_that_departs_from_the_schema_is_named():
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    for mutate, field in ((lambda d: d.update(retrieved="today"), "retrieved"), (lambda d: d["files"][0].update(role="x"), "role"),
                          (lambda d: d["files"][0].update(sha256="abc"), "sha256"), (lambda d: d.pop("licence"), "licence")):
        bad = json.loads(json.dumps(doc))
        mutate(bad)
        assert any(field in e for e in errors("source-manifest", bad)), field


def test_swap_fixture_and_committed_sources(tmp_path):
    """Any valid manifest is planned the same way: the fixture's (one generated file) and the committed dataset's."""
    committed, fixture = load_json(SOURCES[0]), load_json(FIXTURE)
    assert set(committed) == set(fixture)
    for doc in (committed, fixture):
        plan = ingest.plan(doc, None, tmp_path / "root")
        assert plan.files and all(f.state == "absent" for f in plan.files)
    shutil.rmtree(tmp_path / "root", ignore_errors=True)
    with pytest.raises(ingest.IngestError):
        ingest.run({**fixture, "files": [{**fixture["files"][0], "url": "http://127.0.0.1:9/x"}]}, None, tmp_path / "raw")
