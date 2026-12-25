"""Measured resources of the product: time, memory and size of every stage, written into docs/design/measured-resources.md.

    python scripts/measure_resources.py run --step select -- python data-pipeline/run.py select all --workers 4
    python scripts/measure_resources.py write [--site frontend/dist]
    python scripts/measure_resources.py check

``run`` starts a command, waits for it, and appends its wall time and the peak memory of its whole process tree to
``<CAOS_DATA_ROOT>/tesela/measured-runs.jsonl``. ``write`` fills the tables of the page, each between its two markers, from the
train log, the result records, the measured runs and the committed artifacts; a table whose source is absent keeps what it has,
and the source is named with exit code 3. ``check`` compares the one table that needs no data root, the committed artifacts,
with the tree, and exits 1 when they differ.

Standard library only, so that it runs in the guards job and on a fresh clone.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PAGE = "docs/design/measured-resources.md"
DERIVED = "data/derived"
MANIFESTS = "models/tokenizer"
RUNS = "measured-runs.jsonl"
TABLES = ("training", "coding", "runs", "artifacts", "site")


class Absent(Exception):
    """The source of a table is not on this machine."""


# ---- one measured run --------------------------------------------------------------------------------------------------------------
def _windows_job():
    """A job object and the two functions that put a process in it and read the peak of its committed memory."""
    import ctypes
    import ctypes.wintypes as wt

    class Basic(ctypes.Structure):
        _fields_ = [("user", ctypes.c_int64), ("job_user", ctypes.c_int64), ("flags", wt.DWORD), ("min_ws", ctypes.c_size_t),
                    ("max_ws", ctypes.c_size_t), ("active", wt.DWORD), ("affinity", ctypes.c_size_t), ("priority", wt.DWORD),
                    ("scheduling", wt.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_limit", ctypes.c_size_t),
                    ("job_limit", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wt.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
    kernel.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    job = kernel.CreateJobObjectW(None, None)

    def assign(process: subprocess.Popen) -> bool:
        return bool(kernel.AssignProcessToJobObject(job, int(process._handle)))

    def peak() -> int | None:
        info = Extended()
        done = kernel.QueryInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info), None)
        kernel.CloseHandle(job)
        return int(info.peak_job) if done and info.peak_job else None

    return assign, peak


def measured(command: list[str]) -> dict:
    """Run ``command`` to its end; its exit code, wall seconds and the peak memory of its process tree in bytes, or None."""
    assign = peak = None
    if os.name == "nt":
        assign, peak = _windows_job()
    start = time.perf_counter()
    process = subprocess.Popen(command)
    inside = bool(assign and assign(process))
    try:
        code = process.wait()
    except KeyboardInterrupt:
        process.terminate()
        code = process.wait()
    seconds = time.perf_counter() - start
    if peak is not None:
        top = peak()
        top = top if inside else None
    else:
        import resource
        top = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    return {"exit": code, "seconds": seconds, "peak_bytes": top}


def cmd_run(step: str, command: list[str], out: Path) -> int:
    got = measured(command)
    shown = [Path(command[0]).name, *command[1:]]
    row = {"step": step, "date": date.today().isoformat(), "command": " ".join(shown), "cpus": os.cpu_count(),
           "python": platform.python_version(), **got}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"measured {step}: exit {got['exit']}, {clock(got['seconds'])}, peak {size(got['peak_bytes'])}")
    return got["exit"]


# ---- how a figure is written -------------------------------------------------------------------------------------------------------
def clock(seconds: float) -> str:
    if seconds < 90:
        return f"{seconds:.3g} s"
    if seconds < 5400:
        return f"{seconds / 60:.3g} min"
    return f"{seconds / 3600:.3g} h"


def size(n: int | None) -> str:
    if n is None:
        return "not measured"
    for unit, scale in (("GB", 1e9), ("MB", 1e6), ("kB", 1e3)):
        if n >= scale:
            return f"{n / scale:.3g} {unit}"
    return f"{n} B"


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---- the tables --------------------------------------------------------------------------------------------------------------------
def released(root: Path) -> dict[tuple[str, str], str]:
    """(case, model key) to the SHA-256 of the released weights, from the committed manifests."""
    out = {}
    for path in sorted((root / MANIFESTS).glob("*/*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        sha = doc.get("weights_sha256") or doc.get("weights", {}).get("sha256")
        if sha:
            out[(path.parent.name, path.stem)] = sha
    return out


def training(root: Path, log: Path) -> str:
    if not log.is_file():
        raise Absent(f"the train log {log.name} under the models root")
    want = released(root)
    by_sha = {r["weights_sha256"]: r for r in read_jsonl(log) if r.get("status") == "trained" and r.get("weights_sha256")}
    cases: dict[str, list[dict]] = {}
    missing = []
    for (case, key), sha in want.items():
        if sha in by_sha:
            cases.setdefault(case, []).append(by_sha[sha])
        else:
            missing.append(f"{case}/{key}")
    if missing:
        raise Absent(f"the training of {len(missing)} released models ({', '.join(missing[:3])}) in the train log")
    rows = [[case, str(len(rs)), f"{sum(r['steps'] for r in rs):,}", clock(sum(r["seconds"] for r in rs)),
             size(max(r["peak_cuda_memory_bytes"] for r in rs))] for case, rs in sorted(cases.items())]
    every = [r for rs in cases.values() for r in rs]
    rows.append(["all", str(len(every)), f"{sum(r['steps'] for r in every):,}", clock(sum(r["seconds"] for r in every)),
                 size(max(r["peak_cuda_memory_bytes"] for r in every))])
    return table(["case", "models", "steps", "time", "peak card memory"], rows)


def coding(results: Path) -> str:
    if not results.is_dir() or not any(results.iterdir()):
        raise Absent("the result records under the data root")
    rows, total = [], [0, 0.0, 0.0]
    for case in sorted(p for p in results.iterdir() if p.is_dir()):
        recs = [r for path in sorted(case.glob("*/*.jsonl")) for r in read_jsonl(path)]
        if not recs:
            continue
        enc, dec = [r["encode_ms"] / 1e3 for r in recs], [r["decode_ms"] / 1e3 for r in recs]
        methods = {p.parent.name for p in case.glob("*/*.jsonl")}
        rows.append([case.name, str(len(methods)), f"{len(recs):,}", clock(sum(enc)), clock(sum(dec)),
                     clock(statistics.median(dec))])
        total = [total[0] + len(recs), total[1] + sum(enc), total[2] + sum(dec)]
    rows.append(["all", "", f"{total[0]:,}", clock(total[1]), clock(total[2]), ""])
    return table(["case", "methods", "descriptions", "encoding, sum", "decoding, sum", "decoding, median"], rows)


def runs(path: Path) -> str:
    if not path.is_file():
        raise Absent(f"the measured runs ({path.name}) under the data root")
    last: dict[str, dict] = {}
    for r in read_jsonl(path):
        if r["exit"] == 0:
            last[r["step"]] = r
    if not last:
        raise Absent("a measured run that ended with exit code 0")
    return table(["step", "command", "wall time", "peak memory, all processes", "date"],
                 [[s, f"`{r['command']}`", clock(r["seconds"]), size(r["peak_bytes"]), r["date"]] for s, r in last.items()])


def artifacts(derived: Path) -> str:
    if not derived.is_dir():
        raise Absent(f"{DERIVED}")
    groups: dict[str, list[tuple[str, int]]] = {}
    for p in sorted(derived.rglob("*")):
        if p.is_file():
            rel = p.relative_to(derived)
            in_case = len(rel.parts) == 3
            groups.setdefault(rel.parts[0] if in_case else "documents of every case", []).append(
                (rel.parts[1] if in_case else rel.name, p.stat().st_size))
    rows = []
    for name, files in sorted(groups.items(), key=lambda kv: (kv[0] == "documents of every case", kv[0])):
        parts: dict[str, int] = {}
        for bound, n in files:
            parts[bound] = parts.get(bound, 0) + n
        rows.append([name, str(len(files)), size(sum(n for _, n in files)), size(max(parts.values()))])
    every = [n for files in groups.values() for _, n in files]
    rows.append(["all", str(len(every)), size(sum(every)), ""])
    return table(["case", "files", "size", "largest bound or document"], rows)


def site(dist: Path | None) -> str:
    if dist is None or not dist.is_dir():
        raise Absent("the built site (--site frontend/dist)")
    kinds = {"data": 0, "fonts": 0, "code, styles and pages": 0}
    count = 0
    for p in dist.rglob("*"):
        if not p.is_file():
            continue
        count += 1
        kind = "data" if "data" in p.relative_to(dist).parts[:-1] else (
            "fonts" if p.suffix in (".woff", ".woff2", ".ttf") else "code, styles and pages")
        kinds[kind] += p.stat().st_size
    return table(["part", "size"], [[k, size(n)] for k, n in kinds.items()] + [[f"all, {count} files", size(sum(kinds.values()))]])


# ---- the page ----------------------------------------------------------------------------------------------------------------------
def between(text: str, name: str) -> tuple[int, int]:
    a, b = f"<!-- {name}:start -->\n", f"\n<!-- {name}:end -->"
    i, j = text.find(a), text.find(b)
    if i < 0 or j < i:
        raise SystemExit(f"{PAGE}: the markers of the table '{name}' are missing or out of order")
    return i + len(a), j


def fill(text: str, name: str, body: str) -> str:
    i, j = between(text, name)
    return text[:i] + body + text[j:]


def cmd_write(root: Path, data: Path | None, models: Path | None, dist: Path | None) -> int:
    page = root / PAGE
    text = page.read_text(encoding="utf-8")
    makers = {"training": lambda: training(root, need(models, "CAOS_MODELS_ROOT") / "train-log.jsonl"),
              "coding": lambda: coding(need(data, "CAOS_DATA_ROOT") / "results"),
              "runs": lambda: runs(need(data, "CAOS_DATA_ROOT") / RUNS),
              "artifacts": lambda: artifacts(root / DERIVED),
              "site": lambda: site(dist)}
    skipped = 0
    for name in TABLES:
        try:
            text = fill(text, name, makers[name]())
        except Absent as exc:
            skipped += 1
            print(f"{name}: kept as it is, the source is absent: {exc}")
    page.write_text(text, encoding="utf-8", newline="\n")
    print(f"{PAGE}: {len(TABLES) - skipped} of {len(TABLES)} tables written")
    return 3 if skipped else 0


def need(root: Path | None, name: str) -> Path:
    if root is None:
        raise Absent(f"{name} is not set")
    return root


def cmd_check(root: Path) -> int:
    text = (root / PAGE).read_text(encoding="utf-8")
    for name in TABLES:
        between(text, name)
    i, j = between(text, "artifacts")
    if text[i:j] != artifacts(root / DERIVED):
        print(f"{PAGE}: the table of the committed artifacts is not the tree's; run scripts/measure_resources.py write")
        return 1
    print("measured resources: OK, the committed artifacts are the ones the page lists")
    return 0


def _root(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value) / "tesela" if value else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    sub = ap.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run", help="run a command and record its wall time and peak memory")
    one.add_argument("--step", required=True)
    one.add_argument("args", nargs=argparse.REMAINDER)
    wr = sub.add_parser("write", help="fill the tables of the page")
    wr.add_argument("--site", type=Path)
    sub.add_parser("check", help="compare the table of the committed artifacts with the tree")
    args = ap.parse_args(argv)
    if args.command == "run":
        command = args.args[1:] if args.args[:1] == ["--"] else args.args
        data = _root("CAOS_DATA_ROOT")
        if not command or data is None:
            print("run needs a command after -- and CAOS_DATA_ROOT set", file=sys.stderr)
            return 2
        return cmd_run(args.step, command, data / RUNS)
    if args.command == "write":
        return cmd_write(args.repo_root, _root("CAOS_DATA_ROOT"), _root("CAOS_MODELS_ROOT"), args.site)
    return cmd_check(args.repo_root)


if __name__ == "__main__":
    sys.exit(main())
