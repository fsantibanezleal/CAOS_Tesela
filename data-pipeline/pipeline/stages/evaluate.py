"""The evaluate stage (boundary result-record): every row of the method ladder at every bound on every held-out field. A field is
encoded, serialised to the description container, parsed back and decoded from the parsed bytes (the decode a reader would
run), then measured: rate and its streams, pointwise error over eps, relative L2, PSNR, the largest region-integral error over
tau (for every method, certified or not) and the units gate. A decode that leaves the bound of a method that guarantees it, a
non-finite value, a description that does not parse or a value outside the case's expectations fails the bake naming case,
method, bound and sample; a codec that raises is a failure of that cell, with its reason and count, and the other cells go on.

Rows that need more than the bound (a state fitted on the train selection, a released model, values the selection chose) are
resolved by ``selection.plan_row``; a row whose model is absent or stale, or that has no validated parameters, is a not-measured
cell with the reason, never filled by another model. The samples of a (row, bound) are spread over ``workers`` processes; the
records are the same whatever the number of workers, the timings apart.

The certified and the learned rows are decoded again on CUDA when a device with enough free memory exists (the recovery with the
torch backend, a network on the device); the decode must hold the bound like the CPU one, and the integrals where the row
guarantees them, and without a device the value stays null (not measured).

Every record carries the relative L2 error weighted by the domain's quadrature (``rel_l2_weighted``) and the share of the
wavenumbers whose radial power the recovery keeps within one percent (``spectrum_kept``). A row whose codec asked for the
adaptive residual coding also says how its residual was coded (``residual_classes``).

The rows that describe a field in prefixes (the residual quantizer, the tessellation, the full codec and the tessellation
ablations) are also measured prefix by prefix: each header prefix is decoded and compared with the field (``measure_prefixes``), and
a description that certifies a bound per value has its bound read for every value, the values above it counted and the median over
leaves of certified over measured taken. The vector-quantized row records the use of its codebook (``vq_stats``).

Every record states ``header_bytes``, the bytes of the stored description that are no stream payload: the rate counts the streams
alone. ``load`` fills it from the stored description for a record written without it.

A row of the guarded tessellation or of the full codec records which tree the engine's guard kept (``guard``)."""
from __future__ import annotations

import dataclasses
import hashlib
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
from teselado import __version__ as TESELADO_VERSION
from teselado import certify, metrics
from teselado.description import Description
from teselado.domain import Domain
from teselado.entropy import get_varint
from teselado.offsets import region_errors
from teselado.residual_coding import class_map, scan_layout

from .. import bounds as bounds_mod
from .. import methods as methods_mod
from .. import selection as selection_mod
from ..cases.base import Case
from ..core import expect as expect_mod
from ..io import contract, formats
from ..roots import RootError, Tesela
from ..roots import models_root as _models_root
from . import preprocess
from .split import sample_ids
from .tree_guard import header_tree

RESULT_SCHEMA = "tesela.result/v1"
EPS_SLACK = 1e-12  # float64 rounding in the ratio only; the engines' own slacks are inside the codecs
BOUND_OF_THE_ABLATIONS = methods_mod.ABLATION_BOUND
PREFIX_SLACK = 1e-9  # float64 rounding of a prefix decode against its certified bound, relative to eps
PREFIX_ROWS = ("rfsq", "tessellation", "tesela", "tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-guard",
               "tessellation-plain-residual")
SPECTRUM_LIMIT = 0.01  # a wavenumber is kept while the recovery's power is within one percent of the source's (Jin et al. 2020)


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
    not_measured: dict[tuple[str, str], dict] = field(default_factory=dict)


def applicability(case: Case, method) -> dict | None:
    """None when the method runs on the case's domain and dimension, else the bilingual reason it does not."""
    m = methods_mod.get(method) if isinstance(method, str) else method
    if case.domain_kind not in m.domains:
        kinds = ", ".join(m.domains)
        return {"en": f"{m.name['en']} runs on {kinds} domains; this case's domain is {case.domain_kind}.",
                "es": f"{m.name['es']} funciona sobre dominios {kinds}; el dominio de este caso es {case.domain_kind}."}
    if m.dims is not None and case.ndim not in m.dims:
        if m.learned:
            return dict(methods_mod.LEARNED_3D)
        dims = " or ".join(f"{d}D" for d in m.dims)
        return {"en": f"{m.name['en']} runs on {dims} fields; this case is {case.ndim}D.",
                "es": f"{m.name['es']} funciona sobre campos de {dims.replace(' or ', ' o ')}; este caso es de {case.ndim}D."}
    return None


def _finite(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def units_gate(truth: np.ndarray, decoded: np.ndarray) -> dict[str, bool]:
    """The units gate (CONTRACT 3): the reconstruction is finite, lies within [min - R, max + R] with R the range of the field, and
    is not constant when the field varies. It checks units, not accuracy: an inaccurate but honest reconstruction passes."""
    finite = bool(np.isfinite(decoded).all())
    lo, hi = float(np.min(truth)), float(np.max(truth))
    span = hi - lo
    out_of_range = finite and bool(decoded.min() < lo - span or decoded.max() > hi + span)
    constant = finite and span > 0.0 and bool(decoded.min() == decoded.max())
    return {"non_finite": not finite, "out_of_range": out_of_range, "constant": constant}


# ---- the two measures of the recovery ---------------------------------------------------------------------------------------

def radial_spectrum(field: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The radial power spectrum of a field on its index grid: the integer wavenumber bins 0..n/2 (n the shortest side) and the
    mean of |FFT|^2 over the frequencies whose radius rounds to each bin."""
    x = np.asarray(field, dtype=np.float64)
    power = np.abs(np.fft.fftn(x - x.mean())) ** 2
    freqs = np.meshgrid(*[np.fft.fftfreq(n) * n for n in x.shape], indexing="ij")
    radius = np.rint(np.sqrt(sum(f * f for f in freqs))).astype(np.int64)
    top = min(x.shape) // 2
    keep = radius <= top
    sums = np.bincount(radius[keep], weights=power[keep], minlength=top + 1)
    counts = np.bincount(radius[keep], minlength=top + 1)
    return np.arange(top + 1, dtype=np.float64), sums / np.maximum(counts, 1)


def rel_l2_weighted(truth: np.ndarray, decoded: np.ndarray, weights: np.ndarray) -> float:
    """The relative L2 error weighted by the quadrature weights of the domain, one per value."""
    return metrics.rel_l2(truth, decoded, np.asarray(weights, dtype=np.float64).reshape(np.shape(truth)))


def spectrum_kept(truth: np.ndarray, decoded: np.ndarray, domain: Domain) -> float | None:
    """The largest wavenumber v such that the radial power of the recovery is within one percent of the source's at every
    wavenumber from 1 to v, over the last bin (half the shortest side): 0 when wavenumber 1 already departs, 1 when every
    bin holds, and a bin with no power in the source holds only where the recovery has none. None on a domain without an
    index grid (mesh, points) or with a side under two."""
    if domain.kind not in ("grid", "latlon"):
        return None
    _, source = radial_spectrum(np.asarray(truth, dtype=np.float64).reshape(domain.shape))
    _, recovery = radial_spectrum(np.asarray(decoded, dtype=np.float64).reshape(domain.shape))
    last = len(source) - 1
    if last < 1:
        return None
    holds = np.abs(recovery[1:] - source[1:]) <= SPECTRUM_LIMIT * source[1:]
    return float((last if holds.all() else int(np.argmin(holds))) / last)


# ---- how the residual was coded ---------------------------------------------------------------------------------------------

def _residual_of(parsed: Description) -> tuple[dict, bytes, str] | None:
    """The residual stream of a description whose codec was asked for the adaptive coding: (its header entry, its bytes, the id
    of the codec that wrote it); None when the codec never asked."""
    codec = parsed.header["codec"]
    params = codec["params"]
    base = params.get("base_params") or {}
    if "adaptive" not in (params.get("residual_coding"), base.get("residual_coding")):
        return None
    entry = next((e for e in parsed.header["streams"] if e["name"] in ("residual", "base.residual")), None)
    if entry is None:
        return None
    return entry, dict(parsed.streams)[entry["name"]], params.get("base") or codec["id"]


def _class_blocks(data: bytes, n_classes: int) -> list[int]:
    """The bytes of the symbols of each class of a classed payload: the length-prefixed blocks after the head, the split flags
    and the leaf classes; with one class, everything after the head."""
    _, pos = get_varint(data, 2)
    if n_classes == 1:
        return [len(data) - pos]
    sizes = []
    for _ in range(2 + n_classes):
        size, pos = get_varint(data, pos)
        sizes.append(size)
        pos += size
    return sizes[2:]


def residual_classes_of(parsed: Description, domain: Domain) -> dict | None:
    """``{differences, n_classes, n_leaves, map_bits, symbol_bits}`` of a row asked for the adaptive residual coding, None for
    a row that never asks. ``symbol_bits`` are the bytes of the class symbols, ``map_bits`` the rest of the payload (marker,
    split flags, leaf classes and lengths). The plain form has one class and no map."""
    found = _residual_of(parsed)
    if found is None:
        return None
    entry, data, codec_id = found
    if entry["coder"] != "ans-classes":  # the plain form codes the codec's natural symbols
        return {"differences": codec_id == "lorenzo", "n_classes": 1, "n_leaves": 0, "map_bits": 0, "symbol_bits": 8 * len(data)}
    info = class_map(data, scan_layout(domain))
    symbols = sum(_class_blocks(data, info["n_classes"]))
    return {"differences": bool(info["differences"]), "n_classes": int(info["n_classes"]),
            "n_leaves": int(len(info["leaves"])) if info["n_classes"] > 1 else 0, "map_bits": 8 * (len(data) - symbols),
            "symbol_bits": 8 * symbols}


def class_values(parsed: Description, domain: Domain) -> tuple[np.ndarray, dict] | None:
    """The entropy class of every value (uint8, in value order) and ``{differences, bits}`` (the symbol bits of each class) of
    a description whose residual has more than one class, else None."""
    found = _residual_of(parsed)
    if found is None or found[0]["coder"] != "ans-classes":
        return None
    data = found[1]
    layout = scan_layout(domain)
    info = class_map(data, layout)
    if info["n_classes"] < 2:
        return None
    shape, perm = layout
    label = np.zeros(shape, dtype=np.uint8)
    for row in info["leaves"]:  # the start of the cell along each axis, its side (a box may reach past the array), its class
        start, side = row[:len(shape)], int(row[len(shape)])
        label[tuple(slice(int(a), int(a) + side) for a in start)] = row[-1]
    scanned = label.reshape(-1)
    values = scanned if perm is None else np.empty_like(scanned)
    if perm is not None:
        values[perm] = scanned
    return values, {"differences": bool(info["differences"]), "bits": [8 * n for n in _class_blocks(data, info["n_classes"])]}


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
        "units": units_gate(truth, decoded),
        "rel_l2_weighted": rel_l2_weighted(truth, decoded, weights), "spectrum_kept": spectrum_kept(truth, decoded, domain),
    }


def _not_measured_path(tree: Tesela, case_id: str, method_id: str, tag: str) -> Path:
    return tree.results_path(case_id, method_id, tag).with_suffix(".not-measured.json")


def _applies_at(method, tag: str) -> bool:
    return method.only_bounds is None or tag in method.only_bounds


def header_bytes_of(blob: bytes, parsed: Description) -> int:
    """The bytes of a stored description that are not stream payload: its header and the framing around it."""
    return len(blob) - sum(int(e["bytes"]) for e in parsed.header["streams"])


def fill_header_bytes(tree: Tesela, case_id: str, method, tag: str, rows: list[dict]) -> None:
    """Add ``header_bytes`` to the records that lack it, from the stored descriptions (of the recounted row for a derived one). A
    description that is absent, or is not the one the record measured, leaves the record without it."""
    directory = tree.descriptions_dir(case_id, method.derived_from or method.id, tag)
    for row in rows:
        path = directory / f"{row['sample_id']}.tsd"
        if "header_bytes" in row or not path.is_file():
            continue
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest() == row["description_sha256"]:
            row["header_bytes"] = header_bytes_of(blob, Description.from_bytes(blob))


def require_engine(rows: list[dict], where: str) -> None:
    """Refuse records another engine version wrote: every document made from them is labelled with the installed one."""
    others = sorted({r["engine_version"] for r in rows} - {TESELADO_VERSION})
    if others:
        raise EvaluationError(f"{where}: the records are of teselado {', '.join(others)} and the installed one is "
                              f"{TESELADO_VERSION}; measure the row again")


def require_chosen(case: Case, tree: Tesela, method, tag: str, rows: list[dict], selection: dict) -> None:
    """Refuse the records of a tuned row that ran with other values than ``selection`` holds. The values are read from the first
    record and its stored description: a row is measured whole, with one set of values."""
    if not rows or not method.tunes(case.domain_kind):
        return
    where = f"{case.id} {method.id} {tag}"
    path = tree.descriptions_dir(case.id, method.derived_from or method.id, tag) / f"{rows[0]['sample_id']}.tsd"
    blob = path.read_bytes() if path.is_file() else b""
    if hashlib.sha256(blob).hexdigest() != rows[0]["description_sha256"]:
        raise EvaluationError(f"{where}: {path} is absent or is not the description the record measured, so the values the row ran "
                              "with cannot be read; measure the row again")
    ran = selection_mod.stated(method, Description.from_bytes(blob).header["codec"]["params"], rows[0]["model"])
    entry = selection.get("cases", {}).get(case.id, {}).get("rows", {}).get(method.tuned, {}).get(tag) or {}
    if ran != entry.get("chosen"):
        raise EvaluationError(f"{where}: the row ran with {ran} and the selection holds {entry.get('chosen')}; measure the row again")


def load(case: Case, tree: Tesela, *, bounds: list[str] | None = None, selection: dict | None = None) -> Evaluation:
    """The evaluation a previous ``run`` wrote: the result records of every applicable method at every bound, read back from the
    data root, so an export can be rebuilt without encoding a field again. Raises when a records file is absent, when its records
    are of another engine version and, with ``selection`` given, when a tuned row ran with other values than it holds."""
    out = Evaluation()
    for tag in (bounds if bounds is not None else [t for t, _ in case.bounds]):
        for mid in case.methods:
            method = methods_mod.get(mid)
            if not _applies_at(method, tag):
                continue
            reason = applicability(case, method)
            if reason is not None:
                out.not_applicable[(mid, tag)] = reason
                out.results[(mid, tag)] = []
                continue
            marker = _not_measured_path(tree, case.id, mid, tag)
            if marker.is_file():
                out.not_measured[(mid, tag)] = formats.read_json(marker)
                out.results[(mid, tag)] = []
                continue
            path = tree.results_path(case.id, mid, tag)
            if not path.is_file():
                raise EvaluationError(f"{case.id} {mid} {tag}: no result records at {path}; run the bake")
            rows = formats.read_jsonl(path)
            for r in rows:
                contract.require(r, "result-record", f"{case.id} {mid} {tag} {r.get('sample_id')}")  # records of an older contract are refused
            require_engine(rows, f"{case.id} {mid} {tag}")
            if selection is not None:
                require_chosen(case, tree, method, tag, rows, selection)
            fill_header_bytes(tree, case.id, method, tag, rows)
            out.results[(mid, tag)] = rows
    return out


# ---- the prefixes and the codebook ------------------------------------------------------------------------------------------

def _leaf_tightness(err: np.ndarray, bound: np.ndarray, leaf: np.ndarray) -> float | None:
    """The median over leaves of the certified bound over the largest measured error in the leaf (leaves with no error excluded)."""
    n = int(leaf.max()) + 1
    worst = np.zeros(n)
    np.maximum.at(worst, leaf, err)
    cert = np.zeros(n)
    cert[leaf] = bound
    ok = worst > 0.0
    return float(np.median(cert[ok] / worst[ok])) if ok.any() else None


def measure_prefixes(codec: Any, parsed: Description, truth: np.ndarray, domain: Domain, eps: float) -> list[dict]:
    """One entry per header prefix level of ``parsed``, each decoded and compared with ``truth``: its bits, the largest error over
    eps and, when the codec certifies a bound per value (``prefix_bounds``), the largest bound over eps, the number of values whose
    error exceeds their bound and the median over leaves of certified over measured. A description without prefixes gives an empty
    list; a level is read from the header and never interpolated."""
    entries = parsed.header.get("prefixes") or []
    if not entries:
        return []
    x = np.asarray(truth, dtype=np.float64).reshape(-1)
    certifying = hasattr(codec, "prefix_bounds")
    leaf = np.asarray(codec.inspect(parsed, domain)["value_leaf"]).reshape(-1) if certifying else None
    out = []
    for entry in entries:
        level = int(entry["level"])
        err = np.abs(x - np.asarray(codec.decode_prefix(parsed, domain, level), dtype=np.float64).reshape(-1))
        rec = {"level": level, "bits": int(entry["bits"]), "max_err_over_eps": float(err.max() / eps), "bound_over_eps": None,
               "violations": None, "tightness": None}
        if certifying:
            bound = np.asarray(codec.prefix_bounds(parsed, domain, level), dtype=np.float64).reshape(-1)
            rec["bound_over_eps"] = float(bound.max() / eps)
            rec["violations"] = int(np.count_nonzero(err > bound + PREFIX_SLACK * eps))
            rec["tightness"] = _leaf_tightness(err, bound, leaf)
        out.append(rec)
    return out


def vq_stats(parsed: Description) -> dict | None:
    """The use of the codebook by the symbols of a vector-quantized description: the codebook size, the symbols, the distinct codes
    used and the perplexity exp(H) of their empirical distribution; None for a description without a ``symbols`` stream."""
    from teselado.entropy import decode_ints

    entry = next((e for e in parsed.header["streams"] if e["name"] == "symbols"), None)
    if entry is None:
        return None
    codes = decode_ints(dict(parsed.streams)["symbols"], int(entry["count"]))
    counts = np.bincount(codes)
    counts = counts[counts > 0].astype(np.float64)
    p = counts / counts.sum()
    size = int(parsed.header["codec"]["params"].get("codebook_size", 512))
    return {"codebook_size": size, "n_symbols": int(codes.size), "n_used": int(counts.size),
            "perplexity": float(math.exp(-(p * np.log(p)).sum()))}


# ---- the tree guard ---------------------------------------------------------------------------------------------------------

def _is_guarded(codec: Any) -> bool:
    """A tessellation whose encoder also tries the fixed trees: only its ``encode_with_record`` says which tree it kept."""
    if not type(codec).__module__.startswith("teselado.learned"):
        return False
    from teselado.learned.tessellation import TessellationCodec

    return isinstance(codec, TessellationCodec) and bool(codec.params["adapt_tree"] and codec.params["tree_guard"])


def _wrapped_guard(codec: Any, parsed: Description) -> dict | None:
    """The tree the full codec kept, read from its header: its guard runs once per trial, so there is no candidate list."""
    if not type(codec).__module__.startswith("teselado.learned"):
        return None
    from teselado.learned.tessellation import TeselaCodec

    if not isinstance(codec, TeselaCodec):
        return None
    return {**header_tree(parsed), "candidates": None}


# ---- what conservation costs ------------------------------------------------------------------------------------------------

CONSERVING_CODECS = ("certified", "tesela")


def conservation_of(codec: Any, parsed: Description, truth: np.ndarray, domain: Domain, tau: float) -> dict | None:
    """How a certified description holds its integrals and what that costs: the mechanism and, for the offsets, the offset count K,
    the bits of the ``offsets`` stream (0 without it), the distinct offsets used and the median over regions of the share of the
    K offsets whose region error is at most ``tau``. None for a row that is not a certified recovery."""
    header = parsed.header["codec"]
    if header["id"] not in CONSERVING_CODECS:
        return None
    if header["params"].get("mechanism", "projection") != "offset":
        return {"mechanism": "projection", "offset_count": None, "offset_bits": None, "distinct_offsets": None,
                "conserving_share": None}
    inputs = certify.recovery_inputs(parsed, domain, codec=codec)
    k = int(inputs["offset_count"])
    residual = np.asarray(truth, dtype=np.float64).reshape(-1) - np.asarray(inputs["prediction"], dtype=np.float64).reshape(-1)
    errors = region_errors(residual, inputs["weights"], inputs["labels"], len(inputs["offsets"]), inputs["step"], k)
    share = (np.abs(errors) <= tau).mean(axis=1)
    bits = sum(8 * int(s["bytes"]) for s in parsed.header["streams"] if s["name"] == "offsets")
    return {"mechanism": "offset", "offset_count": k, "offset_bits": int(bits),
            "distinct_offsets": int(np.unique(inputs["offsets"]).size), "conserving_share": float(np.median(share))}


# ---- one sample: the work a process does ------------------------------------------------------------------------------------

_CONTEXTS: dict[tuple, Context] = {}
_BUILT: dict[tuple, tuple] = {}


def _reset() -> None:
    _CONTEXTS.clear()
    _BUILT.clear()
    selection_mod.clear_cache()


def _context(case: Case, base: str, sample) -> Context:
    """The domain, regions and weights of a sample: one for the case, or one per sample when every sample has a mesh."""
    key = (case.id, base, sample.sample_id if case.per_sample else "")
    if key not in _CONTEXTS:
        raw_dir = Tesela(base).raw_dir(_dataset_of(case))
        domain = case.domain_at(raw_dir / sample.file, sample.index)
        labels, n_regions = certify.regions_for(domain, "blocks", bounds_mod.BLOCK)
        _CONTEXTS[key] = Context(domain, labels, n_regions, domain.weights(), case.bound_spacing(domain))
    return _CONTEXTS[key]


def _dataset_of(case: Case) -> str:
    return case.dataset_id


def _bound(case: Case, tag: str, span: float, ctx: Context) -> bounds_mod.Bound:
    return bounds_mod.Bound.make(tag, case.bound_rel(tag), span=span, spacing=ctx.spacing)


def _sample_job(job: dict) -> dict:
    """Encode, serialise, parse, decode and measure one held-out field with one row at one bound. Returns ``{"row": record}``, or
    ``{"failed": reason, "exception": type name}`` for a codec that cannot encode the field. Everything it needs is in ``job``, so a worker process runs it."""
    case, method_id, tag, s, plan = job["case"], job["method_id"], job["tag"], job["sample"], job["plan"]
    method = methods_mod.get(method_id)
    base = job["base"]
    tree = Tesela(base)
    where = f"{case.id} {method_id} {tag} {s.sample_id}"
    ctx = _context(case, base, s)
    bound = _bound(case, tag, job["span"], ctx)
    share = job.get("tau_share")
    if share is not None and share != bounds_mod.TAU_SHARE:  # the tolerance sweep: the same pointwise bound, another tau
        bound = dataclasses.replace(bound, tau=bound.tau / bounds_mod.TAU_SHARE * share)
    bkey = (case.id, method_id, tag, share, s.sample_id if case.per_sample else "")
    if bkey not in _BUILT:
        _BUILT[bkey] = selection_mod.materialize(method, plan, bound)
    codec, kwargs = _BUILT[bkey]
    domain = ctx.domain
    record = preprocess.load_record(tree, case.id, s.sample_id)
    values = record.values
    guard = None
    t0 = time.perf_counter()
    try:
        if _is_guarded(codec):
            desc, encoding = codec.encode_with_record(values, domain, bound.eps, value_range=job["vrange"], **kwargs)
            guard = encoding.get("guard")
        else:
            desc = codec.encode(values, domain, bound.eps, value_range=job["vrange"], **kwargs)
    except Exception as exc:  # a codec that cannot encode a field is a failure of the cell, never a drop
        return {"failed": f"{s.sample_id}: {exc}", "exception": type(exc).__name__}
    encode_ms = (time.perf_counter() - t0) * 1000.0
    try:
        blob = desc.to_bytes()
        parsed = Description.from_bytes(blob)
    except Exception as exc:
        raise EvaluationError(f"{where}: the description does not parse ({exc})") from exc
    desc_dir = Path(job["desc_dir"]) if job.get("desc_dir") else tree.descriptions_dir(case.id, method_id, tag)
    desc_dir.mkdir(parents=True, exist_ok=True)
    (desc_dir / f"{s.sample_id}.tsd").write_bytes(blob)
    t0 = time.perf_counter()
    try:
        decoded = np.asarray(codec.decode(parsed, domain))
    except Exception as exc:
        raise EvaluationError(f"{where}: the decode failed ({exc})") from exc
    decode_ms = (time.perf_counter() - t0) * 1000.0
    m = _measure(where, method, bound, values, decoded, domain, ctx.labels, ctx.n_regions, ctx.weights, job["span"])
    try:
        prefixes = measure_prefixes(codec, parsed, values, domain, bound.eps) if method_id in PREFIX_ROWS else []
    except Exception as exc:
        raise EvaluationError(f"{where}: a prefix does not decode ({exc})") from exc
    row = {
        "schema": RESULT_SCHEMA, "case_id": case.id, "sample_id": s.sample_id, "run": record.header["run"], "method_id": method_id,
        "bound": tag,
        "eps": bound.eps, "tau": bound.tau, "payload_bits": int(desc.payload_bits),
        "n_values": int(domain.n_values), "bpv": desc.payload_bits / domain.n_values, **m,
        "header_bytes": header_bytes_of(blob, parsed),
        "encode_ms": encode_ms, "decode_ms": decode_ms,
        "decoders": {"cpu": m["max_err_over_eps"], "cuda": None, "browser": None},
        "decoders_integral": {"cpu": m["integral_err_over_tau"], "cuda": None, "browser": None},
        "stream_bits": {e["name"]: 8 * int(e["bytes"]) for e in parsed.header["streams"]},
        "conservation": conservation_of(codec, parsed, values, domain, bound.tau),
        "model": plan.model, "guard": guard or _wrapped_guard(codec, parsed), "prefixes": prefixes, "learned_stats": vq_stats(parsed) if method_id == "vqvae" else None,
        "description_sha256": hashlib.sha256(blob).hexdigest(), "engine_version": TESELADO_VERSION, "seed": job["seed"],
    }
    classes = residual_classes_of(parsed, domain)
    if classes is not None:
        row["residual_classes"] = classes
    contract.require(row, "result-record", where)
    return {"row": row}


# ---- the CUDA decoder platform ----------------------------------------------------------------------------------------------

def _cuda_free_bytes() -> int | None:
    """Free memory of the CUDA device, or None without one."""
    try:
        import torch

        if not torch.cuda.is_available():
            return None
        return int(torch.cuda.mem_get_info()[0])
    except Exception:
        return None


def _is_wrapper(codec: Any) -> bool:
    return isinstance(codec, certify.CertifiedCodec)


def _is_learned(codec: Any) -> bool:
    return type(codec).__module__.startswith("teselado.learned")


def _decode_cuda(codec: Any, parsed: Description, domain: Domain) -> np.ndarray:
    """The parsed description decoded on CUDA: a recovery computes its projection or offsets with torch in float64, a network
    runs on the card, and a recovery over a learned base decodes its base there too (``base_device``), so the whole description
    decodes on the graphics card. A base without a network has nothing to move."""
    if _is_wrapper(codec):
        kwargs = {"backend": "torch", "device": "cuda"}
        if _is_learned(codec.base):
            kwargs["base_device"] = "cuda"
    else:
        kwargs = {"device": "cuda"}
    return np.asarray(codec.decode(parsed, domain, **kwargs))


def _cuda_pass(case: Case, method, plan, rows: list[dict], samples_by_id: dict, base: str, tag: str, span: float,
               log: Callable[[str], None] | None) -> bool:
    """Decode the descriptions of a certified or learned (row, bound) again on CUDA and record the worst
    errors; a decode outside the bound, or an integral outside tau of a row that guarantees it, fails the
    bake. Without a device, or under the free-memory floor read before the cell, nothing is recorded: the
    values stay null and the answer is False. The bake and ``run.py platforms --decoder cuda`` both call
    this."""
    free = _cuda_free_bytes()
    if free is None or free < selection_mod.MIN_GPU_BYTES or not rows:
        if log and rows:
            log(f"evaluate {case.id} {method.id} {tag}: no CUDA decode ({'no device' if free is None else f'{free / 2 ** 30:.1f} GiB free'})")
        return False
    tree = Tesela(base)
    for row in rows:
        s = samples_by_id[row["sample_id"]]
        where = f"{case.id} {method.id} {tag} {s.sample_id}"
        ctx = _context(case, base, s)
        bound = _bound(case, tag, span, ctx)
        codec, _ = selection_mod.materialize(method, plan, bound)
        parsed = Description.from_bytes((tree.descriptions_dir(case.id, method.id, tag) / f"{s.sample_id}.tsd").read_bytes())
        truth = preprocess.load_record(tree, case.id, s.sample_id).values
        decoded = _decode_cuda(codec, parsed, ctx.domain)
        if decoded.shape != truth.shape or not np.isfinite(decoded).all():
            raise EvaluationError(f"{where}: the CUDA decode is non-finite or has the wrong shape")
        err = metrics.max_err_over_eps(truth, decoded, bound.eps)
        integral = metrics.integral_error_over_tau(truth, decoded, ctx.weights, ctx.labels, ctx.n_regions, bound.tau)
        if err > 1.0 + EPS_SLACK:
            raise EvaluationError(f"{where}: the CUDA decode leaves the bound, max error {err:.6g} eps")
        if method.integral_guaranteed and integral > 1.0 + EPS_SLACK:
            raise EvaluationError(f"{where}: the CUDA decode leaves the integral tolerance, {integral:.6g} tau")
        row["decoders"]["cuda"] = err
        row["decoders_integral"]["cuda"] = integral
        contract.require(row, "result-record", where)
    return True


# ---- the derived row --------------------------------------------------------------------------------------------------------

def recount_without(row: dict, stream: str, method_id: str) -> dict:
    """The record of a row that counts the descriptions of ``row`` without one stream: the same errors and checksum, the rate of the
    other streams. No second encode."""
    bits = dict(row["stream_bits"])
    dropped = bits.pop(stream, 0)
    out = dict(row, method_id=method_id, stream_bits=bits, payload_bits=int(row["payload_bits"]) - int(dropped))
    out["bpv"] = out["payload_bits"] / out["n_values"]
    out["decoders"] = dict(row["decoders"])
    out["decoders_integral"] = dict(row["decoders_integral"])
    out["units"] = dict(row["units"])
    out["prefixes"] = [{**p, "bits": int(p["bits"]) - int(dropped)} for p in row.get("prefixes") or []]
    return out


# ---- the run ----------------------------------------------------------------------------------------------------------------

def _clear_outputs(tree: Tesela, case_id: str, mid: str, tag: str) -> None:
    tree.results_path(case_id, mid, tag).unlink(missing_ok=True)
    _not_measured_path(tree, case_id, mid, tag).unlink(missing_ok=True)


def run(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, *, seed: int,
        bounds: list[str] | None = None, method_ids: list[str] | None = None,
        log: Callable[[str], None] | None = None, selection: dict | None = None, manifests_dir: str | Path | None = None,
        models_root: str | Path | None = None, splits_dir: str | Path | None = None, workers: int = 1,
        cuda: bool = False) -> Evaluation:
    """Measure ``method_ids`` (default: the case's) at ``bounds`` (default: the case's) on every evaluate field.

    ``selection`` is the selection document (the values the tunable rows take), ``manifests_dir`` and ``models_root`` where the
    released models are read, ``workers`` the number of processes the fields of a (row, bound) are spread over, ``cuda`` whether
    the certified rows are decoded again on CUDA (the command line turns it on; a library call keeps the CPU records only)."""
    samples = sorted(sample_ids(split, source)["evaluate"], key=lambda s: s.sample_id)
    span = preprocess.value_range(stats)
    vrange = (float(stats["min"]), float(stats["max"]))
    base = str(tree.base)
    if models_root is None:
        try:
            models_root = _models_root()
        except RootError:
            models_root = None
    if manifests_dir is None:
        from . import infer

        manifests_dir = infer.MODELS_REPO / "tokenizer"
    env = selection_mod.Env(source, split, tree, None if models_root is None else str(models_root), str(manifests_dir),
                            None if splits_dir is None else str(splits_dir), int(seed))
    sel_case = None if selection is None else selection.get("cases", {}).get(case.id)
    out = Evaluation()
    tags = bounds if bounds is not None else [t for t, _ in case.bounds]
    wanted = list(method_ids) if method_ids is not None else list(case.methods)
    _reset()
    executor = None
    if workers > 1:
        executor = selection_mod.pool(workers)
    elif any(methods_mod.get(m).learned or methods_mod.get(m).fits for m in wanted):
        selection_mod._init_worker()  # one intra-op thread: the learned decodes are CPU-deterministic
    samples_by_id = {s.sample_id: s for s in samples}
    try:
        for tag in tags:
            for mid in wanted:
                method = methods_mod.get(mid)
                if not _applies_at(method, tag):
                    continue
                key = (mid, tag)
                reason = applicability(case, method)
                if reason is not None:
                    out.not_applicable[key] = reason
                    out.results[key] = []
                    continue
                _clear_outputs(tree, case.id, mid, tag)
                if method.derived_from:
                    src = out.results.get((method.derived_from, tag))
                    if src is None:
                        path = tree.results_path(case.id, method.derived_from, tag)
                        src = formats.read_jsonl(path) if path.is_file() else []
                    if not src:
                        _mark_not_measured(out, tree, case, key, {
                            "en": f"The row it recounts, {method.derived_from}, is not measured.",
                            "es": f"La fila que recuenta, {method.derived_from}, no está medida."})
                        continue
                    rows = [recount_without(r, "bounds", mid) for r in src]
                    for r in rows:
                        contract.require(r, "result-record", f"{case.id} {mid} {tag} {r['sample_id']}")
                    _write_rows(tree, case, mid, tag, rows, out, 0, "", log)
                    continue
                try:
                    plan = selection_mod.plan_row(case, method, sel_case, env, tag)
                except selection_mod.NotMeasured as exc:
                    _mark_not_measured(out, tree, case, key, exc.reason)
                    continue
                jobs = [{"case": case, "method_id": mid, "tag": tag, "sample": s, "plan": plan, "base": base, "span": span,
                         "vrange": vrange, "seed": int(seed)} for s in samples]
                results = list(executor.map(_sample_job, jobs)) if executor is not None else [_sample_job(j) for j in jobs]
                rows = [r["row"] for r in results if "row" in r]
                failed = [r["failed"] for r in results if "failed" in r]
                if cuda and method.cuda and rows:
                    _cuda_pass(case, method, plan, rows, samples_by_id, base, tag, span, log)
                _write_rows(tree, case, mid, tag, rows, out, len(failed), failed[0] if failed else "", log)
    finally:
        if executor is not None:
            executor.shutdown()
    return out


def _mark_not_measured(out: Evaluation, tree: Tesela, case: Case, key: tuple[str, str], reason: dict) -> None:
    out.not_measured[key] = reason
    out.results[key] = []
    formats.write_json(_not_measured_path(tree, case.id, *key), reason)


def _write_rows(tree: Tesela, case: Case, mid: str, tag: str, rows: list[dict], out: Evaluation, failed: int, first_reason: str,
                log: Callable[[str], None] | None) -> None:
    path = tree.results_path(case.id, mid, tag)
    for row in rows:
        formats.append_jsonl(path, row)
    if not rows:
        path.parent.mkdir(parents=True, exist_ok=True)
    out.results[(mid, tag)] = rows
    if failed:
        out.failures[(mid, tag)] = {"count": failed, "reason": first_reason}
    if log:
        log(f"evaluate {case.id} {mid} {tag}: {len(rows)} fields, {failed} failed")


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
