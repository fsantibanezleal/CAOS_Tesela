"""The criteria of the method matrix, computed only from records and cells: a matrix is built here from planted records and every
criterion's ``met`` and measured sentence is read. A criterion whose inputs are absent is not met and says what is missing; a
decoder platform not measured is never met; Spanish prints decimal commas, English decimal points; no tier name appears."""
from __future__ import annotations

import copy
import re

import pytest

from pipeline import methods
from pipeline.io import contract
from pipeline.stages import export

COUNTED = ("trl2d", "darcy", "swe", "diffreact", "cavity", "airfrans")
TAGS = ("e1e-2", "e1e-3", "e1e-4")
N = 10  # fields per cell: ten all-agreeing pairs give a Wilcoxon p of about 0.002


def rec(case, method, i, bits, *, tag="e1e-3", err=0.9, itau=0.5, cuda=0.9, browser=0.9, icuda=0.5, ibrowser=0.5, prefixes=None,
        learned=None, streams=None) -> dict:
    row = {"schema": "tesela.result/v1", "case_id": case, "sample_id": f"s{i:02d}", "run": f"00-{i:04d}", "method_id": method,
           "bound": tag, "eps": 0.01,
           "tau": 0.5, "payload_bits": bits, "n_values": 1000, "bpv": bits / 1000, "max_err_over_eps": err, "rel_l2": 1e-3,
           "psnr": 60.0, "integral_err_over_tau": itau, "encode_ms": 1.0, "decode_ms": 1.0,
           "decoders": {"cpu": err, "cuda": cuda, "browser": browser},
           "decoders_integral": {"cpu": itau, "cuda": icuda, "browser": ibrowser},
           "units": {"non_finite": False, "out_of_range": False, "constant": False}, "model": None,
           "stream_bits": streams or {"codes": bits}, "description_sha256": "0" * 64, "engine_version": "0.1.0", "seed": 0,
           "conservation": None}
    if prefixes is not None:
        row["prefixes"] = copy.deepcopy(prefixes)
    if learned is not None:
        row["learned_stats"] = learned
    return row


def prefix(level, *, violations=0, tightness=1.1, err=0.8) -> dict:
    return {"level": level, "bits": 100 * (level + 1), "max_err_over_eps": err, "bound_over_eps": 1.0, "violations": violations,
            "tightness": tightness}


class Planted:
    """Records by (case, method, bound), turned into cells and comparisons the way the export stage does."""

    def __init__(self) -> None:
        self.results: dict[tuple[str, str, str], list[dict]] = {}

    def put(self, case, method, tag, rows) -> None:
        self.results[(case, method, tag)] = rows

    def build(self) -> tuple[list[dict], list[dict]]:
        cells = [export.build_cell(c, m, t, rows, len(rows), None) for (c, m, t), rows in self.results.items()]
        comparisons = []
        for case in sorted({k[0] for k in self.results}):
            for tag in sorted({k[2] for k in self.results if k[0] == case}):
                comparisons += export.build_comparisons(case, tag, {m: r for (c, m, t), r in self.results.items() if c == case and t == tag})
        return cells, comparisons

    def criteria(self) -> dict[str, dict]:
        cells, comparisons = self.build()
        return {c["id"]: c for c in export.criteria(cells, comparisons)}


def full_world(*, cuda=0.9, browser=0.9, tess_ratio=0.8, tess_cases=COUNTED, violations=0, tightness=1.1, certified_bits=104) -> Planted:
    w = Planted()
    for case in sorted(set(COUNTED) | {"era5"}):
        for tag in TAGS:
            def put(method, bits, **kw):
                w.put(case, method, tag, [rec(case, method, i, bits + 3 * i, tag=tag, **kw) for i in range(N)])

            put("lorenzo", 100)
            put("tightened-bound", 160)
            put("lsq-projection", 110, err=1.4, itau=0.2)
            put("certified", certified_bits, cuda=cuda, browser=browser)
            put("sz3", 90)
            put("certified-sz3", 99, cuda=None, browser=None, icuda=None, ibrowser=None)
            put("set-field", 1000)
            put("certified-set-field", 1040)
            ratio = tess_ratio if case in tess_cases else 1.2
            put("tessellation", int(1000 * ratio), prefixes=[prefix(0, violations=violations, tightness=tightness), prefix(1, tightness=tightness)])
            put("tesela", int(1000 * ratio) + 60, cuda=cuda, browser=browser, prefixes=[prefix(0, tightness=tightness), prefix(1, tightness=tightness)])
    return w


# ---- the certified recovery on the Lorenzo base -------------------------------------------------------------------------------

def test_every_certified_criterion_is_met_when_every_platform_is_measured_and_inside_the_bound() -> None:
    crit = full_world().criteria()
    for cid in ("certified-bound-cpu", "certified-bound-cuda", "certified-bound-browser", "certified-integrals", "certified-overhead",
                "certified-rate-vs-tightened"):
        assert crit[cid]["met"] is True, (cid, crit[cid]["measured"]["en"])
    assert "0.9" in crit["certified-bound-browser"]["measured"]["en"]


def test_a_platform_not_measured_on_some_cells_is_not_met_and_the_count_is_stated() -> None:
    w = full_world()
    rows = w.results[("trl2d", "certified", "e1e-3")]
    for r in rows[:3]:
        r["decoders"]["browser"] = None  # the browser decoder missed three fields of one cell
    crit = w.criteria()
    assert crit["certified-bound-browser"]["met"] is False
    assert "1 of 21 cells" in crit["certified-bound-browser"]["measured"]["en"]
    assert "1 de 21 celdas" in crit["certified-bound-browser"]["measured"]["es"]
    assert crit["certified-bound-cuda"]["met"] is True and crit["certified-bound-cpu"]["met"] is True
    assert crit["certified-integrals"]["met"] is True, "the integrals were measured on every platform"


def test_a_platform_never_run_is_not_met_by_default() -> None:
    crit = full_world(cuda=None, browser=None).criteria()
    assert crit["certified-bound-cuda"]["met"] is False and crit["certified-bound-browser"]["met"] is False
    assert "21 of 21" in crit["certified-bound-cuda"]["measured"]["en"] and "not measured" in crit["certified-bound-cuda"]["measured"]["en"]
    assert crit["certified-bound-cpu"]["met"] is True


def test_a_decoder_outside_the_bound_fails_its_platform_only() -> None:
    crit = full_world(browser=1.3).criteria()
    assert crit["certified-bound-browser"]["met"] is False and "1.3" in crit["certified-bound-browser"]["measured"]["en"]
    assert crit["certified-bound-cpu"]["met"] is True and crit["certified-bound-cuda"]["met"] is True


def test_the_integrals_must_hold_on_every_platform() -> None:
    w = full_world()
    w.results[("darcy", "certified", "e1e-4")][4]["decoders_integral"]["cuda"] = 1.2
    crit = w.criteria()
    assert crit["certified-integrals"]["met"] is False and "1.2" in crit["certified-integrals"]["measured"]["en"]


def test_the_overhead_and_the_rate_limits() -> None:
    crit = full_world(certified_bits=140).criteria()  # 1.4 times Lorenzo, 0.875 times the tightened bound
    assert crit["certified-overhead"]["met"] is False and crit["certified-rate-vs-tightened"]["met"] is False
    assert crit["certified-overhead"]["measured"]["en"].count("1.3") >= 1


def test_one_comparison_above_the_limit_among_many_below_fails_the_criterion_and_is_named() -> None:
    w = full_world(certified_bits=100)
    w.put("swe", "certified", "e1e-4", [rec("swe", "certified", i, 120 + 3 * i, tag="e1e-4") for i in range(N)])
    crit = w.criteria()["certified-overhead"]
    assert crit["met"] is False
    for lang, unit in (("en", "bits per value"), ("es", "bits por valor")):
        text = crit["measured"][lang]
        assert "swe" in text and "e1e-4" in text and unit in text, text
        assert "20 " in text and "21 " in text, text  # 20 of 21 comparisons within the limit
    assert "every case and bound" in crit["statement"]["en"] and "cada caso y cota" in crit["statement"]["es"]


def test_every_comparison_within_the_limit_passes_it() -> None:
    crit = full_world(certified_bits=100).criteria()
    assert crit["certified-overhead"]["met"] is True and crit["certified-rate-vs-tightened"]["met"] is True
    assert "21 of 21" in crit["certified-overhead"]["measured"]["en"] and "21 de 21" in crit["certified-overhead"]["measured"]["es"]


def test_the_projection_has_a_criterion_with_no_limit_and_the_published_methods_their_ladder_criteria() -> None:
    w = full_world()
    for method in ("certified-projection", "running-budget", "restore"):
        w.put("trl2d", method, "e1e-3", [rec("trl2d", method, i, 200 + i) for i in range(N)])
    crit = w.criteria()
    assert crit["certified-projection-recovery"]["met"] is True and "times" in crit["certified-projection-recovery"]["measured"]["en"]
    for mid in ("running-budget", "restore"):
        assert crit[f"{mid}-bound-holds"]["met"] is True and crit[f"{mid}-integrals"]["met"] is True


# ---- the other bases and the full codec ---------------------------------------------------------------------------------------

def test_certified_over_another_base_reports_every_platform_it_was_measured_on_and_its_overhead() -> None:
    crit = full_world().criteria()
    sz3 = crit["certified-sz3-recovery"]
    assert sz3["met"] is True, sz3["measured"]["en"]
    assert "CUDA" in sz3["measured"]["en"] and "not measured" in sz3["measured"]["en"] and "1.08" in sz3["measured"]["en"]
    assert crit["certified-set-field-recovery"]["met"] is True
    broken = full_world()
    broken.results[("swe", "certified-sz3", "e1e-3")][0]["decoders"]["cpu"] = 1.5
    assert broken.criteria()["certified-sz3-recovery"]["met"] is False


def test_the_full_codec_needs_every_platform() -> None:
    assert full_world().criteria()["tesela-recovery"]["met"] is True
    crit = full_world(cuda=None).criteria()
    assert crit["tesela-recovery"]["met"] is False and "CUDA" in crit["tesela-recovery"]["measured"]["en"]


# ---- the tessellation ---------------------------------------------------------------------------------------------------------

def test_the_rate_criterion_counts_the_cases_that_meet_it_at_every_bound() -> None:
    crit = full_world(tess_ratio=0.8, tess_cases=COUNTED[:4]).criteria()["tessellation-rate"]
    assert crit["met"] is True, crit["measured"]["en"]
    assert "e1e-2: 4 of 6" in crit["measured"]["en"] and "trl2d 0.8" in crit["measured"]["en"]
    crit = full_world(tess_ratio=0.8, tess_cases=COUNTED[:3]).criteria()["tessellation-rate"]
    assert crit["met"] is False and "3 of 6" in crit["measured"]["en"]


def test_a_case_that_fails_at_one_bound_fails_the_criterion_at_that_bound() -> None:
    w = full_world(tess_ratio=0.8, tess_cases=COUNTED[:4])
    for case in COUNTED[:2]:  # two of the four winners lose at the loosest bound
        w.results[(case, "tessellation", "e1e-2")] = [rec(case, "tessellation", i, 1500 + 3 * i, tag="e1e-2", prefixes=[prefix(0)]) for i in range(N)]
    crit = w.criteria()["tessellation-rate"]
    assert crit["met"] is False and "e1e-2: 2 of 6" in crit["measured"]["en"]


def test_era5_is_reported_not_counted() -> None:
    crit = full_world(tess_ratio=0.8, tess_cases=("era5",) + COUNTED[:3]).criteria()["tessellation-rate"]
    assert crit["met"] is False and "e1e-2: 3 of 6" in crit["measured"]["en"] and "era5 (not counted) 0.8" in crit["measured"]["en"]


def test_a_ratio_without_significance_does_not_count() -> None:
    w = full_world(tess_ratio=0.8)
    for case in COUNTED:  # the same ratio with a noisy sign: p well above 0.01
        w.results[(case, "tessellation", "e1e-3")] = [rec(case, "tessellation", i, (700 + 400 * (i % 2)) + 3 * i, prefixes=[prefix(0)]) for i in range(N)]
    crit = w.criteria()["tessellation-rate"]
    assert crit["met"] is False and "e1e-3: 0 of 6" in crit["measured"]["en"]


def test_a_planted_prefix_bound_violation_counts_and_fails_the_criterion() -> None:
    assert full_world().criteria()["tessellation-prefix-bounds"]["met"] is True
    w = full_world()
    w.results[("trl2d", "tessellation", "e1e-3")][2]["prefixes"][0]["violations"] = 1  # one value of one field of one cell
    crit = w.criteria()["tessellation-prefix-bounds"]
    assert crit["met"] is False and "1 violation" in crit["measured"]["en"]
    assert "1 violación" in crit["measured"]["es"] or "1 violaciones" in crit["measured"]["es"]


def test_the_tightness_median_and_its_limit() -> None:
    assert full_world(tightness=1.2).criteria()["tessellation-bound-tightness"]["met"] is True
    crit = full_world(tightness=1.6).criteria()["tessellation-bound-tightness"]
    assert crit["met"] is False and "1.6" in crit["measured"]["en"]


def test_a_tessellation_cell_without_prefixes_does_not_meet_the_prefix_criteria() -> None:
    w = full_world()
    w.results[("trl2d", "tessellation", "e1e-3")] = [rec("trl2d", "tessellation", i, 800 + 3 * i) for i in range(N)]
    crit = w.criteria()
    assert crit["tessellation-prefix-bounds"]["met"] is False and "no prefix" in crit["tessellation-prefix-bounds"]["measured"]["en"]


# ---- the ladder rows ----------------------------------------------------------------------------------------------------------

def test_the_ladder_rows_each_have_a_criterion_and_a_row_that_is_absent_is_not_met() -> None:
    crit = full_world().criteria()
    assert crit["lorenzo-bound-holds"]["met"] is True and crit["sz3-bound-holds"]["met"] is True
    assert crit["lsq-projection-integrals"]["met"] is True, "the integral error of the planted rows is 0.2 tau"
    assert crit["tightened-bound-integrals"]["met"] is True
    for absent in ("zstd-exact", "zfp-bound-holds", "sperr-bound-holds", "patch-pca-bound-holds", "shape-gain-vq-bound-holds",
                   "legendre-bound-holds", "vqvae-bound-holds", "vqvae-usage-perplexity", "fsq-bound-holds", "rfsq-prefixes-decode",
                   "rfsq-bound-holds", "ae-predictor-bound-holds"):
        assert crit[absent]["met"] is False, absent
        assert "no measured cell" in crit[absent]["measured"]["en"].lower(), absent
    assert crit["lorenzo-bound-holds"]["method_id"] == "lorenzo"


def test_the_lossless_row_must_decode_exactly() -> None:
    w = Planted()
    w.put("trl2d", "zstd", "e1e-3", [rec("trl2d", "zstd", i, 5000, err=0.0, itau=0.0) for i in range(N)])
    assert w.criteria()["zstd-exact"]["met"] is True
    w.put("trl2d", "zstd", "e1e-2", [rec("trl2d", "zstd", i, 5000, tag="e1e-2", err=0.1) for i in range(N)])
    assert w.criteria()["zstd-exact"]["met"] is False


def test_a_row_with_a_failed_or_unmeasured_cell_does_not_meet_its_bound_criterion() -> None:
    w = full_world()
    cells, comparisons = w.build()
    cells.append(export.not_measured_cell("trl2d", "lorenzo", "e1e-5", {"en": "no model", "es": "sin modelo"}))
    crit = {c["id"]: c for c in export.criteria(cells, comparisons)}
    assert crit["lorenzo-bound-holds"]["met"] is False and "1 not measured" in crit["lorenzo-bound-holds"]["measured"]["en"]


def test_the_residual_prefixes_must_all_decode_and_the_codebook_use_is_reported() -> None:
    w = Planted()
    w.put("trl2d", "rfsq", "e1e-3", [rec("trl2d", "rfsq", i, 700, prefixes=[prefix(0, tightness=None), prefix(1, tightness=None)]) for i in range(N)])
    learned = {"codebook_size": 512, "n_symbols": 192, "n_used": 128, "perplexity": 90.5}
    w.put("trl2d", "vqvae", "e1e-3", [rec("trl2d", "vqvae", i, 900, learned=learned) for i in range(N)])
    crit = w.criteria()
    assert crit["rfsq-prefixes-decode"]["met"] is True and "2 prefix" in crit["rfsq-prefixes-decode"]["measured"]["en"]
    assert crit["vqvae-usage-perplexity"]["met"] is True
    assert "0.25" in crit["vqvae-usage-perplexity"]["measured"]["en"] and "90.5" in crit["vqvae-usage-perplexity"]["measured"]["en"]
    assert "0,25" in crit["vqvae-usage-perplexity"]["measured"]["es"]
    w.put("trl2d", "rfsq", "e1e-2", [rec("trl2d", "rfsq", i, 700, tag="e1e-2") for i in range(N)])  # a cell with no prefix measured
    assert w.criteria()["rfsq-prefixes-decode"]["met"] is False


# ---- absence, language and names ----------------------------------------------------------------------------------------------

def test_an_empty_matrix_meets_no_criterion_and_each_says_what_is_missing() -> None:
    crit = export.criteria([], [])
    assert crit and not any(c["met"] for c in crit)
    for c in crit:
        assert c["measured"]["en"] and c["measured"]["es"]
        assert re.search(r"no |not |absent|missing|0 of|none", c["measured"]["en"], re.I), c["id"]


def test_spanish_writes_decimal_commas_and_english_decimal_points_in_every_sentence() -> None:
    for crit in (full_world().criteria(), full_world(cuda=None, tess_ratio=1.0, violations=2).criteria()):
        for c in crit.values():
            for part in ("statement", "measured"):
                en, es = c[part]["en"], c[part][ "es"]
                assert not re.search(r"\d\.\d", es), (c["id"], es)
                assert not re.search(r"\d,\d", en), (c["id"], en)
    # a number that has a fractional part appears with a comma in the Spanish sentence of the same criterion
    c = full_world().criteria()["certified-bound-cpu"]
    assert "0,9" in c["measured"]["es"] and "0.9" in c["measured"]["en"]
    over = full_world().criteria()["certified-overhead"]["measured"]
    assert "(límite 1,05)" in over["es"] and "(limit 1.05)" in over["en"]


def test_no_criterion_text_names_a_method_tier() -> None:
    banned = re.compile(r"classical|state of the art|state-of-the-art|beyond|SOTA|BS-\d|clásic|estado del arte|más allá", re.I)
    for c in export.criteria(*full_world().build()):
        for part in ("statement", "measured"):
            for lang in ("en", "es"):
                assert not banned.search(c[part][lang]), (c["id"], c[part][lang])


def test_every_criterion_has_a_unique_id_a_method_and_validates_in_a_matrix() -> None:
    crit = export.criteria(*full_world().build())
    ids = [c["id"] for c in crit]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z0-9][a-z0-9-]*", i) for i in ids)
    assert all(c["method_id"] in methods.METHODS for c in crit)
    assert {"certified-bound-cpu", "certified-bound-cuda", "certified-bound-browser", "certified-integrals", "certified-overhead",
            "certified-rate-vs-tightened", "certified-sz3-recovery", "certified-set-field-recovery", "tessellation-rate",
            "tessellation-prefix-bounds", "tessellation-bound-tightness", "tesela-recovery", "certified-projection-recovery"} <= set(ids)
    doc = {"schema": "tesela.matrix/v1", "engine_version": "0.1.0", "teselado_version": "0.1.1", "bounds": [{"tag": "e1e-3", "bound_rel": 1e-3}],
           "methods": [], "cases": [], "cells": [], "comparisons": [], "criteria": crit}
    errs = contract.validate(doc, "method-matrix")
    assert not any("criteria" in e for e in errs), errs


# ---- comparisons and ablations ------------------------------------------------------------------------------------------------

def test_comparisons_cover_the_declared_pairs() -> None:
    w = full_world()
    pairs = {(c["method_a"], c["method_b"]) for c in w.build()[1]}
    assert {("certified", "lorenzo"), ("certified", "tightened-bound"), ("certified", "lsq-projection"), ("tessellation", "set-field"),
            ("tesela", "tessellation"), ("tesela", "certified"), ("tesela", "sz3"), ("certified-sz3", "sz3"),
            ("certified-set-field", "set-field")} <= pairs
    declared = set(export.pairs_of_comparison())
    assert {("certified", o) for o in ("lsq-projection", "tightened-bound", "lorenzo", "certified-projection", "running-budget",
                                       "restore", "lorenzo-offsets")} | {("certified-projection", "lorenzo"),
            ("certified-smallest-error", "certified")} <= declared


def test_ablation_comparisons_and_variants_exist_at_the_ablation_bound_only() -> None:
    w = Planted()
    for tag in ("e1e-2", methods.ABLATION_BOUND):
        for m, bits in (("tessellation", 800), ("tessellation-fixed-tree", 900), ("tessellation-fixed-levels", 950),
                        ("tessellation-no-bounds", 760), ("tessellation-no-guard", 820), ("set-field", 1000), ("set-field-p8", 1100), ("set-field-p16", 1000),
                        ("certified", 104), ("certified-projection", 106), ("certified-beta-fixed", 110), ("certified-anchor-none", 108), ("certified-anchor-means", 120),
                        ("certified-offsets-none", 130)):
            w.put("trl2d", m, tag, [rec("trl2d", m, i, bits + 3 * i, tag=tag) for i in range(N)])
    pairs = {(c["method_a"], c["method_b"]) for c in w.build()[1]}
    assert {("tessellation-fixed-tree", "tessellation"), ("tessellation-fixed-levels", "tessellation"),
            ("tessellation-no-bounds", "tessellation"), ("set-field-p8", "set-field"), ("set-field-p16", "set-field"),
            ("certified-beta-fixed", "certified-projection"), ("certified-anchor-none", "certified-projection"),
            ("certified-anchor-means", "certified-projection"), ("certified-offsets-none", "certified-projection"),
            ("tessellation-no-guard", "tessellation")} <= pairs


def test_the_ablation_tables_give_median_bits_with_intervals_and_the_refine_share() -> None:
    def streams(bits, share):
        return {"codes": bits - int(bits * share), "refine": int(bits * share)}

    results = {}
    for m, bits, share in (("certified", 990, 0.0), ("certified-smallest-error", 1100, 0.0), ("certified-projection", 1000, 0.2), ("certified-beta-fixed", 1100, 0.3), ("certified-anchor-none", 1050, 0.25),
                           ("tessellation", 800, 0.0), ("tessellation-fixed-tree", 900, 0.0), ("set-field", 1000, 0.0),
                           ("set-field-p8", 1200, 0.0), ("certified-offsets-none", 1200, 0.3),
                           ("tessellation-no-guard", 850, 0.0)):
        results[m] = [rec("trl2d", m, i, bits + 10 * i, streams=streams(bits + 10 * i, share)) for i in range(N)]
    tables = export.ablation_tables("trl2d", methods.ABLATION_BOUND, results)
    by = {t["group"]: t for t in tables}
    assert set(by) == {"certified", "projection", "tessellation", "set-field"}
    assert [r["method_id"] for r in by["certified"]["rows"]] == ["certified", "certified-smallest-error", "lorenzo-offsets"]
    assert all(r["refine_share"] is None for r in by["certified"]["rows"])
    assert "certified-offsets-none" in [r["method_id"] for r in by["projection"]["rows"]]
    assert "tessellation-no-guard" in [r["method_id"] for r in by["tessellation"]["rows"]]
    cert = {r["method_id"]: r for r in by["projection"]["rows"]}
    proj = cert["certified-projection"]
    assert proj["bits"]["median"] == pytest.approx(1045) and proj["refine_share"] == pytest.approx(0.2, abs=0.01)
    assert cert["certified-anchor-means"]["bits"] is None and cert["certified-anchor-means"]["n"] == 0
    assert proj["bits"]["ci_low"] <= 1045 <= proj["bits"]["ci_high"]
    assert all(r["refine_share"] is None for r in by["tessellation"]["rows"])
    assert by["set-field"]["rows"][0]["method_id"] == "set-field"


# ---- the statistics: no interval, equal pairs ---------------------------------------------------------------------------------

def test_one_held_out_field_has_no_interval_and_a_comparison_of_one_pair_has_no_wilcoxon() -> None:
    a, b = [rec("nyx", "certified", 0, 100)], [rec("nyx", "lorenzo", 0, 90)]
    cell = export.build_cell("nyx", "certified", "e1e-3", a, 1, None)
    assert cell["interval_reason"]["en"] and cell["interval_reason"]["es"]
    assert cell["bpv"]["ci_low"] == cell["bpv"]["median"] == cell["bpv"]["ci_high"]
    cmp = export.compare("nyx", "e1e-3", "certified", a, "lorenzo", b)
    assert cmp["wilcoxon_p"] is None and cmp["reason"]["en"] and cmp["n"] == 1


def test_equal_bits_in_every_pair_give_p_one_with_the_reason_and_never_an_exception() -> None:
    a = [rec("c", "tessellation", i, 100 + i) for i in range(5)]
    b = [rec("c", "set-field", i, 100 + i) for i in range(5)]
    cmp = export.compare("c", "e1e-3", "tessellation", a, "set-field", b)
    assert cmp["wilcoxon_p"] == 1.0 and cmp["median_ratio"] == 1.0 and "equal" in cmp["reason"]["en"]
    assert export.compare("c", "e1e-3", "tessellation", a, "set-field", [rec("c", "set-field", 99, 5)]) is None
