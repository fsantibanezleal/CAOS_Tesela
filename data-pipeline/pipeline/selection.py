"""The parameters each tunable row takes, chosen on the validation selection (``run.py select``), and what a row needs before it
can be measured: its chosen values, a state fitted on the train selection, or a released model.

``data-pipeline/config/selection.json`` (schema ``tesela.selection/v2``, committed) holds, per case, tunable row and pointwise
bound, the chosen value and the evidence of every candidate: the median bits per value over the validation fields at that bound,
the number of fields, the size of the model and, for a candidate whose engine raised, the reason. A row is tuned at every bound it
is measured at, because the best value can change with the bound: one chosen at a single bound can handicap the row at the others.
The rule is the smallest median; candidates within 0.5% of it are tied and the smaller model wins, then the smaller patch. A
candidate that failed is never chosen; a row whose candidates all failed has no chosen value and is not measured, with the reason.
The entry of a case names the split it was chosen on (``split_sha256``) and that of a row the engine that measured it: values chosen
on another split, with another engine version or among other candidates than today's are refused.

The selection reads the train and validation selections only: the evaluate selection is never opened here.

A row that needs a fit or a released model is resolved by :func:`plan_row`: it returns a :class:`Plan` (values, the recipe a
worker process realizes into the codec, the model block the result records carry) or raises :class:`NotMeasured` with the
sentence the loader gave, in English and Spanish. A missing model is never replaced by another one."""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from teselado import __version__ as TESELADO_VERSION
from teselado import codecs

from . import methods as methods_mod
from .bounds import Bound
from .cases.base import Case
from .io import formats
from .methods import Method
from .stages import infer, preprocess, train

SCHEMA = "tesela.selection/v2"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "selection.json"
MAX_FIELDS = 16          # validation fields measured per candidate (a seeded choice of the selection, in selector order)
N_QUANTIZERS = 4         # the engine default number of quantizers of the tessellation: the candidates of fixed levels are 0 to 4
TIE = 0.005              # candidates within 0.5% of the smallest median are tied
FIT_FIELDS = 64          # train fields a patch state is fitted on
PATCHES = (4, 8, 16, 32)     # 32 is the largest the engine takes
VQ_PATCHES = (4, 8, 16)
VQ_BITS = (6, 8, 10, 12)
VALUE_ORDERS = ("morton", "stored")  # the order in which the values of a mesh reach SZ3 and ZFP, which take one dimension
MIN_GPU_BYTES = int(1.5 * 2 ** 30)
NO_PARAMS = {"en": "no validated parameters; run `select`", "es": "sin parámetros validados; ejecute `select`"}
STALE_PARAMS = {"en": "the validated parameters were chosen on another split; run `select`",
                "es": "los parámetros validados se eligieron con otra partición; ejecute `select`"}
OLD_PARAMS = {"en": "the validated parameters were measured with another engine version or among other candidates; run `select`",
              "es": "los parámetros validados se midieron con otra versión del motor o entre otros candidatos; ejecute `select`"}


class NotMeasured(Exception):
    """A row that cannot be measured now: its released model is absent or stale, or it has no validated parameters."""

    def __init__(self, reason: dict[str, str]) -> None:
        super().__init__(reason["en"])
        self.reason = reason


# ---- the sentences -----------------------------------------------------------------------------------------------------------

_ES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^The checkpoint manifest (.+) is absent from the manifests of (.+), so no released (.+) model exists\.$"),
     r"El manifiesto de punto de control \1 no está entre los manifiestos de \2, así que no existe un modelo \3 liberado."),
    (re.compile(r"^The checkpoint manifest (.+) is not valid: (.+)\.$"),
     r"El manifiesto de punto de control \1 no es válido: \2."),
    (re.compile(r"^The checkpoint manifest (.+) is for case (.+) and key (.+), not for case (.+) and key (.+)\.$"),
     r"El manifiesto de punto de control \1 es del caso \2 y la clave \3, no del caso \4 y la clave \5."),
    (re.compile(r"^The split manifest of (.+) cannot be read \((.+)\), so (.+) cannot be checked against it\.$"),
     r"El manifiesto de partición de \1 no se puede leer (\2), así que \3 no se puede contrastar con él."),
    (re.compile(r"^The checkpoint manifest (.+) was trained on another split: its split_sha256 differs from the committed split "
                r"manifest\.$"),
     r"El manifiesto de punto de control \1 se entrenó con otra partición: su split_sha256 difiere del manifiesto de "
     r"partición confirmado."),
    (re.compile(r"^The checkpoint manifest (.+) was written by teselado (.+) and the installed engine is (.+)\.$"),
     r"El manifiesto de punto de control \1 lo escribió teselado \2 y el motor instalado es \3."),
    (re.compile(r"^The weights file (.+) named by (.+) is absent from the models root\.$"),
     r"El archivo de pesos \1 que nombra \2 no está en la raíz de modelos."),
    (re.compile(r"^The weights file (.+) is refused: (.+)\.$"), r"Se rechaza el archivo de pesos \1: \2."),
    (re.compile(r"^No models root is configured \((.+)\)\.$"), r"No hay una raíz de modelos configurada (\1)."),
]


def bilingual(reason: str) -> dict[str, str]:
    """The loader's sentence and its Spanish form; a sentence with no known form is given in English in both."""
    for pattern, es in _ES:
        if pattern.match(reason):
            return {"en": reason, "es": pattern.sub(es, reason)}
    return {"en": reason, "es": reason}


# ---- the committed selection -------------------------------------------------------------------------------------------------

def new_document(seed: int, max_fields: int = MAX_FIELDS) -> dict:
    return {"schema": SCHEMA, "seed": int(seed), "max_fields": int(max_fields), "cases": {}}


def validate(doc: Any) -> list[str]:
    """The structural errors of a selection document (empty when it is valid)."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return [f"the selection document must have schema {SCHEMA!r}"]
    errs: list[str] = []
    if not isinstance(doc.get("cases"), dict):
        return ["the selection document has no `cases` object"]
    for cid, entry in doc["cases"].items():
        rows = entry.get("rows") if isinstance(entry, dict) else None
        if not isinstance(rows, dict):
            errs.append(f"{cid}: no `rows` object")
            continue
        if not isinstance(entry.get("split_sha256"), str):
            errs.append(f"{cid}: no `split_sha256`, the split the values were chosen on")
        for name, by_bound in rows.items():
            if not isinstance(by_bound, dict) or not by_bound:
                errs.append(f"{cid}/{name}: a row needs an entry per bound")
                continue
            for tag, row in by_bound.items():
                if not isinstance(row, dict) or "chosen" not in row or not isinstance(row.get("candidates", []), list):
                    errs.append(f"{cid}/{name}/{tag}: an entry needs `chosen` (an object or null) and `candidates`")
                elif row["chosen"] is None and not row.get("reason"):
                    errs.append(f"{cid}/{name}/{tag}: no chosen value and no reason")
                elif not isinstance(row.get("engine_version"), str):
                    errs.append(f"{cid}/{name}/{tag}: no `engine_version`, the engine the candidates were measured with")
    return errs


def load(path: str | Path | None = None) -> dict | None:
    """The selection document at ``path`` (the committed one by default); None when the file is absent, an error when it is
    not valid."""
    p = Path(path) if path else CONFIG_PATH
    if not p.is_file():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    errs = validate(doc)
    if errs:
        raise ValueError(f"{p.name}: {errs[0]}")
    return doc


def write(path: str | Path, doc: dict) -> None:
    errs = validate(doc)
    if errs:
        raise ValueError(errs[0])
    formats.write_json(path, doc)


# ---- the rule ---------------------------------------------------------------------------------------------------------------

def _order(params: dict) -> tuple:
    """The patch order of a candidate, to break ties: the integers of its values (a model key gives its size)."""
    out: list[int] = []
    for k in sorted(params):
        v = params[k]
        if isinstance(v, str):
            m = re.search(r"(\d+)$", v)
            out.append(int(m.group(1)) if m else 0)
        else:
            out.append(int(v))
    return tuple(out)


def choose(candidates: list[dict]) -> tuple[dict | None, str | None]:
    """``(chosen candidate, None)`` by the rule above, or ``(None, reason)`` when no candidate has a measurement."""
    ok = [c for c in candidates if not c.get("failed") and c.get("median_bpv") is not None]
    if not ok:
        first = next((c["failed"] for c in candidates if c.get("failed")), "no candidate")
        return None, f"every candidate failed; the first: {first}"
    best = min(c["median_bpv"] for c in ok)
    tied = [c for c in ok if c["median_bpv"] <= best * (1.0 + TIE)]
    tied.sort(key=lambda c: (c.get("model_bytes") or 0, _order(c["params"])))
    return tied[0], None


def entry_of(sel_case: dict | None, method: Method, tag: str) -> dict:
    """The selection entry a tunable row reads at the bound ``tag``, or NotMeasured when the document has none."""
    entry = ((sel_case or {}).get("rows", {}).get(method.tuned) or {}).get(tag)
    if entry is None:
        raise NotMeasured(NO_PARAMS)
    return entry


def params_of(sel_case: dict | None, method: Method, tag: str) -> dict:
    """The values chosen for a tunable row at the bound ``tag``, or NotMeasured with the reason there are none."""
    entry = entry_of(sel_case, method, tag)
    if entry["chosen"] is None:
        text = entry.get("reason") or "no candidate could be measured"
        raise NotMeasured({"en": f"No validated parameters: {text}.", "es": f"Sin parámetros validados: {text}."})
    return dict(entry["chosen"])


def stated(method: Method, params: dict, model: dict | None) -> dict:
    """The chosen values a tuned row ran with, in the terms of the selection, read from the codec parameters of one of its
    descriptions and from the ``model`` of its record."""
    if method.tuned == methods_mod.SET_FIELD:
        return {"key": (model or {}).get("key")}
    if method.tuned in ("sz3", "zfp"):
        return {"value_order": params.get("value_order", "morton")}  # the engine writes the order only when it is not this one
    if method.tuned == "tessellation-fixed-levels":
        return {"levels": params.get("fixed_levels")}
    if method.tuned == "tessellation-fixed-tree":
        return {"patch": params.get("fixed_patch")}
    names = ("patch", "codebook_bits") if method.tuned == "shape-gain-vq" else ("patch",)
    return {name: params.get(name) for name in names}


# ---- recipes: what a worker process realizes into a codec ------------------------------------------------------------------------

@dataclass(frozen=True)
class Recipe:
    kind: str                  # "released" | "fitted"
    case_id: str
    key: str                   # the model key, or the name of the fitted state
    codec_id: str = ""
    params: tuple = ()         # the codec parameters of a fitted state, as sorted (name, value) pairs
    manifests_dir: str | None = None
    models_root: str | None = None
    splits_dir: str | None = None
    state_path: str | None = None
    state_sha256: str | None = None


_REALIZED: dict[Recipe, Any] = {}


def clear_cache() -> None:
    _REALIZED.clear()


def realize(recipe: Recipe) -> Any:
    """The codec of a recipe, loaded once per process: a released model with its hashes checked, or a fitted state."""
    if recipe in _REALIZED:
        return _REALIZED[recipe]
    if recipe.kind == "released":
        codec, reason = infer.load_released(recipe.case_id, recipe.key, recipe.manifests_dir, recipe.models_root,
                                            splits_dir=recipe.splits_dir)
        if codec is None:
            raise NotMeasured(bilingual(reason))
    else:
        codec = codecs.get(recipe.codec_id, **dict(recipe.params))
        codec.load_state(recipe.state_path)
        if codec.state_sha256 != recipe.state_sha256:
            raise RuntimeError(f"the fitted state {Path(recipe.state_path).name} does not hash to its record")
    _REALIZED[recipe] = codec
    return codec


# ---- fitted states ----------------------------------------------------------------------------------------------------------

def split_hash(split: dict) -> str:
    return hashlib.sha256(json.dumps(split, sort_keys=True).encode()).hexdigest()


def state_name(method_id: str, params: dict, seed: int) -> str:
    tag = "-".join(f"{k[0]}{v}" for k, v in sorted(params.items()))
    return f"{method_id}-{tag}-s{seed}"


def state_path(models_root: str | Path, case_id: str, method_id: str, params: dict, seed: int) -> Path:
    return Path(models_root) / "tesela" / case_id / method_id / f"{state_name(method_id, params, seed)}.state"


def _fitted_recipe(case: Case, method_id: str, params: dict, models_root: str | Path, seed: int, sha: str) -> Recipe:
    path = state_path(models_root, case.id, method_id, params, seed)
    return Recipe("fitted", case.id, state_name(method_id, params, seed), method_id,
                  tuple(sorted(params.items())), models_root=str(models_root), state_path=str(path), state_sha256=sha)


def ensure_fitted(case: Case, source: dict, split: dict, tree, models_root: str | Path, method_id: str, params: dict,
                  seed: int) -> tuple[Recipe, int]:
    """The recipe of the state of ``method_id`` fitted with ``params`` on the train selection, and its size in bytes. The state is
    written to ``<models root>/tesela/<case>/<method>/`` with a sidecar holding its SHA-256, the split and the engine version;
    a state whose sidecar matches is reused, never fitted again."""
    path = state_path(models_root, case.id, method_id, params, seed)
    side = path.with_suffix(".json")
    want = {"split_sha256": split_hash(split), "engine_version": TESELADO_VERSION}
    if path.is_file() and side.is_file():
        rec = json.loads(side.read_text(encoding="utf-8"))
        if all(rec.get(k) == v for k, v in want.items()) and formats.sha256_file(path) == rec.get("sha256"):
            return _fitted_recipe(case, method_id, params, models_root, seed, rec["sha256"]), int(rec["bytes"])
    fields, domain = train.load_fields(case, source, split, tree, "train", FIT_FIELDS, seed)
    if not fields:
        raise ValueError(f"{case.id}: the split has no train field to fit {method_id} on")
    codec = codecs.get(method_id, **params).fit(fields, domain, seed=seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    codec.save_state(path)
    sha = codec.state_sha256
    formats.write_json(side, {**want, "sha256": sha, "bytes": codec.state_bytes, "params": params, "seed": seed})
    return _fitted_recipe(case, method_id, params, models_root, seed, sha), codec.state_bytes


# ---- the plan of a row ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Env:
    """Where a row finds what it needs."""

    source: dict
    split: dict
    tree: Any
    models_root: str | None
    manifests_dir: str | None
    splits_dir: str | None
    seed: int


@dataclass(frozen=True)
class Plan:
    method_id: str
    params: dict = field(default_factory=dict)
    recipe: Recipe | None = None
    model: dict | None = None     # {"key", "weights_sha256", "bytes"} of the model behind the row


def release_key(method: Method, params: dict) -> str:
    return params["key"] if method.release == methods_mod.SET_FIELD else method.release


def _release_info(env: Env, case: Case, key: str) -> dict:
    doc = json.loads(train.manifest_path(env.manifests_dir, case.id, key).read_text(encoding="utf-8"))
    return {"key": key, "weights_sha256": doc["weights"]["sha256"], "bytes": int(doc["weights"]["bytes"])}


def plan_row(case: Case, method: Method, sel_case: dict | None, env: Env, tag: str) -> Plan:
    """What the row needs at the bound ``tag``, resolved, or NotMeasured. A fitted state is fitted here when no matching one is on
    disk; values chosen on another split than the case's, with another engine or among other candidates are refused."""
    params: dict = {}
    if method.tunes(case.domain_kind):
        entry = entry_of(sel_case, method, tag)
        if sel_case.get("split_sha256") != split_hash(env.split):
            raise NotMeasured(STALE_PARAMS)
        if not is_current(case, method.tuned, entry):
            raise NotMeasured(OLD_PARAMS)
        params = params_of(sel_case, method, tag)
    if method.fits:
        if env.models_root is None:
            raise NotMeasured(bilingual("No models root is configured (CAOS_MODELS_ROOT is not set)."))
        try:
            recipe, nbytes = ensure_fitted(case, env.source, env.split, env.tree, env.models_root, method.id, params, env.seed)
        except (ValueError, RuntimeError) as exc:
            raise NotMeasured({"en": f"The {method.id} state could not be fitted: {exc}",
                               "es": f"No se pudo ajustar el estado de {method.id}: {exc}"}) from exc
        return Plan(method.id, params, recipe, {"key": recipe.key, "weights_sha256": recipe.state_sha256, "bytes": nbytes})
    if method.release:
        if env.models_root is None or env.manifests_dir is None:
            raise NotMeasured(bilingual("No models root is configured (CAOS_MODELS_ROOT is not set)."))
        key = release_key(method, params)
        recipe = Recipe("released", case.id, key, manifests_dir=str(env.manifests_dir), models_root=str(env.models_root),
                        splits_dir=None if env.splits_dir is None else str(env.splits_dir))
        realize(recipe)
        return Plan(method.id, params, recipe, _release_info(env, case, key))
    return Plan(method.id, params)


def materialize(method: Method, plan: Plan, bound: Bound) -> tuple[Any, dict]:
    """The codec and the keyword arguments of its ``encode`` for a bound, from the plan (in the process that encodes)."""
    codec = realize(plan.recipe) if plan.recipe is not None else None
    return method.build(bound, methods_mod.Build(plan.params, codec))


# ---- the select step --------------------------------------------------------------------------------------------------------

def _init_worker() -> None:
    clear_cache()
    try:
        import torch

        torch.set_num_threads(1)
    except ImportError:
        pass


def pool(workers: int) -> ProcessPoolExecutor | None:
    """A process pool of ``workers`` (None for one: the work then runs in this process)."""
    if workers <= 1:
        return None
    import multiprocessing

    return ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"), initializer=_init_worker)


def is_current(case: Case, tuned: str, entry: dict) -> bool:
    """The entry was measured with the installed engine among the candidates the row has today. The row that takes the size of
    the chosen set-field variant has no candidates of its own."""
    grid = [] if tuned == "tessellation-fixed-tree" else [c["params"] for c in _candidates(case, methods_mod.get(tuned))]
    return entry.get("engine_version") == TESELADO_VERSION and [c.get("params") for c in entry["candidates"]] == grid


def _candidates(case: Case, method: Method) -> list[dict]:
    """The candidates of a tunable row: ``{"params": ..., "recipe_key": ...}`` entries in the order the rule's tie-break uses."""
    mid = method.id
    if mid == "patch-pca":
        return [{"params": {"patch": p}} for p in PATCHES]
    if mid == "shape-gain-vq":
        return [{"params": {"patch": p, "codebook_bits": b}} for p in VQ_PATCHES for b in VQ_BITS]
    if mid == "legendre":
        return [{"params": {"patch": p}} for p in PATCHES]
    if mid == methods_mod.SET_FIELD:
        from .model import learned

        return [{"params": {"key": k}} for k in learned.keys_for(case) if k.startswith("set-field-")]
    if mid == "tessellation-fixed-levels":
        return [{"params": {"levels": n}} for n in range(0, N_QUANTIZERS + 1)]
    if mid in ("sz3", "zfp"):
        return [{"params": {"value_order": o}} for o in VALUE_ORDERS]
    raise KeyError(mid)


def _encode_bits(job: dict) -> tuple[str, Any]:
    """One candidate on one validation field: ``("ok", bits per value)`` or ``("err", reason)``."""
    try:
        method = methods_mod.get(job["method_id"])
        codec = None
        if job["recipe"] is not None:
            codec = realize(job["recipe"])
        built, _ = method.build(job["bound"], methods_mod.Build(job["params"], codec))
        desc = built.encode(job["values"], job["domain"], job["bound"].eps, value_range=job["vrange"])
        return "ok", desc.payload_bits / job["domain"].n_values
    except Exception as exc:  # a candidate whose engine raises is recorded with its reason, never chosen
        return "err", f"{type(exc).__name__}: {exc}"


def _fit_job(job: dict) -> tuple[str, Any]:
    try:
        return "ok", ensure_fitted(job["case"], job["source"], job["split"], job["tree"], job["models_root"], job["method_id"],
                                   job["params"], job["seed"])
    except Exception as exc:
        return "err", f"{type(exc).__name__}: {exc}"


def _map(executor: ProcessPoolExecutor | None, fn: Callable, jobs: list[dict]) -> list:
    if executor is None:
        return [fn(j) for j in jobs]
    return list(executor.map(fn, jobs))


def select_case(case: Case, source: dict, split: dict, tree, stats: dict, *, seed: int, models_root: str | None,
                manifests_dir: str | None, splits_dir: str | None = None, workers: int = 1, max_fields: int = MAX_FIELDS,
                bounds: list[str] | None = None, log: Callable[[str], None] | None = None) -> dict:
    """The selection entry of a case: for every tunable row that applies and every bound it is measured at (of ``bounds``, by
    default the case's), the candidates measured on the validation fields and the one chosen. Only the train and validation
    selections are read."""
    from .stages.evaluate import _applies_at, applicability

    env = Env(source, split, tree, models_root, manifests_dir, splits_dir, seed)
    known = [t for t, _ in case.bounds]
    tags = known if bounds is None else list(bounds)
    if set(tags) - set(known):
        raise ValueError(f"{case.id}: unknown bounds {sorted(set(tags) - set(known))}; known: {known}")
    tunables = [m for m in methods_mod.METHODS.values()
                if m.tuned == m.id and m.tunes(case.domain_kind) and m.id != "tessellation-fixed-tree" and m.id in case.methods
                and applicability(case, m) is None and any(_applies_at(m, t) for t in tags)]
    if not tunables:
        return {"split_sha256": split_hash(split), "n_validation": 0, "rows": {}}
    span = preprocess.value_range(stats)
    vrange = (float(stats["min"]), float(stats["max"]))
    fields, domains = train.load_fields(case, source, split, tree, "val", max_fields, seed)
    domains = list(domains) if case.per_sample else [domains] * len(fields)
    rows: dict[str, dict] = {}
    clear_cache()
    executor = pool(workers)
    try:
        for method in tunables:
            t0 = time.perf_counter()
            cands = _candidates(case, method)
            at = [t for t in tags if _applies_at(method, t)]
            if not fields:
                out = {t: [{"params": c["params"], "model_bytes": None, "median_bpv": None, "n": 0,
                            "failed": "the split has no validation field"} for c in cands] for t in at}
            else:
                eps = {t: case.bound_rel(t) * span for t in at}
                out = _measure_candidates(case, method, cands, env, fields, domains, eps, vrange, executor, workers)
            rows[method.id] = {}
            for t in at:
                chosen, reason = choose(out[t])
                rows[method.id][t] = {
                    "chosen": None if chosen is None else dict(chosen["params"]), "reason": reason,
                    "median_bpv": None if chosen is None else chosen["median_bpv"], "n": len(fields),
                    "engine_version": TESELADO_VERSION, "candidates": out[t]}
            if log:
                log(f"select {case.id} {method.id}: " + ", ".join(f"{t} {r['chosen']}" for t, r in rows[method.id].items())
                    + f" ({time.perf_counter() - t0:.0f} s)")
    finally:
        if executor is not None:
            executor.shutdown()
    rows.update(_derived(case, rows, tags))
    return {"split_sha256": split_hash(split), "n_validation": len(fields), "rows": rows}


def _measure_candidates(case, method, cands, env: Env, fields, domains, eps: dict[str, float], vrange, executor, workers) -> dict[str, list[dict]]:
    """Encode every candidate on every field at every bound of ``eps`` (one process task each) and summarize per bound."""
    prepared: list[dict] = []   # per candidate: its recipe, model size and the reason it cannot run
    fit_jobs: list[tuple[int, dict]] = []
    for i, c in enumerate(cands):
        entry = {"params": c["params"], "recipe": None, "model_bytes": None, "failed": None}
        prepared.append(entry)
        if method.fits:
            if env.models_root is None:
                entry["failed"] = "no models root is configured"
                continue
            fit_jobs.append((i, {"case": case, "source": env.source, "split": env.split, "tree": env.tree,
                                 "models_root": env.models_root, "method_id": method.id, "params": c["params"], "seed": env.seed}))
    for (i, _), (status, res) in zip(fit_jobs, _map(executor, _fit_job, [j for _, j in fit_jobs])):
        if status == "ok":
            prepared[i]["recipe"], prepared[i]["model_bytes"] = res[0], res[1]
        else:
            prepared[i]["failed"] = res
    model_key = None
    for i, c in enumerate(cands):
        e = prepared[i]
        if method.id == methods_mod.SET_FIELD or method.id == "tessellation-fixed-levels":
            if env.models_root is None or env.manifests_dir is None:
                e["failed"] = "no models root is configured"
                continue
            model_key = c["params"]["key"] if method.id == methods_mod.SET_FIELD else "tessellation"
            recipe = Recipe("released", case.id, model_key, manifests_dir=str(env.manifests_dir), models_root=str(env.models_root),
                            splits_dir=None if env.splits_dir is None else str(env.splits_dir))
            try:
                realize(recipe)
                e["recipe"], e["model_bytes"] = recipe, _release_info(env, case, model_key)["bytes"]
            except NotMeasured as exc:
                e["failed"] = exc.reason["en"]
    jobs: list[dict] = []
    for i, e in enumerate(prepared):
        if e["failed"]:
            continue
        for tag, value in eps.items():
            for f, (values, domain) in enumerate(zip(fields, domains)):
                jobs.append({"cand": i, "tag": tag, "field": f, "method_id": method.id, "params": e["params"], "recipe": e["recipe"],
                             "bound": Bound(tag, case.bound_rel(tag), value, 0.0, 0.0), "values": values, "domain": domain,
                             "vrange": vrange})
    results = _map(executor, _encode_bits, jobs)
    per: dict[tuple[int, str], list[float]] = {}
    raised: dict[tuple[int, str], str] = {}
    for job, (status, res) in zip(jobs, results):
        key = (job["cand"], job["tag"])
        if status == "ok":
            per.setdefault(key, []).append(float(res))
        else:
            raised.setdefault(key, f"field {job['field']}: {res}")
    out: dict[str, list[dict]] = {}
    for tag in eps:
        out[tag] = []
        for i, e in enumerate(prepared):
            vals = per.get((i, tag), [])
            failed = e["failed"] or raised.get((i, tag)) or (None if vals else "no field could be measured")
            if failed:
                vals = []
            out[tag].append({"params": e["params"], "model_bytes": e["model_bytes"],
                             "median_bpv": float(statistics.median(vals)) if vals else None, "n": len(vals), "failed": failed})
    return out


def _derived(case: Case, rows: dict, tags: list[str]) -> dict:
    """The fixed-tree ablation reads the patch (or the leaf) of the chosen set-field variant: no measurement of its own."""
    from .stages.evaluate import _applies_at, applicability

    method = methods_mod.get("tessellation-fixed-tree")
    at = [t for t in tags if _applies_at(method, t)]
    if method.id not in case.methods or applicability(case, method) is not None or not at:
        return {}
    out = {}
    for tag in at:
        chosen = (rows.get(methods_mod.SET_FIELD, {}).get(tag) or {}).get("chosen")
        out[tag] = {"chosen": None if chosen is None else {"patch": _order(chosen)[0]},
                    "reason": "no set-field variant was chosen" if chosen is None else None,
                    "engine_version": TESELADO_VERSION, "candidates": []}
        if chosen is not None:
            out[tag]["from"] = f"{methods_mod.SET_FIELD}: {chosen['key']}"
    return {method.id: out}


def run_select(case: Case, source: dict, split: dict, tree, stats: dict, doc: dict, **kw: Any) -> dict:
    """Measure the case and set its entry in ``doc`` (returned). A run at some of the bounds keeps the entries the document has at
    the others when they were chosen on the same split, with the installed engine and among today's candidates, and drops them when
    they were not."""
    entry = select_case(case, source, split, tree, stats, seed=doc["seed"], max_fields=doc["max_fields"], **kw)
    before = doc["cases"].get(case.id)
    if before and before.get("split_sha256") == entry["split_sha256"]:
        order = [t for t, _ in case.bounds]
        for name, by_bound in before["rows"].items():
            kept = {t: e for t, e in by_bound.items() if name in methods_mod.METHODS and is_current(case, name, e)}
            merged = {**kept, **entry["rows"].get(name, {})}
            if merged:
                entry["rows"][name] = {t: merged[t] for t in order if t in merged}
    doc["cases"][case.id] = entry
    return doc
