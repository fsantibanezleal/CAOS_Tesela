"""The publish mode of a case manifest (case-manifest 5.1.0) and the artifact gate that reads it: a metrics case lists no
artifact and says why, a bundle case lists at least one; scripts/check_artifacts.py accepts an empty list only for the former."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from toycases import grid_case, volume_case

from pipeline import pipeline as pl
from pipeline.io import contract

ROOT = Path(__file__).resolve().parents[2]
REASON = {"en": "SDRBench states no licence for redistributing its fields, so this build publishes the measured metrics only, "
                "never a field or a reconstruction.",
          "es": "SDRBench no declara una licencia para redistribuir sus campos, así que esta versión publica solo las métricas "
                "medidas, nunca un campo ni una reconstrucción."}


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    out = {}
    for name, make in (("grid", grid_case), ("volume", volume_case)):
        base = tmp_path_factory.mktemp(name)
        toy = make(base)
        out[name] = (toy, base / "derived",
                     pl.bake_case(toy.case, toy.source, toy.split, toy.tree, base / "derived", seed=1, baseline_dir=None,
                                  log=lambda m: None))
    return out


def test_every_manifest_states_its_publish_mode(docs) -> None:
    assert docs["grid"][2]["manifest"]["publish"] == {"mode": "bundle"}
    metrics = docs["volume"][2]["manifest"]["publish"]
    assert metrics["mode"] == "metrics" and set(metrics["reason"]) == {"en", "es"}


def test_the_sdrbench_reason_is_the_stated_one() -> None:
    from pipeline.cases import isabel, miranda, nyx

    for mod in (nyx, miranda, isabel):
        assert mod.CASE.publish_reason == REASON, mod.CASE.id


def test_the_schema_ties_artifacts_to_the_publish_mode(docs) -> None:
    bundle = docs["grid"][2]["manifest"]
    metrics = docs["volume"][2]["manifest"]
    assert contract.validate(bundle, "case-manifest") == [] and contract.validate(metrics, "case-manifest") == []
    bad = copy.deepcopy(bundle)
    bad["artifacts"] = []
    assert contract.validate(bad, "case-manifest"), "a bundle case with no artifact is refused"
    bad = copy.deepcopy(bundle)
    del bad["publish"]
    assert contract.validate(bad, "case-manifest") == [], "an absent publish means bundle"
    bad["artifacts"] = []
    assert contract.validate(bad, "case-manifest")
    bad = copy.deepcopy(metrics)
    bad["artifacts"] = bundle["artifacts"]
    assert contract.validate(bad, "case-manifest"), "a metrics case lists no artifact"
    bad = copy.deepcopy(metrics)
    del bad["publish"]["reason"]
    assert contract.validate(bad, "case-manifest"), "a metrics case states why"


def _tree(tmp: Path, manifest: dict, case_id: str = "toy") -> Path:
    (tmp / "data" / "derived" / "manifests").mkdir(parents=True)
    (tmp / "data" / "derived" / "manifests" / f"{case_id}.json").write_text(json.dumps(manifest), encoding="utf-8")
    index = {"cases": [{"case_id": case_id, "manifest_path": f"manifests/{case_id}.json"}], "files": []}
    (tmp / "data" / "derived" / "manifests" / "index.json").write_text(json.dumps(index), encoding="utf-8")
    return tmp


def _check(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_artifacts.py"), str(root)], capture_output=True,
                          text=True, check=False)


def test_an_empty_artifact_list_passes_only_for_a_metrics_manifest(tmp_path) -> None:
    run = _check(_tree(tmp_path, {"artifacts": [], "publish": {"mode": "metrics", "reason": REASON}}))
    assert run.returncode == 0, run.stdout + run.stderr


def test_a_bundle_manifest_with_no_artifact_fails_naming_the_case(tmp_path) -> None:
    for manifest in ({"artifacts": [], "publish": {"mode": "bundle"}}, {"artifacts": []}):
        root = _tree(tmp_path / str(len(manifest)), manifest)
        run = _check(root)
        assert run.returncode == 1 and "toy" in run.stdout, run.stdout


def test_a_metrics_manifest_that_lists_artifacts_fails_naming_the_case(tmp_path) -> None:
    art = {"path": "toy/e1e-3/bundle.json", "bytes": 1, "lane": "live", "gate": {"lane": "live"}}
    run = _check(_tree(tmp_path, {"artifacts": [art], "publish": {"mode": "metrics", "reason": REASON}}))
    assert run.returncode == 1 and "toy" in run.stdout and "metrics" in run.stdout, run.stdout


def test_an_export_from_the_existing_results_writes_what_a_full_bake_writes(docs, tmp_path) -> None:
    for name in ("grid", "volume"):
        toy, derived, baked = docs[name]
        again = tmp_path / name
        out = pl.rebuild_case(toy.case, toy.source, toy.split, toy.tree, again, seed=1, baseline_dir=None, log=lambda m: None)
        assert out["manifest"] == baked["manifest"] and out["matrix"] == baked["matrix"]
        for f in sorted(p for p in derived.rglob("*") if p.is_file()):
            assert (again / f.relative_to(derived)).read_bytes() == f.read_bytes(), f
