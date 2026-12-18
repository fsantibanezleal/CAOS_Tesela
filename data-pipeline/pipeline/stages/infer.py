"""The infer stage: which tokenizer answers a case and what it reconstructs. This build answers with the baseline and the
case manifest says ``baseline``; the loader of a released checkpoint (a valid manifest in models/tokenizer/) belongs with
its trainer. The baseline's reconstruction of the held-out fields is a headline number of the case."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..model import baseline

SLOT = "tokenizer"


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


def models_used() -> dict[str, str]:
    """What answered the model slot of this bake. A released checkpoint is loaded by its own trainer's package; this build
    answers with the baseline and the case manifest says so."""
    return {SLOT: "baseline"}
