"""The artifact guard holds the case index and the method matrix to the same cases, and refuses a manifest or a case
folder that belongs to no case of the index."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_artifacts.py"


def put(root: Path, rel: str, doc) -> None:
    p = root / "data" / "derived" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")


def tree(root: Path, indexed: list[str], held: list[str]) -> Path:
    """Metrics-only cases (a manifest, no bundle), so that only the sets of cases are judged."""
    for cid in indexed:
        put(root, f"manifests/{cid}.json", {"artifacts": [], "publish": {"mode": "metrics"}})
    put(root, "manifests/index.json", {"files": ["matrix.json"],
                                       "cases": [{"case_id": c, "manifest_path": f"manifests/{c}.json"} for c in indexed]})
    put(root, "matrix.json", {"cases": [{"case_id": c} for c in held], "cells": []})
    return root


def check(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), str(root)], capture_output=True, text=True, check=False)


def test_the_same_cases_pass_and_a_metrics_case_needs_no_folder(tmp_path) -> None:
    run = check(tree(tmp_path, ["a", "b"], ["a", "b"]))
    assert run.returncode == 0, run.stdout


def test_an_indexed_case_the_matrix_lacks_fails(tmp_path) -> None:
    run = check(tree(tmp_path, ["a", "b"], ["a"]))
    assert run.returncode == 1 and "the index lists b, which the matrix does not hold" in run.stdout, run.stdout


def test_a_matrix_case_the_index_lacks_fails(tmp_path) -> None:
    run = check(tree(tmp_path, ["a"], ["a", "b"]))
    assert run.returncode == 1 and "the matrix holds b, which the index does not list" in run.stdout, run.stdout


def test_a_manifest_or_a_folder_of_no_indexed_case_fails(tmp_path) -> None:
    root = tree(tmp_path, ["a"], ["a"])
    put(root, "manifests/gone.json", {})
    put(root, "old/e1e-3/bundle.json", {})
    run = check(root)
    assert run.returncode == 1, run.stdout
    assert "manifests/gone.json belongs to no case of the index" in run.stdout
    assert "the folder old belongs to no case of the index" in run.stdout
