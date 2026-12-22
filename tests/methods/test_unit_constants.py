"""The units gate at author time (CONTRACT 3b): ``scripts/check_unit_constants.py`` on planted modules and on the committed baseline."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_unit_constants.py"


def run(*args: str | Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, check=False)


def plant(tmp_path: Path, source: str) -> tuple[Path, Path]:
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text(source, encoding="utf-8")
    return pkg, tmp_path / "baseline.json"


def justify(baseline: Path, text: str = "the pressure floor in pascal") -> None:
    doc = json.loads(baseline.read_text(encoding="utf-8"))
    for e in doc["constants"]:
        e["justification"] = text
    baseline.write_text(json.dumps(doc), encoding="utf-8")


SOURCE = '''"""A module whose docstring says 0.5 and 2.5 and means nothing."""
LIMIT = 0.25


def f(x):
    y = x * 1.5 + 2
    return -3.75 if y else 1e-9
'''


def test_the_committed_pipeline_is_clean() -> None:
    out = run()
    assert out.returncode == 0, out.stdout
    assert " 0 problems" in out.stdout


def test_a_new_literal_fails_until_it_is_in_the_baseline_with_a_justification(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    out = run("--root", pkg, "--baseline", baseline)
    assert out.returncode == 1 and "0.25" in out.stdout and "is not in the baseline" in out.stdout
    assert run("--root", pkg, "--baseline", baseline, "--update").returncode == 0
    out = run("--root", pkg, "--baseline", baseline)
    assert out.returncode == 1 and "no justification" in out.stdout, "--update leaves the justification empty and the gate fails"
    justify(baseline)
    assert run("--root", pkg, "--baseline", baseline).returncode == 0


def test_ints_strings_and_docstrings_are_not_literals_and_negatives_and_scopes_are_kept(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    run("--root", pkg, "--baseline", baseline, "--update")
    doc = json.loads(baseline.read_text(encoding="utf-8"))
    got = {(e["scope"], e["value"]) for e in doc["constants"]}
    assert got == {("<module>", "0.25"), ("f", "1.5"), ("f", "-3.75"), ("f", "1e-09")}


def test_a_literal_that_moves_inside_its_function_is_the_same_entry(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    run("--root", pkg, "--baseline", baseline, "--update")
    justify(baseline)
    moved = SOURCE.replace("    y = x * 1.5 + 2\n", "    z = 1.5 * x\n    y = z + 2\n").replace("-3.75 if y else 1e-9", "1e-9 if y else -3.75")
    (pkg / "mod.py").write_text("\n\n\n" + moved, encoding="utf-8")
    assert run("--root", pkg, "--baseline", baseline).returncode == 0
    run("--root", pkg, "--baseline", baseline, "--update")
    kept = {e["justification"] for e in json.loads(baseline.read_text(encoding="utf-8"))["constants"]}
    assert kept == {"the pressure floor in pascal"}, "--update keeps the justifications already written"


def test_a_changed_value_or_a_removed_literal_fails_the_gate(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    run("--root", pkg, "--baseline", baseline, "--update")
    justify(baseline)
    (pkg / "mod.py").write_text(SOURCE.replace("1.5", "1.6"), encoding="utf-8")
    out = run("--root", pkg, "--baseline", baseline)
    assert out.returncode == 1 and "1.6 is not in the baseline" in out.stdout and "1.5, which is no longer in the code" in out.stdout


def test_an_na_justification_does_not_count(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    run("--root", pkg, "--baseline", baseline, "--update")
    justify(baseline, "n/a")
    assert run("--root", pkg, "--baseline", baseline).returncode == 1


def test_the_baseline_is_sorted_and_stable(tmp_path) -> None:
    pkg, baseline = plant(tmp_path, SOURCE)
    run("--root", pkg, "--baseline", baseline, "--update")
    first = baseline.read_text(encoding="utf-8")
    run("--root", pkg, "--baseline", baseline, "--update")
    assert baseline.read_text(encoding="utf-8") == first
    committed = json.loads((ROOT / "scripts" / "unit_constants_baseline.json").read_text(encoding="utf-8"))["constants"]
    keys = [(e["file"], e["scope"], float(e["value"]), e["value"]) for e in committed]
    assert keys == sorted(keys)
    assert all(e["justification"].strip() and e["justification"].strip().lower() != "n/a" for e in committed)


def test_the_engine_is_not_walked() -> None:
    files = {e["file"] for e in json.loads((ROOT / "scripts" / "unit_constants_baseline.json").read_text(encoding="utf-8"))["constants"]}
    assert files and all(f.startswith("data-pipeline/pipeline/") for f in files)


def test_a_recorded_defect_is_printed_and_never_a_justification() -> None:
    out = run()
    assert "DEFECT" in out.stdout and "index units" in out.stdout
