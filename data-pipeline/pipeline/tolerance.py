"""The tolerance sweep (contract tolerance-sweep 1.0.0, ``run.py tolerance <case|all>``): what a tighter or looser integral costs
with each way of holding it. Every 2-D case, the pointwise bound e1e-3, the tau shares 0.3, 0.1, 0.03, 0.01 and 0.003 of
``eps W`` (W the weight of a full block; the matrix measures at 0.01), the rows that hold the integrals over the Lorenzo
prediction and the Lorenzo predictor itself as the reference, on at most twelve held-out fields: the first field of each
independent run in split order, then the second of each run. The records are result records under the data root
(``results/<case>/tolerance/<share tag>/<method>.jsonl``); the document ``data/derived/tolerance.json`` holds one point per
(case, share, method) and one for the reference, which does not depend on the share. A tolerance a codec refuses (a
ValueError of its encoder) is a not-measured point with the engine's reason, never a missing one; any other failure, a failure
of the reference or a missing record stops the sweep and no document is written."""
from __future__ import annotations

from concurrent.futures import Executor
from pathlib import Path
from typing import Callable

import numpy as np
from teselado import __version__ as TESELADO_VERSION

from . import __version__
from . import bounds as bounds_mod
from . import selection as selection_mod
from .cases.base import Case
from .core import manifest
from .io import contract, formats
from .roots import Tesela
from .stages import evaluate, preprocess
from .stages.split import sample_ids
from .stats import ci, n_runs

SCHEMA = "tesela.tolerance/v1"
FILE = "tolerance.json"
BOUND = "e1e-3"
SHARES = (0.3, 0.1, 0.03, 0.01, 0.003)
METHODS = ("certified", "certified-projection", "tightened-bound", "running-budget", "restore")
REFERENCE = "lorenzo"
N_FIELDS = 12


def share_tag(share: float) -> str:
    """``0.3`` -> ``t3e-1``, the directory of the records of a share."""
    return "t" + bounds_mod.tag_of(share)[1:]


def select_fields(samples: list, runs: list[str], n: int = N_FIELDS) -> list:
    """At most ``n`` of ``samples`` (in split order, ``runs`` their independent runs): the first of each run, then the second
    of each run, and so on."""
    by_run: dict[str, list] = {}
    for sample, run in zip(samples, runs):
        by_run.setdefault(run, []).append(sample)
    out: list = []
    k = 0
    while len(out) < min(n, len(samples)):
        out += [group[k] for group in by_run.values() if k < len(group)]
        k += 1
    return out[:n]


def records_path(tree: Tesela, case_id: str, share: float, method_id: str) -> Path:
    return tree.base / "results" / case_id / "tolerance" / share_tag(share) / f"{method_id}.jsonl"


def _refusal(failed: list[str], n: int) -> dict[str, str]:
    return {"en": f"The engine refuses the tolerance on {len(failed)} of {n} fields; the first: {failed[0]}",
            "es": f"El motor rechaza la tolerancia en {len(failed)} de {n} campos; el primero: {failed[0]}"}


def _not_measured(case_id: str, share: float | None, method_id: str, rows: list[dict], reason: dict[str, str]) -> dict:
    return {"case_id": case_id, "share": share, "method_id": method_id, "n": len(rows), "n_runs": n_runs(rows),
            "status": "not-measured", "reason": reason, "bpv": None, "ratio_vs_lorenzo": None, "max_err_over_eps": None,
            "integral_err_over_tau": None, "offset_count": None}


def point(case_id: str, share: float | None, method_id: str, rows: list[dict], reference: list[dict], failed: list[str],
          n_fields: int) -> dict:
    """One point of the document: the reference's has ``share`` null and no integral error."""
    if len(rows) + len(failed) != n_fields:
        raise evaluate.EvaluationError(f"tolerance {case_id} share {share} {method_id}: {len(rows)} records and {len(failed)} "
                                       f"refusals for {n_fields} fields, a record is missing")
    if failed:
        return _not_measured(case_id, share, method_id, rows, _refusal(failed, n_fields))
    base = {"case_id": case_id, "share": share, "method_id": method_id, "n": len(rows), "n_runs": n_runs(rows)}
    by_sample = {r["sample_id"]: r["payload_bits"] for r in reference}
    ratios = [r["payload_bits"] / by_sample[r["sample_id"]] for r in rows if by_sample.get(r["sample_id"])]
    counts = [r["conservation"]["offset_count"] for r in rows
              if r.get("conservation") and r["conservation"]["mechanism"] == "offset"]
    return {**base, "status": "measured", "reason": None, "bpv": ci([r["bpv"] for r in rows], [r["run"] for r in rows]),
            "ratio_vs_lorenzo": float(np.median(ratios)) if ratios else None,
            "max_err_over_eps": max(r["max_err_over_eps"] for r in rows),
            "integral_err_over_tau": None if method_id == REFERENCE else max(r["integral_err_over_tau"] for r in rows),
            "offset_count": {"min": min(counts), "max": max(counts)} if counts else None}


def measure(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, *, seed: int = 42,
            executor: Executor | None = None, log: Callable[[str], None] | None = None) -> list[dict]:
    """The points of one 2-D case, with its records written."""
    samples = sample_ids(split, source)["evaluate"]
    runs = [preprocess.load_record(tree, case.id, s.sample_id).header["run"] for s in samples]
    fields = select_fields(samples, runs)
    span = preprocess.value_range(stats)
    vrange = (float(stats["min"]), float(stats["max"]))

    def run(method_id: str, share: float) -> tuple[list[dict], list[str]]:
        path = records_path(tree, case.id, share, method_id)
        path.unlink(missing_ok=True)
        jobs = [{"case": case, "method_id": method_id, "tag": BOUND, "sample": s, "plan": selection_mod.Plan(method_id),
                 "base": str(tree.base), "span": span, "vrange": vrange, "seed": int(seed), "tau_share": share,
                 "desc_dir": str(path.parent / "descriptions" / method_id)} for s in fields]
        done = list(executor.map(evaluate._sample_job, jobs)) if executor is not None else [evaluate._sample_job(j) for j in jobs]
        for field, d in zip(fields, done):
            if "failed" in d and (method_id == REFERENCE or d["exception"] != "ValueError"):
                raise evaluate.EvaluationError(f"tolerance {case.id} share {share} {method_id} {field.sample_id}: "
                                               f"{d['exception']} ({d['failed']})")
        rows = [d["row"] for d in done if "row" in d]
        for row in rows:
            formats.append_jsonl(path, row)
        if log:
            log(f"tolerance {case.id} {share_tag(share)} {method_id}: {len(rows)} fields, {len(done) - len(rows)} failed")
        return rows, [d["failed"] for d in done if "failed" in d]

    evaluate._reset()
    reference, failed = run(REFERENCE, bounds_mod.TAU_SHARE)
    points = [point(case.id, None, REFERENCE, reference, reference, failed, len(fields))]
    for share in SHARES:
        for method_id in METHODS:
            reason = evaluate.applicability(case, method_id)
            if reason is not None:
                points.append(_not_measured(case.id, share, method_id, [], reason))
                continue
            rows, failed = run(method_id, share)
            points.append(point(case.id, share, method_id, rows, reference, failed, len(fields)))
    return points


def write(derived_root: str | Path, case_id: str, points: list[dict], *, bound_rel: float,
          log: Callable[[str], None] | None = None) -> dict:
    """Merge the points of a case into ``<derived_root>/tolerance.json``, then list the document in the case index when there is
    one, so the order of this command and the export does not matter. The other cases stay only when the prior document was
    written by this engine version and this teselado version: the document is labelled with them."""
    derived = Path(derived_root)
    prior = formats.read_json(derived / FILE) if (derived / FILE).is_file() else None
    kept = []
    if prior is not None:
        others = [p for p in prior.get("points", []) if p["case_id"] != case_id]
        same = (prior.get("engine_version"), prior.get("teselado_version")) == (__version__, TESELADO_VERSION)
        if same and not contract.validate(prior, "tolerance-sweep"):
            kept = others
        elif others and log:
            dropped = ", ".join(sorted({p["case_id"] for p in others}))
            log(f"tolerance: dropped the points of {dropped}: the prior document is of engine {prior.get('engine_version')} "
                f"and teselado {prior.get('teselado_version')}, or departs from its schema")
    order = (REFERENCE,) + METHODS
    merged = sorted(kept + points, key=lambda p: (p["case_id"], -(p["share"] or 1.0), order.index(p["method_id"])))
    doc = {"schema": SCHEMA, "engine_version": __version__, "teselado_version": TESELADO_VERSION, "bound": BOUND,
           "bound_rel": bound_rel, "shares": list(SHARES), "methods": list(METHODS), "reference": REFERENCE,
           "cases": sorted({p["case_id"] for p in merged}), "points": merged}
    contract.require(doc, "tolerance-sweep", FILE)
    formats.write_json(derived / FILE, doc)
    index_path = derived / manifest.INDEX_REL
    if index_path.is_file():
        index = formats.read_json(index_path)
        index["files"] = sorted(set(index["files"]) | {FILE})
        contract.require(index, "case-index", "index")
        formats.write_json(index_path, index)
    return doc


def run_case(case: Case, source: dict, split: dict, tree: Tesela, derived_root: str | Path, *, seed: int = 42, workers: int = 1,
             log: Callable[[str], None] | None = None) -> dict:
    """Preprocess if needed, sweep one 2-D case and write the document."""
    if case.ndim != 2:
        raise ValueError(f"{case.id}: the tolerance sweep measures the 2-D cases, this one is {case.ndim}D")
    stats = preprocess.ensure_statistics(case, source, split, tree)
    preprocess.ensure_records(case, source, split, tree, log=log)
    executor = selection_mod.pool(workers) if workers > 1 else None
    try:
        points = measure(case, source, split, tree, stats, seed=seed, executor=executor, log=log)
    finally:
        if executor is not None:
            executor.shutdown()
    return write(derived_root, case.id, points, bound_rel=case.bound_rel(BOUND), log=log)
