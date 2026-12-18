"""The analytic oracles (data-pipeline/pipeline/oracles.py): a constant field and an affine ramp, whose answers need no
codec. The notebooks import the same module."""
from __future__ import annotations

import numpy as np
import pytest
from pipeline import methods, oracles


@pytest.mark.parametrize("method_id", methods.ids())
def test_every_method_decodes_a_constant_field_within_eps(method_id):
    r = oracles.constant_field(method_id, 4.5, (32, 48))
    assert r["finite"] and r["n_regions"] == 6
    if methods.get(method_id).bound_guaranteed:
        assert r["max_err_over_eps"] <= 1.0


def test_the_certified_recovery_conserves_the_integrals_of_a_constant_field():
    for value in (0.0, -3.0, 1e3):
        r = oracles.constant_field("certified", value, (32, 32))
        assert r["max_err_over_eps"] <= 1.0 and r["integral_err_over_tau"] <= 1.0, value


def test_an_affine_ramp_leaves_one_residual_value_beyond_the_first_row_and_column():
    r = oracles.affine_ramp_residuals((24, 20), a=1.5, b=-0.5, c=3.0, eps=1e-3)
    assert np.unique(r[1:, 1:]).tolist() == [0]
    assert np.unique(r[0, 1:]).size == 1 and np.unique(r[1:, 0]).size == 1
    assert r[0, 1] == int(np.rint(-0.5 / 2e-3)) and r[1, 0] == int(np.rint(1.5 / 2e-3))
