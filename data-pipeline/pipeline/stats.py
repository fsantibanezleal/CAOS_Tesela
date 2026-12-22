"""The statistics of the method matrix: bootstrap intervals of a median, the paired comparison of two rows (median ratio of
bits and a two-sided Wilcoxon signed-rank p) and the bilingual sentences that carry measured numbers.

Medians over the held-out fields come with a 95% percentile interval of 2000 bootstrap resamples drawn from a seeded generator
(a fresh one per call, so a value never depends on the call order). A set of one field has no interval: the median is the point
itself and the cell says so (``interval_reason``). A paired comparison of fewer than two fields has no Wilcoxon p (null, with its
reason); a comparison whose pairs are all equal has p = 1, with its reason, and never raises.
"""
from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from scipy import stats as scipy_stats

N_RESAMPLES = 2000      # bootstrap resamples per interval
BOOTSTRAP_SEED = 0
INTERVAL = (2.5, 97.5)  # percentiles of the 95% interval
SIG_DIGITS = 3          # timings carry three significant digits: more are noise

ONE_FIELD = {"en": "One held-out field: the interval is the value itself.",
             "es": "Un solo campo reservado: el intervalo es el propio valor."}
FEW_PAIRS = {"en": "Fewer than two fields are paired: no Wilcoxon test.",
             "es": "Hay menos de dos campos pareados: no hay prueba de Wilcoxon."}
EQUAL_PAIRS = {"en": "Every pair is equal: the Wilcoxon test has no differences, so p is 1.",
               "es": "Todos los pares son iguales: la prueba de Wilcoxon no tiene diferencias, así que p vale 1."}


def sig3(x: float) -> float:
    """Three significant digits (timings: more digits are noise)."""
    return float(f"{x:.{SIG_DIGITS}g}")


def bootstrap_ci(values: list[float]) -> dict[str, float]:
    """Median and 95% percentile interval of the median over bootstrap resamples; a fresh seeded generator per call."""
    v = np.asarray(values, dtype=np.float64)
    med = float(np.median(v))
    if v.size == 1:
        return {"median": med, "ci_low": med, "ci_high": med}
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    meds = np.median(v[rng.integers(0, v.size, size=(N_RESAMPLES, v.size))], axis=1)
    lo, hi = np.percentile(meds, INTERVAL)
    return {"median": med, "ci_low": float(lo), "ci_high": float(hi)}


def ci(values: list[float], *, digits3: bool = False) -> dict[str, float]:
    out = bootstrap_ci(values)
    return {k: sig3(v) for k, v in out.items()} if digits3 else out


def text(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


def num(x: float, es: bool = False) -> str:
    """A number as the sentences print it: four significant digits, a decimal comma in Spanish."""
    s = f"{x:.4g}"
    return s.replace(".", ",") if es else s


def say(en: str, es: str, **values: Any) -> dict[str, str]:
    """A bilingual sentence from two templates and the values they share: a float is printed with a point in English and a decimal
    comma in Spanish; an int, a string stays as it is."""
    def fmt(es_side: bool) -> dict[str, str]:
        return {k: (num(v, es_side) if isinstance(v, float) else str(v)) for k, v in values.items()}

    return {"en": en.format(**fmt(False)), "es": es.format(**fmt(True))}


def compare(case_id: str, tag: str, method_a: str, rows_a: list[dict], method_b: str, rows_b: list[dict]) -> dict | None:
    """Paired by field: median of bits(a) / bits(b) and the two-sided Wilcoxon signed-rank p on the bits; None when no field is in
    both rows. Fewer than two pairs give p null and a reason; equal bits in every pair give p = 1 and a reason."""
    by_b = {r["sample_id"]: r for r in rows_b}
    pairs = [(r["payload_bits"], by_b[r["sample_id"]]["payload_bits"]) for r in rows_a if r["sample_id"] in by_b]
    if not pairs:
        return None
    a = np.array([p[0] for p in pairs], dtype=np.float64)
    b = np.array([p[1] for p in pairs], dtype=np.float64)
    reason: dict[str, str] | None = None
    p: float | None
    if len(pairs) < 2:
        p, reason = None, dict(FEW_PAIRS)
    elif not np.any(a - b != 0):
        p, reason = 1.0, dict(EQUAL_PAIRS)
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = min(1.0, max(0.0, float(scipy_stats.wilcoxon(a, b, alternative="two-sided").pvalue)))
    return {"case_id": case_id, "bound": tag, "method_a": method_a, "method_b": method_b, "n": len(pairs),
            "median_ratio": float(np.median(a / b)), "wilcoxon_p": p, "reason": reason}
