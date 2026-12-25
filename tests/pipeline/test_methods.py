"""The rows of the method ladder: ids in ladder order, names and references in both languages, families, bound guarantees, the
domain and dimension each runs on (the three-dimensional non-goal of the learned rows included) and the factory of each."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
from teselado.domain import Domain

from pipeline import bounds as bounds_mod
from pipeline import methods, registry
from pipeline.cases.base import declared
from pipeline.model import learned
from pipeline.stages import evaluate

LADDER = ("zstd", "lorenzo", "lorenzo-classes", "sz3", "zfp", "sperr", "patch-pca", "shape-gain-vq", "legendre", "vqvae", "fsq", "rfsq",
          "ae-predictor", "set-field", "certified", "certified-classes", "certified-projection", "lsq-projection", "tightened-bound", "running-budget",
          "restore", "certified-sz3", "certified-sperr", "certified-set-field",
          "tessellation", "tesela")
ABLATIONS = ("tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds", "tessellation-no-guard",
             "tessellation-plain-residual", "tessellation-no-symbols", "set-field-p8", "set-field-p16", "set-field-p32", "set-field-l64", "set-field-l256", "set-field-l1024", "set-field-classes", "certified-beta-fixed", "certified-anchor-none",
             "certified-anchor-means", "certified-offsets-none", "certified-smallest-error", "lorenzo-offsets")
THREE_BOUNDS = ("certified-smallest-error", "lorenzo-offsets")
IDS = LADDER + ABLATIONS
STATELESS = ("zstd", "lorenzo", "lorenzo-classes", "sz3", "zfp", "sperr", "certified", "certified-classes", "certified-projection", "lsq-projection", "tightened-bound",
             "running-budget", "restore", "certified-sz3", "certified-sperr", "certified-beta-fixed", "certified-anchor-none", "certified-anchor-means",
             "certified-offsets-none", "certified-smallest-error", "lorenzo-offsets")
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
    assert {i: tuple(methods.get(i).name.values()) for i in ("lorenzo-classes", "certified-classes", "set-field-classes")} == {
        "lorenzo-classes": ("Lorenzo coded by regions", "Lorenzo codificado por regiones"),
        "certified-classes": ("Certified recovery over Lorenzo coded by regions",
                              "Recuperación certificada sobre Lorenzo codificado por regiones"),
        "set-field-classes": ("Set-field tokenizer coded by regions", "Tokenizador de campos por conjuntos codificado por regiones")}


def test_the_rows_of_this_product_point_to_its_repository_and_the_others_to_a_source() -> None:
    for mid in ("certified", "certified-classes", "certified-projection", "tightened-bound", "certified-sz3", "certified-sperr",
                "certified-set-field", "tesela",
                "certified-beta-fixed", "certified-smallest-error", "lorenzo-offsets"):
        assert methods.get(mid).reference["url"] == methods.TECHNICAL_REPORT, mid
    assert methods.get("sz3").reference["url"] == "https://arxiv.org/abs/2111.02925"
    assert methods.get("zfp").reference["doi"] == "10.1109/TVCG.2014.2346458"
    assert methods.get("sperr").reference["doi"] == "10.1109/IPDPS54959.2023.00104"
    assert methods.get("vqvae").reference["url"] == "https://arxiv.org/abs/1711.00937"
    assert methods.get("fsq").reference["url"] == "https://arxiv.org/abs/2309.15505"
    assert methods.get("ae-predictor").reference["url"] == "https://arxiv.org/abs/2105.11730"


def test_families_and_flags() -> None:
    fam = {i: methods.get(i).family for i in IDS}
    assert fam["zstd"] == "lossless" and fam["lorenzo"] == fam["lorenzo-classes"] == "predictive" and fam["sz3"] == "predictive"
    assert fam["zfp"] == fam["sperr"] == fam["legendre"] == "transform"
    assert fam["patch-pca"] == fam["shape-gain-vq"] == "patch"
    assert {fam[k] for k in ("vqvae", "fsq", "rfsq", "ae-predictor", "set-field", "set-field-p8", "set-field-l64", "set-field-classes")} == {"learned"}
    assert fam["lsq-projection"] == fam["tightened-bound"] == fam["running-budget"] == fam["restore"] == "constraint"
    assert fam["certified-projection"] == fam["certified-smallest-error"] == "certified" and fam["lorenzo-offsets"] == "predictive"
    assert {fam[k] for k in ("certified", "certified-classes", "certified-sz3", "certified-sperr", "certified-set-field", "certified-beta-fixed")} == {"certified"}
    assert fam["tessellation"] == fam["tesela"] == fam["tessellation-fixed-tree"] == "tessellation"
    assert fam["tessellation-plain-residual"] == fam["tessellation-no-symbols"] == "tessellation"
    conserving = {i for i in IDS if methods.get(i).conservation}
    assert conserving == {"certified", "certified-projection", "lsq-projection", "tightened-bound", "running-budget", "restore",
                          "certified-sz3", "certified-set-field", "tesela", "certified-classes", "certified-sperr", "certified-beta-fixed",
                          "certified-anchor-none", "certified-anchor-means", "certified-offsets-none", "certified-smallest-error"}
    # the projection is the one row whose pointwise bound is not guaranteed: a violation is counted, not fatal
    assert [i for i in IDS if not methods.get(i).bound_guaranteed] == ["lsq-projection"]
    assert {i for i in IDS if methods.get(i).integral_guaranteed} == conserving  # every conserving row holds its integrals
    certified = {"certified", "certified-classes", "certified-projection", "certified-sz3", "certified-sperr",
                 "certified-set-field", "tesela"}
    learned = {i for i in IDS if methods.get(i).learned}
    assert {i for i in IDS if methods.get(i).cuda} == certified | learned  # every learned row decodes on CUDA too
    assert {i for i in IDS if methods.get(i).only_bounds} == set(ABLATIONS)
    assert all(methods.get(i).only_bounds == ("e1e-3",) for i in ABLATIONS if i not in THREE_BOUNDS)
    assert all(methods.get(i).only_bounds == ("e1e-2", "e1e-3", "e1e-4") for i in THREE_BOUNDS)


def test_the_domains_of_the_rows_follow_the_ladder() -> None:
    everywhere = ("grid", "latlon", "mesh2d", "pointcloud")
    assert methods.get("lorenzo").domains == methods.get("sz3").domains == methods.get("zfp").domains == everywhere
    assert methods.get("sperr").domains == ("grid", "latlon") == methods.get("certified-sperr").domains and methods.get("certified-sz3").domains == ("grid",)
    assert methods.get("running-budget").domains == methods.get("restore").domains == everywhere
    assert methods.get("sperr").dims == (2, 3) == methods.get("certified-sperr").dims
    assert methods.get("lorenzo-classes").domains == everywhere == methods.get("certified-classes").domains
    assert methods.get("patch-pca").domains == ("grid", "latlon") == methods.get("shape-gain-vq").domains
    assert set(methods.get("legendre").domains) == {"grid", "latlon", "mesh2d"}
    assert methods.get("vqvae").domains == ("grid", "latlon")
    assert methods.get("set-field-l64").domains == ("mesh2d",) and methods.get("set-field-p8").domains == ("grid", "latlon")
    assert {i for i in IDS if methods.get(i).learned} == {
        "vqvae", "fsq", "rfsq", "ae-predictor", "set-field", "certified-set-field", "tessellation", "tesela",
        "tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds", "tessellation-no-guard",
        "tessellation-plain-residual", "tessellation-no-symbols", "set-field-classes", "set-field-p8", "set-field-p16", "set-field-p32", "set-field-l64", "set-field-l256", "set-field-l1024"}


def test_a_case_lists_the_rows_of_its_domain_kind_and_the_criterion_cases_add_the_ablations() -> None:
    for cid in ("trl2d", "darcy", "swe", "diffreact", "cavity"):
        c = registry.get_case(cid)
        assert c.methods == declared("grid", criterion=True) and len(c.methods) == 42, cid
        assert not set(methods.MESH_ONLY) & set(c.methods)
    af = registry.get_case("airfrans")
    assert af.methods == declared("mesh2d", criterion=True) and not set(methods.GRID_ONLY) & set(af.methods)
    assert {"vqvae", "sperr", "patch-pca"}.isdisjoint(af.methods) and {"lorenzo", "sz3", "zfp"} <= set(af.methods)
    era = registry.get_case("era5")
    assert methods.EVERY_CASE == THREE_BOUNDS  # what the integrals cost is measured on every case
    assert era.methods == declared("latlon") and {"lorenzo", "sz3", "zfp", "sperr"} <= set(era.methods) and set(methods.ABLATIONS) & set(era.methods) == set(THREE_BOUNDS)
    for cid in ("nyx", "miranda", "isabel"):
        c = registry.get_case(cid)
        assert c.methods == declared("grid") and "tesela" in c.methods and set(methods.ABLATIONS) & set(c.methods) == set(THREE_BOUNDS), cid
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
        assert runs == {"zstd", "lorenzo", "lorenzo-classes", "sz3", "zfp", "sperr", "certified", "certified-classes",
                        "certified-projection", "certified-sz3", "certified-sperr",
                        "lsq-projection", "tightened-bound", "running-budget", "restore", *THREE_BOUNDS}, cid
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
    why = evaluate.applicability(registry.get_case("airfrans"), "sperr")
    assert why and "grid" in why["en"] and "mesh2d" in why["en"] and why["es"]


def test_the_certified_factories_name_their_mechanism_so_a_default_cannot_move_a_row() -> None:
    for mid, base, mechanism in (("certified", "lorenzo", "offset"), ("certified-projection", "lorenzo", "projection"),
                                 ("certified-sz3", "sz3", "projection"), ("certified-classes", "lorenzo", "offset"),
                                 ("certified-sperr", "sperr", "projection")):
        codec, kwargs = methods.get(mid).build(BOUND)
        assert codec.id == "certified" and codec.params["base"] == base and codec.params["mechanism"] == mechanism, mid
        assert (codec.params["regions"], codec.params["block"], codec.params["functionals"]) == ("blocks", 16, 1)
        assert kwargs == {"tau": BOUND.tau, "delta": BOUND.delta}
    rows = Path(methods.__file__).read_text(encoding="utf-8")
    assert not re.search(r'beta="auto"|mechanism="auto"', rows)


@pytest.mark.parametrize("mid", ["certified", "certified-projection", "lsq-projection", "tightened-bound", "running-budget", "restore",
                                 "certified-smallest-error", "lorenzo-offsets"])
def test_conserving_factories_pass_tau_and_the_declared_delta(mid) -> None:
    codec, kwargs = methods.get(mid).build(BOUND)
    assert kwargs["tau"] == BOUND.tau and kwargs["delta"] == BOUND.delta
    assert codec.params["base"] == "lorenzo"


def test_the_rows_of_the_classed_residual_name_their_residual_coding() -> None:
    plain, _ = methods.get("lorenzo").build(BOUND)
    assert plain.params.get("residual_coding", "plain") == "plain"
    classes, kwargs = methods.get("lorenzo-classes").build(BOUND)
    assert classes.id == "lorenzo" and classes.params["residual_coding"] == "adaptive" and kwargs == {}
    certified, _ = methods.get("certified-classes").build(BOUND)
    assert certified.params["base_params"]["residual_coding"] == "adaptive" and certified.params["mechanism"] == "offset"
    assert methods.LEGACY == ("lorenzo", "lorenzo-classes", "certified", "certified-classes", "certified-projection",
                              "lsq-projection", "tightened-bound")
    text = methods.get("lorenzo").reference["text"]
    order = [text.index(x) for x in ("Ibarria", "Tao", "Tian")]
    assert order == sorted(order) and "10.1111/1467-8659.00681" in text and "10.1145/3410463.3414624" in text
    assert methods.get("lorenzo").reference["url"] == "https://arxiv.org/abs/1706.03791"
    credits = methods.get("lorenzo-classes").reference["text"]
    assert "Matsuda" in credits and "Lookabaugh" in credits and "error-bounded residual" in credits


@pytest.mark.parametrize("mid, expected", [
    ("tessellation-plain-residual", {"residual_coding": "plain"}),
    ("tessellation-no-symbols", {"residual_coding": "adaptive", "adapt_levels": False, "fixed_levels": 0}),
    ("set-field-classes", {"residual_coding": "adaptive"})])
def test_the_ablations_of_the_residual_coding_change_the_stated_switches(mid, expected) -> None:
    class Model:
        def variant(self, **changes):
            return changes

    codec, kwargs = methods.get(mid).build(BOUND, methods.Build({}, Model()))
    assert codec == expected and kwargs == {}


def test_the_published_methods_run_at_their_stated_settings() -> None:
    budget, _ = methods.get("running-budget").build(BOUND)
    assert budget.id == "running-budget" and budget.params["early_share"] == 2.0 and budget.params["tighten"] == "auto"
    restore, _ = methods.get("restore").build(BOUND)
    assert restore.id == "restore" and restore.params["tighten"] == "auto"


def test_the_offset_ablations() -> None:
    small, _ = methods.get("certified-smallest-error").build(BOUND)
    assert small.params["mechanism"] == "offset" and small.params["offset_choice"] == "smallest-error"
    grid, kwargs = methods.get("lorenzo-offsets").build(BOUND)
    assert grid.id == "offset-grid" and grid.params.get("offset_count") is None and kwargs["tau"] == BOUND.tau
    row = methods.get("lorenzo-offsets")
    assert not row.conservation and row.bound_guaranteed and not row.integral_guaranteed


def test_the_certified_ablations_ablate_the_projection_and_say_so() -> None:
    base = methods.get("certified-projection").build(BOUND)[0].params
    assert base["mechanism"] == "projection"
    for mid, change in (("certified-beta-fixed", {"beta": 0.05}), ("certified-anchor-none", {"anchor": "none"}),
                        ("certified-anchor-means", {"anchor": "means"}),
                        ("certified-offsets-none", {"offsets": 1})):
        row = methods.get(mid)
        codec, kwargs = row.build(BOUND)
        assert codec.params == {**base, **change}, mid
        assert kwargs == {"tau": BOUND.tau, "delta": BOUND.delta}
        assert "projection" in row.name["en"].lower() and "proyección" in row.name["es"].lower(), mid
        assert "projection" in row.reference["text"], mid
    assert base["anchor"] == "auto" and base["beta"] == "auto" and base["offsets"] == "auto"


def test_the_references_say_how_a_mesh_is_read_and_how_the_degree_is_chosen() -> None:
    for mid in ("sz3", "zfp"):
        assert "Morton" in methods.get(mid).reference["text"], mid
    assert "per patch" in methods.get("legendre").reference["text"]
    assert "per field" not in methods.get("legendre").reference["text"]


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
    assert codec.id == "tesela" and codec.params["base"] == "tessellation" and codec.base.params["residual_coding"] == "adaptive"
    assert (codec.params["regions"], codec.params["block"], codec.params["functionals"], codec.params["mechanism"]) == ("blocks", 16, 1, "offset")
    assert kwargs["tau"] == BOUND.tau
    codec, kwargs = methods.get("certified-set-field").build(BOUND, methods.Build({"key": "set-field-p8"}, setf))
    assert codec.id == "certified" and codec.params["base"] == "set-field" and codec.params["base_params"]["patch"] == 8
    assert codec.params["mechanism"] == "offset"
    plain, kw = methods.get("tessellation").build(BOUND, methods.Build({}, tess))
    assert kw == {} and plain.params["residual_coding"] == "adaptive"
    no_bounds = methods.get("tessellation-no-bounds").build(BOUND, methods.Build({}, tess))[0]
    assert no_bounds.params == plain.params


def test_the_tessellation_ablations_set_the_encode_time_switches_over_the_same_model() -> None:
    tess = learned.codec_for("tessellation")
    fixed, _ = methods.get("tessellation-fixed-tree").build(BOUND, methods.Build({"patch": 16}, tess))
    assert fixed.params["adapt_tree"] is False and fixed.params["fixed_patch"] == 16 and fixed.params["adapt_levels"] is True
    levels, _ = methods.get("tessellation-fixed-levels").build(BOUND, methods.Build({"levels": 2}, tess))
    assert levels.params["adapt_levels"] is False and levels.params["fixed_levels"] == 2 and levels.params["adapt_tree"] is True
    assert methods.get("tessellation-no-bounds").derived_from == "tessellation"
    free, _ = methods.get("tessellation-no-guard").build(BOUND, methods.Build({}, tess))
    assert free.params == {**tess.params, "tree_guard": False, "residual_coding": "adaptive"} and tess.params["tree_guard"] is True
    assert fixed.params["residual_coding"] == levels.params["residual_coding"] == "adaptive"
    assert methods.get("tessellation-no-guard").name["es"] and methods.get("certified-offsets-none").name == {
        "en": "Certified recovery by projection without grid offsets", "es": "Recuperación certificada por proyección sin desplazamientos de rejilla"}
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


def test_the_published_methods_name_their_authors_as_the_doi_records_do() -> None:
    # Surnames and their order as the DOI records give them (and the engine's docs/references.md).
    for mid, authors in (("running-budget", "Jiao, Di, Guo, Zhao, Tian, Tao, Liang and Cappello (2022). "),
                         ("restore", "Liu, Jiao, Zhao, Liang, Di and Cappello (2025). ")):
        assert methods.get(mid).reference["text"].startswith(authors), mid
