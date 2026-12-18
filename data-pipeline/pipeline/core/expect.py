"""The numeric expectations of a case, checked at bake time.

An expectation written only as prose can be wrong for months without anyone noticing, so every case states its expected
range for named measured values; the bake fails on a value outside its range and the manifest carries the ranges so the
web can judge what it shows against them. Keys are ``<metric>.<method>``; a ``bpv`` range excludes its lower end (a
description of no bits is a defect, not a rate).
"""
from __future__ import annotations

import math


class ExpectationError(ValueError):
    """A measured value fell outside the range its case declares."""


def check(case_id: str, expect: dict[str, tuple[float, float]], values: dict[str, float]) -> dict[str, list[float]]:
    """Return the ranges as written to the manifest; raise ExpectationError naming every value out of range."""
    if not expect:
        raise ExpectationError(f"{case_id}: no expected range declared (every case states what a reader should see)")
    ranges: dict[str, list[float]] = {}
    bad: list[str] = []
    for name in sorted(expect):
        if name not in values:
            raise ExpectationError(f"{case_id}: unmeasured expected value {name!r} (measured: {', '.join(sorted(values))})")
        lo, hi = expect[name]
        if lo > hi:
            raise ExpectationError(f"{case_id}: empty range for {name}: [{lo}, {hi}]")
        ranges[name] = [float(lo), float(hi)]
        v = values[name]
        if not math.isfinite(v):
            bad.append(f"{name}={v} is not finite")
            continue
        inside = (lo < v if name.startswith("bpv.") else lo <= v) and v <= hi
        if not inside:
            bad.append(f"{name}={v:.6g} outside [{float(lo)}, {float(hi)}]")
    if bad:
        raise ExpectationError(f"{case_id}: " + "; ".join(bad))
    return ranges
