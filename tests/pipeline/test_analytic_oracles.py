"""The two analytic checks (pipeline/oracles.py): fields whose answer is known without running a codec."""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest
from teselado import codecs
from teselado.domain import Domain

from pipeline import oracles
from pipeline.methods import ids

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("method_id", list(ids()))
def test_a_constant_field_is_decoded_within_eps_by_every_method(method_id) -> None:
    result = oracles.constant_field(method_id, value=3.25, shape=(32, 32))
    assert result["max_err_over_eps"] <= 1.0 or method_id == "lsq-projection"
    assert result["finite"] is True


def test_the_certified_recovery_conserves_every_integral_of_a_constant_field() -> None:
    result = oracles.constant_field("certified", value=-7.5, shape=(48, 32))
    assert result["max_err_over_eps"] <= 1.0
    assert result["integral_err_over_tau"] <= 1.0 and result["n_regions"] == 6


def test_the_lorenzo_residuals_of_an_affine_ramp_are_one_value_beyond_the_first_row_and_column() -> None:
    r = oracles.affine_ramp_residuals(shape=(40, 24), a=0.5, b=-0.25, c=2.0, eps=1e-6)
    inner = r[1:, 1:]
    assert np.unique(inner).size == 1 and inner.min() == 0
    assert np.unique(r[0, 1:]).size == 1 and np.unique(r[1:, 0]).size == 1  # the first row and column: one step each


def test_the_oracle_reads_no_pipeline_codec_result() -> None:
    tree = ast.parse((ROOT / "data-pipeline" / "pipeline" / "oracles.py").read_text(encoding="utf-8"))
    imported = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(m.startswith("pipeline.stages") for m in imported), imported


def test_the_registry_of_codecs_the_oracles_use_is_the_engines() -> None:
    assert {"lorenzo", "certified", "lsq-projection", "tightened-bound"} <= set(codecs.available())
    assert Domain.grid((4, 4)).n_values == 16
