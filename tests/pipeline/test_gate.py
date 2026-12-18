"""The lane gate of the artifacts (core/gate.py): measured, never declared."""
from __future__ import annotations

import numpy as np
import pytest

from pipeline.core import gate


def test_a_small_fast_recovery_is_live() -> None:
    g = gate.classify_recovery(binary_bytes=2_000_000, run_ms=40.0)
    assert g["lane"] == "live" and g["reasons"] == [] and g["pure_python"] is True and g["wheels"] == ["numpy"]
    assert g["trace_bytes"] == 2_000_000 and g["run_ms_budget"] == 1500.0 and g["trace_bytes_budget"] == 8 * 1024 * 1024


def test_a_recovery_over_8_mb_is_precompute_with_the_reason() -> None:
    g = gate.classify_recovery(binary_bytes=8 * 1024 * 1024 + 1, run_ms=10.0)
    assert g["lane"] == "precompute" and any("8" in r and "bytes" in r for r in g["reasons"])


def test_a_slow_recovery_is_precompute_with_the_reason() -> None:
    g = gate.classify_recovery(binary_bytes=1000, run_ms=1500.5)
    assert g["lane"] == "precompute" and any("1500" in r for r in g["reasons"])
    assert gate.classify_recovery(binary_bytes=1000, run_ms=1500.0)["lane"] == "live"


def test_the_measured_time_is_not_stored() -> None:
    g = gate.classify_recovery(binary_bytes=1000, run_ms=12.345)
    assert "12.345" not in repr(g) and "run_ms" not in g


def test_a_bundle_is_precompute_because_the_encoders_run_offline() -> None:
    g = gate.classify_bundle(bytes_=5000)
    assert g["lane"] == "precompute" and g["reasons"] == ["the encoders run offline"] and g["trace_bytes"] == 5000


def test_the_binary_is_precompute_data() -> None:
    g = gate.classify_binary(bytes_=1_800_000)
    assert g["lane"] == "precompute" and g["trace_bytes"] == 1_800_000


def test_the_projection_time_is_a_median_of_five_after_a_warm_up() -> None:
    calls = []

    def fake() -> None:
        calls.append(1)

    ms = gate.measure_ms(fake, repeats=5)
    assert len(calls) == 6 and ms >= 0.0 and np.isfinite(ms)
    with pytest.raises(ValueError):
        gate.measure_ms(fake, repeats=0)
