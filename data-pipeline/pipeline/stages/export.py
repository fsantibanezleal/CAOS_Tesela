"""The export stage (boundaries method-matrix, case-bundle, recovery-fixture, case-manifest, case-index): the measured
records become the documents the site reads.

* The method matrix: one cell per (case, method, bound) with medians and 95% bootstrap intervals over the held-out
  fields (2000 resamples of the independent runs, seed 0, ``stats``), the paired comparisons (median ratio of bits over
  the fields and a two-sided Wilcoxon signed-rank p-value on one pair per run), the number of runs behind every cell,
  comparison and ablation row, the ablation tables and the declared criteria, each with its measured value. The criteria are
  computed from the cells and the comparisons alone; a criterion whose inputs are absent is not met and says what is
  missing, and a decoder platform that was not measured is never met.
* A case bundle and a recovery fixture per bound, for the one field whose Lorenzo rate is the median at the case's
  default bound: the truth, the certified decode, the regions, the error of every method, the prefix decodes, the
  tessellation and its pruning record, the radial spectra, the class of every value where the main description's residual
  has more than one table and the inputs of the recovery, in one binary file of 8-byte aligned arrays.
* The case manifest and the index.

The bundle of a case that publishes fields carries the geometry of its domain as named arrays (case-bundle 1.1.0): grid
``axis.<d>``, latitude-longitude ``lat`` and ``lon``, mesh ``points`` and ``cells``, point cloud ``points``. A case that publishes
metrics only writes no bundle, no binary and no recovery fixture: its manifest lists no artifact.
"""
from __future__ import annotations

import hashlib
import math
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from teselado import __version__ as TESELADO_VERSION
from teselado import certify
from teselado.description import Description
from teselado.domain import Domain
from teselado.offsets import offset_of, region_errors

from .. import __version__, registry
from .. import bounds as bounds_mod
from .. import methods as methods_mod
from ..cases.base import Case
from ..core import gate, manifest
from ..io import contract, formats
from ..roots import Tesela
from ..stats import BOOTSTRAP_SEED, N_RESAMPLES, ONE_FIELD, ONE_RUN, bootstrap_ci, compare, n_runs, num, say, sig3, text  # noqa: F401 (re-exported)
from ..stats import ci as _ci
from . import evaluate, preprocess
from .evaluate import radial_spectrum
from .split import sample_ids
from .tree_guard import base_params_of, header_tree

MATRIX_SCHEMA = "tesela.matrix/v1"
ALIGN = 8
CERTIFIED = "certified"
CLASSES = "lorenzo-classes"
CERTIFIED_CLASSES = "certified-classes"
SPERR_RECOVERY = "certified-sperr"
RESIDUAL_ABLATIONS = ("lorenzo", CLASSES, methods_mod.SET_FIELD, "set-field-classes", "tessellation-plain-residual", "tessellation")
CASES_OF_THE_PRODUCT = 10      # every case of the product: the certified classes are held to eight of them
CLASSES_RATE = 0.90            # the Lorenzo predictor with classes over without, at most this ...
CLASSES_CASES = 3              # ... on at least this many of the counted cases, at every bound
CERTIFIED_CASES = 8
OFFSETS_FOR_RATE = "lorenzo-offsets"
INTEGRALS_PRICE = 1.10         # the certified recovery over the same offsets chosen for rate alone, at most this on the counted cases ...
PRICE_BOUNDS = ("e1e-3", "e1e-4")   # ... at these bounds; the ratio at the others is stated with no limit
PROJECTION_CASES = 9           # the offsets code less than the projection on at least this many cases, at every bound
GAIN_SHARE = 0.5               # the share of the tessellation's gain that the coding of the residual gives, at least this ...
GAIN_CASES = 4                 # ... on at least this many of the counted cases ...
GAIN_BOUNDS = ("e1e-3", "e1e-4")    # ... at these bounds, where the residual holds most of the bits
SYMBOLS_SHARE = 0.5            # fewer than this share of the tessellation's descriptions keep a learned symbol
EMPTY_STREAM_BITS = 8          # a stream of no symbols is the one byte of its count (teselado.entropy.encode_ints)
PROJECTION = "certified-projection"
PROJECTION_ABLATIONS = ("certified-beta-fixed", "certified-anchor-none", "certified-anchor-means", "certified-offsets-none")
SET_FIELD = methods_mod.SET_FIELD
PLATFORMS = ("cpu", "cuda", "browser")
PLATFORM_NAMES = {"cpu": "CPU", "cuda": "CUDA", "browser": "browser"}
PLATFORM_NAMES_ES = {**PLATFORM_NAMES, "browser": "navegador"}
OVERHEAD_LIMIT = 1.05          # the certified rate may exceed Lorenzo's by at most 5%
TIGHTENED_LIMIT = 0.70         # and must be at least 30% below the tightened pointwise bound's
COUNTED = ("trl2d", "darcy", "swe", "diffreact", "cavity", "airfrans")  # the cases the tessellation criteria count; era5 is reported
TESSELLATION_RATE = 0.90       # tessellation bits over set-field bits at most this, at every bound ...
TESSELLATION_P = 0.01          # ... with a paired Wilcoxon p below this ...
TESSELLATION_CASES = 4         # ... on at least this many of the counted cases
TIGHTNESS_LIMIT = 1.25         # median certified bound over measured error of the leaves
BUNDLE_BYTES_LIMIT = 25_000_000    # one bound's bundle (json and binary); scripts/check_artifacts.py holds the same figure
DERIVED_BYTES_LIMIT = 120_000_000  # everything under data/derived


def pairs_of_comparison() -> list[tuple[str, str]]:
    """The (a, b) pairs compared per case and bound: the certified recovery against its competitors, the tessellation against the
    selected set-field and every variant against it, the full codec against its parts, each recovery against its own base,
    each ablation against the row it ablates, and against the Lorenzo predictor every row that says where a gain comes from (the
    coding of the residual, the tree or the learned symbols)."""
    out = [(CERTIFIED, other) for other in ("lsq-projection", "tightened-bound", "lorenzo", PROJECTION, "running-budget", "restore",
                                            "lorenzo-offsets")]
    out += [(PROJECTION, "lorenzo")]
    out += [("tessellation", SET_FIELD)]
    out += [(m, SET_FIELD) for m in methods_mod.ABLATIONS if m.startswith("set-field-")]
    out += [("tesela", "tessellation"), ("tesela", CERTIFIED), ("tesela", "sz3"), ("certified-sz3", "sz3"),
            ("certified-set-field", SET_FIELD)]
    out += [(m, "tessellation") for m in ("tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds",
                                           "tessellation-no-guard")]
    out += [(m, PROJECTION) for m in PROJECTION_ABLATIONS]
    out += [("certified-smallest-error", CERTIFIED)]
    out += [(CLASSES, "lorenzo"), (CLASSES, "sz3")]
    out += [(CERTIFIED_CLASSES, other) for other in ("lorenzo", CLASSES, CERTIFIED, "lsq-projection", "tightened-bound",
                                                     "running-budget", "restore")]
    out += [(SPERR_RECOVERY, "sperr"), (SPERR_RECOVERY, "lorenzo"), (SPERR_RECOVERY, CERTIFIED_CLASSES)]
    out += [("tessellation", CLASSES), ("tesela", CERTIFIED_CLASSES), ("tessellation", "set-field-classes")]
    out += [(m, "tessellation") for m in ("tessellation-plain-residual", "tessellation-no-symbols")]
    out += [(m, "lorenzo") for m in ("tessellation", "tessellation-plain-residual", "tessellation-no-symbols", SET_FIELD,
                                     "set-field-classes")]
    return out


def build_comparisons(case_id: str, tag: str, results: dict[str, list[dict]]) -> list[dict]:
    """The comparisons of one case at one bound from the records of its rows (``method id -> records``); a pair with a row absent
    or sharing no field is not compared."""
    out = []
    for a, b in pairs_of_comparison():
        if results.get(a) and results.get(b):
            cmp = compare(case_id, tag, a, results[a], b, results[b])
            if cmp is not None:
                bits = {r["sample_id"]: r["payload_bits"] for r in results[b]}
                cmp["max_ratio"] = max(r["payload_bits"] / bits[r["sample_id"]] for r in results[a] if r["sample_id"] in bits)
                out.append(cmp)
    return out


def _worst(values: list[float | None]) -> float | None:
    """The largest value; null when any is null (a platform not run on every field is not measured)."""
    return None if any(v is None for v in values) else max(values)


def _prefix_levels(rows: list[dict]) -> list[dict]:
    """Per prefix level over the fields that have it (a missing level is never interpolated): the median bits, the largest error, the
    largest certified bound, the violations summed and the median tightness."""
    levels = sorted({p["level"] for r in rows for p in r.get("prefixes") or []})
    out = []
    for lv in levels:
        ps = [p for r in rows for p in r.get("prefixes") or [] if p["level"] == lv]
        bound = [p["bound_over_eps"] for p in ps if p["bound_over_eps"] is not None]
        viol = [p["violations"] for p in ps if p["violations"] is not None]
        tight = [p["tightness"] for p in ps if p["tightness"] is not None]
        out.append({"level": lv, "bits": float(np.median([p["bits"] for p in ps])),
                    "max_err_over_eps": max(p["max_err_over_eps"] for p in ps),
                    "bound_over_eps": max(bound) if bound else None, "violations": sum(viol) if viol else None,
                    "tightness": float(np.median(tight)) if tight else None})
    return out


def _learned_stats(rows: list[dict]) -> dict | None:
    stats = [r["learned_stats"] for r in rows if r.get("learned_stats")]
    if not stats:
        return None
    runs = [r["run"] for r in rows if r.get("learned_stats")]
    return {"codebook_size": stats[0]["codebook_size"],
            "codebook_usage": _ci([s["n_used"] / s["codebook_size"] for s in stats], runs),
            "perplexity": _ci([s["perplexity"] for s in stats], runs)}


def _conservation(rows: list[dict]) -> dict | None:
    """What conservation costs over the fields of a cell: the offset count's range, the median share of the payload the offsets
    stream takes, the median distinct offsets and conserving share; the offset figures are null for the projection, the whole
    block for a row that is not a certified recovery."""
    have = [(r, r["conservation"]) for r in rows if r.get("conservation")]
    if not have:
        return None
    if have[0][1]["mechanism"] != "offset":
        return {"mechanism": "projection", "offset_count": None, "offset_share": None, "distinct_offsets": None,
                "conserving_share": None}
    ks = [c["offset_count"] for _, c in have]
    return {"mechanism": "offset", "offset_count": {"min": min(ks), "max": max(ks)},
            "offset_share": float(np.median([c["offset_bits"] / r["payload_bits"] for r, c in have])),
            "distinct_offsets": float(np.median([c["distinct_offsets"] for _, c in have])),
            "conserving_share": float(np.median([c["conserving_share"] for _, c in have]))}


def _residual_classes(rows: list[dict]) -> dict | None:
    """How the residual of the fields of a cell was coded: the share of fields with more than one class and of fields coded by
    differences, the range of the class counts, the median leaves and the median share of the payload the map takes;
    None for a row that never asks for the adaptive coding."""
    blocks = [r["residual_classes"] for r in rows if r.get("residual_classes")]
    if not blocks:
        return None
    counts = [b["n_classes"] for b in blocks]
    return {"share_with_classes": sum(c > 1 for c in counts) / len(blocks),
            "differences_share": sum(b["differences"] for b in blocks) / len(blocks),
            "n_classes": {"min": min(counts), "max": max(counts)},
            "n_leaves": float(np.median([b["n_leaves"] for b in blocks])),
            "map_share": float(np.median([b["map_bits"] / r["payload_bits"]
                                          for r, b in ((r, r["residual_classes"]) for r in rows if r.get("residual_classes"))]))}


def _symbols_share(rows: list[dict]) -> float | None:
    """The share of the fields whose description holds at least one learned symbol of the tessellation, alone or as the base of a
    recovery; None for a row without a tree (every patch of a fixed tokenizer has its symbols)."""
    have = []
    for r in rows:
        streams = {k.removeprefix("base."): v for k, v in r["stream_bits"].items()}
        if "tree" in streams:
            have.append(any(k.startswith("symbols.") and v > EMPTY_STREAM_BITS for k, v in streams.items()))
    return sum(have) / len(have) if have else None


def _cuda_difference(rows: list[dict]) -> float | None:
    """The largest difference between the CUDA and the CPU value of max error over eps over the fields; None unless every field
    was decoded on CUDA."""
    if any(r["decoders"].get("cuda") is None for r in rows):
        return None
    return max(abs(r["decoders"]["cuda"] - r["decoders"]["cpu"]) for r in rows)


def build_cell(case_id: str, method_id: str, tag: str, rows: list[dict], n_expected: int, failure: dict | None) -> dict:
    base = {"case_id": case_id, "method_id": method_id, "bound": tag, "n": len(rows), "n_runs": n_runs(rows)}
    empty = _empty_cell_fields()
    if failure is not None:
        reason = text(f"{failure['count']} of {n_expected} fields failed to encode; the first: {failure['reason']}",
                      f"{failure['count']} de {n_expected} campos fallaron al codificar; el primero: {failure['reason']}")
        return {**base, "status": "failed", "reason": reason, **empty}
    if len(rows) != n_expected:
        reason = text(f"{len(rows)} of {n_expected} fields have a result record.",
                      f"{len(rows)} de {n_expected} campos tienen un registro de resultado.")
        return {**base, "status": "failed", "reason": reason, **empty}
    psnr = [r["psnr"] for r in rows]
    runs = [r["run"] for r in rows]
    if len(rows) == 1:
        interval_reason = dict(ONE_FIELD)
    else:
        interval_reason = dict(ONE_RUN) if base["n_runs"] == 1 else None
    kept = [r["spectrum_kept"] for r in rows if "spectrum_kept" in r]
    cell = {
        **base, "status": "measured", "reason": None,
        "bpv": _ci([r["bpv"] for r in rows], runs),
        "max_err_over_eps": max(r["max_err_over_eps"] for r in rows),
        "rel_l2": _ci([r["rel_l2"] for r in rows], runs),
        "rel_l2_weighted": _ci([r["rel_l2_weighted"] for r in rows], runs),
        "spectrum_kept": None if any(k is None for k in kept) else _ci(kept, runs),
        "psnr": None if any(p is None for p in psnr) else _ci(psnr, runs),
        "integral_err_over_tau": max(r["integral_err_over_tau"] for r in rows),
        "bound_violations": sum(1 for r in rows if r["max_err_over_eps"] > 1.0),
        "encode_ms": _ci([r["encode_ms"] for r in rows], runs, digits3=True),
        "decode_ms": _ci([r["decode_ms"] for r in rows], runs, digits3=True),
        "model": rows[0].get("model"),
        "units_violations": {"out_of_range": sum(1 for r in rows if r.get("units", {}).get("out_of_range")),
                             "constant": sum(1 for r in rows if r.get("units", {}).get("constant"))},
        # the worst of each decoder; a platform not run on every field is null (not measured), never met
        "decoders": {p: _worst([r["decoders"].get(p) for r in rows]) for p in PLATFORMS},
        "decoders_integral": {p: _worst([(r.get("decoders_integral") or {"cpu": r["integral_err_over_tau"]}).get(p) for r in rows])
                              for p in PLATFORMS},
        "prefixes": _prefix_levels(rows),
        "learned_stats": _learned_stats(rows),
        "conservation": _conservation(rows),
        "interval_reason": interval_reason,
    }
    headers = [r["header_bytes"] for r in rows if "header_bytes" in r]
    if headers:
        cell["header_bytes"] = float(np.median(headers))
    classes = _residual_classes(rows)
    if classes is not None:
        cell["residual_classes"] = classes
    symbols = _symbols_share(rows)
    if symbols is not None:
        cell["symbols_share"] = symbols
    if methods_mod.METHODS[method_id].learned:
        cell["cuda_difference"] = _cuda_difference(rows)
    return cell


def _empty_cell_fields() -> dict:
    return {"bpv": None, "max_err_over_eps": None, "rel_l2": None, "rel_l2_weighted": None, "spectrum_kept": None, "psnr": None, "integral_err_over_tau": None,
            "bound_violations": None, "encode_ms": None, "decode_ms": None, "model": None,
            "units_violations": {"out_of_range": 0, "constant": 0}, "decoders": dict.fromkeys(PLATFORMS),
            "decoders_integral": dict.fromkeys(PLATFORMS), "prefixes": [], "learned_stats": None, "conservation": None, "interval_reason": None}


def _unmeasured_cell(case_id: str, method_id: str, tag: str, status: str, reason: dict) -> dict:
    return {"case_id": case_id, "method_id": method_id, "bound": tag, "status": status, "reason": reason, "n": 0, "n_runs": 0,
            **_empty_cell_fields()}


def not_applicable_cell(case_id: str, method_id: str, tag: str, reason: dict) -> dict:
    return _unmeasured_cell(case_id, method_id, tag, "not-applicable", reason)


def not_measured_cell(case_id: str, method_id: str, tag: str, reason: dict) -> dict:
    """A learned row whose released checkpoint is absent or stale, or a tunable row without validated parameters: the reason is the
    loader's sentence, and no other model fills the cell."""
    return _unmeasured_cell(case_id, method_id, tag, "not-measured", reason)


def median_sample(rows: list[dict]) -> str:
    """The sample whose rate is the (lower) median, ties broken by sample id."""
    ordered = sorted(rows, key=lambda r: (r["bpv"], r["sample_id"]))
    return ordered[(len(ordered) - 1) // 2]["sample_id"]


# ---- the criteria -----------------------------------------------------------------------------------------------------------

def _cells_of(cells: list[dict], method_id: str) -> tuple[list[dict], dict[str, int]]:
    """The measured cells of a row and the counts of its cells that are not (failed, not measured); not-applicable cells are the
    row's own domain limits and are left out."""
    mine = [c for c in cells if c["method_id"] == method_id]
    measured = [c for c in mine if c["status"] == "measured"]
    return measured, {"failed": sum(c["status"] == "failed" for c in mine), "not measured": sum(c["status"] == "not-measured" for c in mine)}


GAP_WORDS = {"failed": {"en": ("failed", "failed"), "es": ("fallida", "fallidas")},
             "not measured": {"en": ("not measured", "not measured"), "es": ("sin medir", "sin medir")}}


def _gaps(gaps: dict[str, int], lang: str = "en") -> str:
    """The counts of the cells that are not measured, by kind, in the language of the sentence they close."""
    return ", ".join(f"{n} {GAP_WORDS[k][lang][n != 1]}" for k, n in gaps.items() if n)


def _absent(cid: str, method_id: str, statement: dict, what: str) -> dict:
    return {"id": cid, "method_id": method_id, "statement": statement,
            "measured": say(f"No measured cell of {method_id}: the row is absent from the matrix, so {what} is not checked.",
                            f"Ninguna celda medida de {method_id}: la fila falta en la matriz, así que {what} no se comprueba."),
            "met": False}


def _platforms(measured: list[dict], key: str) -> dict[str, tuple[float | None, int]]:
    """Per decoder platform the worst value over the cells and the number of cells where it was not measured. A cell without the
    integral per platform (an older cell) has its CPU value in ``integral_err_over_tau``."""
    out = {}
    for p in PLATFORMS:
        vals = []
        for c in measured:
            if key == "decoders_integral":
                vals.append((c.get(key) or {"cpu": c["integral_err_over_tau"]}).get(p))
            else:
                vals.append((c.get(key) or {}).get(p))
        have = [v for v in vals if v is not None]
        out[p] = (max(have) if have else None, len(vals) - len(have))
    return out


def _platform_sentence(plat: dict[str, tuple[float | None, int]], n_cells: int, unit: str, only: tuple[str, ...] = PLATFORMS) -> dict:
    en, es = [], []
    for p in only:
        worst, missing = plat[p]
        name, name_es = PLATFORM_NAMES[p], PLATFORM_NAMES_ES[p]
        if worst is None:
            en.append(f"{name} not measured on {missing} of {n_cells} cells")
            es.append(f"{name_es} sin medir en {missing} de {n_cells} celdas")
        else:
            s = say("{name} {w} {unit}", "{name_es} {w} {unit}", name=name, name_es=name_es, w=float(worst), unit=unit)
            miss_en = f" (not measured on {missing} of {n_cells} cells)" if missing else ""
            miss_es = f" (sin medir en {missing} de {n_cells} celdas)" if missing else ""
            en.append(s["en"] + miss_en)
            es.append(s["es"] + miss_es)
    return {"en": "; ".join(en), "es": "; ".join(es)}


def _certified_guarantee(cells: list[dict], cid: str, method_id: str, platform: str | None, statement: dict) -> dict:
    """bound on one decoder platform (``platform``), or the integrals on every platform (None)."""
    measured, gaps = _cells_of(cells, method_id)
    if not measured:
        return _absent(cid, method_id, statement, "the guarantee")
    if platform is not None:
        plat = _platforms(measured, "decoders")
        worst, missing = plat[platform]
        sent = _platform_sentence(plat, len(measured), "eps", (platform,))
        met = worst is not None and missing == 0 and worst <= 1.0 and not any(gaps.values())
    else:
        plat = _platforms(measured, "decoders_integral")
        sent = _platform_sentence(plat, len(measured), "tau")
        met = all(plat[p][0] is not None and plat[p][1] == 0 and plat[p][0] <= 1.0 for p in PLATFORMS) and not any(gaps.values())
    if any(gaps.values()):
        sent = {"en": f"{sent['en']}; cells {_gaps(gaps)}", "es": f"{sent['es']}; celdas {_gaps(gaps, 'es')}"}
    return {"id": cid, "method_id": method_id, "statement": statement, "measured": sent, "met": met}


def _ratios(comparisons: list[dict], a: str, b: str) -> list[float]:
    return [c["median_ratio"] for c in comparisons if c["method_a"] == a and c["method_b"] == b]


def _recovery_over_base(cells: list[dict], comparisons: list[dict], method_id: str, base: str, cid: str, label: str,
                        label_es: str, statement: dict, *, every_platform: bool) -> dict:
    """A certified recovery on another base: the bound and the integrals on every platform measured (every platform, for the full
    codec), and the median rate over its base reported, with no limit."""
    measured, gaps = _cells_of(cells, method_id)
    if not measured:
        return _absent(cid, method_id, statement, "the recovery")
    bound = _platforms(measured, "decoders")
    integral = _platforms(measured, "decoders_integral")
    ok = bound["cpu"][0] is not None and not any(gaps.values())
    for p in PLATFORMS:
        for plat in (bound, integral):
            worst, missing = plat[p]
            if worst is not None and worst > 1.0:
                ok = False
            if every_platform and (worst is None or missing):
                ok = False
    ratios = _ratios(comparisons, method_id, base)
    over = float(np.median(ratios)) if ratios else math.nan
    n = len(measured)
    b = _platform_sentence(bound, n, "eps")
    i = _platform_sentence(integral, n, "tau")
    r = say("median rate {r} times {label} over {k} comparisons", "razón mediana de tasa sobre {label_es}: {r}, en {k} comparaciones",
            r=over, label=label, label_es=label_es, k=len(ratios)) if ratios else \
        say("no rate comparison with {label}", "sin comparación de tasa con {label_es}", label=label, label_es=label_es)
    sentence = {"en": f"Bound: {b['en']}. Integrals: {i['en']}. {r['en'][0].upper() + r['en'][1:]}.",
                "es": f"Cota: {b['es']}. Integrales: {i['es']}. {r['es'][0].upper() + r['es'][1:]}."}
    if any(gaps.values()):
        sentence = {"en": f"{sentence['en']} Cells {_gaps(gaps)}.", "es": f"{sentence['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": cid, "method_id": method_id, "statement": statement, "measured": sentence, "met": ok}


def _rate_limit(cells: list[dict], comparisons: list[dict], cid: str, other: str, limit: float, statement: dict, label: str,
                label_es: str) -> dict:
    """The declared limit on the median rate ratio of the certified recovery, held on every (case, bound) comparison and not on
    their median. A failed or not-measured cell of either row is a comparison that was not made, so the criterion is not met."""
    mine = [c for c in comparisons if c["method_a"] == CERTIFIED and c["method_b"] == other]
    if not mine:
        return {"id": cid, "method_id": CERTIFIED, "statement": statement, "met": False,
                "measured": say("No comparison of the certified recovery with {label}: a row is absent.",
                                "Sin comparación de la recuperación certificada con {label_es}: falta una fila.",
                                label=label, label_es=label_es)}
    within = sum(c["median_ratio"] <= limit for c in mine)
    worst = max(mine, key=lambda c: (c["median_ratio"], c["case_id"], c["bound"]))
    rate = {c["method_id"]: c["bpv"]["median"] for c in cells
            if c["case_id"] == worst["case_id"] and c["bound"] == worst["bound"] and c["status"] == "measured"}
    sentence = say("{k} of {n} comparisons within the rate ratio (limit {lim}); median ratio {r}; worst {case} at {tag}: ratio {w}",
                   "{k} de {n} comparaciones dentro de la razón (límite {lim}); razón mediana {r}; la peor, {case} en {tag}: razón {w}",
                   k=str(within), n=str(len(mine)), lim=limit, r=float(np.median([c["median_ratio"] for c in mine])),
                   case=worst["case_id"], tag=worst["bound"], w=float(worst["median_ratio"]))
    if CERTIFIED in rate and other in rate:
        diff = say(", {d} bits per value", ", {d} bits por valor", d=float(sig3(rate[CERTIFIED] - rate[other])))
        sentence = {k: sentence[k] + diff[k] for k in sentence}
    gaps = {}
    for mid in (CERTIFIED, other):
        for kind, n in _cells_of(cells, mid)[1].items():
            gaps[kind] = gaps.get(kind, 0) + n
    tail = {"en": f"; cells {_gaps(gaps)}", "es": f"; celdas {_gaps(gaps, 'es')}"} if any(gaps.values()) else {"en": "", "es": ""}
    return {"id": cid, "method_id": CERTIFIED, "statement": statement,
            "measured": {"en": f"{sentence['en']}{tail['en']}.", "es": f"{sentence['es']}{tail['es']}."},
            "met": within == len(mine) and not any(gaps.values())}


def _tessellation_rate(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    statement = say("The tessellation codes at most {r} of the set-field tokenizer's bits and the paired Wilcoxon p is below {p}, "
                    "on at least {k} of the six counted cases at every bound.",
                    "La teselación codifica a lo más {r} de los bits del tokenizador de campos por conjuntos y el p de Wilcoxon "
                    "pareado es menor que {p}, en al menos {k} de los seis casos contados en cada cota.",
                    r=TESSELLATION_RATE, p=TESSELLATION_P, k=str(TESSELLATION_CASES))
    mine = [c for c in comparisons if c["method_a"] == "tessellation" and c["method_b"] == SET_FIELD]
    if not mine:
        return {"id": "tessellation-rate", "method_id": "tessellation", "statement": statement, "met": False,
                "measured": say("No comparison of the tessellation with the set-field tokenizer: one of the rows is absent, so the rate is not checked.",
                                "Sin comparación de la teselación con el tokenizador de campos por conjuntos: falta una de las filas, así que la tasa no se comprueba.")}
    gaps = _gaps_of(cells, ("tessellation", SET_FIELD), bounds)
    en_parts, es_parts, ok = [], [], not any(gaps.values())
    for tag in bounds:
        at = {c["case_id"]: c for c in mine if c["bound"] == tag}
        meets = 0
        en_c, es_c = [], []
        for case in COUNTED + tuple(sorted(set(at) - set(COUNTED))):
            c = at.get(case)
            tail_en, tail_es = ("", "") if case in COUNTED else (" (not counted)", " (no contado)")
            if c is None:
                en_c.append(f"{case}{tail_en} not compared")
                es_c.append(f"{case}{tail_es} sin comparar")
                continue
            p = c["wilcoxon_p"]
            meets += int(case in COUNTED and c["median_ratio"] <= TESSELLATION_RATE and p is not None and p < TESSELLATION_P)
            ps = say("p {p}", "p {p}", p=float(p)) if p is not None else {"en": "p undefined", "es": "p indefinido"}
            en_c.append(f"{case}{tail_en} {num(c['median_ratio'])} {ps['en']}")
            es_c.append(f"{case}{tail_es} {num(c['median_ratio'], True)} {ps['es']}")
        ok = ok and meets >= TESSELLATION_CASES and set(COUNTED) <= set(at)
        en_parts.append(f"{tag}: {meets} of 6 ({', '.join(en_c)})")
        es_parts.append(f"{tag}: {meets} de 6 ({', '.join(es_c)})")
    tail = _cells_tail(gaps)
    measured = {"en": "; ".join(en_parts) + tail[0], "es": "; ".join(es_parts) + tail[1]}
    for other in ("set-field-classes", CLASSES):  # how much of the gain is the coding of the residual: stated, never judged
        ratios = sorted(((c["case_id"], c["median_ratio"]) for c in comparisons
                         if c["method_a"] == "tessellation" and c["method_b"] == other and c["bound"] == methods_mod.ABLATION_BOUND))
        if ratios:
            measured["en"] += (f". At {methods_mod.ABLATION_BOUND}, the tessellation over {other}: "
                               + ", ".join(f"{c} {num(r)}" for c, r in ratios))
            measured["es"] += (f". En {methods_mod.ABLATION_BOUND}, la teselación sobre {other}: "
                               + ", ".join(f"{c} {num(r, True)}" for c, r in ratios))
    return {"id": "tessellation-rate", "method_id": "tessellation", "statement": statement, "met": ok, "measured": measured}


def _classes_never_longer(cells: list[dict], comparisons: list[dict]) -> dict:
    statement = text("On every held-out field and bound, Lorenzo coded by regions codes at most the bits of the "
                     "Lorenzo predictor.",
                     "En cada campo reservado y cota, Lorenzo codificado por regiones codifica a lo más los bits "
                     "del predictor de Lorenzo.")
    mine = [c for c in comparisons if c["method_a"] == CLASSES and c["method_b"] == "lorenzo"]
    gaps = _gaps_of(cells, (CLASSES, "lorenzo"))
    if not mine:
        return {"id": "regional-classes-never-longer", "method_id": CLASSES, "statement": statement, "met": False,
                "measured": say("No comparison with the Lorenzo predictor: a row is absent.",
                                "Sin comparación con el predictor de Lorenzo: falta una fila.")}
    worst = max(mine, key=lambda c: (c["max_ratio"], c["case_id"], c["bound"]))
    longer = sum(c["max_ratio"] > 1.0 for c in mine)
    sent = say("{k} of {n} comparisons with a field that codes more bits; largest ratio of a field {w} ({case} at {tag}).",
               "{k} de {n} comparaciones con un campo que codifica más bits; mayor razón de un campo {w} ({case} en {tag}).",
               k=str(longer), n=str(len(mine)), w=float(worst["max_ratio"]), case=worst["case_id"], tag=worst["bound"])
    if any(gaps.values()):
        sent = {"en": f"{sent['en']} Cells {_gaps(gaps)}.", "es": f"{sent['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": "regional-classes-never-longer", "method_id": CLASSES, "statement": statement, "measured": sent,
            "met": longer == 0 and not any(gaps.values())}


def _gaps_of(cells: list[dict], ids: tuple[str, ...], tags: tuple[str, ...] | list[str] | None = None) -> dict[str, int]:
    """The failed and not-measured cells of the rows; with ``tags``, only those of the counted cases at those bounds, the scope of a
    criterion on the counted cases. A comparison may exist over the fields a failed cell did record, so the cells are read too."""
    scope = cells if tags is None else [c for c in cells if c["case_id"] in COUNTED and c["bound"] in tags]
    gaps = {"failed": 0, "not measured": 0}
    for mid in ids:
        for kind, n in _cells_of(scope, mid)[1].items():
            gaps[kind] += n
    return gaps


def _cells_tail(gaps: dict[str, int]) -> tuple[str, str]:
    return (f". Cells {_gaps(gaps)}", f". Celdas {_gaps(gaps, 'es')}") if any(gaps.values()) else ("", "")


def _classes_rate(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    statement = say("At every bound, the median ratio of Lorenzo coded by regions to the Lorenzo predictor is at "
                    "most {r} on at least {k} of the six counted cases.",
                    "En cada cota, la razón mediana de Lorenzo codificado por regiones sobre el predictor de Lorenzo "
                    "es a lo más {r} en al menos {k} de los seis casos contados.", r=CLASSES_RATE, k=str(CLASSES_CASES))
    mine = [c for c in comparisons if c["method_a"] == CLASSES and c["method_b"] == "lorenzo"]
    gaps = _gaps_of(cells, (CLASSES, "lorenzo"), bounds)
    if not mine:
        return {"id": "regional-classes-rate", "method_id": CLASSES, "statement": statement, "met": False,
                "measured": say("No comparison with the Lorenzo predictor: a row is absent.",
                                "Sin comparación con el predictor de Lorenzo: falta una fila.")}
    en_parts, es_parts, ok = [], [], not any(gaps.values())
    for tag in bounds:
        at = {c["case_id"]: c["median_ratio"] for c in mine if c["bound"] == tag}
        meets = sum(at.get(case, math.inf) <= CLASSES_RATE for case in COUNTED)
        ok = ok and meets >= CLASSES_CASES and set(COUNTED) <= set(at)
        names = COUNTED + tuple(sorted(set(at) - set(COUNTED)))
        def tail(case: str, es: bool) -> str:
            return "" if case in COUNTED else (" (no contado)" if es else " (not counted)")

        for es, parts, of in ((False, en_parts, "of"), (True, es_parts, "de")):
            listed = ", ".join(f"{case}{tail(case, es)} " + (num(at[case], es) if case in at else ("sin comparar" if es else "not compared"))
                               for case in names)
            parts.append(f"{tag}: {meets} {of} 6 ({listed})")
    tail = _cells_tail(gaps)
    return {"id": "regional-classes-rate", "method_id": CLASSES, "statement": statement, "met": ok,
            "measured": {"en": "; ".join(en_parts) + tail[0], "es": "; ".join(es_parts) + tail[1]}}


def _certified_classes_rate(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    statement = say("With both guarantees held on every platform measured, the median ratio of the certified recovery over Lorenzo coded "
                    "by regions to the Lorenzo predictor is at most 1 on at least {k} of the {n} cases at every bound.",
                    "Con las dos garantías cumplidas en cada plataforma medida, la razón mediana de la recuperación certificada sobre "
                    "Lorenzo codificado por regiones sobre el predictor de Lorenzo es a lo más 1 en al menos {k} de los {n} casos en cada cota.",
                    k=str(CERTIFIED_CASES), n=str(CASES_OF_THE_PRODUCT))
    measured, _ = _cells_of(cells, CERTIFIED_CLASSES)
    mine = [c for c in comparisons if c["method_a"] == CERTIFIED_CLASSES and c["method_b"] == "lorenzo"]
    if not measured or not mine:
        return _absent("certified-classes-below-lorenzo", CERTIFIED_CLASSES, statement, "the rate")
    gaps = _gaps_of(cells, (CERTIFIED_CLASSES, "lorenzo"))
    bound = _platforms(measured, "decoders")
    integral = _platforms(measured, "decoders_integral")
    ok = not any(gaps.values())
    for plat in (bound, integral):
        ok = ok and plat["cpu"][0] is not None and plat["cpu"][1] == 0
        ok = ok and all(plat[p][0] is None or plat[p][0] <= 1.0 for p in PLATFORMS)
    bpv = {(c["case_id"], c["bound"], c["method_id"]): c["bpv"]["median"] for c in cells if c["status"] == "measured"}
    en_parts, es_parts = [], []
    for tag in bounds:
        at = sorted((c["case_id"], c["median_ratio"]) for c in mine if c["bound"] == tag)
        within = sum(r <= 1.0 for _, r in at)
        ok = ok and within >= CERTIFIED_CASES
        above_en, above_es = [], []
        for case, r in at:
            if r <= 1.0:
                continue
            diff = float(sig3(bpv[(case, tag, CERTIFIED_CLASSES)] - bpv[(case, tag, "lorenzo")]))
            above_en.append(f"{case} {num(r)}, {num(diff)} bits per value")
            above_es.append(f"{case} {num(r, True)}, {num(diff, True)} bits por valor")
        en_parts.append(f"{tag}: {within} of {len(at)} cases at most 1" + (f" (above: {'; '.join(above_en)})" if above_en else ""))
        es_parts.append(f"{tag}: {within} de {len(at)} casos a lo más 1" + (f" (sobre 1: {'; '.join(above_es)})" if above_es else ""))
    n = len(measured)
    b, i = _platform_sentence(bound, n, "eps"), _platform_sentence(integral, n, "tau")
    sent = {"en": f"{'; '.join(en_parts)}. Bound: {b['en']}. Integrals: {i['en']}.",
            "es": f"{'; '.join(es_parts)}. Cota: {b['es']}. Integrales: {i['es']}."}
    if any(gaps.values()):
        sent = {"en": f"{sent['en']} Cells {_gaps(gaps)}.", "es": f"{sent['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": "certified-classes-below-lorenzo", "method_id": CERTIFIED_CLASSES, "statement": statement, "measured": sent,
            "met": ok}


def _listed(at: dict[str, float], cases: tuple[str, ...], es: bool) -> str:
    """``case ratio`` for every case, a case without a comparison named as such."""
    return ", ".join(f"{case} {num(at[case], es)}" if case in at else f"{case} {'sin comparar' if es else 'not compared'}" for case in cases)


def _integrals_price(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    cid = "certified-price-of-integrals"
    statement = say("On each of the six counted cases, the median ratio of the certified recovery to the same offsets chosen for rate "
                    "alone, with no integral held, is at most {r} at {tags}.",
                    "En cada uno de los seis casos contados, la razón mediana de la recuperación certificada sobre los mismos "
                    "desplazamientos elegidos solo por tasa, sin mantener integrales, es a lo más {r} en {tags}.",
                    r=INTEGRALS_PRICE, tags=", ".join(PRICE_BOUNDS))
    mine = [c for c in comparisons if c["method_a"] == CERTIFIED and c["method_b"] == OFFSETS_FOR_RATE]
    if not mine:
        return {"id": cid, "method_id": CERTIFIED, "statement": statement, "met": False,
                "measured": say("No comparison with the offsets chosen for rate alone: a row is absent.",
                                "Sin comparación con los desplazamientos elegidos solo por tasa: falta una fila.")}
    gaps = _gaps_of(cells, (CERTIFIED, OFFSETS_FOR_RATE), PRICE_BOUNDS)
    en_parts, es_parts, ok = [], [], not any(gaps.values()) and set(PRICE_BOUNDS) <= set(bounds)
    for tag in bounds:
        at = {c["case_id"]: c["median_ratio"] for c in mine if c["bound"] == tag}
        others = tuple(sorted(set(at) - set(COUNTED)))
        rest = (f"; not counted: {_listed(at, others, False)}", f"; no contados: {_listed(at, others, True)}") if others else ("", "")
        if tag in PRICE_BOUNDS:
            within = sum(at.get(case, math.inf) <= INTEGRALS_PRICE for case in COUNTED)
            ok = ok and within == len(COUNTED)
            en_parts.append(f"{tag}: {within} of {len(COUNTED)} ({_listed(at, COUNTED, False)}{rest[0]})")
            es_parts.append(f"{tag}: {within} de {len(COUNTED)} ({_listed(at, COUNTED, True)}{rest[1]})")
        else:
            en_parts.append(f"{tag} (no limit): {_listed(at, COUNTED, False)}{rest[0]}")
            es_parts.append(f"{tag} (sin límite): {_listed(at, COUNTED, True)}{rest[1]}")
    tail = _cells_tail(gaps)
    return {"id": cid, "method_id": CERTIFIED, "statement": statement, "met": ok,
            "measured": {"en": f"{'; '.join(en_parts)}{tail[0]}.", "es": f"{'; '.join(es_parts)}{tail[1]}."}}


def _offsets_below_projection(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    cid = "certified-offsets-below-projection"
    statement = say("At every bound, the certified recovery by offsets codes less than the recovery by projection over the same Lorenzo "
                    "predictor, in the median, on at least {k} of the {n} cases.",
                    "En cada cota, la recuperación certificada por desplazamientos codifica menos que la recuperación por proyección "
                    "sobre el mismo predictor de Lorenzo, en la mediana, en al menos {k} de los {n} casos.",
                    k=str(PROJECTION_CASES), n=str(CASES_OF_THE_PRODUCT))
    mine = [c for c in comparisons if c["method_a"] == CERTIFIED and c["method_b"] == PROJECTION]
    if not mine:
        return {"id": cid, "method_id": CERTIFIED, "statement": statement, "met": False,
                "measured": say("No comparison with the recovery by projection: a row is absent.",
                                "Sin comparación con la recuperación por proyección: falta una fila.")}
    gaps = _gaps_of(cells, (CERTIFIED, PROJECTION))
    en_parts, es_parts, ok = [], [], not any(gaps.values())
    for tag in bounds:
        at = {c["case_id"]: c["median_ratio"] for c in mine if c["bound"] == tag}
        below = sum(r < 1.0 for r in at.values())
        ok = ok and below >= PROJECTION_CASES
        rest = tuple(sorted(case for case, r in at.items() if r >= 1.0))
        above = [f" (not below: {_listed(at, rest, False)})", f" (no menos: {_listed(at, rest, True)})"] if rest else ["", ""]
        en_parts.append(f"{tag}: {below} of {len(at)} cases below 1{above[0]}")
        es_parts.append(f"{tag}: {below} de {len(at)} casos bajo 1{above[1]}")
    tail = _cells_tail(gaps)
    return {"id": cid, "method_id": CERTIFIED, "statement": statement, "met": ok,
            "measured": {"en": f"{'; '.join(en_parts)}{tail[0]}.", "es": f"{'; '.join(es_parts)}{tail[1]}."}}


def _residual_coding_share(cells: list[dict], comparisons: list[dict], bounds: list[str]) -> dict:
    cid = "residual-coding-share"
    statement = say("Of what the tessellation saves over the Lorenzo predictor, the coding of the residual by regions gives at least {g} with "
                    "no learned part, on at least {k} of the six counted cases at {tags}.",
                    "De lo que la teselación ahorra sobre el predictor de Lorenzo, la codificación del residuo por regiones da al menos {g} "
                    "sin ninguna parte aprendida, en al menos {k} de los seis casos contados en {tags}.",
                    g=GAIN_SHARE, k=str(GAIN_CASES), tags=", ".join(GAIN_BOUNDS))
    ratio = {(c["method_a"], c["case_id"], c["bound"]): c["median_ratio"] for c in comparisons if c["method_b"] == "lorenzo"}
    if not any(a == "tessellation" for a, _, _ in ratio) or not any(a == CLASSES for a, _, _ in ratio):
        return {"id": cid, "method_id": "tessellation", "statement": statement, "met": False,
                "measured": say("No comparison of the tessellation or of the coding by regions with the Lorenzo predictor: a row is absent.",
                                "Sin comparación de la teselación o de la codificación por regiones con el predictor de Lorenzo: falta una fila.")}
    gaps = _gaps_of(cells, ("tessellation", CLASSES, "lorenzo"), GAIN_BOUNDS)
    en_parts, es_parts, ok = [], [], not any(gaps.values()) and set(GAIN_BOUNDS) <= set(bounds)
    for tag in (t for t in bounds if t in GAIN_BOUNDS):
        en_c, es_c, meets = [], [], 0
        for case in COUNTED:
            whole, coding = ratio.get(("tessellation", case, tag)), ratio.get((CLASSES, case, tag))
            if whole is None or coding is None:
                ok = False
                en_c.append(f"{case} not compared")
                es_c.append(f"{case} sin comparar")
            elif whole >= 1.0:
                en_c.append(f"{case} no gain")
                es_c.append(f"{case} sin ganancia")
            else:
                share = (1.0 - coding) / (1.0 - whole)
                meets += int(share >= GAIN_SHARE)
                en_c.append(f"{case} {num(share)}")
                es_c.append(f"{case} {num(share, True)}")
        ok = ok and meets >= GAIN_CASES
        en_parts.append(f"{tag}: {meets} of {len(COUNTED)} ({', '.join(en_c)})")
        es_parts.append(f"{tag}: {meets} de {len(COUNTED)} ({', '.join(es_c)})")
    tail = _cells_tail(gaps)
    return {"id": cid, "method_id": "tessellation", "statement": statement, "met": ok,
            "measured": {"en": f"{'; '.join(en_parts)}{tail[0]}. Above 1, the learned part gives some of the gain back.",
                         "es": f"{'; '.join(es_parts)}{tail[1]}. Sobre 1, la parte aprendida devuelve algo de la ganancia."}}


def _symbols_rare(cells: list[dict], bounds: list[str]) -> dict:
    cid = "learned-symbols-rare"
    statement = say("At every bound, less than {s} of the tessellation's descriptions of the six counted cases keep a learned symbol.",
                    "En cada cota, menos de {s} de las descripciones de la teselación de los seis casos contados conservan un símbolo aprendido.",
                    s=SYMBOLS_SHARE)
    measured, _ = _cells_of(cells, "tessellation")
    mine = [c for c in measured if c["case_id"] in COUNTED and c.get("symbols_share") is not None]
    if not mine:
        return {"id": cid, "method_id": "tessellation", "statement": statement, "met": False,
                "measured": say("No measured cell of the tessellation on a counted case: the symbols are not counted.",
                                "Ninguna celda medida de la teselación en un caso contado: los símbolos no se cuentan.")}
    en_parts, es_parts, ok = [], [], True
    for tag in bounds:
        at = [c for c in mine if c["bound"] == tag]
        total = sum(c["n"] for c in at)
        kept = sum(round(c["symbols_share"] * c["n"]) for c in at)
        ok = ok and len(at) == len(COUNTED) and kept < SYMBOLS_SHARE * total
        missing = [case for case in COUNTED if case not in {c["case_id"] for c in at}]
        en_parts.append(f"{tag}: {kept} of {total} descriptions" + (f" ({', '.join(missing)} not measured)" if missing else ""))
        es_parts.append(f"{tag}: {kept} de {total} descripciones" + (f" ({', '.join(missing)} sin medir)" if missing else ""))
    return {"id": cid, "method_id": "tessellation", "statement": statement, "met": ok,
            "measured": {"en": f"{'; '.join(en_parts)}.", "es": f"{'; '.join(es_parts)}."}}


def _learned_decoders_agree(cells: list[dict]) -> dict:
    statement = text("On every held-out field decoded there, every learned description stays within the pointwise bound on the CUDA "
                     "decoder.",
                     "En cada campo reservado decodificado allí, cada descripción aprendida se mantiene dentro de la cota puntual en "
                     "el decodificador CUDA.")
    learned = [c for c in cells if methods_mod.METHODS[c["method_id"]].learned and not methods_mod.METHODS[c["method_id"]].derived_from]
    measured = [c for c in learned if c["status"] == "measured"]
    gaps = {"failed": sum(c["status"] == "failed" for c in learned), "not measured": sum(c["status"] == "not-measured" for c in learned)}
    cid, mid = "learned-bound-cuda", "tessellation"
    if not measured:
        return _absent(cid, mid, statement, "the bound on CUDA")
    have = [c for c in measured if (c.get("decoders") or {}).get("cuda") is not None]
    missing = len(measured) - len(have)
    if not have:
        sent = say("CUDA not measured on {m} of {n} cells.", "CUDA sin medir en {m} de {n} celdas.", m=str(missing), n=str(len(measured)))
        return {"id": cid, "method_id": mid, "statement": statement, "measured": sent, "met": False}
    worst = float(max(c["decoders"]["cuda"] for c in have))
    diff = float(max(c.get("cuda_difference") or 0.0 for c in have))
    sent = say("Largest error over the bound on CUDA {w} over {d} descriptions; largest difference between the CPU and CUDA values {x}.",
               "Mayor error sobre la cota en CUDA {w} en {d} descripciones; mayor diferencia entre los valores de CPU y CUDA {x}.",
               w=worst, d=str(sum(c["n"] for c in have)), x=float(sig3(diff)))
    if missing:
        add = say(" CUDA not measured on {m} of {n} cells.", " CUDA sin medir en {m} de {n} celdas.", m=str(missing), n=str(len(measured)))
        sent = {k: sent[k] + add[k] for k in sent}
    if any(gaps.values()):
        sent = {"en": f"{sent['en']} Cells {_gaps(gaps)}.", "es": f"{sent['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": cid, "method_id": mid, "statement": statement, "measured": sent,
            "met": worst <= 1.0 and missing == 0 and not any(gaps.values())}


def _prefix_cells(cells: list[dict]) -> tuple[list[dict], dict[str, int], int]:
    """The measured cells of the tessellation and the full codec, the gaps, and the cells that have no prefix measured."""
    measured, gaps = [], {"failed": 0, "not measured": 0}
    for mid in ("tessellation", "tesela"):
        m, g = _cells_of(cells, mid)
        measured += m
        for k, v in g.items():
            gaps[k] += v
    return measured, gaps, sum(1 for c in measured if not c.get("prefixes"))


def _prefix_bounds(cells: list[dict]) -> dict:
    statement = text("No value of a prefix decode of the tessellation or of the full codec has an error above its certified bound.",
                     "Ningún valor de una decodificación por prefijo de la teselación ni del códec completo tiene un error mayor que su cota certificada.")
    measured, gaps, bare = _prefix_cells(cells)
    if not measured:
        return {"id": "tessellation-prefix-bounds", "method_id": "tessellation", "statement": statement, "met": False,
                "measured": text("No measured cell of the tessellation or the full codec: the prefix bounds are not checked.",
                                 "Ninguna celda medida de la teselación ni del códec completo: las cotas de prefijo no se comprueban.")}
    violations = sum(p["violations"] or 0 for c in measured for p in c["prefixes"])
    uncounted = sum(1 for c in measured if any(p["violations"] is None for p in c["prefixes"]))  # never read as zero
    gaps["not measured"] += uncounted
    levels = sum(len(c["prefixes"]) for c in measured)
    sent = say("{v} violations over {l} prefix levels of {n} cells.", "{v} violaciones en {l} niveles de prefijo de {n} celdas.",
               v=str(violations), l=str(levels), n=str(len(measured)))
    if violations == 1:
        sent = say("1 violation over {l} prefix levels of {n} cells.", "1 violación en {l} niveles de prefijo de {n} celdas.",
                   l=str(levels), n=str(len(measured)))
    if bare:
        sent = {"en": f"{sent['en']} {bare} cells have no prefix measured.", "es": f"{sent['es']} {bare} celdas no tienen prefijo medido."}
    if any(gaps.values()):
        sent = {"en": f"{sent['en']} Cells {_gaps(gaps)}.", "es": f"{sent['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": "tessellation-prefix-bounds", "method_id": "tessellation", "statement": statement, "measured": sent,
            "met": violations == 0 and bare == 0 and not any(gaps.values())}


def _tightness(cells: list[dict]) -> dict:
    statement = say("The median of the certified bound over the measured error of the leaves is at most {t}.",
                    "La mediana de la cota certificada sobre el error medido de las hojas es a lo más {t}.", t=TIGHTNESS_LIMIT)
    measured, gaps, bare = _prefix_cells(cells)
    vals = [p["tightness"] for c in measured for p in c["prefixes"] if p["tightness"] is not None]
    if not vals:
        return {"id": "tessellation-bound-tightness", "method_id": "tessellation", "statement": statement, "met": False,
                "measured": text("No measured tightness: no prefix of the tessellation or the full codec has a certified bound over a measured error.",
                                 "Sin estrechez medida: ningún prefijo de la teselación ni del códec completo tiene una cota certificada sobre un error medido.")}
    med = float(np.median(vals))
    sent = say("Median {m} over {n} values, each the median over leaves of a prefix level of a cell (cases, bounds and prefixes pooled).",
               "Mediana {m} sobre {n} valores, cada uno la mediana sobre hojas de un nivel de prefijo de una celda (casos, cotas y prefijos juntos).",
               m=med, n=str(len(vals)))
    return {"id": "tessellation-bound-tightness", "method_id": "tessellation", "statement": statement, "measured": sent,
            "met": med <= TIGHTNESS_LIMIT and bare == 0 and not any(gaps.values())}


# the ladder rows with an acceptance criterion of their own: (method id, id of the criterion, kind)
LADDER_BOUND_ROWS = ("lorenzo", "lorenzo-classes", "sz3", "zfp", "sperr", "patch-pca", "shape-gain-vq", "legendre", "vqvae", "fsq", "rfsq",
                     "ae-predictor", SET_FIELD, "tightened-bound", "running-budget", "restore", "tessellation")


def _ladder(cells: list[dict], mid: str, cid: str, statement: dict, check, describe) -> dict:
    """One ladder criterion: the row's measured cells, every one checked; a failed or not-measured cell counts against it."""
    measured, gaps = _cells_of(cells, mid)
    if not measured:
        return _absent(cid, mid, statement, "the acceptance criterion")
    bad = [c for c in measured if not check(c)]
    sent = describe(measured, bad)
    if any(gaps.values()):
        sent = {"en": f"{sent['en']} Cells {_gaps(gaps)}.", "es": f"{sent['es']} Celdas {_gaps(gaps, 'es')}."}
    return {"id": cid, "method_id": mid, "statement": statement, "measured": sent, "met": not bad and not any(gaps.values())}


def _ladder_criteria(cells: list[dict]) -> list[dict]:
    out = []
    for mid in methods_mod.LADDER:
        name = methods_mod.get(mid).name
        if mid == "zstd":
            out.append(_ladder(
                cells, mid, "zstd-exact", say("The lossless reference decodes every value exactly.", "La referencia sin pérdida decodifica cada valor exactamente."),
                lambda c: c["max_err_over_eps"] == 0.0,
                lambda m, bad: say("Largest error {e} eps over {n} cells.", "Mayor error {e} eps en {n} celdas.", e=float(max(c["max_err_over_eps"] for c in m)), n=str(len(m)))))
        if mid in LADDER_BOUND_ROWS:
            out.append(_ladder(
                cells, mid, f"{mid}-bound-holds",
                say(f"{name['en']} decodes every value within the pointwise bound.", f"{name['es']} decodifica cada valor dentro de la cota puntual."),
                lambda c: c["max_err_over_eps"] <= 1.0 and not c["bound_violations"],
                lambda m, bad: say("Largest error {e} eps over {n} cells; {b} cells above the bound.", "Mayor error {e} eps en {n} celdas; {b} celdas sobre la cota.",
                                   e=float(max(c["max_err_over_eps"] for c in m)), n=str(len(m)), b=str(len(bad)))))
        if mid in ("lsq-projection", "tightened-bound", "running-budget", "restore"):
            out.append(_ladder(
                cells, mid, f"{mid}-integrals",
                say(f"{name['en']} keeps every region integral within its tolerance.", f"{name['es']} mantiene cada integral por región dentro de su tolerancia."),
                lambda c: c["integral_err_over_tau"] is not None and c["integral_err_over_tau"] <= 1.0,
                lambda m, bad: say("Largest region-integral error {e} tau over {n} cells; {b} cells above the tolerance.",
                                   "Mayor error de integral por región {e} tau en {n} celdas; {b} celdas sobre la tolerancia.",
                                   e=float(max(c["integral_err_over_tau"] or 0.0 for c in m)), n=str(len(m)), b=str(len(bad)))))
        if mid == "rfsq":
            out.append(_ladder(
                cells, mid, "rfsq-prefixes-decode",
                say("Every prefix of the residual finite scalar quantization description decodes.", "Cada prefijo de la descripción de cuantización escalar finita residual se decodifica."),
                lambda c: bool(c.get("prefixes")),
                lambda m, bad: say("{k} prefix levels decoded on {n} cells; {b} cells with no prefix measured.", "{k} niveles de prefijo decodificados en {n} celdas; {b} celdas sin prefijo medido.",
                                   k=str(max((len(c["prefixes"]) for c in m), default=0)), n=str(len(m)), b=str(len(bad)))))
        if mid == "vqvae":
            out.append(_ladder(
                cells, mid, "vqvae-usage-perplexity",
                say("The codebook usage and the perplexity of the vector-quantized tokenizer are reported.", "El uso del libro de códigos y la perplejidad del tokenizador cuantizado vectorialmente se informan."),
                lambda c: c.get("learned_stats") is not None,
                lambda m, bad: _usage_sentence(m, bad)))
    return out


def _usage_sentence(measured: list[dict], bad: list[dict]) -> dict:
    stats = [c["learned_stats"] for c in measured if c.get("learned_stats")]
    if not stats:
        return text(f"{len(bad)} cells with no codebook statistics.", f"{len(bad)} celdas sin estadísticas del libro de códigos.")
    usage = float(np.median([s["codebook_usage"]["median"] for s in stats]))
    perp = float(np.median([s["perplexity"]["median"] for s in stats]))
    return say("Median codebook usage {u} and median perplexity {p} over {n} cells of codebook size {k}.",
               "Uso mediano del libro de códigos {u} y perplejidad mediana {p} en {n} celdas con libro de tamaño {k}.",
               u=usage, p=perp, n=str(len(stats)), k=str(stats[0]["codebook_size"]))


def declared_cells(cases: list[Case]) -> list[tuple[str, str, str]]:
    """The (case, method, bound) cells the registry asks for: every method of a case at every bound where it applies and is measured."""
    return [(case.id, mid, tag) for case in cases for tag, _ in case.bounds for mid in case.methods
            if evaluate._applies_at(methods_mod.get(mid), tag) and evaluate.applicability(case, methods_mod.get(mid)) is None]


# The rows, the cases (only the counted ones) and the bounds (None: all) that each criterion reads; a criterion not listed reads
# every cell of its own method.
_SCOPES = {
    "certified-overhead": ((CERTIFIED, "lorenzo"), False, None),
    "certified-rate-vs-tightened": ((CERTIFIED, "tightened-bound"), False, None),
    "regional-classes-never-longer": ((CLASSES, "lorenzo"), False, None),
    "regional-classes-rate": ((CLASSES, "lorenzo"), True, None),
    "certified-classes-below-lorenzo": ((CERTIFIED_CLASSES, "lorenzo"), False, None),
    "certified-price-of-integrals": ((CERTIFIED, OFFSETS_FOR_RATE), True, PRICE_BOUNDS),
    "certified-offsets-below-projection": ((CERTIFIED, PROJECTION), False, None),
    "tessellation-rate": (("tessellation", SET_FIELD), True, None),
    "tessellation-prefix-bounds": (("tessellation", "tesela"), False, None),
    "tessellation-bound-tightness": (("tessellation", "tesela"), False, None),
    "residual-coding-share": (("tessellation", CLASSES, "lorenzo"), True, GAIN_BOUNDS),
    "learned-symbols-rare": (("tessellation",), True, None),
    "learned-bound-cuda": (tuple(m for m in methods_mod.all_ids()
                                 if methods_mod.METHODS[m].learned and not methods_mod.METHODS[m].derived_from), False, None),
}


def _name_absent(criterion: dict, absent: list[tuple[str, str, str]]) -> dict:
    """The criterion with the cases of its own scope that the matrix lacks named once after its sentence; such a criterion is not met."""
    methods, counted, tags = _SCOPES.get(criterion["id"], ((criterion["method_id"],), False, None))
    cases = sorted({case for case, mid, tag in absent
                    if mid in methods and (not counted or case in COUNTED) and (tags is None or tag in tags)})
    if not cases:
        return criterion
    named = ", ".join(cases)
    add = {"en": f"Absent from the matrix: {named}.", "es": f"Faltan en la matriz: {named}."}
    sentence = {k: f"{v.removesuffix('.')}. {add[k]}" for k, v in criterion["measured"].items()}
    return {**criterion, "measured": sentence, "met": False}


def criteria(cells: list[dict], comparisons: list[dict], bounds: list[str] | None = None,
             declared: list[tuple[str, str, str]] | None = None) -> list[dict]:
    """The declared criteria, each with the value measured over every case and bound, computed from the cells and the comparisons
    alone: the certified recovery on the Lorenzo base, on the other bases, the tessellation, the full codec and every row of the
    ladder. A criterion whose inputs are absent is not met and its sentence says what is missing.

    ``declared`` lists the (case, method, bound) cells the product asks for: each one that ``cells`` lacks counts as not measured in
    every criterion that reads it, and the absent cases are named. Without it only the cells given are read."""
    present = {(c["case_id"], c["method_id"], c["bound"]) for c in cells}
    absent = [d for d in (declared or []) if d not in present]
    cells = cells + [{"case_id": case, "method_id": mid, "bound": tag, "status": "not-measured"} for case, mid, tag in absent]
    if bounds is None or absent:
        bounds = sorted(set(bounds or []) | {c["bound"] for c in cells}, key=lambda t: -float(t[1:]))
    out = []
    bound_statement = {
        "cpu": text("The certified recovery decodes every value within the pointwise bound on the CPU decoder.",
                    "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador de CPU."),
        "cuda": text("The certified recovery decodes every value within the pointwise bound on the CUDA decoder.",
                     "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador CUDA."),
        "browser": text("The certified recovery decodes every value within the pointwise bound in the browser decoder.",
                        "La recuperación certificada decodifica cada valor dentro de la cota puntual en el decodificador del navegador."),
    }
    for p in PLATFORMS:
        out.append(_certified_guarantee(cells, f"certified-bound-{p}", CERTIFIED, p, bound_statement[p]))
    out.append(_certified_guarantee(cells, "certified-integrals", CERTIFIED, None,
                                    text("Every region integral of the certified recovery is within its tolerance on every decoder platform.",
                                         "Cada integral por región de la recuperación certificada está dentro de su tolerancia en cada plataforma de decodificación.")))
    out.append(_rate_limit(
        cells, comparisons, "certified-overhead", "lorenzo", OVERHEAD_LIMIT,
        say("On every case and bound, the median rate of the certified recovery exceeds the Lorenzo predictor's by at most {pc}%.",
            "En cada caso y cota, la tasa mediana de la recuperación certificada supera la del predictor de Lorenzo en a lo más {pc}%.",
            pc=float(round((OVERHEAD_LIMIT - 1.0) * 100.0, 6))), "the Lorenzo predictor", "el predictor de Lorenzo"))
    out.append(_rate_limit(
        cells, comparisons, "certified-rate-vs-tightened", "tightened-bound", TIGHTENED_LIMIT,
        say("On every case and bound, the median rate of the certified recovery is at least {pc}% below the tightened pointwise bound's.",
            "En cada caso y cota, la tasa mediana de la recuperación certificada es al menos {pc}% menor que la de la cota puntual más estricta.",
            pc=float(round((1.0 - TIGHTENED_LIMIT) * 100.0, 6))), "the tightened pointwise bound", "la cota puntual más estricta"))
    out.append(_recovery_over_base(
        cells, comparisons, PROJECTION, "lorenzo", "certified-projection-recovery", "the Lorenzo predictor", "el predictor de Lorenzo",
        text("The certified recovery by projection keeps the pointwise bound and every region integral on every platform measured.",
             "La recuperación certificada por proyección mantiene la cota puntual y cada integral por región en cada plataforma medida."),
        every_platform=False))
    out.append(_recovery_over_base(
        cells, comparisons, "certified-sz3", "sz3", "certified-sz3-recovery", "SZ3", "SZ3",
        text("The certified recovery over SZ3 keeps the pointwise bound and every region integral on every platform measured.",
             "La recuperación certificada sobre SZ3 mantiene la cota puntual y cada integral por región en cada plataforma medida."), every_platform=False))
    out.append(_recovery_over_base(
        cells, comparisons, "certified-set-field", SET_FIELD, "certified-set-field-recovery", "the set-field tokenizer",
        "el tokenizador de campos por conjuntos",
        text("The certified recovery over the set-field tokenizer keeps the pointwise bound and every region integral on every platform measured.",
             "La recuperación certificada sobre el tokenizador de campos por conjuntos mantiene la cota puntual y cada integral por región en cada plataforma medida."),
        every_platform=False))
    out.append(_recovery_over_base(
        cells, comparisons, SPERR_RECOVERY, "sperr", "certified-sperr-recovery", "SPERR", "SPERR",
        text("The certified recovery over SPERR keeps the pointwise bound and every region integral on every platform measured.",
             "La recuperación certificada sobre SPERR mantiene la cota puntual y cada integral por región en cada plataforma medida."),
        every_platform=False))
    out.append(_classes_never_longer(cells, comparisons))
    out.append(_classes_rate(cells, comparisons, bounds))
    out.append(_certified_classes_rate(cells, comparisons, bounds))
    out.append(_integrals_price(cells, comparisons, bounds))
    out.append(_offsets_below_projection(cells, comparisons, bounds))
    out.append(_tessellation_rate(cells, comparisons, bounds))
    out.append(_prefix_bounds(cells))
    out.append(_tightness(cells))
    out.append(_residual_coding_share(cells, comparisons, bounds))
    out.append(_symbols_rare(cells, bounds))
    out.append(_recovery_over_base(
        cells, comparisons, "tesela", "tessellation", "tesela-recovery", "the tessellation", "la teselación",
        text("The full codec keeps the pointwise bound and every region integral on every decoder platform.",
             "El códec completo mantiene la cota puntual y cada integral por región en cada plataforma de decodificación."), every_platform=True))
    out.append(_learned_decoders_agree(cells))
    out += _ladder_criteria(cells)
    return [_name_absent(c, absent) for c in out]


# ---- the ablation tables ------------------------------------------------------------------------------------------------------

ABLATION_GROUPS = (
    ("tessellation", ("tessellation", "tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds",
                      "tessellation-no-guard", "tessellation-plain-residual", "tessellation-no-symbols")),
    ("set-field", (SET_FIELD,) + tuple(m for m in methods_mod.ABLATIONS if m.startswith("set-field-"))),
    ("certified", (CERTIFIED, "certified-smallest-error", "lorenzo-offsets")),
    ("projection", (PROJECTION,) + PROJECTION_ABLATIONS),
    ("residual", RESIDUAL_ABLATIONS),
)


def _refine_share(row: dict) -> float:
    bits = row["stream_bits"]
    return sum(v for k, v in bits.items() if k.startswith("refine")) / max(1, sum(bits.values()))


def ablation_tables(case_id: str, tag: str, results: dict[str, list[dict]]) -> list[dict]:
    """The ablation tables of one case at the ablation bound: per group, the median total bits per field of each row with its
    interval, and for the projection group the median share of the refine streams. A row with no record shows null bits and n 0."""
    out = []
    for group, ids in ABLATION_GROUPS:
        if not any(results.get(m) for m in ids[1:]):
            continue
        rows = []
        for mid in ids:
            recs = results.get(mid) or []
            bits = _ci([r["payload_bits"] for r in recs], [r["run"] for r in recs]) if recs else None
            rows.append({"method_id": mid, "n": len(recs), "n_runs": n_runs(recs), "bits": bits,
                         "refine_share": float(np.median([_refine_share(r) for r in recs])) if recs and group == "projection" else None})
        out.append({"case_id": case_id, "bound": tag, "group": group, "rows": rows})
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
        comparisons += build_comparisons(case.id, tag, {m: r for (m, t), r in ev.results.items() if t == tag})
    return cells, comparisons


def case_ablation(case: Case, ev: evaluate.Evaluation) -> list[dict]:
    tag = methods_mod.ABLATION_BOUND
    if tag not in dict(case.bounds):
        return []
    return ablation_tables(case.id, tag, {m: r for (m, t), r in ev.results.items() if t == tag})


def write_matrix(derived_root: Path, case: Case, cells: list[dict], comparisons: list[dict], n_evaluate: int,
                 existing: dict | None = None, ablation: list[dict] | None = None) -> dict:
    """Merge this case into the matrix of the derived root (other baked cases stay) and write it."""
    cases = {c["case_id"]: c for c in (existing or {}).get("cases", [])}
    all_cells = [c for c in (existing or {}).get("cells", []) if c["case_id"] != case.id]
    all_cmp = [c for c in (existing or {}).get("comparisons", []) if c["case_id"] != case.id]
    all_abl = [a for a in (existing or {}).get("ablation", []) if a["case_id"] != case.id] + (ablation or [])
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
    order = sorted(bound_tags, key=lambda t: -bound_tags[t])
    doc = {
        "schema": MATRIX_SCHEMA, "engine_version": __version__, "teselado_version": TESELADO_VERSION,
        "bounds": [{"tag": t, "bound_rel": bound_tags[t]} for t in order],
        "methods": [methods[m] for m in methods_mod.all_ids() if m in methods],
        "cases": [cases[k] for k in sorted(cases)],
        "cells": sorted(all_cells, key=lambda c: (c["case_id"], methods_mod.all_ids().index(c["method_id"]), -bound_tags[c["bound"]])),
        "comparisons": sorted(all_cmp, key=lambda c: (c["case_id"], -bound_tags[c["bound"]], c["method_a"], c["method_b"])),
        "ablation": sorted(all_abl, key=lambda a: (a["case_id"], a["group"])),
        "criteria": [],
    }
    product = {c.id for c in registry.list_cases()}
    declared = declared_cells(registry.list_cases()) if product & set(cases) else None  # a matrix of test cases declares nothing
    doc["criteria"] = criteria(doc["cells"], doc["comparisons"], order, declared)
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


def recovery_run(inputs: dict, truth: np.ndarray):
    """What the browser does for the whole field, as a callable to time: the decode and, for the offsets, the error of every region
    over its K offsets; for the projection, the projection."""
    labels = np.asarray(inputs["labels"], dtype=np.int64).reshape(-1)
    w = inputs["weights"]
    if inputs["mechanism"] != "offset":
        n_regions, functionals = inputs["targets"].shape

        def project() -> None:
            certify.project(inputs["v0"], w, labels, n_regions, inputs["targets"], inputs["box"], functionals)

        return project
    step, k, n_regions = inputs["step"], int(inputs["offset_count"]), len(inputs["offsets"])
    prediction = np.asarray(inputs["prediction"], dtype=np.float64).reshape(-1)
    codes = np.asarray(inputs["codes"], dtype=np.int64).reshape(-1)
    residual = np.asarray(truth, dtype=np.float64).reshape(-1) - prediction

    def recover() -> None:
        offsets = offset_of(step, k, inputs["offsets"])
        _ = prediction + (step * codes + offsets[labels])
        region_errors(residual, w, labels, n_regions, step, k)

    return recover


# ---- the codecs behind a bundle -------------------------------------------------------------------------------------------------

class Resolver:
    """The codec of any row of a case at a bound, resolved as the evaluate stage resolves it: the stateless engine codec, the values
    the selection chose, the state fitted on the train selection, the released model of a learned row with its hashes checked. A row
    that cannot be resolved raises ``selection.NotMeasured`` with its reason; no other model stands in for it."""

    def __init__(self, case: Case, source: dict, split: dict, tree: Tesela, *, selection: dict | None = None,
                 manifests_dir: str | Path | None = None, models_root: str | Path | None = None,
                 splits_dir: str | Path | None = None, seed: int = 42) -> None:
        from .. import roots
        from .. import selection as selection_mod
        from . import infer

        if models_root is None:
            try:
                models_root = roots.models_root()
            except roots.RootError:
                models_root = None
        if manifests_dir is None:
            manifests_dir = infer.MODELS_REPO / "tokenizer"
        self.case = case
        self.selection_mod = selection_mod
        self.env = selection_mod.Env(source, split, tree, None if models_root is None else str(models_root), str(manifests_dir),
                                     None if splits_dir is None else str(splits_dir), int(seed))
        self.sel_case = None if selection is None else selection.get("cases", {}).get(case.id)
        self._plans: dict[tuple[str, str], Any] = {}  # the values of a row are chosen per bound
        selection_mod._init_worker()  # one intra-op thread: the learned decodes are CPU-deterministic

    def codec(self, method_id: str, bound: bounds_mod.Bound) -> tuple[Any, dict]:
        method = methods_mod.get(method_id)
        key = (method_id, bound.tag)
        if key not in self._plans:
            self._plans[key] = self.selection_mod.plan_row(self.case, method, self.sel_case, self.env, bound.tag)
        return self.selection_mod.materialize(method, self._plans[key], bound)

    def available(self, method_id: str, bound: bounds_mod.Bound) -> bool:
        try:
            self.codec(method_id, bound)
        except self.selection_mod.NotMeasured:
            return False
        return True


def _build_codec(resolver: Resolver | None, method_id: str, bound: bounds_mod.Bound) -> tuple[Any, dict] | None:
    """The codec of a row, from the resolver or (a row built from the bound alone) from the engine; None for a row that needs a
    source and has no resolver, or whose model is absent."""
    method = methods_mod.get(method_id)
    if resolver is not None:
        try:
            return resolver.codec(method_id, bound)
        except resolver.selection_mod.NotMeasured:
            return None
    return None if method.needs_source else method.build(bound)


def quad_rects(levels: np.ndarray, keys: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """The rectangles (row origin, column origin, rows, columns) of quadtree cells given as (level, Morton key), clipped to the
    shape: a cell of level l has the side 2^(root - l) with root the bit length of (longest side - 1)."""
    from teselado.tree import morton_decode

    root = max(int(max(shape)) - 1, 0).bit_length()
    side = np.left_shift(1, root - np.asarray(levels, dtype=np.int64))
    origin = morton_decode(np.asarray(keys), 2).astype(np.int64) * side[:, None]
    extent = np.minimum(origin + side[:, None], np.asarray(shape, dtype=np.int64)) - origin
    return np.concatenate([origin, extent], axis=1).astype(np.int32)


def candidate_tree(base: Any, domain: Domain):
    """The candidate tree the tessellation codec prunes over: the quadtree of a grid or sphere grid, the k-d tree of a mesh or
    point cloud, with the patch range of the codec's parameters (a fixed tree has one patch size)."""
    from teselado import tessellate as T

    p = base.params
    grid = domain.shape is not None
    hi, lo = (p["p_max"], p["p_min"]) if grid else (p["l_max"], p["l_min"])
    if not p["adapt_tree"]:
        hi = lo = int(p["fixed_patch"] if p["fixed_patch"] is not None else hi)
    return T.CandidateTree.quad(domain.shape, hi, lo) if grid else T.CandidateTree.kd(domain.points(), hi, lo)


def prune_arrays(base: Any, truth: np.ndarray, domain: Domain, eps_q: float,
                 leaf_nodes: np.ndarray) -> tuple[list[tuple[str, np.ndarray]], Description, dict]:
    """The pruning record of the final iteration of the base's encode (``prune.*``), or no array when the re-encode does not give
    the leaves the description holds; with them the re-encoded description and its record (the guard's choice and candidates),
    so that the export encodes the base once."""
    from teselado import tessellate as T

    tree = candidate_tree(base, domain)
    redone, rec = base.encode_with_record(truth, domain, eps_q)
    last = rec["iterations"][-1]
    nodes = np.asarray(last["node"], dtype=np.int64)
    split = tree.kind == T.SPLIT
    split[nodes] = np.asarray(last["split"], dtype=bool)
    if not np.array_equal(T.leaves_from_choices(tree, split), np.asarray(leaf_nodes)):
        return [], redone, rec
    index = {int(n): i for i, n in enumerate(nodes)}
    parent = np.full(nodes.size, -1, dtype=np.int32)
    for i, n in enumerate(nodes):
        a = int(tree.parent[n])
        while a != -1 and a not in index:
            a = int(tree.parent[a])
        parent[i] = -1 if a == -1 else index[a]
    j_leaf = np.min(np.asarray(last["j_leaf"], dtype=np.float64), axis=1) if np.ndim(last["j_leaf"]) > 1 else np.asarray(last["j_leaf"])
    out = [("prune.parent", parent), ("prune.depth", tree.depth[nodes].astype(np.uint8)),
           ("prune.j_leaf", j_leaf.astype(np.float32)), ("prune.j_split", np.asarray(last["j_split"], dtype=np.float32)),
           ("prune.leaf", (~np.asarray(last["split"], dtype=bool)).astype(np.uint8))]
    if tree.family == "quad":
        out.append(("prune.rect", quad_rects(tree.depth[nodes], tree.key[nodes], domain.shape)))
    return out, redone, rec


def reproduces(redone: Description, desc: Description) -> bool:
    """Whether the re-encode of the base gives the description's base again: every stream but the residual and the escapes is
    byte-identical. Those two always differ under conserving offsets, which code the residual again on the shifted grids."""
    skip = ("residual", "escapes")
    prefix = "base." if any(n.startswith("base.") for n, _ in desc.streams) else ""
    mine = {n: d for n, d in redone.streams if n not in skip}
    held = {n[len(prefix):]: d for n, d in desc.streams if n.startswith(prefix) and n[len(prefix):] not in skip}
    return mine == held


def guard_block(desc: Description, redone: Description, rec: dict) -> dict | None:
    """The bundle's ``tessellation.guard``: the tree the header says was kept and, when the re-encode reproduces the description,
    the candidates of its record; None for a description written without the guard."""
    if not base_params_of(desc).get("tree_guard"):
        return None
    kept = header_tree(desc)
    found = rec.get("guard")
    if found is None or not reproduces(redone, desc):
        return {**kept, "candidates": None}
    if (found["kept"], found["patch"]) != (kept["kept"], kept["patch"]):
        raise evaluate.EvaluationError(f"the tree guard of the re-encode kept {found['kept']} {found['patch']}, the description "
                                       f"header says {kept['kept']} {kept['patch']}")
    return {**kept, "candidates": found["candidates"]}


def tessellation_arrays(codec: Any, desc: Description, domain: Domain, truth: np.ndarray, eps_q: float) -> tuple[list, dict]:
    """The named arrays of the tessellation inside a ``tesela`` or ``tessellation`` description (``tess.*`` and ``prune.*``) and the
    bundle's tessellation block."""
    insp = codec.inspect(desc, domain)
    names = [str(n) for n in insp["stream_names"]]
    out: list[tuple[str, np.ndarray]] = [
        ("tess.leaf", insp["value_leaf"].astype(np.int32).reshape(-1)), ("tess.levels", insp["levels"].astype(np.uint8)),
        ("tess.mean", insp["m_hat"].astype(np.float64)), ("tess.gain", insp["g_hat"].astype(np.float64)),
        ("tess.bits", sum(insp[f"ideal_bits.{n}"] for n in names).astype(np.float32)),
        ("tess.bounds", insp["bounds"].astype(np.float64))]
    grid = domain.shape is not None
    if grid:
        out.append(("tess.rect", quad_rects(insp["leaf_level"], insp["leaf_key"], domain.shape)))
    base = codec.base if hasattr(codec, "base") else codec
    pruning, redone, rec = prune_arrays(base, truth, domain, eps_q, insp["leaf_node"])
    block = {"kind": "quadtree" if grid else "kdtree", "n_leaves": int(insp["levels"].size), "leaves": "tess.leaf"}
    guard = guard_block(desc, redone, rec)
    if guard is None or guard["kept"] != "fixed":  # a kept fixed tree has no pruned leaves to draw
        out += pruning
    if guard is not None:
        block["guard"] = guard
    return out, block


def add_recovery_arrays(binary: Binary, inputs: dict, shape: tuple[int, ...]) -> None:
    """The arrays of the recovery fixture after the labels, in its order, by the mechanism of ``inputs``. Offsets: the prediction,
    the codes (stored once, as ``residual.codes``), the offset index of every region, the weights and the engine's decode.
    Projection: v0, the box (a two-valued uint8 mask with its scale), the weights, the targets and the engine's reference. The
    weights are a ones mask and its scale when one weight holds everywhere, else the weight of every value."""
    offset = inputs["mechanism"] == "offset"
    if offset:
        codes = np.asarray(inputs["codes"])
        if codes.size and (codes.min() < -2 ** 31 or codes.max() >= 2 ** 31):
            raise ValueError("a residual code does not fit int32")
        if int(inputs["offset_count"]) > 4096:
            raise ValueError(f"the recovery fixture holds at most 4096 offsets, the description has {inputs['offset_count']}")
        binary.add("prediction", np.asarray(inputs["prediction"], dtype=np.float64).reshape(shape))
        binary.add("residual.codes", codes.astype(np.int32).reshape(shape))
        binary.add("offsets", np.asarray(inputs["offsets"]).astype(np.uint16))
    else:
        box = inputs["box"]
        scale_box = _box_scale(box)
        binary.add("v0", inputs["v0"].reshape(shape))
        binary.add("box", np.rint(box / scale_box).astype(np.uint8).reshape(shape), scale=scale_box, origin=0.0)
    w_all = np.asarray(inputs["weights"], dtype=np.float64)
    if np.all(w_all == w_all[0]):
        binary.add("weights", np.ones(shape, dtype=np.uint8), scale=float(w_all[0]), origin=0.0)
    else:
        binary.add("weights", w_all.reshape(shape))
    if not offset:
        binary.add("targets", inputs["targets"])
    binary.add("expected_v", inputs["expected_v"].reshape(shape))
    if not offset:
        binary.add("expected_lambda", inputs["expected_lambda"])


RECOVERY_ARRAYS = {"offset": ("prediction", "residual.codes", "offsets", "weights", "labels", "expected_v"),
                   "projection": ("v0", "box", "weights", "labels", "targets", "expected_v", "expected_lambda")}


def recovery_document(inputs: dict, *, case_id: str, sample_id: str, bound: bounds_mod.Bound, n_values: int, binary: dict,
                      arrays: list[dict], max_err: float, integral_err: float) -> dict:
    """The recovery-fixture 2.0.0 document of one field, by the mechanism of ``inputs``."""
    offset = inputs["mechanism"] == "offset"
    doc = {
        "schema": "tesela.recovery/v1", "mechanism": inputs["mechanism"], "case_id": case_id, "sample_id": sample_id,
        "bound": {"tag": bound.tag, "eps": bound.eps, "eps_q": inputs["eps_q"], "delta": inputs["delta"], "tau": bound.tau},
        "n_values": n_values, "binary": binary, "arrays": arrays,
        "expected": {"max_err_over_eps": max_err, "integral_err_over_tau": integral_err},
    }
    if offset:  # the browser does the same float64 operations in the same order: no difference is accepted
        doc.update(n_regions=int(len(inputs["offsets"])), functionals=1, step=float(inputs["step"]),
                   offset_count=int(inputs["offset_count"]), tolerance=0.0)
    else:
        doc.update(n_regions=int(inputs["targets"].shape[0]), functionals=int(inputs["targets"].shape[1]),
                   solver={"method": "closed-form", "tol": 1e-12, "max_iter": 1}, tolerance=inputs["delta"])
        doc["expected"]["iterations"] = int(inputs["iterations"])
    return doc


def write_platform_input(directory: Path, bound: bounds_mod.Bound, inputs: dict, truth: np.ndarray, row: dict) -> Path:
    """One field's input of the browser decoder platform, in the layout of recovery-fixture 2.0.0 (<sample>.json and its
    <sample>.bin) with the field's ``truth`` as one more array, so the runner measures the recovery itself. Returns the JSON path."""
    sample = row["sample_id"]
    binary = Binary([])
    binary.add("labels", inputs["labels"].reshape(truth.shape).astype(np.uint16))
    binary.add("truth", np.asarray(truth, dtype=np.float64))
    add_recovery_arrays(binary, inputs, truth.shape)
    meta = binary.write(directory / f"{sample}.bin")
    doc = recovery_document(inputs, case_id=row["case_id"], sample_id=sample, bound=bound, n_values=int(truth.size),
                            binary={"path": f"{sample}.bin", **meta}, arrays=binary.entries, max_err=row["max_err_over_eps"],
                            integral_err=row["integral_err_over_tau"])
    contract.require(doc, "recovery-fixture", f"{row['case_id']} {row['method_id']} {bound.tag} {sample}")
    formats.write_json(directory / f"{sample}.json", doc)
    return directory / f"{sample}.json"


def add_class_arrays(binary: Binary, desc: Description, domain: Domain, shape: tuple[int, ...]) -> dict | None:
    """The array ``residual.class`` (the entropy class of every value, in value order) and the bundle's ``classes`` block of the
    main description, when its residual has more than one class; otherwise neither, and None."""
    found = evaluate.class_values(desc, domain)
    if found is None:
        return None
    values, info = found
    measured = evaluate.residual_classes_of(desc, domain)
    if values.size and int(values.max()) >= measured["n_classes"]:
        raise evaluate.EvaluationError("a class index is at or above the number of classes")
    binary.add("residual.class", values.reshape(shape))
    return {"n_classes": measured["n_classes"], "differences": measured["differences"], "n_leaves": measured["n_leaves"],
            "map_bits": measured["map_bits"], "symbol_bits": measured["symbol_bits"], "bits": info["bits"]}


def build_bound_documents(case: Case, tree: Tesela, derived_root: Path, bound: bounds_mod.Bound, sample_id: str,
                          domain: Domain, rows_by_method: dict[str, dict], record: preprocess.Record, run_ms: list[float],
                          geometry: list[tuple[str, np.ndarray]] | None = None, resolver: Resolver | None = None) -> dict:
    """Write bundle.json, bundle.bin and recovery.json of one bound; return their sizes and the gate verdicts.

    The main description is the full codec ``tesela`` when its row is measured and its model resolves, else the certified recovery
    with entropy classes (the plain certified recovery on a case that does not list it), each holding the integrals by offsets; the prefix decodes, the tessellation, the pruning record, the
    prediction, the codes and the offsets come from it, the radial
    spectra and the error arrays from every measured row."""
    tag = bound.tag
    out_dir = derived_root / case.id / tag
    truth = record.values

    def description_of(mid: str) -> Description:
        return Description.from_bytes((tree.descriptions_dir(case.id, mid, tag) / f"{sample_id}.tsd").read_bytes())

    main_id, main_codec = (CERTIFIED_CLASSES if CERTIFIED_CLASSES in rows_by_method else CERTIFIED), None
    if "tesela" in rows_by_method:
        made = _build_codec(resolver, "tesela", bound)
        if made is not None:
            main_id, main_codec = "tesela", made[0]
    if main_codec is None:
        main_codec = methods_mod.get(main_id).build(bound)[0]
    main_desc = description_of(main_id)
    recovered = np.asarray(main_codec.decode(main_desc, domain), dtype=np.float32)
    inputs = certify.recovery_inputs(main_desc, domain, codec=main_codec)
    mechanism = inputs["mechanism"]
    n_regions = int(len(inputs["offsets"]) if mechanism == "offset" else inputs["targets"].shape[0])
    binary = Binary([])
    binary.add("truth", truth)
    binary.add("recovered", recovered)
    binary.add("labels", inputs["labels"].reshape(truth.shape).astype(np.uint16))
    for name, array in geometry or []:
        binary.add(name, array)
    prefixes: list[dict] = []
    tessellation = {"kind": "uniform", "n_leaves": n_regions, "leaves": "labels"}
    if main_id == "tesela":
        for entry in main_desc.header["prefixes"]:
            q = int(entry["level"])
            binary.add(f"prefix.{q}", np.asarray(main_codec.decode_prefix(main_desc, domain, q), dtype=np.float32).reshape(truth.shape))
            prefixes.append({"level": q, "bits": int(entry["bits"]), "bound": float(entry["bound"]), "array": f"prefix.{q}"})
        arrays, tessellation = tessellation_arrays(main_codec, main_desc, domain, truth, float(inputs["eps_q"]))
        for name, array in arrays:
            binary.add(name, array)
    spectral = domain.kind in ("grid", "latlon")
    spectra: dict[str, np.ndarray] = {}
    if spectral:
        k, spectra["truth"] = radial_spectrum(truth)
        binary.add("spectrum.k", k)
    error_names: dict[str, str | None] = {}
    for mid in case.methods:
        method = methods_mod.get(mid)
        if mid not in rows_by_method:
            error_names[mid] = None
            continue
        if method.derived_from:  # a recount of another row's descriptions: its error is that row's
            error_names[mid] = f"error.{method.derived_from}" if method.derived_from in rows_by_method else None
            continue
        made = _build_codec(resolver, mid, bound)
        if made is None:
            error_names[mid] = None
            continue
        dec = np.asarray(made[0].decode(description_of(mid), domain), dtype=np.float64)
        err = np.abs(dec - truth.astype(np.float64)) / bound.eps
        binary.add(f"error.{mid}", np.rint(np.clip(err, 0.0, 1.0) * 255.0).astype(np.uint8), scale=1.0 / 255.0, origin=0.0)
        error_names[mid] = f"error.{mid}"
        if spectral:
            spectra[mid] = radial_spectrum(dec)[1]
    for name, power in spectra.items():
        binary.add(f"spectrum.{name}", power)
    add_recovery_arrays(binary, inputs, truth.shape)
    classes = add_class_arrays(binary, main_desc, domain, truth.shape)
    bin_path = out_dir / "bundle.bin"
    meta = binary.write(bin_path)
    if meta["bytes"] > BUNDLE_BYTES_LIMIT:
        bin_path.unlink()
        raise evaluate.EvaluationError(f"{case.id} {tag}: the bundle is {meta['bytes']} bytes, over the {BUNDLE_BYTES_LIMIT} budget: "
                                       "move the geometry to one file per case (a later case-bundle version)")
    binary_doc = {"path": bin_path.relative_to(derived_root).as_posix(), **meta}
    arrays = binary.entries
    main_row = rows_by_method[main_id]
    dom = domain.to_header()
    bundle = {
        "schema": "tesela.bundle/v1", "case_id": case.id, "sample_id": sample_id,
        "bound": {"tag": tag, "bound_rel": bound.rel, "eps": bound.eps, "eps_q": inputs["eps_q"], "tau": bound.tau,
                  "delta": inputs["delta"]},
        "domain": {"shape": None, **dom},
        "variable": {"name": case.variable, "unit": case.unit, "min": record.header["stats"]["min"],
                     "max": record.header["stats"]["max"]},
        "binary": binary_doc, "arrays": arrays,
        "tessellation": tessellation,
        "prefixes": prefixes,
        "methods": [{"method_id": mid, "payload_bits": rows_by_method[mid]["payload_bits"], "bpv": rows_by_method[mid]["bpv"],
                     "max_err_over_eps": rows_by_method[mid]["max_err_over_eps"], "error_array": error_names[mid]}
                    for mid in case.methods if mid in rows_by_method],
        "description": {"codec_id": main_id, "payload_bits": int(main_desc.payload_bits),
                        "streams": [{"name": s["name"], "role": s["role"], "bits": 8 * int(s["bytes"])}
                                    for s in main_desc.header["streams"]]},
    }
    if classes is not None:
        bundle["classes"] = classes
    contract.require(bundle, "case-bundle", f"{case.id} {tag}")
    bundle_bytes = formats.write_json(out_dir / "bundle.json", bundle)
    wanted = set(RECOVERY_ARRAYS[mechanism])
    recovery = recovery_document(inputs, case_id=case.id, sample_id=sample_id, bound=bound, n_values=int(domain.n_values),
                                 binary=binary_doc, arrays=[a for a in arrays if a["name"] in wanted],
                                 max_err=main_row["max_err_over_eps"], integral_err=main_row["integral_err_over_tau"])
    contract.require(recovery, "recovery-fixture", f"{case.id} {tag}")
    recovery_bytes = formats.write_json(out_dir / "recovery.json", recovery)

    run_ms.append(gate.measure_ms(recovery_run(inputs, truth), repeats=5))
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


def remove_case_outputs(derived: Path, case_id: str) -> None:
    """Remove the manifest and the folder of a case the index dropped. An id that is not a case id, or that names a file or
    folder of the root's own (``index``, ``manifests``), removes nothing; neither does a folder that resolves elsewhere."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", case_id) or case_id in ("index", "manifests"):
        return
    (derived / "manifests" / f"{case_id}.json").unlink(missing_ok=True)
    folder = derived / case_id
    if folder.is_dir() and folder.resolve() == derived.resolve() / case_id:
        shutil.rmtree(folder)


def run(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, ev: evaluate.Evaluation, derived_root: str | Path,
        *, seed: int, models: dict[str, str], extra_metrics: dict[str, float] | None = None, log=None,
        resolver: Resolver | None = None) -> dict:
    """Write the matrix, the bundles and recovery fixtures, the case manifest and the index under ``derived_root``;
    return the documents. The matrix keeps the other baked cases of the root when it was written by this version of the product and
    of the engine, whose labels it carries, and the index keeps those the matrix holds: the manifest and folder of a case it drops
    are removed."""
    derived = Path(derived_root)
    samples = sample_ids(split, source)
    n_eval = len(samples["evaluate"])
    cells, comparisons = case_cells(case, ev, n_eval)
    existing = None
    if (derived / "matrix.json").is_file():
        prior = formats.read_json(derived / "matrix.json")
        same = (prior.get("engine_version"), prior.get("teselado_version")) == (__version__, TESELADO_VERSION)
        if same and not contract.validate(prior, "method-matrix"):
            existing = prior
        elif log:
            log(f"matrix: the prior one is not kept: it is of version {prior.get('engine_version')} and teselado "
                f"{prior.get('teselado_version')}, or departs from its schema")
    matrix = write_matrix(derived, case, cells, comparisons, n_eval, existing, case_ablation(case, ev))
    expect_ranges = evaluate.check_expectations(case, ev.results)

    span = preprocess.value_range(stats)
    artifacts: list[dict] = []
    bounds_doc: list[dict] = []
    if case.publish == "fields":
        if {t for _, t in ev.results} < {t for t, _ in case.bounds}:  # a bake of some of the bounds: the matrix is complete, the bundles need all
            if log:
                log("bundles skipped: they need every bound of the case")
            return {"matrix": matrix, "manifest": None, "index": None, "sample_id": None}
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
            made = build_bound_documents(case, tree, derived, bound, sample_id, domain, rows, record, run_ms, geometry, resolver)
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
    held = {c["case_id"] for c in matrix["cases"]}
    dropped = [e["case_id"] for e in entries if e["case_id"] not in held]
    entries = [e for e in entries if e["case_id"] in held]
    entries.append(manifest.index_entry(man, man_rel))
    default = formats.read_json(derived / manifest.INDEX_REL)["default_case"] if (derived / manifest.INDEX_REL).is_file() else case.id
    if default not in {e["case_id"] for e in entries}:
        default = case.id
    files = ["matrix.json"] + (["tolerance.json"] if (derived / "tolerance.json").is_file() else [])
    index = manifest.build_index(entries, default, files)
    contract.require(index, "case-index", "index")
    formats.write_json(derived / manifest.INDEX_REL, index)
    for case_id in dropped:  # after the index no longer names them
        remove_case_outputs(derived, case_id)
    if dropped and log:
        log(f"index: dropped {', '.join(sorted(dropped))}, which the matrix does not hold")
    return {"matrix": matrix, "manifest": man, "index": index, "sample_id": sample_id}
