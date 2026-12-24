"""The ten declared cases against their committed source manifests: the variable and unit the host documents, the publish flag the
licence allows, the file the split names, the methods that run on the domain, the expectations the bake checks."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import methods, registry

ROOT = Path(__file__).resolve().parents[2]
CASES = registry.list_cases()


def source_of(case) -> dict:
    return json.loads((ROOT / "data" / "sources" / f"{case.dataset_id}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_the_variable_and_unit_are_the_ones_the_source_manifest_documents(case) -> None:
    var = next(v for v in source_of(case)["variables"] if v["name"] == case.variable)
    assert var["unit"] == case.unit


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_the_publish_flag_follows_the_licence_of_the_dataset(case) -> None:
    lic = source_of(case)["licence"]
    assert (case.publish == "fields") == lic["publish_fields"]
    assert case.publish in ("fields", "metrics-only")
    if lic["id"] == "none-stated":
        assert case.publish == "metrics-only" and lic["publish_fields"] is False
    if case.id == "airfrans":
        assert lic["id"] == "ODbL-1.0" and lic["share_alike"] is True and "Open Database License" in lic["attribution"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_the_titles_and_the_category_are_bilingual_and_the_bounds_are_the_three_of_the_product(case) -> None:
    assert case.title["en"] and case.title["es"] and case.category["en"] and case.category["es"]
    assert [t for t, _ in case.bounds] == ["e1e-2", "e1e-3", "e1e-4"] and case.default_bound == "e1e-3"


@pytest.mark.parametrize("case", [c for c in CASES if c.id != "trl2d"], ids=lambda c: c.id)
def test_the_split_names_a_file_of_the_source_and_a_policy_of_the_schema(case) -> None:
    spec = case.split_spec
    assert spec["file"] in {f["name"] for f in source_of(case)["files"]}
    assert spec["policy"] in ("contiguous", "interleaved", "temporal", "official", "spatial")
    assert spec["note"]["en"] and spec["note"]["es"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_every_method_of_the_case_runs_on_its_domain_and_is_expected(case) -> None:
    for mid in case.methods:
        assert case.domain_kind in methods.get(mid).domains, (case.id, mid)
        assert f"bpv.{mid}" in case.expect
        assert case.expect[f"bpv.{mid}"][1] == case.max_bpv
    for mid in ("certified", "tightened-bound"):
        assert case.expect[f"integral_err_over_tau.{mid}"] == (0.0, 1.0) and case.expect[f"max_err_over_eps.{mid}"] == (0.0, 1.0)
    assert "max_err_over_eps.lsq-projection" not in case.expect  # the projection holds no pointwise bound


def test_the_domains_weights_and_per_sample_flags() -> None:
    by = {c.id: c for c in CASES}
    assert by["era5"].domain_kind == "latlon" and by["era5"].weights == "cos-latitude" and "lorenzo" not in by["era5"].methods
    assert by["airfrans"].domain_kind == "mesh2d" and by["airfrans"].weights == "lumped-area" and by["airfrans"].per_sample
    assert not any(c.per_sample for c in CASES if c.id != "airfrans")
    assert all(c.weights == "cell-volume" for c in CASES if c.domain_kind == "grid")
    assert [c.id for c in CASES if c.publish == "metrics-only"] == ["nyx", "miranda", "isabel"]
    assert {c.id for c in CASES if c.max_bpv == 64.0} == {"cavity", "miranda"}  # float64 data
    assert by["nyx"].shape == (128, 128, 128) and by["miranda"].shape == (128, 128, 128) and by["isabel"].shape == (100, 125, 125)
