"""The export stage (boundaries method-matrix, case-bundle, recovery-fixture, case-manifest, case-index): the measured
records become the documents the site reads.

* The method matrix: one cell per (case, method, bound) with medians and 95% bootstrap intervals over the held-out
  fields (2000 resamples, seed 0), the paired comparisons of the certified recovery with the other methods (median ratio
  of bits and a two-sided Wilcoxon signed-rank p-value) and the criteria of the certified recovery, each with its
  measured value.
* A case bundle and a recovery fixture per bound, for the one field whose Lorenzo rate is the median at the case's
  default bound: the truth, the certified decode, the regions, the error of every method and the inputs of the
  projection, in one binary file of 8-byte aligned arrays.
* The case manifest and the index.

The bundle of a case that publishes fields carries the geometry of its domain as named arrays (case-bundle 1.1.0): grid
``axis.<d>``, latitude-longitude ``lat`` and ``lon``, mesh ``points`` and ``cells``, point cloud ``points``. A case that publishes
metrics only writes no bundle, no binary and no recovery fixture: its manifest lists no artifact.
"""
from __future__ import annotations

import hashlib
import math
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import stats as scipy_stats
from teselado import __version__ as TESELADO_VERSION
from teselado import certify
from teselado.description import Description
from teselado.domain import Domain

from .. import __version__
from .. import bounds as bounds_mod
from .. import methods as methods_mod
from ..cases.base import Case
from ..core import gate, manifest
from ..io import contract, formats
from ..roots import Tesela
from . import evaluate, preprocess
from .split import sample_ids

N_RESAMPLES = 2000
BOOTSTRAP_SEED = 0
MATRIX_SCHEMA = "tesela.matrix/v1"
ALIGN = 8
CERTIFIED = "certified"
OVERHEAD_LIMIT = 1.05          # the certified rate may exceed Lorenzo's by at most 5%
TIGHTENED_LIMIT = 0.70         # and must be at least 30% below the tightened pointwise bound's


def sig3(x: float) -> float:
    """Three significant digits (timings: more digits are noise)."""
    return float(f"{x:.3g}")


def bootstrap_ci(values: list[float]) -> dict[str, float]:
    """Median and 95% percentile interval of the median over bootstrap resamples; a fresh seeded generator per call."""
    v = np.asarray(values, dtype=np.float64)
    med = float(np.median(v))
    if v.size == 1:
        return {"median": med, "ci_low": med, "ci_high": med}
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    meds = np.median(v[rng.integers(0, v.size, size=(N_RESAMPLES, v.size))], axis=1)
    lo, hi = np.percentile(meds, [2.5, 97.5])
    return {"median": med, "ci_low": float(lo), "ci_high": float(hi)}


def _ci(values: list[float], *, digits3: bool = False) -> dict[str, float]:
    ci = bootstrap_ci(values)
    return {k: sig3(v) for k, v in ci.items()} if digits3 else ci


def _text(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


def build_cell(case_id: str, method_id: str, tag: str, rows: list[dict], n_expected: int, failure: dict | None) -> dict:
    base = {"case_id": case_id, "method_id": method_id, "bound": tag, "n": len(rows)}
    empty = {"bpv": None, "max_err_over_eps": None, "rel_l2": None, "psnr": None, "integral_err_over_tau": None,
             "bound_violations": None, "encode_ms": None, "decode_ms": None, "model": None,
             "units_violations": {"out_of_range": 0, "constant": 0}, "decoders": {"cpu": None, "cuda": None, "browser": None}}
    if failure is not None:
        reason = _text(f"{failure['count']} of {n_expected} fields failed to encode; the first: {failure['reason']}",
                       f"{failure['count']} de {n_expected} campos fallaron al codificar; el primero: {failure['reason']}")
        return {**base, "status": "failed", "reason": reason, **empty}
    if len(rows) != n_expected:
        reason = _text(f"{len(rows)} of {n_expected} fields have a result record.",
                       f"{len(rows)} de {n_expected} campos tienen un registro de resultado.")
        return {**base, "status": "failed", "reason": reason, **empty}
    psnr = [r["psnr"] for r in rows]
    cuda = [r["decoders"].get("cuda") for r in rows]
    return {
        **base, "status": "measured", "reason": None,
        "bpv": _ci([r["bpv"] for r in rows]),
        "max_err_over_eps": max(r["max_err_over_eps"] for r in rows),
        "rel_l2": _ci([r["rel_l2"] for r in rows]),
        "psnr": None if any(p is None for p in psnr) else _ci(psnr),
        "integral_err_over_tau": max(r["integral_err_over_tau"] for r in rows),
        "bound_violations": sum(1 for r in rows if r["max_err_over_eps"] > 1.0),
        "encode_ms": _ci([r["encode_ms"] for r in rows], digits3=True),
        "decode_ms": _ci([r["decode_ms"] for r in rows], digits3=True),
        "model": rows[0].get("model"),
        "units_violations": {"out_of_range": sum(1 for r in rows if r.get("units", {}).get("out_of_range")),
                             "constant": sum(1 for r in rows if r.get("units", {}).get("constant"))},
        # the worst max error over eps of each decoder; a platform not run on every field is null (not measured), never met
        "decoders": {"cpu": max(r["decoders"]["cpu"] for r in rows),
                     "cuda": None if any(c is None for c in cuda) else max(cuda), "browser": None},
    }


def _unmeasured_cell(case_id: str, method_id: str, tag: str, status: str, reason: dict) -> dict:
    return {"case_id": case_id, "method_id": method_id, "bound": tag, "status": status, "reason": reason, "n": 0,
            "bpv": None, "max_err_over_eps": None, "rel_l2": None, "psnr": None, "integral_err_over_tau": None,
            "bound_violations": None, "encode_ms": None, "decode_ms": None, "model": None,
            "units_violations": {"out_of_range": 0, "constant": 0}, "decoders": {"cpu": None, "cuda": None, "browser": None}}


def not_applicable_cell(case_id: str, method_id: str, tag: str, reason: dict) -> dict:
    return _unmeasured_cell(case_id, method_id, tag, "not-applicable", reason)


def not_measured_cell(case_id: str, method_id: str, tag: str, reason: dict) -> dict:
    """A learned row whose released checkpoint is absent or stale, or a tunable row without validated parameters: the reason is the
    loader's sentence, and no other model fills the cell."""
    return _unmeasured_cell(case_id, method_id, tag, "not-measured", reason)


def compare(case_id: str, tag: str, method_a: str, rows_a: list[dict], method_b: str, rows_b: list[dict]) -> dict:
    """Paired by field: median of bits(a) / bits(b) and the two-sided Wilcoxon signed-rank p on the bits."""
    by_b = {r["sample_id"]: r for r in rows_b}
    pairs = [(r["payload_bits"], by_b[r["sample_id"]]["payload_bits"]) for r in rows_a if r["sample_id"] in by_b]
    a = np.array([p[0] for p in pairs], dtype=np.float64)
    b = np.array([p[1] for p in pairs], dtype=np.float64)
    diff = a - b
    if not np.any(diff != 0):
        p = 1.0
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = float(scipy_stats.wilcoxon(a, b, alternative="two-sided").pvalue)
    return {"case_id": case_id, "bound": tag, "method_a": method_a, "method_b": method_b, "n": len(pairs),
            "median_ratio": float(np.median(a / b)), "wilcoxon_p": min(1.0, max(0.0, p))}


def median_sample(rows: list[dict]) -> str:
    """The sample whose rate is the (lower) median, ties broken by sample id."""
    ordered = sorted(rows, key=lambda r: (r["bpv"], r["sample_id"]))
    return ordered[(len(ordered) - 1) // 2]["sample_id"]


def criteria(cells: list[dict], comparisons: list[dict]) -> list[dict]:
    """The declared criteria of the certified recovery, each with the value measured over every case and bound."""
    cert = [c for c in cells if c["method_id"] == CERTIFIED and c["status"] == "measured"]
    n_fields = sum(c["n"] for c in cert)
    worst_err = max((c["max_err_over_eps"] for c in cert), default=math.nan)
    worst_int = max((c["integral_err_over_tau"] for c in cert), default=math.nan)
    violations = sum(c["bound_violations"] for c in cert)

    def ratios(other: str) -> list[float]:
        return [c["median_ratio"] for c in comparisons if c["method_a"] == CERTIFIED and c["method_b"] == other]

    over, tight = ratios("lorenzo"), ratios("tightened-bound")
    med_over = float(np.median(over)) if over else math.nan
    med_tight = float(np.median(tight)) if tight else math.nan
    out = [
        {"id": "certified-bound-cpu", "method_id": CERTIFIED,
         "statement": _text("The certified recovery decodes every value within the pointwise bound on the CPU decoder.",
                            "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador de CPU."),
         "measured": _text(f"Largest error {worst_err:.4g} eps over {n_fields} field-bound pairs; {violations} violations.",
                           f"Mayor error {worst_err:.4g} eps en {n_fields} pares campo-cota; {violations} violaciones."),
         "met": bool(cert) and violations == 0 and worst_err <= 1.0},
        {"id": "certified-bound-cuda", "method_id": CERTIFIED,
         "statement": _text("The certified recovery decodes every value within the pointwise bound on the CUDA decoder.",
                            "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador CUDA."),
         "measured": _text("The CUDA decoder is not yet measured.", "El decodificador de CUDA aún no se mide."),
         "met": False},
        {"id": "certified-bound-browser", "method_id": CERTIFIED,
         "statement": _text("The certified recovery decodes every value within the pointwise bound in the browser decoder.",
                            "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador del navegador."),
         "measured": _text("The browser decoder is not yet measured.", "El decodificador del navegador aún no se mide."),
         "met": False},
        {"id": "certified-integrals", "method_id": CERTIFIED,
         "statement": _text("Every region integral of the certified recovery is within its tolerance.",
                            "Cada integral por región de la recuperación certificada está dentro de su tolerancia."),
         "measured": _text(f"Largest region-integral error {worst_int:.4g} tau over {n_fields} field-bound pairs.",
                           f"Mayor error de integral por región {worst_int:.4g} tau en {n_fields} pares campo-cota."),
         "met": bool(cert) and worst_int <= 1.0},
        {"id": "certified-overhead", "method_id": CERTIFIED,
         "statement": _text("The median rate of the certified recovery exceeds the Lorenzo predictor's by at most 5%.",
                            "La tasa mediana de la recuperación certificada supera la del predictor de Lorenzo en a lo más 5%."),
         "measured": _text(f"Median rate ratio {med_over:.4g} against the Lorenzo predictor over {len(over)} comparisons.",
                           f"Razón mediana de tasa {med_over:.4g} frente al predictor de Lorenzo en {len(over)} comparaciones."),
         "met": bool(over) and med_over <= OVERHEAD_LIMIT},
        {"id": "certified-rate-vs-tightened", "method_id": CERTIFIED,
         "statement": _text("The median rate of the certified recovery is at least 30% below the tightened pointwise bound's.",
                            "La tasa mediana de la recuperación certificada es al menos 30% menor que la de la cota puntual ajustada."),
         "measured": _text(f"Median rate ratio {med_tight:.4g} against the tightened pointwise bound over {len(tight)} comparisons.",
                           f"Razón mediana de tasa {med_tight:.4g} frente a la cota puntual ajustada en {len(tight)} comparaciones."),
         "met": bool(tight) and med_tight <= TIGHTENED_LIMIT},
    ]
    return out


def model_bytes(method_id: str, cells: list[dict]) -> int | None:
    """The bytes of the shared decoder state of a method: the largest ``model`` of its measured cells (a model per case; the cells
    hold each one), 0 for a method with no state, null for a learned or fitted method no cell of which was measured."""
    m = methods_mod.get(method_id)
    sizes = [c["model"]["bytes"] for c in cells if c["method_id"] == method_id and c.get("model")]
    if sizes:
        return max(sizes)
    return None if (m.learned or m.fits) else 0


def method_entry(method_id: str, cells: list[dict] | None = None) -> dict:
    m = methods_mod.get(method_id)
    return {"method_id": m.id, "name": m.name, "family": m.family, "domains": list(m.domains),
            "conservation": m.conservation, "model_bytes": model_bytes(method_id, cells or []), "reference": m.reference}


def case_cells(case: Case, ev: evaluate.Evaluation, n_expected: int) -> tuple[list[dict], list[dict]]:
    cells: list[dict] = []
    comparisons: list[dict] = []
    for tag, _ in case.bounds:
        for mid in case.methods:
            key = (mid, tag)
            if key not in ev.results:
                continue
            if key in ev.not_applicable:
                cells.append(not_applicable_cell(case.id, mid, tag, ev.not_applicable[key]))
            elif key in ev.not_measured:
                cells.append(not_measured_cell(case.id, mid, tag, ev.not_measured[key]))
            else:
                cells.append(build_cell(case.id, mid, tag, ev.results[key], n_expected, ev.failures.get(key)))
        base = ev.results.get((CERTIFIED, tag)) or []
        for other in ("lsq-projection", "tightened-bound", "lorenzo"):
            rows_b = ev.results.get((other, tag)) or []
            if base and rows_b:
                comparisons.append(compare(case.id, tag, CERTIFIED, base, other, rows_b))
    return cells, comparisons


def write_matrix(derived_root: Path, case: Case, cells: list[dict], comparisons: list[dict], n_evaluate: int,
                 existing: dict | None = None) -> dict:
    """Merge this case into the matrix of the derived root (other baked cases stay) and write it."""
    cases = {c["case_id"]: c for c in (existing or {}).get("cases", [])}
    all_cells = [c for c in (existing or {}).get("cells", []) if c["case_id"] != case.id]
    all_cmp = [c for c in (existing or {}).get("comparisons", []) if c["case_id"] != case.id]
    cases[case.id] = {"case_id": case.id, "title": case.title, "domain_kind": case.domain_kind, "n_evaluate": n_evaluate,
                      "publish": case.publish}
    all_cells += cells
    all_cmp += comparisons
    bound_tags: dict[str, float] = {t: r for t, r in ((b["tag"], b["bound_rel"]) for b in (existing or {}).get("bounds", []))}
    bound_tags.update(dict(case.bounds))
    used = {c["method_id"] for c in all_cells}
    methods = {m["method_id"]: m for m in (existing or {}).get("methods", [])}
    for mid in used:
        methods[mid] = method_entry(mid, all_cells)
    doc = {
        "schema": MATRIX_SCHEMA, "engine_version": __version__, "teselado_version": TESELADO_VERSION,
        "bounds": [{"tag": t, "bound_rel": r} for t, r in sorted(bound_tags.items(), key=lambda kv: -kv[1])],
        "methods": [methods[m] for m in methods_mod.all_ids() if m in methods],
        "cases": [cases[k] for k in sorted(cases)],
        "cells": sorted(all_cells, key=lambda c: (c["case_id"], methods_mod.all_ids().index(c["method_id"]), -bound_tags[c["bound"]])),
        "comparisons": sorted(all_cmp, key=lambda c: (c["case_id"], -bound_tags[c["bound"]], c["method_a"], c["method_b"])),
        "criteria": [],
    }
    doc["criteria"] = criteria(doc["cells"], doc["comparisons"])
    contract.require(doc, "method-matrix", "matrix")
    formats.write_json(derived_root / "matrix.json", doc)
    return doc


# ---- the binary of a bound: arrays 8-byte aligned in one file ----------------------------------------------------------

@dataclass
class Binary:
    parts: list[tuple[dict, bytes]]
    size: int = 0

    def add(self, name: str, array: np.ndarray, *, scale: float | None = None, origin: float | None = None) -> None:
        a = np.ascontiguousarray(array)
        data = a.astype(a.dtype.newbyteorder("<"), copy=False).tobytes()
        pad = (-self.size) % ALIGN
        entry = {"name": name, "dtype": a.dtype.name, "shape": [int(n) for n in a.shape], "offset": self.size + pad,
                 "bytes": len(data), "scale": scale, "origin": origin}
        self.parts.append((entry, b"\x00" * pad + data))
        self.size += pad + len(data)

    def write(self, path: Path) -> dict:
        data = b"".join(b for _, b in self.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    @property
    def entries(self) -> list[dict]:
        return [e for e, _ in self.parts]


def geometry_arrays(case: Case, raw_file: Path, domain: Domain) -> list[tuple[str, np.ndarray]]:
    """The named geometry arrays of the domain, in the dtypes of case-bundle 1.1.0."""
    if domain.kind == "grid":
        axes = case.reader.axes(raw_file) if hasattr(case.reader, "axes") else None
        if axes is None:
            axes = [np.arange(n, dtype=np.float64) * step for n, step in zip(domain.shape, domain.spacing)]
        if [len(a) for a in axes] != list(domain.shape):
            raise ValueError(f"{case.id}: the coordinates have lengths {[len(a) for a in axes]}, the domain {list(domain.shape)}")
        return [(f"axis.{d}", np.asarray(a, dtype=np.float64)) for d, a in enumerate(axes)]
    if domain.kind == "latlon":
        return [("lat", np.asarray(domain.lat, dtype=np.float64)), ("lon", np.asarray(domain.lon, dtype=np.float64))]
    if domain.kind == "mesh2d":
        return [("points", np.asarray(domain.coords, dtype=np.float32)), ("cells", np.asarray(domain.triangles, dtype=np.uint32))]
    return [("points", np.asarray(domain.coords, dtype=np.float32))]


def _box_scale(box: np.ndarray) -> float:
    top = float(box.max())
    if top <= 0.0:
        return 1.0
    if not np.all((box == 0.0) | (box == top)):
        raise ValueError("the recovery fixture stores a two-valued box only")
    return top


def build_bound_documents(case: Case, tree: Tesela, derived_root: Path, bound: bounds_mod.Bound, sample_id: str,
                          domain: Domain, rows_by_method: dict[str, dict], record: preprocess.Record, run_ms: list[float],
                          geometry: list[tuple[str, np.ndarray]] | None = None) -> dict:
    """Write bundle.json, bundle.bin and recovery.json of one bound; return their sizes and the gate verdicts."""
    tag = bound.tag
    out_dir = derived_root / case.id / tag
    truth = record.values
    cert_desc = Description.from_bytes((tree.descriptions_dir(case.id, CERTIFIED, tag) / f"{sample_id}.tsd").read_bytes())
    codec, _ = methods_mod.get(CERTIFIED).build(bound)
    recovered = np.asarray(codec.decode(cert_desc, domain), dtype=np.float32)
    inputs = certify.recovery_inputs(cert_desc, domain)
    n_regions = int(inputs["targets"].shape[0])
    functionals = int(inputs["targets"].shape[1])
    binary = Binary([])
    binary.add("truth", truth)
    binary.add("recovered", recovered)
    binary.add("labels", inputs["labels"].reshape(truth.shape).astype(np.uint16))
    for name, array in geometry or []:
        binary.add(name, array)
    error_names: dict[str, str | None] = {}
    for mid in case.methods:
        if mid not in rows_by_method or methods_mod.get(mid).needs_source:  # the error of a row that needs its model is U7b2's stream
            error_names[mid] = None
            continue
        mdesc = Description.from_bytes((tree.descriptions_dir(case.id, mid, tag) / f"{sample_id}.tsd").read_bytes())
        mcodec, _ = methods_mod.get(mid).build(bound)
        dec = np.asarray(mcodec.decode(mdesc, domain), dtype=np.float64)
        err = np.abs(dec - truth.astype(np.float64)) / bound.eps
        binary.add(f"error.{mid}", np.rint(np.clip(err, 0.0, 1.0) * 255.0).astype(np.uint8), scale=1.0 / 255.0, origin=0.0)
        error_names[mid] = f"error.{mid}"
    box = inputs["box"]
    scale_box = _box_scale(box)
    binary.add("v0", inputs["v0"].reshape(truth.shape))
    binary.add("box", np.rint(box / scale_box).astype(np.uint8).reshape(truth.shape), scale=scale_box, origin=0.0)
    w_all = np.asarray(inputs["weights"], dtype=np.float64)
    if np.all(w_all == w_all[0]):  # one weight everywhere: a stored ones mask and its scale
        binary.add("weights", np.ones(truth.shape, dtype=np.uint8), scale=float(w_all[0]), origin=0.0)
    else:  # a sphere grid or a mesh: the weight of every value
        binary.add("weights", w_all.reshape(truth.shape))
    binary.add("targets", inputs["targets"])
    binary.add("expected_v", inputs["expected_v"].reshape(truth.shape))
    binary.add("expected_lambda", inputs["expected_lambda"])
    bin_path = out_dir / "bundle.bin"
    meta = binary.write(bin_path)
    binary_doc = {"path": bin_path.relative_to(derived_root).as_posix(), **meta}
    arrays = binary.entries
    cert_row = rows_by_method[CERTIFIED]
    dom = domain.to_header()
    bundle = {
        "schema": "tesela.bundle/v1", "case_id": case.id, "sample_id": sample_id,
        "bound": {"tag": tag, "bound_rel": bound.rel, "eps": bound.eps, "eps_q": inputs["eps_q"], "tau": bound.tau,
                  "delta": inputs["delta"]},
        "domain": {"shape": None, **dom},
        "variable": {"name": case.variable, "unit": case.unit, "min": record.header["stats"]["min"],
                     "max": record.header["stats"]["max"]},
        "binary": binary_doc, "arrays": arrays,
        "tessellation": {"kind": "uniform", "n_leaves": n_regions, "leaves": "labels"},
        "prefixes": [],
        "methods": [{"method_id": mid, "payload_bits": rows_by_method[mid]["payload_bits"], "bpv": rows_by_method[mid]["bpv"],
                     "max_err_over_eps": rows_by_method[mid]["max_err_over_eps"], "error_array": error_names[mid]}
                    for mid in case.methods if mid in rows_by_method],
        "description": {"codec_id": CERTIFIED, "payload_bits": int(cert_desc.payload_bits),
                        "streams": [{"name": s["name"], "role": s["role"], "bits": 8 * int(s["bytes"])}
                                    for s in cert_desc.header["streams"]]},
    }
    contract.require(bundle, "case-bundle", f"{case.id} {tag}")
    bundle_bytes = formats.write_json(out_dir / "bundle.json", bundle)
    wanted = {"v0", "box", "weights", "labels", "targets", "expected_v", "expected_lambda"}
    recovery = {
        "schema": "tesela.recovery/v1", "case_id": case.id, "sample_id": sample_id,
        "bound": {"tag": tag, "eps": bound.eps, "eps_q": inputs["eps_q"], "delta": inputs["delta"], "tau": bound.tau},
        "n_values": int(domain.n_values), "n_regions": n_regions, "functionals": functionals,
        "solver": {"method": "closed-form", "tol": 1e-12, "max_iter": 1},
        "binary": binary_doc, "arrays": [a for a in arrays if a["name"] in wanted],
        "expected": {"max_err_over_eps": cert_row["max_err_over_eps"], "integral_err_over_tau": cert_row["integral_err_over_tau"],
                     "iterations": int(inputs["iterations"])},
        "tolerance": inputs["delta"],
    }
    contract.require(recovery, "recovery-fixture", f"{case.id} {tag}")
    recovery_bytes = formats.write_json(out_dir / "recovery.json", recovery)

    labels = inputs["labels"].astype(np.int64)
    w, k = inputs["weights"], functionals

    def project() -> None:
        certify.project(inputs["v0"], w, labels, n_regions, inputs["targets"], box, k)

    run_ms.append(gate.measure_ms(project, repeats=5))
    base = f"{case.id}/{tag}"
    return {
        "bound": tag,
        "artifacts": [
            {"path": f"{base}/bundle.json", "bytes": bundle_bytes, "format": "json", "schema": "tesela.bundle/v1", "bound": tag,
             "lane": "precompute", "gate": gate.classify_bundle(bytes_=bundle_bytes)},
            {"path": binary_doc["path"], "bytes": meta["bytes"], "format": "binary", "schema": "binary", "bound": tag,
             "lane": "precompute", "gate": gate.classify_binary(bytes_=meta["bytes"])},
            {"path": f"{base}/recovery.json", "bytes": recovery_bytes, "format": "json", "schema": "tesela.recovery/v1",
             "bound": tag, "lane": (g := gate.classify_recovery(binary_bytes=meta["bytes"], run_ms=run_ms[-1]))["lane"], "gate": g},
        ],
    }


def headline_metrics(case: Case, cells: list[dict], comparisons: list[dict]) -> dict[str, float]:
    out: dict[str, float] = {}
    tag = case.default_bound
    for c in cells:
        if c["bound"] == tag and c["status"] == "measured":
            key = c["method_id"].replace("-", "_")
            out[f"{key}_bpv"] = c["bpv"]["median"]
            out[f"{key}_max_err_over_eps"] = c["max_err_over_eps"]
            out[f"{key}_integral_err_over_tau"] = c["integral_err_over_tau"]
    for c in comparisons:
        if c["bound"] == tag and c["method_a"] == CERTIFIED:
            out[f"certified_rate_vs_{c['method_b'].replace('-', '_')}"] = c["median_ratio"]
    return out


def run(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, ev: evaluate.Evaluation, derived_root: str | Path,
        *, seed: int, models: dict[str, str], extra_metrics: dict[str, float] | None = None, log=None) -> dict:
    """Write the matrix, the bundles and recovery fixtures, the case manifest and the index under ``derived_root``;
    return the documents. The matrix and the index keep the other baked cases of the root."""
    derived = Path(derived_root)
    samples = sample_ids(split, source)
    n_eval = len(samples["evaluate"])
    cells, comparisons = case_cells(case, ev, n_eval)
    existing = None
    if (derived / "matrix.json").is_file():
        prior = formats.read_json(derived / "matrix.json")
        if not contract.validate(prior, "method-matrix"):
            existing = prior
    matrix = write_matrix(derived, case, cells, comparisons, n_eval, existing)
    expect_ranges = evaluate.check_expectations(case, ev.results)

    span = preprocess.value_range(stats)
    artifacts: list[dict] = []
    bounds_doc: list[dict] = []
    if case.publish == "fields":
        default_rows = ev.results.get(("lorenzo", case.default_bound)) or ev.results.get((CERTIFIED, case.default_bound)) or []
        if not default_rows or any(not ev.results.get((CERTIFIED, t)) for t, _ in case.bounds):
            raise evaluate.EvaluationError(f"{case.id}: the bundles need the certified recovery measured at every bound")
        sample_id = median_sample(default_rows)
        shown = next(s for s in samples["evaluate"] if s.sample_id == sample_id)
    else:  # metrics only: no field value leaves the data root; the manifest states the domain of the first held-out field
        sample_id = None
        shown = samples["evaluate"][0]
    raw = tree.raw_dir(source["dataset_id"]) / shown.file
    domain = case.domain_at(raw, shown.index)
    run_ms: list[float] = []
    geometry = geometry_arrays(case, raw, domain) if case.publish == "fields" else []
    record = preprocess.load_record(tree, case.id, sample_id) if sample_id else None
    for tag, rel in case.bounds:
        bound = bounds_mod.Bound.make(tag, rel, span=span, spacing=case.bound_spacing(domain))
        if case.publish == "fields":
            rows = {mid: next(r for r in ev.results[(mid, tag)] if r["sample_id"] == sample_id)
                    for mid in case.methods if ev.results.get((mid, tag))}
            made = build_bound_documents(case, tree, derived, bound, sample_id, domain, rows, record, run_ms, geometry)
            artifacts += made["artifacts"]
            if log:
                log(f"export {case.id} {tag}: bundle for {sample_id}")
        bounds_doc.append({"tag": tag, "bound_rel": rel, "eps": bound.eps, "tau": bound.tau})
    metrics = headline_metrics(case, cells, comparisons) | (extra_metrics or {})
    man = manifest.build_case_manifest(
        case=case, source=source, split=split, domain_header=domain.to_header(),
        variable_range=[float(stats["min"]), float(stats["max"])], bounds=bounds_doc, seed=seed, artifacts=artifacts,
        metrics=metrics, models=models, expect=expect_ranges)
    contract.require(man, "case-manifest", case.id)
    man_rel = f"manifests/{case.id}.json"
    formats.write_json(derived / man_rel, man)
    entries = [e for e in (formats.read_json(derived / manifest.INDEX_REL)["cases"] if (derived / manifest.INDEX_REL).is_file() else [])
               if e["case_id"] != case.id]
    entries.append(manifest.index_entry(man, man_rel))
    default = formats.read_json(derived / manifest.INDEX_REL)["default_case"] if (derived / manifest.INDEX_REL).is_file() else case.id
    if default not in {e["case_id"] for e in entries}:
        default = case.id
    index = manifest.build_index(entries, default, ["matrix.json"])
    contract.require(index, "case-index", "index")
    formats.write_json(derived / manifest.INDEX_REL, index)
    return {"matrix": matrix, "manifest": man, "index": index, "sample_id": sample_id}
