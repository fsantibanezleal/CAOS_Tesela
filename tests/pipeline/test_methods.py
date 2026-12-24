"""The rows of the method ladder: ids in ladder order, names and references in both languages, families, bound guarantees, the
domain and dimension each runs on (the three-dimensional non-goal of the learned rows included) and the factory of each."""
from __future__ import annotations

import re

import numpy as np
import pytest
from teselado.domain import Domain

from pipeline import bounds as bounds_mod
from pipeline import methods, registry
from pipeline.cases.base import declared
from pipeline.model import learned
from pipeline.stages import evaluate

LADDER = ("zstd", "lorenzo", "sz3", "zfp", "sperr", "patch-pca", "shape-gain-vq", "legendre", "vqvae", "fsq", "rfsq",
          "ae-predictor", "set-field", "certified", "lsq-projection", "tightened-bound", "certified-sz3", "certified-set-field",
          "tessellation", "tesela")
ABLATIONS = ("tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds", "tessellation-no-guard",
             "set-field-p8", "set-field-p16", "set-field-p32", "set-field-l64", "set-field-l256", "set-field-l1024", "certified-beta-fixed", "certified-anchor-none",
             "certified-anchor-means", "certified-offsets-none")
IDS = LADDER + ABLATIONS
STATELESS = ("zstd", "lorenzo", "sz3", "zfp", "sperr", "certified", "lsq-projection", "tightened-bound", "certified-sz3",
             "certified-beta-fixed", "certified-anchor-none", "certified-anchor-means",
             "certified-offsets-none")
RANKING = re.compile(r"\b(best|better|worse|worst|optimal|superior|state of the art|sota|classical|beyond|bs-\d)\b", re.I)
BOUND = bounds_mod.Bound.make("e1e-3", 1e-3, span=10.0, spacing=(1.0, 1.0))


def test_every_row_in_ladder_order() -> None:
    assert tuple(methods.all_ids()) == IDS
    assert methods.LADDER == LADDER and methods.ABLATIONS == ABLATIONS
    assert tuple(methods.ids()) == STATELESS  # the rows the engine builds from a bound alone


def test_every_method_names_itself_and_its_reference_in_both_languages() -> None:
    for mid in IDS:
        m = methods.get(mid)
        assert set(m.name) == {"en", "es"} and m.name["en"] and m.name["es"], mid
        assert m.reference["text"] and set(m.reference) == {"text", "doi", "url"}, mid
        assert m.reference["url"] is None or m.reference["url"].startswith("https://"), mid
        assert m.reference["doi"] is None or re.fullmatch(r"10\.\d{4,9}/\S+", m.reference["doi"]), mid
        for text in (m.name["en"], m.name["es"], m.reference["text"]):
            assert not RANKING.search(text), (mid, text)
        assert m.domains and set(m.domains) <= {"grid", "latlon", "mesh2d", "pointcloud"}, mid


def test_the_names_of_the_first_rows_describe_the_methods() -> None:
    assert {i: methods.get(i).name["en"] for i in ("lorenzo", "certified", "lsq-projection", "tightened-bound")} == {
        "lorenzo": "Lorenzo predictor", "certified": "Certified conservative recovery",
        "lsq-projection": "Least-squares integral projection", "tightened-bound": "Tightened pointwise bound"}


def test_the_rows_of_this_product_point_to_its_repository_and_the_others_to_a_source() -> None:
    for mid in ("certified", "tightened-bound", "certified-sz3", "certified-set-field", "tesela", "certified-beta-fixed"):
        assert methods.get(mid).reference["url"] == methods.TECHNICAL_REPORT, mid
    assert methods.get("sz3").reference["url"] == "https://arxiv.org/abs/2111.02925"
    assert methods.get("zfp").reference["doi"] == "10.1109/TVCG.2014.2346458"
    assert methods.get("sperr").reference["doi"] == "10.1109/IPDPS54959.2023.00104"
    assert methods.get("vqvae").reference["url"] == "https://arxiv.org/abs/1711.00937"
    assert methods.get("fsq").reference["url"] == "https://arxiv.org/abs/2309.15505"
    assert methods.get("ae-predictor").reference["url"] == "https://arxiv.org/abs/2105.11730"


def test_families_and_flags() -> None:
    fam = {i: methods.get(i).family for i in IDS}
    assert fam["zstd"] == "lossless" and fam["lorenzo"] == "predictive" and fam["sz3"] == "predictive"
    assert fam["zfp"] == fam["sperr"] == fam["legendre"] == "transform"
    assert fam["patch-pca"] == fam["shape-gain-vq"] == "patch"
    assert {fam[k] for k in ("vqvae", "fsq", "rfsq", "ae-predictor", "set-field", "set-field-p8", "set-field-l64")} == {"learned"}
    assert fam["lsq-projection"] == fam["tightened-bound"] == "constraint"
    assert {fam[k] for k in ("certified", "certified-sz3", "certified-set-field", "certified-beta-fixed")} == {"certified"}
    assert fam["tessellation"] == fam["tesela"] == fam["tessellation-fixed-tree"] == "tessellation"
    conserving = {i for i in IDS if methods.get(i).conservation}
    assert conserving == {"certified", "lsq-projection", "tightened-bound", "certified-sz3", "certified-set-field", "tesela",
                          "certified-beta-fixed", "certified-anchor-none", "certified-anchor-means", "certified-offsets-none"}
    # the projection is the one row whose pointwise bound is not guaranteed: a violation is counted, not fatal
    assert [i for i in IDS if not methods.get(i).bound_guaranteed] == ["lsq-projection"]
    assert {i for i in IDS if methods.get(i).integral_guaranteed} == conserving - {"lsq-projection"}
    assert {i for i in IDS if methods.get(i).cuda} == {"certified", "certified-sz3", "certified-set-field", "tesela"}
    assert {i for i in IDS if methods.get(i).only_bounds} == set(ABLATIONS)
    assert all(methods.get(i).only_bounds == ("e1e-3",) for i in ABLATIONS)


def test_the_domains_of_the_rows_follow_the_ladder() -> None:
    assert methods.get("lorenzo").domains == ("grid",) and methods.get("sz3").domains == ("grid",)
    assert methods.get("zfp").domains == ("grid",) and methods.get("sperr").domains == ("grid",)
    assert methods.get("sperr").dims == (2, 3)
    assert methods.get("patch-pca").domains == ("grid", "latlon") == methods.get("shape-gain-vq").domains
    assert set(methods.get("legendre").domains) == {"grid", "latlon", "mesh2d"}
    assert methods.get("vqvae").domains == ("grid", "latlon")
    assert methods.get("set-field-l64").domains == ("mesh2d",) and methods.get("set-field-p8").domains == ("grid", "latlon")
    assert {i for i in IDS if methods.get(i).learned} == {
        "vqvae", "fsq", "rfsq", "ae-predictor", "set-field", "certified-set-field", "tessellation", "tesela",
        "tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds", "tessellation-no-guard",
        "set-field-p8", "set-field-p16", "set-field-p32", "set-field-l64", "set-field-l256", "set-field-l1024"}


def test_a_case_lists_the_rows_of_its_domain_kind_and_the_criterion_cases_add_the_ablations() -> None:
    for cid in ("trl2d", "darcy", "swe", "diffreact", "cavity"):
        c = registry.get_case(cid)
        assert c.methods == declared("grid", criterion=True) and len(c.methods) == 31, cid
        assert not set(methods.MESH_ONLY) & set(c.methods)
    af = registry.get_case("airfrans")
    assert af.methods == declared("mesh2d", criterion=True) and not set(methods.GRID_ONLY) & set(af.methods)
    assert {"vqvae", "lorenzo", "sz3", "patch-pca"}.isdisjoint(af.methods)
    era = registry.get_case("era5")
    assert era.methods == declared("latlon") and "lorenzo" not in era.methods and not set(methods.ABLATIONS) & set(era.methods)
    for cid in ("nyx", "miranda", "isabel"):
        c = registry.get_case(cid)
        assert c.methods == declared("grid") and "tesela" in c.methods and not set(methods.ABLATIONS) & set(c.methods), cid
    for c in registry.list_cases():
        for mid in c.methods:
            assert c.domain_kind in methods.get(mid).domains
            assert f"bpv.{mid}" in c.expect
            assert (f"max_err_over_eps.{mid}" in c.expect) == methods.get(mid).bound_guaranteed
            assert (f"integral_err_over_tau.{mid}" in c.expect) == methods.get(mid).integral_guaranteed


def test_the_three_dimensional_cases_run_no_learned_row_and_say_why() -> None:
    reason = {"en": "learned descriptions are measured on two-dimensional cases only",
              "es": "las descripciones aprendidas se miden solo en casos bidimensionales"}
    for cid in ("nyx", "miranda", "isabel"):
        c = registry.get_case(cid)
        assert c.ndim == 3
        runs = {m for m in c.methods if evaluate.applicability(c, m) is None}
        assert runs == {"zstd", "lorenzo", "sz3", "zfp", "sperr", "certified", "certified-sz3", "lsq-projection", "tightened-bound"}, cid
        for mid in c.methods:
            why = evaluate.applicability(c, mid)
            if why is None:
                continue
            if methods.get(mid).learned:
                assert why == reason, (cid, mid)
            else:
                assert "2D" in why["en"] and "3D" in why["en"] and why["es"], (cid, mid)


def test_every_row_runs_on_the_two_dimensional_cases_that_list_it() -> None:
    for cid in ("trl2d", "darcy", "swe", "diffreact", "cavity", "era5", "airfrans"):
        c = registry.get_case(cid)
        assert c.ndim == 2
        assert [m for m in c.methods if evaluate.applicability(c, m) is not None] == [], cid


def test_a_row_on_a_domain_it_does_not_run_on_names_the_domains_it_does() -> None:
    why = evaluate.applicability(registry.get_case("era5"), "lorenzo")
    assert why and "grid" in why["en"] and "latlon" in why["en"] and why["es"]


def test_the_certified_factories_ask_for_blocks_of_16_with_the_automatic_box_share() -> None:
    for mid, base in (("certified", "lorenzo"), ("certified-sz3", "sz3")):
        codec, kwargs = methods.get(mid).build(BOUND)
        assert codec.id == "certified" and codec.params["base"] == base and codec.params["beta"] == "auto"
        assert (codec.params["regions"], codec.params["block"], codec.params["functionals"]) == ("blocks", 16, 1)
        assert kwargs == {"tau": BOUND.tau, "delta": BOUND.delta}


@pytest.mark.parametrize("mid", ["certified", "lsq-projection", "tightened-bound"])
def test_conserving_factories_pass_tau_and_the_declared_delta(mid) -> None:
    codec, kwargs = methods.get(mid).build(BOUND)
    assert kwargs["tau"] == BOUND.tau and kwargs["delta"] == BOUND.delta
    assert codec.params["base"] == "lorenzo"


def test_the_certified_ablations_fix_one_parameter_each() -> None:
    base = methods.get("certified").build(BOUND)[0].params
    for mid, change in (("certified-beta-fixed", {"beta": 0.05}), ("certified-anchor-none", {"anchor": "none"}),
                        ("certified-anchor-means", {"anchor": "means"}),
                        ("certified-offsets-none", {"offsets": 1})):
        codec, kwargs = methods.get(mid).build(BOUND)
        assert codec.params == {**base, **change}, mid
        assert kwargs == {"tau": BOUND.tau, "delta": BOUND.delta}
    assert base["anchor"] == "auto" and base["beta"] == "auto" and base["offsets"] == "auto"


def test_the_established_factories_take_no_tau() -> None:
    for mid in ("zstd", "lorenzo", "sz3", "zfp", "sperr"):
        codec, kwargs = methods.get(mid).build(BOUND)
        assert codec.id == mid and kwargs == {}, mid
    assert methods.get("zstd").build(BOUND)[0].params["level"] == 19


def test_legendre_takes_the_patch_the_selection_chose() -> None:
    codec, kwargs = methods.get("legendre").build(BOUND, methods.Build({"patch": 16}))
    assert codec.id == "legendre" and codec.params["patch"] == 16 and kwargs == {}
    with pytest.raises(KeyError):
        methods.get("legendre").build(BOUND)


def test_the_rows_that_need_a_source_refuse_to_build_without_it() -> None:
    for mid in ("patch-pca", "shape-gain-vq", "vqvae", "set-field", "certified-set-field", "tessellation", "tesela",
                "tessellation-fixed-tree", "tessellation-no-bounds"):
        with pytest.raises(ValueError, match="needs"):
            methods.get(mid).build(BOUND)


def test_the_rows_over_a_released_model_are_built_from_the_loaded_codec() -> None:
    tess = learned.codec_for("tessellation")
    setf = learned.codec_for("set-field-p8")
    codec, kwargs = methods.get("tesela").build(BOUND, methods.Build({}, tess))
    assert codec.id == "tesela" and codec.params["base"] == "tessellation" and codec.base is tess
    assert (codec.params["regions"], codec.params["block"], codec.params["functionals"], codec.params["beta"]) == ("blocks", 16, 1, "auto")
    assert kwargs["tau"] == BOUND.tau
    codec, kwargs = methods.get("certified-set-field").build(BOUND, methods.Build({"key": "set-field-p8"}, setf))
    assert codec.id == "certified" and codec.params["base"] == "set-field" and codec.params["base_params"]["patch"] == 8
    assert methods.get("tessellation").build(BOUND, methods.Build({}, tess)) == (tess, {})


def test_the_tessellation_ablations_set_the_encode_time_switches_over_the_same_model() -> None:
    tess = learned.codec_for("tessellation")
    fixed, _ = methods.get("tessellation-fixed-tree").build(BOUND, methods.Build({"patch": 16}, tess))
    assert fixed.params["adapt_tree"] is False and fixed.params["fixed_patch"] == 16 and fixed.params["adapt_levels"] is True
    levels, _ = methods.get("tessellation-fixed-levels").build(BOUND, methods.Build({"levels": 2}, tess))
    assert levels.params["adapt_levels"] is False and levels.params["fixed_levels"] == 2 and levels.params["adapt_tree"] is True
    assert methods.get("tessellation-no-bounds").derived_from == "tessellation"
    free, _ = methods.get("tessellation-no-guard").build(BOUND, methods.Build({}, tess))
    assert free.params == {**tess.params, "tree_guard": False} and tess.params["tree_guard"] is True
    assert methods.get("tessellation-no-guard").name["es"] and methods.get("certified-offsets-none").name == {
        "en": "Certified recovery without grid offsets", "es": "Recuperación certificada sin desplazamientos de rejilla"}
    assert "the middle of the four" not in methods.get("certified-beta-fixed").reference["text"]
    assert "one of the six" in methods.get("certified-beta-fixed").reference["text"]


def test_the_faulty_codec_hook_of_the_tests_still_replaces_a_factory_of_one_parameter() -> None:
    real = methods.get("lorenzo")
    faulty = real.replace(build=lambda bound: ("planted", {"k": bound.tau}))
    assert faulty.build(BOUND) == ("planted", {"k": BOUND.tau}) and faulty.id == "lorenzo"
    assert real.build(BOUND)[0].id == "lorenzo"


def test_bound_tag_and_tolerances_follow_the_brief() -> None:
    b = bounds_mod.Bound.make("e1e-3", 1e-3, span=40.0, spacing=(0.5, 0.25))
    assert b.eps == pytest.approx(0.04)
    w16 = 256 * 0.5 * 0.25
    assert b.tau == pytest.approx(0.01 * b.eps * w16)
    assert b.delta == pytest.approx(min(1e-6 * 40.0, 1e-3 * b.eps))
    assert bounds_mod.tag_of(1e-2) == "e1e-2" and bounds_mod.tag_of(1e-4) == "e1e-4" and bounds_mod.tag_of(5e-3) == "e5e-3"
    with pytest.raises(ValueError):
        bounds_mod.Bound.make("e1e-3", 1e-3, span=0.0, spacing=(1.0, 1.0))
    assert np.isfinite(b.delta)


def test_an_unknown_method_names_the_known_ones() -> None:
    with pytest.raises(KeyError, match="lorenzo"):
        methods.get("no-such-row")
    assert Domain.grid((4, 4)).n_values == 16
