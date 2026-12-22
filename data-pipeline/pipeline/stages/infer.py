"""The infer stage: which tokenizer answers a case and what it reconstructs. A released checkpoint (a valid manifest in
models/tokenizer/<case_id>/<key>.json whose weights are in the models root) is loaded with its hashes checked; without one, or
with a stale one, the baseline answers and the loader says why. The baseline's reconstruction of the held-out fields is a
headline number of the case."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..io import contract
from ..model import baseline, learned
from ..roots import RootError, models_root as _models_root
from . import train

SLOT = "tokenizer"
FULL_KEY = "tessellation"  # the model whose checkpoint makes a case's learned descriptions "real"
MODELS_REPO = Path(__file__).resolve().parents[3] / "models"  # the committed checkpoint manifests live in models/tokenizer


def baseline_rel_l2(tok: baseline.Tokenizer, fields: list[np.ndarray]) -> float:
    """Relative L2 error of the baseline's full reconstruction of the patches of ``fields``."""
    num = den = 0.0
    for f in fields:
        for patch in baseline.cut_patches(f, tok.patch):
            rec = tok.decode(tok.encode(patch)).astype(np.float64)
            num += float(np.sum((rec - patch) ** 2))
            den += float(np.sum(patch.astype(np.float64) ** 2))
    return float(np.sqrt(num / den)) if den > 0 else 0.0


def load_baseline(path: str | Path) -> baseline.Tokenizer:
    return baseline.load(path)


def _sentence(text: str) -> str:
    return " ".join(text.split()).rstrip(".") + "."


def load_released(case_id: str, key: str, manifests_dir: str | Path, models_root: str | Path, *,
                  splits_dir: str | Path | None = None):
    """The released codec of one model of a case, or the reason it cannot be used: ``(codec, None)`` or ``(None, reason)``.

    Never raises for these causes: the manifest is absent or invalid, it is for another case or key, it was trained on another
    split than the committed one, it was written by another engine version than the installed one, the weights file is
    absent, or its size or hash differs from the manifest's (the engine's own refusal). The reason is one sentence naming the
    cause and the file; the caller answers with the baseline and keeps it for the Benchmark label."""
    mpath = Path(manifests_dir) / case_id / f"{key}.json"
    name = mpath.name
    if not mpath.is_file():
        return None, _sentence(f"The checkpoint manifest {name} is absent from the manifests of {case_id}, so no released {key} model exists")
    try:
        doc = json.loads(mpath.read_text(encoding="utf-8"))
        errs = contract.validate(doc, "checkpoint-manifest")
    except (OSError, ValueError) as exc:
        doc, errs = None, [f"it cannot be read as JSON ({exc})"]
    if errs:
        return None, _sentence(f"The checkpoint manifest {name} is not valid: {errs[0]}")
    if doc["case_id"] != case_id or doc.get("key") != key:
        return None, _sentence(f"The checkpoint manifest {name} is for case {doc['case_id']} and key {doc.get('key')}, "
                               f"not for case {case_id} and key {key}")
    try:
        committed = train.split_sha256(case_id, splits_dir)
    except OSError as exc:
        return None, _sentence(f"The split manifest of {case_id} cannot be read ({exc.strerror or exc}), so {name} cannot be checked against it")
    if doc["training"]["split_sha256"] != committed:
        return None, _sentence(f"The checkpoint manifest {name} was trained on another split: its split_sha256 differs from the "
                               "committed split manifest")
    installed = learned.installed_engine_version()
    if doc["engine"]["version"] != installed:
        return None, _sentence(f"The checkpoint manifest {name} was written by teselado {doc['engine']['version']} and the installed "
                               f"engine is {installed}")
    weights = Path(models_root) / "tesela" / case_id / key / doc["weights"]["file"]
    if not weights.is_file():
        return None, _sentence(f"The weights file {weights.name} named by {name} is absent from the models root")
    try:
        from teselado.learned import checkpoint

        return checkpoint.load_checkpoint(weights, doc["weights"]["sha256"], doc["weights"]["bytes"]), None
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        return None, _sentence(f"The weights file {weights.name} is refused: {exc}")


def model_status(case_id: str, *, manifests_dir: str | Path | None = None, models_root: str | Path | None = None,
                 splits_dir: str | Path | None = None) -> tuple[dict[str, str], str | None]:
    """``({"tokenizer": "real"|"baseline"}, reason)``: ``real`` when the case's tessellation checkpoint loads, else ``baseline``
    with the loader's reason (None for a case that has no learned model, which keeps the baseline of the skeleton)."""
    from .. import registry

    try:
        case = registry.get_case(case_id)
    except KeyError:
        return {SLOT: "baseline"}, None
    if FULL_KEY not in learned.keys_for(case):
        return {SLOT: "baseline"}, None
    try:
        root = Path(models_root) if models_root else _models_root()
    except RootError as exc:
        return {SLOT: "baseline"}, _sentence(f"No models root is configured ({exc})")
    codec, reason = load_released(case_id, FULL_KEY, Path(manifests_dir) if manifests_dir else MODELS_REPO / "tokenizer", root,
                                  splits_dir=splits_dir)
    return ({SLOT: "real"}, None) if codec is not None else ({SLOT: "baseline"}, reason)


def models_used(case_id: str | None = None, **where) -> dict[str, str]:
    """What answered the model slot of a bake of ``case_id``: ``real`` when the case's tessellation checkpoint loads, else
    ``baseline`` (also for a case with no learned keys and when no case is named)."""
    return {SLOT: "baseline"} if case_id is None else model_status(case_id, **where)[0]
