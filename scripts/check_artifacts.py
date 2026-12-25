"""Validate CONTRACT 2 on disk (the pipeline -> web artifact contract): the index references every case; each
manifest exists; each artifact it names exists, is non-empty, and its byte size matches the manifest; each lane
matches its gate verdict. A manifest whose `publish.mode` is `metrics` (a case whose fields may not be redistributed)
names no artifact, and only such a manifest may. A manifest names one artifact (`artifact: {path, bytes}`, the lane and gate at the
manifest's top level) or several (`artifacts: [{path, bytes, lane, gate, ...}]`, one per variant baked apart, each
with its own lane and gate). Stdlib only (runs in CI WITHOUT installing the package). Exit non-zero on any drift.

The index and the method matrix list the same cases, and no manifest or folder belongs to a case the index lacks.

Used by scripts/smoke.* and by .github/workflows/ci.yml, the mechanical guard that a product can't regress to
serving artifacts that don't match their manifests.
Usage: python scripts/check_artifacts.py [repo_root]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
MANIFESTS = DERIVED / "manifests"


def artifacts_of(m: dict) -> list[dict]:
    """The artifact entries a manifest names, each with the lane and gate it is judged by."""
    if isinstance(m.get("artifacts"), list):
        return [dict(a) for a in m["artifacts"]]
    if isinstance(m.get("artifact"), dict):
        return [{**m["artifact"], "lane": m.get("lane"), "gate": m.get("gate", {})}]
    return []


def declared_absent() -> set[str]:
    """The paths the readiness document declares absent: the ``missing`` of every row whose state is ``partial``
    (catalog, Missing-data states). Empty when the document is absent or unreadable: nothing is tolerated then."""
    try:
        rows = json.loads((DERIVED / "readiness.json").read_text(encoding="utf-8")).get("contracts", [])
        return {m for r in rows if isinstance(r, dict) and r.get("state") == "partial"
                for m in r.get("missing", []) if isinstance(m, str)}
    except (OSError, ValueError, AttributeError):
        return set()


def case_set_violations(derived: Path, index: dict) -> list[str]:
    """The index and the method matrix list the same cases, and every manifest and every folder of the tree belongs to a
    case of the index (a folder that holds a file the index declares is that file's). A case that publishes metrics only
    has a manifest and no folder."""
    entries = index.get("cases", [])
    listed = {e["case_id"] for e in entries}
    out = []
    matrix = derived / "matrix.json"
    if matrix.is_file():
        try:
            cases = json.loads(matrix.read_text(encoding="utf-8")).get("cases")
            held = None if cases is None else {c["case_id"] for c in cases}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            held = None  # unit_violations reports a matrix that cannot be read
        if held is not None:
            out += [f"cases: the index lists {c}, which the matrix does not hold" for c in sorted(listed - held)]
            out += [f"cases: the matrix holds {c}, which the index does not list" for c in sorted(held - listed)]
    named = {e["manifest_path"] for e in entries} | {"manifests/index.json"}
    out += [f"cases: manifests/{p.name} belongs to no case of the index"
            for p in sorted((derived / "manifests").glob("*.json")) if f"manifests/{p.name}" not in named]
    declared = {rel.split("/")[0] for rel in index.get("files", []) or [] if "/" in rel}
    out += [f"cases: the folder {d.name} belongs to no case of the index"
            for d in sorted(derived.iterdir()) if d.is_dir() and d.name not in listed | declared | {"manifests"}]
    return out


def unit_violations(path: Path) -> list[str]:
    """The units gate over the shipped matrix (CONTRACT 3): a cell that counts a reconstruction outside [min - R, max + R] or a
    constant one of a varying field is refused. A matrix of the first contract version has no counts: nothing to refuse."""
    if not path.is_file():
        return []
    try:
        matrix = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [f"unreadable matrix: {path}"]
    out = []
    for c in matrix.get("cells", []):
        for kind, n in (c.get("units_violations") or {}).items():
            if n:
                out.append(f"units gate: {c.get('case_id')} {c.get('method_id')} {c.get('bound')} counts {n} {kind} reconstructions")
    return out


def _swept_cases(derived: Path, cases: list[str]) -> list[str]:
    """The sweep's cases against the case index of the tree, when it has one: every 2-D case the index lists is swept and no
    case the index does not list. The index does not say the dimension, so it is read from the case manifest: the shape of a
    grid, two for a 2-D mesh."""
    index_path = derived / "manifests" / "index.json"
    if not index_path.is_file():
        return []
    out, listed = [], set()
    try:
        entries = json.loads(index_path.read_text(encoding="utf-8"))["cases"]
        for entry in entries:
            case_id = entry["case_id"]
            listed.add(case_id)
            domain = json.loads((derived / entry["manifest_path"]).read_text(encoding="utf-8"))["domain"]
            if domain["shape"] is None and domain["kind"] != "mesh2d":
                out.append(f"tolerance: the manifest of {case_id} does not say whether the case is two-dimensional")
                continue
            two = domain["shape"] is None or len(domain["shape"]) == 2
            if two and case_id not in cases:
                out.append(f"tolerance: the sweep lacks the 2-D case {case_id}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"tolerance: the case index cannot be read against the sweep ({exc})"]
    return out + [f"tolerance: the sweep holds {c}, which the case index does not list" for c in cases if c not in listed]


def tolerance_violations(path: Path) -> list[str]:
    """The tolerance sweep, when the tree holds it: every 2-D case of the index, every (case, share, method) present, a point
    not measured with its reason, every measured point inside the pointwise bound and, but for the reference, inside the
    integral tolerance."""
    if not path.is_file():
        return []
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        have = {(p["case_id"], p["share"], p["method_id"]): p for p in doc["points"]}
        wanted = [(c, s, m) for c in doc["cases"] for s in doc["shares"] for m in doc["methods"]]
        wanted += [(c, None, doc["reference"]) for c in doc["cases"]]
    except (OSError, ValueError, KeyError) as exc:
        return [f"unreadable tolerance sweep: {path} ({exc})"]
    out = _swept_cases(path.parent, doc["cases"])
    out += [f"tolerance: the point {k} is absent" for k in wanted if k not in have]
    for key, p in have.items():
        if p["status"] != "measured":
            if not p.get("reason"):
                out.append(f"tolerance: the point {key} is not measured and gives no reason")
            continue
        for field in ("max_err_over_eps", "integral_err_over_tau"):
            value = p.get(field)
            if value is None and field == "integral_err_over_tau" and p["method_id"] == doc["reference"]:
                continue
            if value is None or value > 1.0 + 1e-12:
                out.append(f"tolerance: the point {key} has {field} {value}")
    return out


TOTAL_BYTES_LIMIT = 120_000_000   # everything under data/derived
BUNDLE_BYTES_LIMIT = 25_000_000   # the files of one bound of one case (bundle.json and bundle.bin), the airfrans bundle included


def size_violations(derived: Path) -> list[str]:
    """The size budget: data/derived at most 120 MB in all and no bound's bundle over 25 MB; a tree over either is refused
    with the figures, and the way out (the geometry in one file per case, a new version of case-bundle)."""
    out = []
    total = sum(f.stat().st_size for f in derived.rglob("*") if f.is_file()) if derived.is_dir() else 0
    if total > TOTAL_BYTES_LIMIT:
        out.append(f"size budget: {derived.name} holds {total} bytes, over {TOTAL_BYTES_LIMIT}; move the geometry to one file per case (a new version of case-bundle)")
    for d in sorted(p.parent for p in derived.glob("*/*/bundle.json")):
        size = sum(f.stat().st_size for f in d.iterdir() if f.name in ("bundle.json", "bundle.bin"))
        if size > BUNDLE_BYTES_LIMIT:
            out.append(f"size budget: the bundle {d.parent.name}/{d.name} is {size} bytes, over {BUNDLE_BYTES_LIMIT}")
    return out


def main() -> int:
    idx_path = MANIFESTS / "index.json"
    if not idx_path.exists():
        print(f"FAIL: missing {idx_path} (run scripts/precompute.sh first)")
        return 1
    index = json.loads(idx_path.read_text(encoding="utf-8"))
    errs: list[str] = []
    tolerated = declared_absent()
    n_art = 0
    n_declared_absent = 0

    def absent(rel: str, what: str, path: Path) -> None:
        """A declared-absent path is a warning (a partial bake builds); any other absence is drift."""
        nonlocal n_declared_absent
        if rel in tolerated:
            n_declared_absent += 1
            print(f"WARN: {what} {rel} is absent, as readiness.json declares (partial)")
        else:
            errs.append(f"missing {what}: {path}")

    for rel in index.get("files", []) or []:
        f = DERIVED / rel
        if not f.is_file() or f.stat().st_size == 0:
            if rel in tolerated and not f.exists():
                n_declared_absent += 1
                print(f"WARN: file {rel} is absent, as readiness.json declares (partial)")
            else:
                errs.append(f"declared by the index but missing or empty: {f}")
    for entry in index.get("cases", []):
        mp = DERIVED / entry["manifest_path"]
        if not mp.exists():
            absent(entry["manifest_path"], "manifest", mp)
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        arts = artifacts_of(m)
        metrics = (m.get("publish") or {}).get("mode") == "metrics"
        if metrics and arts:
            errs.append(f"{entry['case_id']}: a metrics manifest lists artifacts (publish.mode metrics publishes none)")
        elif not arts and not metrics:
            errs.append(f"{entry['case_id']}: the manifest names no artifact (artifact or artifacts) and does not publish metrics only")
        for a in arts:
            n_art += 1
            art = DERIVED / a["path"]
            if not art.exists():
                absent(a["path"], "artifact", art)
                continue
            size = art.stat().st_size
            if size != a.get("bytes"):
                errs.append(f"byte drift {art}: manifest={a.get('bytes')} disk={size}")
            if size == 0:
                errs.append(f"empty artifact: {art}")
            if (a.get("gate") or {}).get("lane") != a.get("lane"):
                errs.append(f"lane/gate mismatch: {entry['case_id']} {a['path']}")
    errs += case_set_violations(DERIVED, index)
    errs += unit_violations(DERIVED / "matrix.json")
    errs += tolerance_violations(DERIVED / "tolerance.json")
    errs += size_violations(DERIVED)
    if errs:
        print("CONTRACT 2 DRIFT:")
        for e in errs:
            print("  -", e)
        return 1
    print(f"CONTRACT 2 OK: {len(index.get('cases', []))} cases, {n_art} artifacts, manifests <-> artifacts consistent"
          + (f" ({n_declared_absent} declared absent)." if n_declared_absent else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
