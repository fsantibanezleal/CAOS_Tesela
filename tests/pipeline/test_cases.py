"""The case registry and the first case, trl2d."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import registry
from pipeline.io import contract

ROOT = Path(__file__).resolve().parents[2]


def test_the_registry_lists_the_ten_cases_with_trl2d_as_the_default() -> None:
    assert [c.id for c in registry.list_cases()] == ["trl2d", "darcy", "swe", "diffreact", "cavity", "era5", "airfrans", "nyx",
                                                      "miranda", "isabel"]
    assert registry.default_case() == "trl2d"
    assert registry.get_case("trl2d").id == "trl2d"
    with pytest.raises(KeyError, match="trl2d"):
        registry.get_case("no-such-case")


def test_trl2d_is_declared_as_the_brief_says() -> None:
    c = registry.get_case("trl2d")
    assert c.title == {"en": "Turbulent radiative layer, 2D", "es": "Capa radiativa turbulenta, 2D"}
    assert c.category == {"en": "Simulation on a regular grid", "es": "Simulación en malla regular"}
    assert c.real_or_synthetic == "real" and c.dataset_id == "the-well-trl2d"
    assert (c.variable, c.domain_kind, c.shape) == ("density", "grid", (128, 384))
    assert [t for t, _ in c.bounds] == ["e1e-2", "e1e-3", "e1e-4"] and c.default_bound == "e1e-3"
    assert dict(c.bounds) == {"e1e-2": 1e-2, "e1e-3": 1e-3, "e1e-4": 1e-4}
    assert c.methods[:2] == ("zstd", "lorenzo") and len(c.methods) == 29 and "tesela" in c.methods  # the whole ladder and the ablation rows (test_methods.py lists them)
    assert c.publish == "fields"


def test_the_expectations_cover_the_brief_at_every_bound() -> None:
    e = registry.get_case("trl2d").expect
    for m in ("lorenzo", "certified", "tightened-bound"):
        assert e[f"max_err_over_eps.{m}"] == (0.0, 1.0)
    for m in ("certified", "tightened-bound"):
        assert e[f"integral_err_over_tau.{m}"] == (0.0, 1.0)
    for m in ("lorenzo", "certified", "lsq-projection", "tightened-bound"):
        assert e[f"bpv.{m}"] == (0.0, 32.0)
    assert "max_err_over_eps.lsq-projection" not in e  # the projection holds no pointwise bound


def test_the_variable_unit_is_the_one_the_source_manifest_documents() -> None:
    src = json.loads((ROOT / "data" / "sources" / "the-well-trl2d.json").read_text(encoding="utf-8"))
    c = registry.get_case("trl2d")
    var = next(v for v in src["variables"] if v["name"] == c.variable)
    assert c.unit == var["unit"]


def test_the_case_manifest_source_block_validates_against_the_sources() -> None:
    src = json.loads((ROOT / "data" / "sources" / "the-well-trl2d.json").read_text(encoding="utf-8"))
    assert contract.validate(src, "source-manifest") == []
    assert registry.list_categories() == {
        "Simulation on a regular grid": ["trl2d", "darcy", "swe", "diffreact", "cavity"],
        "Reanalysis on a sphere grid": ["era5"], "Simulation on an unstructured mesh": ["airfrans"],
        "Volume from a simulation": ["nyx", "miranda", "isabel"]}
