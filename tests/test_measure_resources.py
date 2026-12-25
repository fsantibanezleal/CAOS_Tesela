"""scripts/measure_resources.py: every table comes from its source, an absent source keeps the table and says so."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("measure_resources", ROOT / "scripts" / "measure_resources.py")
mr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mr)


def page_text() -> str:
    return "# Page\n\n" + "\n\n".join(f"<!-- {n}:start -->\nold {n}\n<!-- {n}:end -->" for n in mr.TABLES) + "\n"


@pytest.fixture
def tree(tmp_path, monkeypatch):
    root, data, models = tmp_path / "repo", tmp_path / "data", tmp_path / "models"
    (root / "docs/design").mkdir(parents=True)
    (root / mr.PAGE).write_text(page_text(), encoding="utf-8")
    man = root / mr.MANIFESTS / "caseA"
    man.mkdir(parents=True)
    (man / "vqvae.json").write_text(json.dumps({"weights": {"sha256": "aa"}}), encoding="utf-8")
    (man / "fsq.json").write_text(json.dumps({"weights": {"sha256": "bb"}}), encoding="utf-8")
    (models / "tesela").mkdir(parents=True)
    log = [{"status": "trained", "weights_sha256": "aa", "steps": 1000, "seconds": 3600.0, "peak_cuda_memory_bytes": 2_000_000_000},
           {"status": "trained", "weights_sha256": "bb", "steps": 500, "seconds": 3600.0, "peak_cuda_memory_bytes": 1_000_000_000},
           {"status": "trained", "weights_sha256": "old", "steps": 9, "seconds": 9.0, "peak_cuda_memory_bytes": 9},
           {"status": "stopped", "weights_sha256": None, "steps": 1, "seconds": 1.0, "peak_cuda_memory_bytes": 1}]
    (models / "tesela/train-log.jsonl").write_text("\n".join(map(json.dumps, log)) + "\n", encoding="utf-8")
    recs = data / "tesela/results/caseA"
    for method, ms in (("lorenzo", 10.0), ("sz3", 30.0)):
        (recs / method).mkdir(parents=True)
        (recs / method / "e1e-3.jsonl").write_text(
            "".join(json.dumps({"encode_ms": ms, "decode_ms": ms / 10}) + "\n" for _ in range(2)), encoding="utf-8")
    bundle = root / mr.DERIVED / "caseA"
    for bound, n in (("e1e-2", 1500), ("e1e-3", 2500)):
        (bundle / bound).mkdir(parents=True)
        (bundle / bound / "bundle.bin").write_bytes(b"x" * n)
    (root / mr.DERIVED / "matrix.json").write_bytes(b"y" * 100)
    monkeypatch.setenv("CAOS_DATA_ROOT", str(data))
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(models))
    return root, data, models


def body(root: Path, name: str) -> str:
    text = (root / mr.PAGE).read_text(encoding="utf-8")
    i, j = mr.between(text, name)
    return text[i:j]


def test_the_training_table_counts_the_released_models_only(tree):
    root, _, models = tree
    got = mr.training(root, models / "tesela/train-log.jsonl")
    assert "| caseA | 2 | 1,500 | 2 h | 2 GB |" in got
    assert "| all | 2 | 1,500 | 2 h | 2 GB |" in got


def test_a_released_model_without_its_training_is_named(tree):
    root, _, models = tree
    (root / mr.MANIFESTS / "caseA/rfsq.json").write_text(json.dumps({"weights": {"sha256": "zz"}}), encoding="utf-8")
    with pytest.raises(mr.Absent, match="caseA/rfsq"):
        mr.training(root, models / "tesela/train-log.jsonl")


def test_the_coding_table_sums_the_records(tree):
    _, data, _ = tree
    got = mr.coding(data / "tesela/results")
    assert "| caseA | 2 | 4 | 0.08 s | 0.008 s | 0.002 s |" in got


def test_the_artifacts_are_grouped_by_case_with_the_largest_bound(tree):
    root, _, _ = tree
    got = mr.artifacts(root / mr.DERIVED).splitlines()
    assert got[2] == "| caseA | 2 | 4 kB | 2.5 kB |"
    assert got[3] == "| documents of every case | 1 | 100 B | 100 B |"
    assert got[4] == "| all | 3 | 4.1 kB |  |"


def test_write_keeps_the_table_of_an_absent_source_and_exits_3(tree, capsys):
    root, _, _ = tree
    assert mr.main(["--repo-root", str(root), "write"]) == 3
    assert body(root, "runs") == "old runs" and body(root, "site") == "old site"
    assert "caseA" in body(root, "training") and "caseA" in body(root, "coding")
    out = capsys.readouterr().out
    assert "runs: kept as it is" in out and "site: kept as it is" in out and "3 of 5" in out


def test_a_run_is_measured_and_a_failed_one_is_never_shown(tree):
    root, data, _ = tree
    code = "x = bytearray(60_000_000); import time; time.sleep(0.2)"
    assert mr.main(["run", "--step", "select", "--", sys.executable, "-c", code]) == 0
    assert mr.main(["run", "--step", "evaluate", "--", sys.executable, "-c", "raise SystemExit(4)"]) == 4
    rows = mr.read_jsonl(data / "tesela" / mr.RUNS)
    assert [r["exit"] for r in rows] == [0, 4]
    assert rows[0]["seconds"] >= 0.2
    assert rows[0]["peak_bytes"] is None or rows[0]["peak_bytes"] > 60_000_000
    assert str(Path(sys.executable).parent) not in rows[0]["command"], "no machine path reaches the page"
    got = mr.runs(data / "tesela" / mr.RUNS)
    assert "| select |" in got and "evaluate" not in got


def test_the_memory_of_a_child_process_counts(tree):
    _, data, _ = tree
    child = "x = bytearray(80_000_000); import time; time.sleep(0.3)"
    code = f"import subprocess, sys, time; time.sleep(0.2); subprocess.run([sys.executable, '-c', {child!r}])"
    assert mr.main(["run", "--step", "tree", "--", sys.executable, "-c", code]) == 0
    top = mr.read_jsonl(data / "tesela" / mr.RUNS)[-1]["peak_bytes"]
    assert top is None or top > 80_000_000


def test_run_refuses_without_a_command_or_a_data_root(tree, monkeypatch):
    assert mr.main(["run", "--step", "x"]) == 2
    monkeypatch.delenv("CAOS_DATA_ROOT")
    assert mr.main(["run", "--step", "x", "--", sys.executable, "-c", "pass"]) == 2


def test_check_sees_an_artifact_that_changed(tree):
    root, _, _ = tree
    mr.main(["--repo-root", str(root), "write"])
    assert mr.main(["--repo-root", str(root), "check"]) == 0
    (root / mr.DERIVED / "caseA/e1e-3/bundle.bin").write_bytes(b"x" * 9000)
    assert mr.main(["--repo-root", str(root), "check"]) == 1


def test_a_page_without_its_markers_is_refused(tree):
    root, _, _ = tree
    (root / mr.PAGE).write_text("# Page\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="markers"):
        mr.main(["--repo-root", str(root), "check"])


def test_the_site_is_split_into_data_fonts_and_the_rest(tmp_path):
    for rel, n in (("data/derived/a.bin", 3000), ("assets/k.woff2", 2000), ("assets/index.js", 1000), ("index.html", 1000)):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"z" * n)
    got = mr.site(tmp_path)
    assert "| data | 3 kB |" in got and "| fonts | 2 kB |" in got and "| all, 4 files | 7 kB |" in got


@pytest.mark.parametrize("seconds,text", [(0.0021, "0.0021 s"), (89, "89 s"), (120, "2 min"), (7200, "2 h")])
def test_times_are_written_in_the_unit_a_reader_uses(seconds, text):
    assert mr.clock(seconds) == text
