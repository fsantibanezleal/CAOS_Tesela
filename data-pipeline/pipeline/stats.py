"""The statistics of the method matrix: bootstrap intervals of a median, the paired comparison of two rows (median ratio of
bits and a two-sided Wilcoxon signed-rank p) and the bilingual sentences that carry measured numbers.

The unit of evidence is the independent run (one simulation or trajectory, one draw, one time step of a reanalysis subsampled
in time, one volume), not the field: the fields of one simulation resemble each other. Every value therefore arrives with the run
id of its field, and there is no default for it.

Medians over the held-out fields come with a 95% percentile interval of 2000 bootstrap resamples of the runs, drawn from a seeded
generator (a fresh one per call, so a value never depends on the call order): as many runs as there are, with replacement, every
field of a drawn run (a run drawn twice counts twice), the median of the pooled fields. With one field per run these are the draws
of a field bootstrap. A set of one field has no interval: the median is the point itself and the cell says so
(``interval_reason``). A set of several fields of one run (the blocks of one volume) resamples its fields, so the interval
describes that run and no other.

A paired comparison takes one pair per run for the Wilcoxon test, the means of the bits of the run's paired fields; the median
ratio stays over the paired fields. Fewer than two runs paired give no p (null, with its reason); pairs that are all equal give
p = 1, with its reason, and never raise.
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
ONE_RUN = {"en": "All held-out fields are blocks of one volume (one run): the interval resamples those fields and describes that run, "
                 "not others.",
           "es": "Todos los campos reservados son bloques de un solo volumen (una sola corrida): el intervalo remuestrea esos campos y "
                 "describe esa corrida, no otras."}
FEW_PAIRS = {"en": "Fewer than two fields are paired: no Wilcoxon test.",
             "es": "Hay menos de dos campos pareados: no hay prueba de Wilcoxon."}
ONE_RUN_PAIRS = {"en": "All paired fields come from one run: the test takes one pair per run, so there is no Wilcoxon test.",
                 "es": "Todos los campos pareados vienen de una sola corrida: la prueba toma un par por corrida, así que no hay prueba "
                       "de Wilcoxon."}
EQUAL_PAIRS = {"en": "Every run pair is equal: the Wilcoxon test has no differences, so p is 1.",
               "es": "Todos los pares por corrida son iguales: la prueba de Wilcoxon no tiene diferencias, así que p vale 1."}


def sig3(x: float) -> float:
    """Three significant digits (timings: more digits are noise)."""
    return float(f"{x:.{SIG_DIGITS}g}")


def run_groups(runs: list[str]) -> list[list[int]]:
    """The row indices of each run, the runs in the order of their first appearance."""
    groups: dict[str, list[int]] = {}
    for i, r in enumerate(runs):
        groups.setdefault(r, []).append(i)
    return list(groups.values())


def bootstrap_ci(values: list[float], runs: list[str]) -> dict[str, float]:
    """Median and 95% percentile interval of the median over bootstrap resamples of the runs (``runs[i]`` is the run id of
    ``values[i]``); a fresh seeded generator per call."""
    if len(runs) != len(values):
        raise ValueError(f"one run id per value: {len(values)} values, {len(runs)} run ids")
    v = np.asarray(values, dtype=np.float64)
    med = float(np.median(v))
    if v.size == 1:
        return {"median": med, "ci_low": med, "ci_high": med}
    groups = run_groups(runs)
    if len(groups) == 1:  # one run: its fields are all there is to resample
        groups = [[i] for i in range(v.size)]
    owner = np.empty(v.size, dtype=np.int64)
    for g, members in enumerate(groups):
        owner[members] = g
    n = len(groups)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = rng.integers(0, n, size=(N_RESAMPLES, n))
    times = np.bincount((draws + n * np.arange(N_RESAMPLES)[:, None]).ravel(), minlength=N_RESAMPLES * n).reshape(N_RESAMPLES, n)
    # the median of a resample is read from the sorted values weighted by how often their run was drawn
    order = np.argsort(v, kind="stable")
    below = np.cumsum(times[:, owner[order]], axis=1)
    total = below[:, -1:]
    lower = v[order][np.argmax(below > (total - 1) // 2, axis=1)]
    upper = v[order][np.argmax(below > total // 2, axis=1)]
    lo, hi = np.percentile((lower + upper) / 2.0, INTERVAL)
    return {"median": med, "ci_low": float(lo), "ci_high": float(hi)}


def ci(values: list[float], runs: list[str], *, digits3: bool = False) -> dict[str, float]:
    out = bootstrap_ci(values, runs)
    return {k: sig3(v) for k, v in out.items()} if digits3 else out


def n_runs(rows: list[dict]) -> int:
    """The distinct runs behind a set of records."""
    return len({r["run"] for r in rows})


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
    """Paired by field: median of bits(a) / bits(b); the two-sided Wilcoxon signed-rank p on one pair per run, the mean bits of the
    run's paired fields; None when no field is in both rows. One paired field, or fields of one run only, give p null and a
    reason; run pairs that are all equal give p = 1 and a reason."""
    by_b = {r["sample_id"]: r for r in rows_b}
    pairs = [(r["run"], r["payload_bits"], by_b[r["sample_id"]]["payload_bits"]) for r in rows_a if r["sample_id"] in by_b]
    if not pairs:
        return None
    a = np.array([p[1] for p in pairs], dtype=np.float64)
    b = np.array([p[2] for p in pairs], dtype=np.float64)
    groups = run_groups([p[0] for p in pairs])
    run_a = np.array([a[g].mean() for g in groups])
    run_b = np.array([b[g].mean() for g in groups])
    reason: dict[str, str] | None = None
    p: float | None
    if len(pairs) < 2:
        p, reason = None, dict(FEW_PAIRS)
    elif len(groups) < 2:
        p, reason = None, dict(ONE_RUN_PAIRS)
    elif not np.any(run_a - run_b != 0):
        p, reason = 1.0, dict(EQUAL_PAIRS)
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = min(1.0, max(0.0, float(scipy_stats.wilcoxon(run_a, run_b, alternative="two-sided").pvalue)))
    return {"case_id": case_id, "bound": tag, "method_a": method_a, "method_b": method_b, "n": len(pairs), "n_runs": len(groups),
            "median_ratio": float(np.median(a / b)), "wilcoxon_p": p, "reason": reason}
