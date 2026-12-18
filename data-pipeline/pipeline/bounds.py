"""The error bounds a case is measured at. A bound is a relative tolerance of the training range; it fixes the absolute
bound eps, the tolerance tau on every 16 x 16 block integral (one hundredth of what eps allows over a full block) and
the decoder tolerance delta the certified recovery records."""
from __future__ import annotations

import math
from dataclasses import dataclass

BLOCK = 16
TAU_SHARE = 0.01


def tag_of(rel: float) -> str:
    """``1e-3`` -> ``e1e-3``."""
    mantissa, exponent = f"{rel:e}".split("e")
    mantissa = mantissa.rstrip("0").rstrip(".")
    return f"e{mantissa}e{int(exponent)}"


@dataclass(frozen=True)
class Bound:
    tag: str
    rel: float
    eps: float
    tau: float
    delta: float

    @classmethod
    def make(cls, tag: str, rel: float, *, span: float, spacing: tuple[float, ...]) -> "Bound":
        if not (math.isfinite(span) and span > 0):
            raise ValueError(f"the value range must be positive and finite, got {span}")
        eps = rel * span
        w_block = float(BLOCK ** len(spacing)) * math.prod(spacing)
        tau = TAU_SHARE * eps * w_block
        delta = min(1e-6 * span, 1e-3 * eps)
        return cls(tag, rel, eps, tau, delta)
