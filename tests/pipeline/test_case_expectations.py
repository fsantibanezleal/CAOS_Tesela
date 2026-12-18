"""The expectations of a case (core/expect.py): a measured value outside its range fails the bake, naming it."""
from __future__ import annotations

import pytest

from pipeline import registry
from pipeline.core.expect import ExpectationError, check

GOOD = {"max_err_over_eps.lorenzo": 0.9, "bpv.lorenzo": 3.2}


def test_a_value_inside_every_range_returns_the_ranges_for_the_manifest() -> None:
    ranges = check("trl2d", {"max_err_over_eps.lorenzo": (0.0, 1.0), "bpv.lorenzo": (0.0, 32.0)}, GOOD)
    assert ranges == {"bpv.lorenzo": [0.0, 32.0], "max_err_over_eps.lorenzo": [0.0, 1.0]}


def test_a_value_outside_its_range_is_named_with_the_case() -> None:
    with pytest.raises(ExpectationError, match=r"trl2d: max_err_over_eps\.lorenzo=1\.5 outside \[0\.0, 1\.0\]"):
        check("trl2d", {"max_err_over_eps.lorenzo": (0.0, 1.0)}, {"max_err_over_eps.lorenzo": 1.5})


def test_every_value_out_of_range_is_listed() -> None:
    with pytest.raises(ExpectationError) as e:
        check("t", {"a": (0.0, 1.0), "b": (0.0, 1.0)}, {"a": 2.0, "b": -1.0})
    assert "a=2" in str(e.value) and "b=-1" in str(e.value)


def test_a_bits_per_value_of_zero_is_outside_the_open_interval() -> None:
    with pytest.raises(ExpectationError, match=r"bpv\.lorenzo=0"):
        check("t", {"bpv.lorenzo": (0.0, 32.0)}, {"bpv.lorenzo": 0.0})
    assert check("t", {"bpv.lorenzo": (0.0, 32.0)}, {"bpv.lorenzo": 32.0})


def test_a_non_finite_value_fails() -> None:
    with pytest.raises(ExpectationError, match="not finite"):
        check("t", {"a": (0.0, 1.0)}, {"a": float("nan")})


def test_a_case_without_expectations_or_with_an_unmeasured_metric_fails() -> None:
    with pytest.raises(ExpectationError, match="no expected range"):
        check("t", {}, GOOD)
    with pytest.raises(ExpectationError, match="unmeasured"):
        check("t", {"bpv.sz3": (0.0, 32.0)}, GOOD)
    with pytest.raises(ExpectationError, match="empty range"):
        check("t", {"a": (2.0, 1.0)}, {"a": 1.5})


def test_every_registered_case_declares_expectations() -> None:
    for case in registry.list_cases():
        assert case.expect, case.id
