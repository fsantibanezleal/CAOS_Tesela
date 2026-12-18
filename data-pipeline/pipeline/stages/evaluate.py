"""The evaluate stage (boundary result-record): every method at every bound on every held-out field. A field is encoded,
serialised to the description container, parsed back and decoded from the parsed bytes (the decode a reader would run),
then measured: rate, pointwise error over eps, relative L2, PSNR and the largest region-integral error over tau (for
every method, certified or not). A decode that leaves the bound of a method that guarantees it, a non-finite value, a
description that does not parse or a value outside the case's expectations fails the bake naming case, method, bound and
sample; a codec that raises is a failure of that cell, with its reason and count, and the other cells go on."""
from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from teselado import __version__ as TESELADO_VERSION
from teselado import certify, metrics
from teselado.description import Description
from teselado.domain import Domain

from .. import bounds as bounds_mod
from .. import methods as methods_mod
from ..cases.base import Case
from ..core import expect as expect_mod
from ..io import contract, formats
from ..roots import Tesela
from . import preprocess
from .split import sample_ids

RESULT_SCHEMA = "tesela.result/v1"
EPS_SLACK = 1e-12  # float64 rounding in the ratio only; the engines' own slacks are inside the codecs


class EvaluationError(RuntimeError):
    """A result is outside its guarantee, or a description is unusable."""


@dataclass(frozen=True)
class Context:
    domain: Domain
    labels: np.ndarray
    n_regions: int
    weights: np.ndarray
    spacing: tuple


@dataclass
class Evaluation:
    results: dict[tuple[str, str], list[dict]] = field(default_factory=dict)
    failures: dict[tuple[str, str], dict] = field(default_factory=dict)
    not_applicable: dict[tuple[str, str], dict] = field(default_factory=dict)


def applicability(case: Case, method) -> dict | None:
    """None when the method runs on the case's domain, else the bilingual reason it does not."""
    m = methods_mod.get(method) if isinstance(method, str) else method
    if case.domain_kind in m.domains:
        return None
    kinds = ", ".join(m.domains)
    return {"en": f"{m.name['en']} runs on {kinds} domains; this case's domain is {case.domain_kind}.",
            "es": f"{m.name['es']} funciona sobre dominios {kinds}; el dominio de este caso es {case.domain_kind}."}


def _finite(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def _measure(where: str, method, bound: bounds_mod.Bound, truth: np.ndarray, decoded: np.ndarray, domain: Domain,
             labels: np.ndarray, n_regions: int, weights: np.ndarray, span: float) -> dict:
    if decoded.shape != truth.shape or not np.isfinite(decoded).all():
        raise EvaluationError(f"{where}: the decode is non-finite or has the wrong shape ({decoded.shape} for {truth.shape})")
    err = metrics.max_err_over_eps(truth, decoded, bound.eps)
    if method.bound_guaranteed and err > 1.0 + EPS_SLACK:
        raise EvaluationError(f"{where}: the decode leaves the bound, max error {err:.6g} eps")
    l2 = metrics.rel_l2(truth, decoded)
    if not math.isfinite(l2):
        raise EvaluationError(f"{where}: the relative L2 error is not finite")
    return {
        "max_err_over_eps": err, "rel_l2": l2, "psnr": _finite(metrics.psnr(truth, decoded, span)),
        "integral_err_over_tau": metrics.integral_error_over_tau(truth, decoded, weights, labels, n_regions, bound.tau),
    }


def load(case: Case, tree: Tesela, *, bounds: list[str] | None = None) -> Evaluation:
    """The evaluation a previous ``run`` wrote: the result records of every applicable method at every bound, read back from the
    data root, so an export can be rebuilt without encoding a field again. Raises when a records file is absent."""
    out = Evaluation()
    for tag in (bounds if bounds is not None else [t for t, _ in case.bounds]):
        for mid in case.methods:
            reason = applicability(case, methods_mod.get(mid))
            if reason is not None:
                out.not_applicable[(mid, tag)] = reason
                out.results[(mid, tag)] = []
                continue
            path = tree.results_path(case.id, mid, tag)
            if not path.is_file():
                raise EvaluationError(f"{case.id} {mid} {tag}: no result records at {path}; run the bake")
            out.results[(mid, tag)] = formats.read_jsonl(path)
    return out


def run(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, *, seed: int,
        bounds: list[str] | None = None, method_ids: list[str] | None = None,
        log: Callable[[str], None] | None = None) -> Evaluation:
    """Measure ``method_ids`` (default: the case's) at ``bounds`` (default: the case's) on every evaluate field."""
    samples = sorted(sample_ids(split, source)["evaluate"], key=lambda s: s.sample_id)
    raw_dir = tree.raw_dir(source["dataset_id"])
    span = preprocess.value_range(stats)
    vrange = (float(stats["min"]), float(stats["max"]))
    records = {s.sample_id: preprocess.load_record(tree, case.id, s.sample_id) for s in samples}
    contexts: dict[str, Context] = {}

    def context(s) -> Context:
        """The domain, regions and weights of a sample: one for the case, or one per sample when every sample has a mesh."""
        key = s.sample_id if case.per_sample else ""
        if key not in contexts:
            domain = case.domain_at(raw_dir / s.file, s.index)
            labels, n_regions = certify.regions_for(domain, "blocks", bounds_mod.BLOCK)
            contexts[key] = Context(domain, labels, n_regions, domain.weights(), case.bound_spacing(domain))
        return contexts[key]

    out = Evaluation()
    tags = bounds if bounds is not None else [t for t, _ in case.bounds]
    for tag in tags:
        def bound_of(s, tag=tag) -> bounds_mod.Bound:
            return bounds_mod.Bound.make(tag, case.bound_rel(tag), span=span, spacing=context(s).spacing)

        for mid in (method_ids if method_ids is not None else list(case.methods)):
            method = methods_mod.get(mid)
            key = (mid, tag)
            reason = applicability(case, method)
            if reason is not None:
                out.not_applicable[key] = reason
                out.results[key] = []
                continue
            built: dict[str, tuple] = {}
            rows: list[dict] = []
            failed = 0
            first_reason = ""
            desc_dir = tree.descriptions_dir(case.id, mid, tag)
            desc_dir.mkdir(parents=True, exist_ok=True)
            for s in samples:
                where = f"{case.id} {mid} {tag} {s.sample_id}"
                ctx = context(s)
                bound = bound_of(s)
                bkey = s.sample_id if case.per_sample else ""
                if bkey not in built:
                    built[bkey] = method.build(bound)
                codec, kwargs = built[bkey]
                domain, labels, n_regions, weights = ctx.domain, ctx.labels, ctx.n_regions, ctx.weights
                values = records[s.sample_id].values
                t0 = time.perf_counter()
                try:
                    desc = codec.encode(values, domain, bound.eps, value_range=vrange, **kwargs)
                except Exception as exc:  # a codec that cannot encode a field is a failure of the cell, never a drop
                    failed += 1
                    first_reason = first_reason or f"{s.sample_id}: {exc}"
                    continue
                encode_ms = (time.perf_counter() - t0) * 1000.0
                try:
                    blob = desc.to_bytes()
                    parsed = Description.from_bytes(blob)
                except Exception as exc:
                    raise EvaluationError(f"{where}: the description does not parse ({exc})") from exc
                (desc_dir / f"{s.sample_id}.tsd").write_bytes(blob)
                t0 = time.perf_counter()
                try:
                    decoded = np.asarray(codec.decode(parsed, domain))
                except Exception as exc:
                    raise EvaluationError(f"{where}: the decode failed ({exc})") from exc
                decode_ms = (time.perf_counter() - t0) * 1000.0
                m = _measure(where, method, bound, values, decoded, domain, labels, n_regions, weights, span)
                row = {
                    "schema": RESULT_SCHEMA, "case_id": case.id, "sample_id": s.sample_id, "method_id": mid, "bound": tag,
                    "eps": bound.eps, "tau": bound.tau, "payload_bits": int(desc.payload_bits),
                    "n_values": int(domain.n_values), "bpv": desc.payload_bits / domain.n_values, **m,
                    "encode_ms": encode_ms, "decode_ms": decode_ms,
                    "decoders": {"cpu": m["max_err_over_eps"], "cuda": None, "browser": None},
                    "description_sha256": hashlib.sha256(blob).hexdigest(), "engine_version": TESELADO_VERSION, "seed": int(seed),
                }
                contract.require(row, "result-record", where)
                rows.append(row)
            path = tree.results_path(case.id, mid, tag)
            path.unlink(missing_ok=True)
            for row in rows:
                formats.append_jsonl(path, row)
            out.results[key] = rows
            if failed:
                out.failures[key] = {"count": failed, "reason": first_reason}
            if log:
                log(f"evaluate {case.id} {mid} {tag}: {len(rows)} fields, {failed} failed")
    return out


def check_expectations(case: Case, results: dict[tuple[str, str], list[dict]]) -> dict[str, list[float]]:
    """The case's expectations checked on the worst value of each measured method over every bound and field."""
    values: dict[str, float] = {}
    for (mid, _tag), rows in results.items():
        for metric in ("max_err_over_eps", "integral_err_over_tau", "bpv"):
            vals = [r[metric] for r in rows if r[metric] is not None]
            if vals:
                key = f"{metric}.{mid}"
                values[key] = max(values.get(key, -math.inf), max(vals))
    measured = {mid for (mid, _t), rows in results.items() if rows}
    wanted = {k: v for k, v in case.expect.items() if k.split(".", 1)[1] in measured}
    return expect_mod.check(case.id, wanted, values)
