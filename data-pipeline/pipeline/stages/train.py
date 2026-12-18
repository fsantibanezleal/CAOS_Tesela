"""The train stage (boundary checkpoint-manifest): fit the baseline tokenizer of a case on patches of its training split
and keep the state in the models root with its SHA-256. The learned tokenizers are another unit's; this stage never
touches a GPU. The checkpoint manifests a released tokenizer commits (models/tokenizer/<case_id>.json) are validated here
so the inference side can choose between the released checkpoint and the baseline."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from ..cases.base import Case
from ..io import contract
from ..model import baseline
from ..roots import Tesela
from . import preprocess
from .split import sample_ids

PATCH_FIELDS = 500  # fields the fit reads; each yields an equal share of the patch budget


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


def released(case_id: str, repo_models: str | Path) -> dict | None:
    """The released checkpoint manifest of a case, or None (the baseline then answers)."""
    return load_manifest(Path(repo_models) / "tokenizer" / f"{case_id}.json")

