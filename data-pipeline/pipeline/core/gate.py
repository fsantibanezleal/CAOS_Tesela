"""The measured lane gate (ADR-0054), per artifact. A recovery fixture may be replayed LIVE in the browser iff its
binary is small and the Python run of what the browser computes for the whole field (the decode and the errors of every
region over its offsets; the projection for a projection fixture) fits the interaction budget (the engine is pure numpy);
a bundle and its binary hold what the encoders produced offline, so they are PRECOMPUTE. The verdict and the budgets go
into the manifest, and scripts/check_artifacts.py fails on a mislabelled lane. The measured run time decides the lane
and is not stored: a committed manifest is a pure function of its inputs, the live runtime is measured in the browser."""
from __future__ import annotations

import statistics
import time
from typing import Callable

RUN_MS_GATE = 1500.0
BINARY_BYTES_GATE = 8 * 1024 * 1024


def _gate(lane: str, bytes_: int, reasons: list[str]) -> dict:
    return {"lane": lane, "pure_python": True, "wheels": ["numpy"], "trace_bytes": int(bytes_),
            "run_ms_budget": RUN_MS_GATE, "trace_bytes_budget": BINARY_BYTES_GATE, "reasons": reasons}


def classify_recovery(*, binary_bytes: int, run_ms: float) -> dict:
    reasons: list[str] = []
    if run_ms > RUN_MS_GATE:
        reasons.append(f"the recovery exceeds the {RUN_MS_GATE:.0f} ms budget")
    if binary_bytes > BINARY_BYTES_GATE:
        reasons.append(f"the binary is over the {BINARY_BYTES_GATE} bytes budget")
    return _gate("precompute" if reasons else "live", binary_bytes, reasons)


def classify_bundle(*, bytes_: int) -> dict:
    return _gate("precompute", bytes_, ["the encoders run offline"])


def classify_binary(*, bytes_: int) -> dict:
    return _gate("precompute", bytes_, ["the encoders run offline"])


def measure_ms(fn: Callable[[], object], *, repeats: int = 5) -> float:
    """Median wall time of ``repeats`` calls after one warm-up call, in milliseconds."""
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    fn()
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return float(statistics.median(times))
