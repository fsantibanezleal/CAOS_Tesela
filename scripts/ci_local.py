#!/usr/bin/env python3
"""Run the steps of .github/workflows/ci.yml on this machine, before a push.

CI runs on develop and main only (ADR-0074), and every change reaches them through a pull request, so a guard that
fails in CI has already landed: the branch is red until the next fix. This script runs the same `run:` steps, read
from the workflow itself, so the local list can never drift from the CI list.

- Every job of the workflow, in file order (or the ones named with `--job`). By default every step runs, including
  the planted-defect suites that CI runs only when a guard changed. With `--fast` the run is the one a push of this
  branch onto develop would get: a step gated on an earlier step's output (`if: steps.<id>.outputs.<key> == '<v>'`)
  follows that output, so the plants run only when the branch changed a guard, and a current `node_modules` is reused.
- `uses:` steps are skipped (checkout, setup-python, setup-node): the checkout is this tree, and the tools come from
  a private virtual environment (`.venv-ci`, ignored by git) created on the first run. The `pip install` lines of the
  workflow install into it, never into the system Python.
- The GitHub expressions the steps use are filled in for a local run: the workspace is the repository root, the ref
  is the current branch, the event is a manual run (so the contract-version check compares with origin/develop). A
  step that uses any other expression is reported as skipped.
- Every step runs under `bash -eo pipefail`, as in CI. All steps run and every failure is listed at the end.
- On Windows the steps run in Git for Windows' Bash, found beside `git.exe`, never WSL's `System32/bash.exe`
  (which PATH can reach first from PowerShell and which cannot read a Windows worktree).

Usage:
  python scripts/ci_local.py                 # every job
  python scripts/ci_local.py --job checks    # one job (repeatable)
  python scripts/ci_local.py --fast          # what a push onto develop would run; reuse a current node_modules
  python scripts/ci_local.py --list          # print the steps and exit

Opt-in pre-push hook: `git config core.hooksPath scripts/hooks` runs `ci_local.py --fast` before each push.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
VENV = ROOT / ".venv-ci"
YAML_PIN = "pyyaml==6.0.2"
EXPRESSION = re.compile(r"\$\{\{\s*([^}]*?)\s*\}\}")
STEP_OUTPUT_IF = re.compile(r"^\s*(?:\$\{\{\s*)?steps\.([\w-]+)\.outputs\.([\w-]+)\s*==\s*'([^']*)'\s*(?:\}\})?\s*$")


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure_venv() -> None:
    """Re-run this script inside .venv-ci, with PyYAML installed, unless it already runs there."""
    py = venv_python()
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if not py.exists():
        print(f"ci_local: creating {VENV.name} (once)")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    probe = subprocess.run([str(py), "-c", "import yaml"], capture_output=True)
    if probe.returncode != 0:
        subprocess.run([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", YAML_PIN], check=True)
    sys.exit(subprocess.run([str(py), str(Path(__file__).resolve()), *sys.argv[1:]]).returncode)


def current_branch() -> str:
    out = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip() or "HEAD"


def fill(text: str, values: dict[str, str]) -> str | None:
    """Replace the known GitHub expressions; None when the text uses one this script cannot fill."""
    unknown = [m.group(1) for m in EXPRESSION.finditer(text) if m.group(1) not in values]
    if unknown:
        return None
    return EXPRESSION.sub(lambda m: values[m.group(1)], text)


def merge_base() -> str:
    """The commit this branch left develop at: the `before` of a push onto develop."""
    out = subprocess.run(["git", "merge-base", "HEAD", "origin/develop"], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip()


def read_outputs(path: Path) -> dict[str, str]:
    pairs = (line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs}


def find_bash(windows: bool = os.name == "nt") -> str | None:
    """Git for Windows' Bash on Windows, the bash on PATH elsewhere.

    On Windows, PATH can reach System32's bash.exe first: that is WSL, which runs in a Linux filesystem view and
    cannot read a Windows worktree's metadata. The Bash that ships with Git for Windows sits beside git.exe.
    """
    if not windows:
        return shutil.which("bash")
    git = shutil.which("git")
    if git:
        top = Path(git).resolve().parent.parent  # <Git>/cmd/git.exe or <Git>/bin/git.exe -> <Git>
        for candidate in (top / "bin" / "bash.exe", top / "usr" / "bin" / "bash.exe"):
            if candidate.exists():
                return str(candidate)
    found = shutil.which("bash")
    system32 = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"
    if found and Path(found).resolve().parent != system32.resolve():
        return found
    return None


def node_modules_fresh() -> bool:
    lock = ROOT / "frontend" / "package-lock.json"
    marker = ROOT / "frontend" / "node_modules" / ".package-lock.json"
    return lock.exists() and marker.exists() and marker.stat().st_mtime >= lock.stat().st_mtime


def steps(workflow: dict, jobs: list[str]) -> list[tuple[str, str, str, dict, str, str]]:
    """(job, step name, command, env, step id, step if) for every `run:` step of the selected jobs, in file order."""
    out = []
    for job, spec in (workflow.get("jobs") or {}).items():
        if jobs and job not in jobs:
            continue
        job_env = {k: str(v) for k, v in (spec.get("env") or {}).items()}
        for i, step in enumerate(spec.get("steps") or [], 1):
            if "run" not in step:
                continue
            env = {**job_env, **{k: str(v) for k, v in (step.get("env") or {}).items()}}
            out.append((job, step.get("name") or f"step {i}", str(step["run"]), env,
                        str(step.get("id") or ""), str(step.get("if") or "")))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--job", action="append", default=[], help="run only this job (repeatable)")
    ap.add_argument("--fast", action="store_true", help="skip `npm ci` when frontend/node_modules is current")
    ap.add_argument("--list", action="store_true", help="list the steps and exit")
    args = ap.parse_args()

    ensure_venv()
    import yaml  # noqa: PLC0415 (installed in .venv-ci by ensure_venv)

    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    names = list((workflow.get("jobs") or {}).keys())
    missing = [j for j in args.job if j not in names]
    if missing:
        print(f"ci_local: no job named {', '.join(missing)} (jobs: {', '.join(names)})")
        return 2
    branch = current_branch()
    values = {
        "github.workspace": str(ROOT),
        "github.ref": f"refs/heads/{branch}",
        "github.ref_name": branch,
        "github.event_name": "push" if args.fast else "workflow_dispatch",
        "github.event.before": merge_base() if args.fast else "",
        "github.event.repository.name": ROOT.name,
    }
    plan = steps(workflow, args.job)
    if args.list:
        for job, name, *_ in plan:
            print(f"{job:16} {name}")
        return 0

    bash = find_bash()
    if bash is None:
        print("ci_local: bash is required (on Windows, Git for Windows' Bash; WSL's bash.exe cannot run the steps)")
        return 2
    base_env = dict(os.environ)
    bin_dir = venv_python().parent
    base_env["PATH"] = str(bin_dir) + os.pathsep + base_env.get("PATH", "")
    base_env["VIRTUAL_ENV"] = str(VENV)
    base_env["GITHUB_REF"] = values["github.ref"]
    base_env["GITHUB_REF_NAME"] = branch
    base_env["GITHUB_EVENT_NAME"] = values["github.event_name"]
    base_env["GITHUB_WORKSPACE"] = str(ROOT)
    outputs_dir = Path(tempfile.mkdtemp(prefix="ci_local-"))

    results: list[tuple[str, str, str, float]] = []
    outputs: dict[tuple[str, str], dict[str, str]] = {}
    for n, (job, name, command, env, step_id, condition) in enumerate(plan):
        gate = STEP_OUTPUT_IF.match(condition) if args.fast else None
        if gate and outputs.get((job, gate[1]), {}).get(gate[2]) != gate[3]:
            results.append((job, name, f"skipped ({gate[1]}.{gate[2]} != {gate[3]})", 0.0))
            continue
        cmd = fill(command, values)
        env_filled = {k: fill(v, values) for k, v in env.items()}
        if cmd is None or any(v is None for v in env_filled.values()):
            results.append((job, name, "skipped (CI-only expression)", 0.0))
            continue
        if args.fast and re.fullmatch(r"cd frontend && npm ci", cmd.strip()) and node_modules_fresh():
            results.append((job, name, "skipped (node_modules current)", 0.0))
            continue
        print(f"\n=== {job}: {name}", flush=True)
        started = time.monotonic()
        out_file = outputs_dir / f"{n}.out"
        out_file.write_text("", encoding="utf-8")
        step_env = {**base_env, **env_filled, "GITHUB_OUTPUT": str(out_file)}
        code = subprocess.run([bash, "-eo", "pipefail", "-c", cmd], cwd=ROOT, env=step_env).returncode
        if step_id:
            outputs[(job, step_id)] = read_outputs(out_file)
        results.append((job, name, "ok" if code == 0 else f"FAILED (exit {code})", time.monotonic() - started))

    print("\n--- ci_local summary")
    for job, name, status, seconds in results:
        print(f"{status:32} {seconds:6.1f}s  {job}: {name}")
    failed = [r for r in results if r[2].startswith("FAILED")]
    shutil.rmtree(outputs_dir, ignore_errors=True)
    print(f"ci_local: {len(failed)} failed, {len(results) - len(failed)} passed or skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
