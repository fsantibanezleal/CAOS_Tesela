"""Expected ranges (core/expect.py): a measured value outside its case's range fails the bake, with its name, and every
registered case states its ranges."""
import pytest
from pipeline import registry
from pipeline.core.expect import ExpectationError, check


def test_every_registered_case_declares_ranges_for_what_it_guarantees():
    for case in registry.list_cases():
        assert case.expect, case.id
        for method in case.methods:
            assert f"bpv.{method}" in case.expect, (case.id, method)


def test_every_measured_cell_of_a_bake_meets_its_declared_range(tmp_path):
    from pipeline import fixtures
    from pipeline.stages import evaluate

    world = fixtures.sandbox(tmp_path)
    ranges = evaluate.check_expectations(world.case, world.results)
    assert ranges and all(lo <= hi for lo, hi in ranges.values())
    assert set(world.manifest["expect"]) == set(world.case.expect)


def test_a_value_outside_its_range_is_named():
    with pytest.raises(ExpectationError, match=r"integral_err_over_tau\.certified=1\.5 outside \[0\.0, 1\.0\]"):
        check("c", {"integral_err_over_tau.certified": (0.0, 1.0)}, {"integral_err_over_tau.certified": 1.5})


def test_adversarial_a_case_without_expectations_or_with_an_unmeasured_value_fails():
    with pytest.raises(ExpectationError, match="no expected range"):
        check("c", {}, {"bpv.lorenzo": 1.0})
    with pytest.raises(ExpectationError, match="unmeasured expected value 'bpv.sz3'"):
        check("c", {"bpv.sz3": (0.0, 32.0)}, {"bpv.lorenzo": 1.0})
