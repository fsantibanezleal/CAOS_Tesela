"""The train stage (boundary checkpoint-manifest, catalog row tokenizer).

Two things live here.

* The baseline tokenizer (``run``): patch principal components fitted on patches of the training split, kept in the models root
  with its SHA-256. It needs no GPU and answers whenever no released checkpoint exists.
* The learned models of the method ladder (``train_case``, ``calibrate_case``): every key of ``model/learned.py`` trained per
  case with ``teselado.learned.fit``, written as ``<models root>/tesela/<case>/<key>/<case>-<key>.pt`` with the checkpoint
  manifest ``<manifests dir>/<case>/<key>.json`` (committed; the weights never are) and one line in
  ``<models root>/tesela/train-log.jsonl`` per model asked for, whatever its outcome.

The training settings are ``data-pipeline/config/training.json`` (schema ``tesela.training/v1``): per key ``steps`` (null until
``run.py calibrate`` measures it), ``batch`` (null: the engine default), ``lr``, ``warmup``, ``eval_every``, ``precision``,
``seed`` and ``calibration``, null or the block ``calibrate`` writes: ``case``, ``device``, ``torch``, ``cuda`` (the CUDA
runtime of a CUDA calibration, else null), ``s_per_step``, ``s_cap``, ``curve`` (``[step, relative L2]`` every 500 steps),
``plateau`` (the first curve step within 2% of the best) and ``steps`` (the plateau rounded up, at least 2,000, at most
``s_cap``). ``TESELA_TRAINING`` or ``--training`` names a file whose keys replace the committed ones for one run.

The seed of a key stands for the whole model: it chooses the training and validation fields when the split has more than the
caps (1,000 train fields on grids, 128 on meshes, 64 validation fields) and it seeds ``fit``.

A fit is stuck when its best validation error over the curve stays above ``1 - stuck_drop`` times its first evaluation, or times
the error of the patch means alone where the record holds it: the network never left its initial output. A stuck model is fitted
again from a fresh codec with the fit seed ``seed + r`` (r up to ``max_restarts``) on the same fields; the first fit that is not
stuck is released with ``training.restarts``, and when none is left the model is logged ``stuck`` and nothing is written.

A released model is current while the engine trains as it did (``learned.engine_mismatch``), not while its version is unchanged.
"""
from __future__ import annotations

import copy
import gc
import hashlib
import json
import math
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ..cases.base import Case
from ..core.rng import make_rng
from ..io import contract
from ..model import baseline, learned
from ..roots import Tesela
from . import preprocess
from .split import Sample, sample_ids

PATCH_FIELDS = 500  # fields the baseline fit reads; each yields an equal share of the patch budget
CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "training.json"
CONFIG_ENV = "TESELA_TRAINING"
CONFIG_SCHEMA = "tesela.training/v1"
GIB = 1024 ** 3
MAX_TRAIN_FIELDS = 1000
# A per-field (mesh) fit holds the structures of every training and validation mesh for the whole fit, so the cap is set by
# host memory: on an AirfRANS mesh (159,987 values) the tessellation's training context holds 21.7 MiB and the mesh arrays
# about 11 MB (measured 2026-12-22), so 192 meshes hold about 6.4 GiB, inside an 8 GiB budget.
MESH_FIT_BYTES = 34 * 1024 ** 2
MESH_FIT_BUDGET = 8 * GIB
MAX_TRAIN_FIELDS_MESH = 128
MAX_VAL_FIELDS = 64
OK_STATUSES = ("trained", "skipped")


@dataclass(frozen=True)
class Rules:
    """The constants of the training and of the calibration (the brief's): a 100-step timing fit, a cap in multiples of 500
    steps between 1,000 and 40,000, the plateau at 2% of the best, at least 2,000 steps; a fit that improves less than
    ``stuck_drop`` is fitted again at most ``max_restarts`` times. A test passes smaller ones."""

    timing_steps: int = 100
    unit: int = 500
    s_cap_min: int = 1000
    s_cap_max: int = 40000
    plateau_tol: float = 1.02
    min_steps: int = 2000
    stuck_drop: float = 0.05
    max_restarts: int = 2


def is_stuck(record: dict, rules: Rules = Rules()) -> bool:
    """Whether a training record (or its line in the train log) shows a network that never left its initial output."""
    best = min(v for _, v in record["curve"])
    references = [record["curve"][0][1]]
    if "val_rel_l2_mean" in record:
        references.append(record["val_rel_l2_mean"])
    return any(best > (1.0 - rules.stuck_drop) * ref for ref in references)
KEY_FIELDS = ("steps", "batch", "lr", "warmup", "eval_every", "precision", "seed", "calibration")
CALIBRATION_FIELDS = ("case", "device", "torch", "cuda", "s_per_step", "s_cap", "curve", "plateau", "steps")


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# --- the baseline tokenizer -----------------------------------------------------------------------------------------------
def training_patches(case: Case, source: dict, split: dict, tree: Tesela, seed: int,
                     max_patches: int = baseline.MAX_PATCHES) -> np.ndarray:
    """Seeded patches of the train selection (of the evaluate fields when the case has none)."""
    samples = sample_ids(split, source)
    chosen = samples["train"] or samples["evaluate"]
    rng = np.random.default_rng(seed)
    if len(chosen) > PATCH_FIELDS:
        chosen = [chosen[i] for i in sorted(rng.choice(len(chosen), size=PATCH_FIELDS, replace=False))]
    share = max(1, math.ceil(max_patches / len(chosen)))
    by_file: dict[str, list] = {}
    for s in chosen:
        by_file.setdefault(s.file, []).append(s)
    out: list[np.ndarray] = []
    for name, group in by_file.items():
        path = tree.raw_dir(source["dataset_id"]) / name
        if not path.is_file():
            raise preprocess.RawMissing(f"{name} is absent from the raw directory of {source['dataset_id']}: run ingest first")
        for start in range(0, len(group), preprocess.BATCH):
            part = group[start:start + preprocess.BATCH]
            for field in case.reader.read(path, [s.index for s in part]):
                cut = baseline.cut_patches(field)
                pick = rng.choice(cut.shape[0], size=min(share, cut.shape[0]), replace=False)
                out.append(cut[np.sort(pick)])
    return np.concatenate(out)


def run(case: Case, source: dict, split: dict, tree: Tesela, stats: dict, models_dir: str | Path, seed: int) -> dict:
    """Fit and save the baseline; return ``{path, bytes, sha256, n_patches}``."""
    patches = training_patches(case, source, split, tree, seed)
    tok = baseline.fit(patches, value_range=(float(stats["min"]), float(stats["max"])), seed=seed)
    path = Path(models_dir) / f"{case.id}.npz"
    meta = baseline.save(tok, path)
    (Path(models_dir) / f"{case.id}.npz.sha256").write_text(meta["sha256"] + "\n", encoding="utf-8")
    return {"path": path, **meta, "n_patches": int(min(patches.shape[0], baseline.MAX_PATCHES))}


def load_manifest(path: str | Path) -> dict | None:
    """A checkpoint manifest that validates, else None."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if not contract.validate(doc, "checkpoint-manifest") else None


def released(case_id: str, key: str, repo_models: str | Path) -> dict | None:
    """The released checkpoint manifest of a case's model, or None (the baseline then answers)."""
    doc = load_manifest(Path(repo_models) / "tokenizer" / case_id / f"{key}.json")
    return doc if doc is not None and doc.get("case_id") == case_id and doc.get("key") in (None, key) else None


# --- paths and the settings file --------------------------------------------------------------------------------------------
def weights_path(models_root: str | Path, case_id: str, key: str) -> Path:
    return Path(models_root) / "tesela" / case_id / key / f"{case_id}-{key}.pt"


def manifest_path(manifests_dir: str | Path, case_id: str, key: str) -> Path:
    return Path(manifests_dir) / case_id / f"{key}.json"


def log_path(models_root: str | Path) -> Path:
    return Path(models_root) / "tesela" / "train-log.jsonl"


def split_sha256(case_id: str, splits_dir: str | Path | None = None) -> str:
    """The SHA-256 of the committed split manifest file of a case (line ends normalised, so a checkout cannot change it)."""
    from .split import SPLITS_DIR

    raw = (Path(splits_dir) if splits_dir else SPLITS_DIR) / f"{case_id}.json"
    return hashlib.sha256(raw.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8", newline="\n")
    os.replace(part, path)


def _read_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config(path: str | Path | None = None) -> dict:
    """The training settings: the committed file, with the keys of ``path`` (or of the file ``TESELA_TRAINING`` names) laid over
    it entry by entry when one is given. Returns a complete, independent document."""
    cfg = _read_config(CONFIG_PATH)
    chosen = path if path is not None else (os.environ.get(CONFIG_ENV) or None)
    if chosen is not None and Path(chosen).resolve() != CONFIG_PATH.resolve() and Path(chosen).is_file():
        for key, entry in _read_config(Path(chosen)).get("keys", {}).items():
            cfg["keys"].setdefault(key, {}).update(copy.deepcopy(entry))
    return cfg


def save_config(path: str | Path, cfg: dict) -> None:
    _atomic_write(Path(path), json.dumps(cfg, indent=2) + "\n")


def validate_config(cfg: Any) -> list[str]:
    """Every way ``cfg`` departs from the settings schema (the calibration block included); empty when it conforms."""
    errs: list[str] = []
    if not isinstance(cfg, dict) or cfg.get("schema") != CONFIG_SCHEMA or not isinstance(cfg.get("keys"), dict):
        return [f"the document is not a {CONFIG_SCHEMA} settings file"]
    for key, entry in cfg["keys"].items():
        where = f"keys/{key}"
        if key not in learned.KEYS:
            errs.append(f"{where}: not a model key")
        if not isinstance(entry, dict) or set(entry) != set(KEY_FIELDS):
            errs.append(f"{where}: fields must be exactly {', '.join(KEY_FIELDS)}")
            continue
        for name in ("steps", "batch"):
            if entry[name] is not None and not (isinstance(entry[name], int) and not isinstance(entry[name], bool) and entry[name] >= 1):
                errs.append(f"{where}/{name}: null or a positive integer")
        for name in ("warmup", "eval_every", "seed"):
            if not isinstance(entry[name], int) or isinstance(entry[name], bool) or entry[name] < (0 if name != "eval_every" else 1):
                errs.append(f"{where}/{name}: an integer")
        if not isinstance(entry["lr"], (int, float)) or not entry["lr"] > 0:
            errs.append(f"{where}/lr: a positive number")
        if entry["precision"] not in ("fp32", "bf16"):
            errs.append(f"{where}/precision: fp32 or bf16")
        block = entry["calibration"]
        if block is not None:
            if not isinstance(block, dict) or set(block) != set(CALIBRATION_FIELDS):
                errs.append(f"{where}/calibration: fields must be exactly {', '.join(CALIBRATION_FIELDS)}")
            elif not (isinstance(block["curve"], list) and all(isinstance(p, list) and len(p) == 2 for p in block["curve"])
                      and isinstance(block["steps"], int) and isinstance(block["s_cap"], int) and block["steps"] <= block["s_cap"]
                      and block["s_per_step"] > 0 and block["device"] in ("cpu", "cuda")):
                errs.append(f"{where}/calibration: malformed values")
            elif entry["steps"] is not None and entry["steps"] != block["steps"]:
                errs.append(f"{where}: steps {entry['steps']} differ from the calibration's {block['steps']}")
    return errs


def expected_steps(entry: dict, case_id: str) -> int | None:
    """The steps a finished model of ``case_id`` must have: the calibration case keeps its calibration model (``s_cap`` steps),
    every other case trains at the calibrated ``steps``."""
    block = entry.get("calibration")
    if block and block.get("case") == case_id:
        return int(block["s_cap"])
    return entry["steps"]


# --- the GPU gate ------------------------------------------------------------------------------------------------------------
class GpuGate:
    """Wait for free GPU memory before a CUDA model: poll every ``poll_s`` seconds while less than ``min_free`` bytes are free,
    give up after ``max_wait_s`` (the model is then recorded as ``gpu-busy``). The clock, the sleep and the memory reading are
    parameters so a test runs it with fakes; nothing here ever selects the CPU."""

    def __init__(self, min_free: int = 3 * GIB, poll_s: float = 30, max_wait_s: float = 1800, *,
                 mem_get_info: Callable[[], tuple[int, int]] | None = None, sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic) -> None:
        self.min_free, self.poll_s, self.max_wait_s = min_free, poll_s, max_wait_s
        self._mem, self._sleep, self._clock = mem_get_info, sleep, monotonic

    def _free(self) -> int:
        if self._mem is not None:
            return int(self._mem()[0])
        import torch

        return int(torch.cuda.mem_get_info()[0])

    def acquire(self) -> tuple[str, int]:
        """``("ok", free bytes)`` once enough is free, ``("gpu-busy", last free bytes)`` after the wait."""
        start = self._clock()
        while True:
            free = self._free()
            if free >= self.min_free:
                return "ok", free
            if self._clock() - start >= self.max_wait_s:
                return "gpu-busy", free
            self._sleep(self.poll_s)


# --- the training data -------------------------------------------------------------------------------------------------------
def _choose(samples: list[Sample], limit: int, seed: int) -> list[Sample]:
    if len(samples) <= limit:
        return samples
    pick = sorted(make_rng(seed).choice(len(samples), size=limit, replace=False))
    return [samples[i] for i in pick]


def load_fields(case: Case, source: dict, split: dict, tree: Tesela, which: str, limit: int, seed: int):
    """``(fields, domain)`` of a selection of the split: at most ``limit`` fields (a seeded choice, in selector order), read
    through the case's reader (memory maps stay maps); ``domain`` is the case's single Domain, or one Domain per field for a
    case whose samples each carry their own mesh. ``([], None)`` when the selection is empty."""
    chosen = _choose(sample_ids(split, source)[which], limit, seed)
    if not chosen:
        return [], None
    by_file: dict[str, list[Sample]] = {}
    for s in chosen:
        by_file.setdefault(s.file, []).append(s)
    fields: list[np.ndarray] = []
    domains: list = []
    domain = None
    for name, group in by_file.items():
        path = tree.raw_dir(source["dataset_id"]) / name
        if not path.is_file():
            raise preprocess.RawMissing(f"{name} is absent from the raw directory of {source['dataset_id']}: run ingest for the case first")
        if domain is None and not case.per_sample:
            domain = case.domain(path)
        for start in range(0, len(group), preprocess.BATCH):
            part = group[start:start + preprocess.BATCH]
            fields.extend(np.asarray(f, dtype=np.float32) for f in case.reader.read(path, [s.index for s in part]))
            if case.per_sample:
                domains.extend(case.domain_at(path, s.index) for s in part)
    return fields, (domains if case.per_sample else domain)


class _Data:
    """The training and validation fields of a case, read once for all the keys a run trains."""

    def __init__(self, case: Case, source: dict, split: dict, tree: Tesela, seed: int) -> None:
        limit = MAX_TRAIN_FIELDS_MESH if case.per_sample else MAX_TRAIN_FIELDS
        self.train, self.domain = load_fields(case, source, split, tree, "train", limit, seed)
        if not self.train:
            raise learned.NoLearnedKeys(f"{case.id}: the split has no train field to learn from")
        self.val, self.val_domain = load_fields(case, source, split, tree, "val", MAX_VAL_FIELDS, seed)
        self.per_sample = case.per_sample

    def fit_args(self) -> dict[str, Any]:
        kw: dict[str, Any] = {}
        if self.val:
            kw["val_samples"] = self.val
            if self.per_sample:
                kw["val_domains"] = self.val_domain
        return kw


# --- training one model -----------------------------------------------------------------------------------------------------
def write_manifest(path: Path, doc: dict) -> None:
    _atomic_write(path, json.dumps(doc, indent=2, sort_keys=True) + "\n")


def _fit(codec, data: _Data, settings: dict, device: str, *, steps: int, eval_every: int | None = None,
         seed: int | None = None) -> dict:
    return codec.fit(data.train, data.domain, steps=steps, batch=settings["batch"], lr=settings["lr"], warmup=settings["warmup"],
                     seed=settings["seed"] if seed is None else seed, device=device, eval_every=eval_every or settings["eval_every"],
                     precision=settings["precision"], **data.fit_args())


def _commit(codec, case: Case, key: str, split_hash: str, models_root: Path, manifests_dir: Path, restarts: int = 0) -> dict:
    """Write the weights, then the manifest: the weights go to a temporary name and are renamed when complete, the old manifest
    is removed before the weights it describes are replaced, and the new one is written last. Returns the manifest."""
    from teselado.learned import checkpoint

    final = weights_path(models_root, case.id, key)
    final.parent.mkdir(parents=True, exist_ok=True)
    part = final.with_name(final.name + ".part")
    try:
        ck = checkpoint.save_checkpoint(codec, part)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    engine = {"package": "teselado", "version": learned.installed_engine_version()}
    abi = learned.installed_training_abi(codec.id)
    if abi is not None:
        engine["training_abi"] = abi[0]
    doc = {"schema": "tesela.checkpoint/v1", "slot": "tokenizer", "method_id": codec.id, "case_id": case.id, "key": key,
           "architecture": ck.architecture, "training": {**ck.training, "split_sha256": split_hash, "restarts": restarts},
           "metrics": ck.metrics, "weights": {"file": final.name, "bytes": ck.bytes, "sha256": ck.sha256}, "engine": engine}
    try:
        contract.require(doc, "checkpoint-manifest", f"{case.id}/{key}")
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    target = manifest_path(manifests_dir, case.id, key)
    target.unlink(missing_ok=True)
    os.replace(part, final)
    write_manifest(target, doc)
    return doc


def _finished(case: Case, key: str, settings: dict, steps: int, split_hash: str, models_root: Path, manifests_dir: Path) -> bool:
    """A model is finished when its committed manifest validates and matches the current split, training fingerprint and
    settings (its fit seed is the settings seed plus its restarts), and its weights file is the one the manifest describes."""
    doc = load_manifest(manifest_path(manifests_dir, case.id, key))
    if doc is None or doc["case_id"] != case.id or doc.get("key") != key or doc["method_id"] != learned.KEYS[key]["codec"]:
        return False
    tr = doc["training"]
    if (tr["split_sha256"] != split_hash or learned.engine_mismatch(doc["engine"], doc["method_id"]) or tr["steps"] != steps
            or tr["lr"] != settings["lr"] or tr["seed"] != settings["seed"] + tr.get("restarts", 0)
            or tr["precision"] != settings["precision"]
            or (settings["batch"] is not None and tr["batch"] != settings["batch"])):
        return False
    weights = weights_path(models_root, case.id, key)
    if not weights.is_file() or weights.stat().st_size != doc["weights"]["bytes"]:
        return False
    return hashlib.sha256(weights.read_bytes()).hexdigest() == doc["weights"]["sha256"]


def _append_log(models_root: Path, entry: dict) -> None:
    path = log_path(models_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


def _entry(case: Case, key: str, status: str, steps: int | None, **more: Any) -> dict:
    base = {"case": case.id, "key": key, "status": status, "steps": steps, "seconds": 0.0, "peak_cuda_memory_bytes": None,
            "val_rel_l2": None, "free_gpu_bytes_at_start": None}
    return {**base, **more}


def _release_gpu(device: str) -> None:
    gc.collect()
    if device == "cuda":
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def _acquire(case: Case, key: str, steps: int | None, device: str, gate: GpuGate | None) -> tuple[int | None, dict | None]:
    """``(free bytes at start, None)`` once a model may start, or ``(None, gpu-busy entry)``. A CPU job has no gate."""
    if device != "cuda":
        return None, None
    gate = gate or GpuGate()
    status, free = gate.acquire()
    if status == "ok":
        return free, None
    return None, _entry(case, key, "gpu-busy", steps, free_gpu_bytes_at_start=free,
                        message=f"less than {gate.min_free / GIB:.0f} GiB of GPU memory was free for {gate.max_wait_s / 60:.0f} "
                                "minutes; the model was not trained")


def _train_model(case: Case, key: str, settings: dict, steps: int, data: _Data, split_hash: str, models_root: Path,
                 manifests_dir: Path, device: str, free_at_start: int | None, *,
                 eval_every: int | None = None, rules: Rules = Rules()) -> tuple[dict, dict | None]:
    """Train and release one model, fitting a stuck one again; returns its log entry and its training record (None unless
    trained)."""
    import torch

    cuda = device == "cuda" and torch.cuda.is_available()
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    t0 = time.perf_counter()
    codec = None
    discarded: list[dict] = []
    try:
        for restarts in range(rules.max_restarts + 1):
            codec = None
            _release_gpu(device)
            codec = learned.codec_for(key)
            record = _fit(codec, data, settings, device, steps=steps, eval_every=eval_every, seed=settings["seed"] + restarts)
            if not is_stuck(record, rules):
                break
            discarded.append(record)
        else:
            ends = "; ".join(f"first {r['curve'][0][1]:.5g}, best {min(v for _, v in r['curve']):.5g}" for r in discarded)
            entry = _entry(case, key, "stuck", steps, seconds=time.perf_counter() - t0, free_gpu_bytes_at_start=free_at_start,
                           restarts=restarts, discarded_curves=[r["curve"] for r in discarded],
                           message=f"the network never left its initial output in {len(discarded)} fits (validation relative L2: "
                                   f"{ends}); no model was released")
            return entry, None
        doc = _commit(codec, case, key, split_hash, models_root, manifests_dir, restarts)
        entry = _entry(case, key, "trained", steps, seconds=time.perf_counter() - t0, val_rel_l2=record["val_rel_l2"],
                       peak_cuda_memory_bytes=int(torch.cuda.max_memory_allocated()) if cuda else None,
                       free_gpu_bytes_at_start=free_at_start, device=device, n_train=record["n_train"], n_val=record["n_val"],
                       val_source=record["val_source"], selected_step=record["selected_step"], curve=record["curve"],
                       train_seconds=record["train_seconds"], eval_seconds=record["eval_seconds"],
                       weights_sha256=doc["weights"]["sha256"], restarts=restarts,
                       discarded_curves=[r["curve"] for r in discarded])
        if "val_rel_l2_mean" in record:
            entry["val_rel_l2_mean"] = record["val_rel_l2_mean"]
        return entry, record
    except torch.cuda.OutOfMemoryError as exc:
        entry = _entry(case, key, "oom", steps, seconds=time.perf_counter() - t0, free_gpu_bytes_at_start=free_at_start,
                       message=f"out of GPU memory: {str(exc).splitlines()[0] if str(exc) else 'no detail'}")
        return entry, None
    except Exception as exc:  # one model failing never stops the job: it is logged and the exit code says so
        entry = _entry(case, key, "failed", steps, seconds=time.perf_counter() - t0, free_gpu_bytes_at_start=free_at_start,
                       message=f"{type(exc).__name__}: {exc}")
        return entry, None
    finally:
        del codec
        _release_gpu(device)


def train_case(case: Case, source: dict, split: dict, split_hash: str, tree: Tesela, models_root: str | Path,
               manifests_dir: str | Path, config: dict, *, keys: list[str] | None = None, device: str = "cpu",
               force: bool = False, gate: GpuGate | None = None, log: Callable[[str], None] = _log,
               rules: Rules = Rules()) -> list[dict]:
    """Train the models of one case (all its keys, or ``keys``); returns the log entries, one per model asked for, which are also
    appended to the train log. A finished model is skipped unless ``force``; a model that cannot train (steps not calibrated,
    GPU busy, out of memory, stuck after every restart, a failure) is recorded and the job goes on. A case with no learned model, or a key it does not
    train, is an error before anything runs; a missing raw file stops with the ingest message."""
    keys = learned.check_keys(case, keys)
    models_root, manifests_dir = Path(models_root), Path(manifests_dir)
    entries: list[dict] = []
    data: _Data | None = None
    for key in keys:
        settings = config["keys"][key]
        steps = expected_steps(settings, case.id)
        if steps is None:
            entry = _entry(case, key, "failed", None,
                           message=f"steps for {key} is null: measure it first with `run.py calibrate <case> --device cuda --keys {key}`")
        elif not force and _finished(case, key, settings, steps, split_hash, models_root, manifests_dir):
            entry = _entry(case, key, "skipped", steps, message="a finished checkpoint of this split, engine and steps exists")
        else:
            if data is None:
                data = _Data(case, source, split, tree, settings["seed"])
            free, entry = _acquire(case, key, steps, device, gate)
            if entry is None:
                entry, _ = _train_model(case, key, settings, steps, data, split_hash, models_root, manifests_dir, device, free,
                                        rules=rules)
        _append_log(models_root, entry)
        log(f"train {case.id}/{key}: {entry['status']}" + (f" ({entry['message']})" if entry.get("message") and entry["status"] != "skipped" else "")
            + (f", {entry['steps']} steps, val rel L2 {entry['val_rel_l2']:.4g}, {entry['seconds']:.0f} s" if entry["status"] == "trained" else ""))
        entries.append(entry)
    return entries


def exit_code(entries: list[dict]) -> int:
    """0 when every model is trained or skipped, else 1."""
    return 0 if all(e["status"] in OK_STATUSES for e in entries) else 1


def failure_report(entries: list[dict]) -> str:
    """One line per model that is neither trained nor skipped."""
    return "\n".join(f"{e['case']}/{e['key']}: {e['status']}" + (f" ({e['message']})" if e.get("message") else "")
                     for e in entries if e["status"] not in OK_STATUSES)


# --- the calibration --------------------------------------------------------------------------------------------------------
def s_cap(s_per_step: float, cap_minutes: float, rules: Rules = Rules()) -> int:
    """The steps a ``cap_minutes`` budget buys at ``s_per_step`` seconds a step, in whole ``unit`` steps, clamped."""
    steps = math.floor(cap_minutes * 60.0 / s_per_step / rules.unit) * rules.unit
    return int(min(rules.s_cap_max, max(rules.s_cap_min, steps)))


def plateau_step(curve: list[list[float]], rules: Rules = Rules()) -> int:
    """The first curve step whose relative L2 is at most ``plateau_tol`` times the curve's minimum."""
    best = min(v for _, v in curve)
    return int(next(s for s, v in curve if v <= rules.plateau_tol * best))


def chosen_steps(plateau: int, s_cap: int, rules: Rules = Rules()) -> int:
    """The plateau rounded up to the evaluation grid, at least ``min_steps``, at most ``s_cap``."""
    return int(min(s_cap, max(rules.min_steps, math.ceil(plateau / rules.unit) * rules.unit)))


def calibrate_case(case: Case, source: dict, split: dict, split_hash: str, tree: Tesela, models_root: str | Path,
                   manifests_dir: str | Path, config_path: str | Path, *, keys: list[str] | None = None, device: str = "cuda",
                   cap_minutes: float = 20.0, rules: Rules = Rules(), gate: GpuGate | None = None,
                   log: Callable[[str], None] = _log) -> list[dict]:
    """Measure the step budget of each key on ``case`` and write it into the settings file ``config_path``.

    Per key: a timing fit of ``timing_steps`` gives ``s_per_step``; ``s_cap`` steps fit the cap; a fit of ``s_cap`` steps
    evaluated every ``unit`` gives the curve, whose plateau sets ``steps``. That last fit is kept as the case's released model
    (its steps are ``s_cap``) with its manifest and its line in the train log. The file is rewritten after every key, so an
    interrupted calibration keeps the keys it finished. Returns the log entries of the kept models."""
    import torch

    keys = learned.check_keys(case, keys)
    models_root, manifests_dir, config_path = Path(models_root), Path(manifests_dir), Path(config_path)
    cfg = load_config(config_path)
    data: _Data | None = None
    out: list[dict] = []
    for key in keys:
        settings = cfg["keys"][key]
        if data is None:
            data = _Data(case, source, split, tree, settings["seed"])
        free, busy = _acquire(case, key, None, device, gate)
        if busy is not None:
            _append_log(models_root, busy)
            out.append(busy)
            continue
        timing = _fit(learned.codec_for(key), data, settings, device, steps=rules.timing_steps, eval_every=rules.timing_steps)
        _release_gpu(device)
        per_step = timing["train_seconds"] / rules.timing_steps
        cap = s_cap(per_step, cap_minutes, rules)
        log(f"calibrate {case.id}/{key}: {per_step * 1000:.1f} ms a step, cap {cap} steps")
        entry, record = _train_model(case, key, settings, cap, data, split_hash, models_root, manifests_dir, device, free,
                                     eval_every=rules.unit, rules=rules)
        _append_log(models_root, entry)
        out.append(entry)
        if record is None:
            log(f"calibrate {case.id}/{key}: {entry['status']} ({entry.get('message')}); the key keeps its settings")
            continue
        plateau = plateau_step(record["curve"], rules)
        steps = chosen_steps(plateau, cap, rules)
        settings["steps"] = steps
        settings["calibration"] = {"case": case.id, "device": device, "torch": torch.__version__,
                                   "cuda": torch.version.cuda if device == "cuda" else None, "s_per_step": per_step,
                                   "s_cap": cap, "curve": record["curve"], "plateau": plateau, "steps": steps}
        save_config(config_path, cfg)
        log(f"calibrate {case.id}/{key}: plateau {plateau}, steps {steps}, val rel L2 {record['val_rel_l2']:.4g}")
    return out

