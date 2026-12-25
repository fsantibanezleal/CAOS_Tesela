"""The criteria of the method matrix, computed only from records and cells: a matrix is built here from planted records and every
criterion's ``met`` and measured sentence is read. A criterion whose inputs are absent is not met and says what is missing; a
decoder platform not measured is never met; Spanish prints decimal commas, English decimal points; no tier name appears."""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import re

import pytest

from pipeline import methods, registry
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
           "conservation": None, "rel_l2_weighted": 1e-3, "spectrum_kept": 0.5}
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
    assert "navegador" in crit["certified-bound-browser"]["measured"]["es"] and "browser" not in crit["certified-bound-browser"]["measured"]["es"]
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


def test_the_cells_that_are_not_measured_are_counted_in_the_words_of_each_language() -> None:
    w = full_world(violations=1)
    cells, comparisons = w.build()
    absent = {"en": "no model", "es": "sin modelo"}
    for method in sorted({c["method_id"] for c in cells}):
        cells.append(export.not_measured_cell("trl2d", method, "e1e-5", absent))
        cells += [dict(export.not_measured_cell("darcy", method, tag, absent), status="failed") for tag in ("e1e-5", "e1e-6")]
    crit = [c for c in export.criteria(cells, comparisons) if "not measured" in c["measured"]["en"]]
    assert len(crit) > 10
    for c in crit:
        en, es = c["measured"]["en"], c["measured"]["es"]
        assert not re.search(r"not measured|failed|[Cc]ells", es), (c["id"], es)
        assert "sin medir" in es and ("fallida" in es) == ("failed" in en), (c["id"], es)
    lorenzo = next(c for c in crit if c["id"] == "lorenzo-bound-holds")["measured"]
    assert "2 failed, 1 not measured" in lorenzo["en"] and "2 fallidas, 1 sin medir" in lorenzo["es"]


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
            "tessellation-prefix-bounds", "tessellation-bound-tightness", "tesela-recovery", "certified-projection-recovery",
            "certified-sperr-recovery", "regional-classes-never-longer", "regional-classes-rate", "certified-classes-below-lorenzo",
            "learned-bound-cuda", "lorenzo-classes-bound-holds", "certified-price-of-integrals",
            "certified-offsets-below-projection", "residual-coding-share", "learned-symbols-rare"} <= set(ids)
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
    assert set(by) == {"certified", "projection", "tessellation", "set-field", "residual"}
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


# ---- the residual coded by regions of like statistics -----------------------------------------------------------------------------

TEN = COUNTED + ("era5", "isabel", "miranda", "nyx")


def regional(*, classes_ratio=0.8, ratio_cases=COUNTED, certified_above=(), sperr_bits=80, cuda=0.9, browser=0.9,
             itau_browser=0.5) -> Planted:
    w = Planted()
    for case in TEN:
        for tag in TAGS:
            def put(method, bits, **kw):
                w.put(case, method, tag, [rec(case, method, i, bits, tag=tag, **kw) for i in range(N)])

            classes = int(1000 * (classes_ratio if case in ratio_cases else 0.99))
            put("lorenzo", 1000)
            put("lorenzo-classes", classes)
            put("certified-classes", 1100 if case in certified_above else 900, cuda=cuda, browser=browser, ibrowser=itau_browser)
            put("sperr", 2000)
            put("certified-sperr", sperr_bits, cuda=cuda, browser=browser)
    return w


def test_the_classes_never_longer_criterion_looks_at_every_field() -> None:
    w = regional()
    crit = w.criteria()["regional-classes-never-longer"]
    assert crit["met"] is True and crit["method_id"] == "lorenzo-classes"
    w.results[("swe", "lorenzo-classes", "e1e-3")][4]["payload_bits"] = 1001  # one field, one bit longer
    crit = w.criteria()["regional-classes-never-longer"]
    assert crit["met"] is False and "swe" in crit["measured"]["en"] and "1.001" in crit["measured"]["en"]
    assert "1,001" in crit["measured"]["es"]


def test_the_classes_rate_needs_three_counted_cases_at_every_bound() -> None:
    crit = regional(ratio_cases=COUNTED[:3]).criteria()["regional-classes-rate"]
    assert crit["met"] is True, crit["measured"]["en"]
    assert "trl2d 0.8" in crit["measured"]["en"] and "cavity 0.99" in crit["measured"]["en"] and "0,8" in crit["measured"]["es"]
    crit = regional(ratio_cases=COUNTED[:2]).criteria()["regional-classes-rate"]
    assert crit["met"] is False and "2 of 6" in crit["measured"]["en"]


def test_certified_classes_below_lorenzo_counts_the_ten_cases_and_names_the_ones_above() -> None:
    crit = regional(certified_above=("era5", "nyx")).criteria()["certified-classes-below-lorenzo"]
    assert crit["met"] is True, crit["measured"]["en"]
    assert "8 of 10" in crit["measured"]["en"] and "era5 1.1" in crit["measured"]["en"] and "nyx" in crit["measured"]["en"]
    assert "0.1 bits per value" in crit["measured"]["en"] and "0,1 bits por valor" in crit["measured"]["es"]
    assert regional(certified_above=("era5", "nyx", "swe")).criteria()["certified-classes-below-lorenzo"]["met"] is False
    broken = regional(itau_browser=1.2).criteria()["certified-classes-below-lorenzo"]
    assert broken["met"] is False and "1.2" in broken["measured"]["en"]


def test_certified_over_sperr_has_the_recovery_criterion_and_no_limit() -> None:
    crit = regional(sperr_bits=5000).criteria()["certified-sperr-recovery"]
    assert crit["met"] is True and "2.5" in crit["measured"]["en"] and "SPERR" in crit["measured"]["en"]
    assert regional(cuda=1.5).criteria()["certified-sperr-recovery"]["met"] is False


def test_the_tessellation_sentence_states_how_much_of_the_gain_is_the_residual_coding() -> None:
    w = full_world(tess_ratio=0.8)
    before = w.criteria()["tessellation-rate"]["met"]
    for case in COUNTED:
        w.put(case, "set-field-classes", "e1e-3", [rec(case, "set-field-classes", i, 500 + 3 * i) for i in range(N)])
        w.put(case, "lorenzo-classes", "e1e-3", [rec(case, "lorenzo-classes", i, 1600 + 3 * i) for i in range(N)])
    crit = w.criteria()["tessellation-rate"]
    assert crit["met"] is before is True, "the two ratios are reported, never judged"
    assert "set-field-classes" in crit["measured"]["en"] and "lorenzo-classes" in crit["measured"]["en"]
    assert "1.584" in crit["measured"]["en"] and "0.5042" in crit["measured"]["en"] and "1,584" in crit["measured"]["es"]


def test_the_learned_bound_on_cuda_criterion_needs_the_cuda_decoder_on_every_cell() -> None:
    w = full_world()
    crit = w.criteria()["learned-bound-cuda"]
    assert crit["met"] is True, crit["measured"]["en"]
    assert "0.9" in crit["measured"]["en"] and "840 descriptions" in crit["measured"]["en"]  # set-field, over it, tessellation and tesela
    rows = w.results[("swe", "tessellation", "e1e-3")]
    rows[0]["decoders"].update(cpu=0.9, cuda=0.95)
    crit = w.criteria()["learned-bound-cuda"]
    assert crit["met"] is True and "0.05" in crit["measured"]["en"] and "0,05" in crit["measured"]["es"]
    rows[0]["decoders"]["cuda"] = 1.02
    crit = w.criteria()["learned-bound-cuda"]
    assert crit["met"] is False and "1.02" in crit["measured"]["en"]
    crit = full_world(cuda=None).criteria()["learned-bound-cuda"]
    assert crit["met"] is False and "not measured" in crit["measured"]["en"] and "sin medir" in crit["measured"]["es"]


def test_the_pairs_of_the_residual_coding_are_declared_and_carry_the_largest_ratio() -> None:
    declared = set(export.pairs_of_comparison())
    certified = ("lorenzo", "lorenzo-classes", "certified", "lsq-projection", "tightened-bound", "running-budget", "restore")
    assert {("lorenzo-classes", "lorenzo"), ("lorenzo-classes", "sz3"), ("certified-sperr", "sperr"), ("certified-sperr", "lorenzo"),
            ("certified-sperr", "certified-classes"), ("tessellation", "lorenzo-classes"), ("tesela", "certified-classes"),
            ("set-field-classes", "set-field"), ("tessellation-plain-residual", "tessellation"),
            ("tessellation-no-symbols", "tessellation"), ("tessellation", "set-field-classes")} <= declared
    assert {("certified-classes", o) for o in certified} <= declared
    w = regional()
    w.results[("swe", "lorenzo-classes", "e1e-3")][4]["payload_bits"] = 1100
    cmp = next(c for c in w.build()[1] if (c["case_id"], c["bound"], c["method_a"], c["method_b"]) == ("swe", "e1e-3", "lorenzo-classes", "lorenzo"))
    assert cmp["max_ratio"] == pytest.approx(1.1) and cmp["median_ratio"] == pytest.approx(0.8)


def test_the_residual_ablation_group_and_the_two_tessellation_rows() -> None:
    results = {m: [rec("trl2d", m, i, 800 + 3 * i) for i in range(N)]
               for m in ("lorenzo", "lorenzo-classes", "set-field", "set-field-classes", "tessellation", "tessellation-plain-residual",
                         "tessellation-no-symbols")}
    by = {t["group"]: [r["method_id"] for r in t["rows"]] for t in export.ablation_tables("trl2d", methods.ABLATION_BOUND, results)}
    assert by["residual"] == ["lorenzo", "lorenzo-classes", "set-field", "set-field-classes", "tessellation-plain-residual",
                              "tessellation"]
    assert {"tessellation-plain-residual", "tessellation-no-symbols"} <= set(by["tessellation"])
    assert "set-field-classes" in by["set-field"]


def test_the_cell_summarizes_the_classes_of_its_fields() -> None:
    blocks = [{"differences": True, "n_classes": 4, "n_leaves": 10, "map_bits": 80, "symbol_bits": 720},
              {"differences": False, "n_classes": 1, "n_leaves": 0, "map_bits": 0, "symbol_bits": 800},
              {"differences": True, "n_classes": 2, "n_leaves": 6, "map_bits": 40, "symbol_bits": 760}]
    rows = [dict(rec("swe", "lorenzo-classes", i, 800), residual_classes=b) for i, b in enumerate(blocks)]
    cell = export.build_cell("swe", "lorenzo-classes", "e1e-3", rows, 3, None)
    assert cell["residual_classes"] == {"share_with_classes": pytest.approx(2 / 3), "differences_share": pytest.approx(2 / 3),
                                        "n_classes": {"min": 1, "max": 4}, "n_leaves": 6.0, "map_share": pytest.approx(0.05)}
    plain = export.build_cell("swe", "lorenzo", "e1e-3", [rec("swe", "lorenzo", i, 800) for i in range(3)], 3, None)
    assert "residual_classes" not in plain


def test_the_cell_has_the_two_measures_with_their_intervals() -> None:
    rows = [dict(rec("swe", "lorenzo", i, 800), rel_l2_weighted=1e-3 * (i + 1), spectrum_kept=0.5) for i in range(3)]
    cell = export.build_cell("swe", "lorenzo", "e1e-3", rows, 3, None)
    assert cell["rel_l2_weighted"]["median"] == pytest.approx(2e-3) and cell["spectrum_kept"]["median"] == 0.5
    mesh = export.build_cell("airfrans", "lorenzo", "e1e-3", [dict(r, spectrum_kept=None) for r in rows], 3, None)
    assert mesh["spectrum_kept"] is None
    empty = export.not_measured_cell("swe", "lorenzo", "e1e-3", {"en": "a", "es": "b"})
    assert empty["rel_l2_weighted"] is None and empty["spectrum_kept"] is None


# ---- the four criteria on where the bits come from --------------------------------------------------------------------------------

def shares(*, price=1.03, price_above=(), projection=1100, projection_below=(), classes=850, tessellation=800, gain_cases=COUNTED,
           symbols=2) -> Planted:
    """Ten cases with the certified recovery, the same offsets for rate alone, the projection, the coding by regions and the
    tessellation, ``symbols`` of whose ten descriptions hold a learned symbol."""
    w = Planted()
    for case in TEN:
        for tag in TAGS:
            def put(method, bits, **kw):
                w.put(case, method, tag, [rec(case, method, i, bits, tag=tag, **kw) for i in range(N)])

            put("lorenzo", 1000)
            put("certified", int(1000 * (1.2 if (case, tag) in price_above else price)))
            put("certified-projection", 900 if case in projection_below else projection + 100)
            put("lorenzo-classes", classes)
            put("lorenzo-offsets", 1000)
            if case in COUNTED:
                bits = tessellation if case in gain_cases else 1010
                w.put(case, "tessellation", tag, [
                    rec(case, "tessellation", i, bits, tag=tag, prefixes=[prefix(0)],
                        streams={"tree": 8, "symbols.q0": 240 if i < symbols else 8, "symbols.q1": 8, "residual": bits - 256})
                    for i in range(N)])
    return w


def test_the_price_of_the_integrals_is_judged_at_the_two_tighter_bounds_and_stated_at_the_third() -> None:
    crit = shares(price_above=(("darcy", "e1e-2"),)).criteria()["certified-price-of-integrals"]
    assert crit["met"] is True and crit["method_id"] == "certified", crit["measured"]["en"]
    assert "e1e-2 (no limit): " in crit["measured"]["en"] and "darcy 1.2" in crit["measured"]["en"] and "darcy 1,2" in crit["measured"]["es"]
    crit = shares(price_above=(("nyx", "e1e-4"),)).criteria()["certified-price-of-integrals"]  # a case that is not counted
    assert crit["met"] is True and "; not counted: era5 1.03, isabel 1.03, miranda 1.03, nyx 1.2" in crit["measured"]["en"], crit["measured"]["en"]
    assert "; no contados: era5 1,03, isabel 1,03, miranda 1,03, nyx 1,2" in crit["measured"]["es"]
    crit = shares(price_above=(("darcy", "e1e-3"),)).criteria()["certified-price-of-integrals"]
    assert crit["met"] is False and "e1e-3: 5 of 6" in crit["measured"]["en"] and "e1e-3: 5 de 6" in crit["measured"]["es"]
    w = shares()
    del w.results[("swe", "lorenzo-offsets", "e1e-4")]
    crit = w.criteria()["certified-price-of-integrals"]
    assert crit["met"] is False and "swe not compared" in crit["measured"]["en"] and "swe sin comparar" in crit["measured"]["es"]


def test_the_offsets_are_below_the_projection_on_nine_cases_at_every_bound() -> None:
    crit = shares(projection_below=("era5",)).criteria()["certified-offsets-below-projection"]
    assert crit["met"] is True and "9 of 10" in crit["measured"]["en"] and "era5 1.144" in crit["measured"]["en"], crit["measured"]["en"]
    crit = shares(projection_below=("era5", "nyx")).criteria()["certified-offsets-below-projection"]
    assert crit["met"] is False and "8 de 10" in crit["measured"]["es"] and "nyx 1,144" in crit["measured"]["es"]


def test_the_share_of_the_gain_that_the_residual_coding_gives() -> None:
    crit = shares(gain_cases=COUNTED[:4]).criteria()["residual-coding-share"]  # (1 - 0.85) / (1 - 0.8) = 0.75
    assert crit["met"] is True and crit["method_id"] == "tessellation", crit["measured"]["en"]
    assert "trl2d 0.75" in crit["measured"]["en"] and "trl2d 0,75" in crit["measured"]["es"]
    assert "airfrans no gain" in crit["measured"]["en"] and "airfrans sin ganancia" in crit["measured"]["es"]
    assert shares(gain_cases=COUNTED[:3]).criteria()["residual-coding-share"]["met"] is False, "a case without a gain counts against it"
    assert shares(classes=950).criteria()["residual-coding-share"]["met"] is False, "a quarter of the gain is not half"


def test_fewer_than_half_of_the_descriptions_keep_a_learned_symbol() -> None:
    w = shares(symbols=4)
    crit = w.criteria()["learned-symbols-rare"]
    assert crit["met"] is True and "24 of 60" in crit["measured"]["en"] and "24 de 60" in crit["measured"]["es"], crit["measured"]["en"]
    assert shares(symbols=5).criteria()["learned-symbols-rare"]["met"] is False, "half is not fewer than half"
    cells, _ = w.build()
    by = {(c["case_id"], c["method_id"], c["bound"]): c for c in cells}
    assert by[("trl2d", "tessellation", "e1e-3")]["symbols_share"] == pytest.approx(0.4)
    assert "symbols_share" not in by[("trl2d", "lorenzo", "e1e-3")]


def test_a_symbol_of_the_base_counts_in_the_full_codec_and_fixed_patches_have_no_share() -> None:
    streams = ({"base.tree": 8, "base.symbols.q0": 96, "offsets": 80}, {"base.tree": 8, "base.symbols.q0": 8, "offsets": 80})
    rows = [rec("swe", "tesela", i, 800, streams=s) for i, s in enumerate(streams)]
    assert export.build_cell("swe", "tesela", "e1e-3", rows, 2, None)["symbols_share"] == 0.5
    fixed = [rec("swe", "set-field", i, 800, streams={"symbols.q0": 400, "residual": 400}) for i in range(2)]
    assert "symbols_share" not in export.build_cell("swe", "set-field", "e1e-3", fixed, 2, None)


def test_the_four_criteria_say_what_is_missing_when_their_rows_are_absent() -> None:
    w = Planted()
    w.put("trl2d", "lorenzo", "e1e-3", [rec("trl2d", "lorenzo", i, 100) for i in range(N)])
    crit = w.criteria()
    for cid in ("certified-price-of-integrals", "certified-offsets-below-projection", "residual-coding-share", "learned-symbols-rare"):
        assert crit[cid]["met"] is False and crit[cid]["measured"]["en"].startswith("No ") and crit[cid]["measured"]["es"], cid


def with_a_failed_cell(w: Planted, case: str, method: str, tag: str) -> dict[str, dict]:
    """The criteria when only three of the ten fields of one cell were recorded: the cell is failed and its comparisons still exist."""
    kept = w.results[(case, method, tag)][:3]
    w.results[(case, method, tag)] = kept
    cells, comparisons = w.build()
    at = next(i for i, c in enumerate(cells) if (c["case_id"], c["method_id"], c["bound"]) == (case, method, tag))
    cells[at] = export.build_cell(case, method, tag, kept, N, None)
    assert cells[at]["status"] == "failed"
    assert any(c["case_id"] == case and c["bound"] == tag and method in (c["method_a"], c["method_b"]) for c in comparisons)
    return {c["id"]: c for c in export.criteria(cells, comparisons)}


@pytest.mark.parametrize(("cid", "world", "method"), [
    ("tessellation-rate", full_world, "tessellation"), ("tessellation-rate", full_world, "set-field"),
    ("residual-coding-share", shares, "tessellation"), ("residual-coding-share", shares, "lorenzo-classes"),
    ("residual-coding-share", shares, "lorenzo"), ("regional-classes-rate", regional, "lorenzo-classes"),
    ("certified-price-of-integrals", shares, "lorenzo-offsets")])
def test_a_failed_cell_in_the_scope_of_a_criterion_leaves_it_unmet_and_is_counted(cid, world, method) -> None:
    assert world().criteria()[cid]["met"] is True, "the other five cases meet it, so only the failed cell can decide"
    crit = with_a_failed_cell(world(), "swe", method, "e1e-3")[cid]
    assert crit["met"] is False, crit["measured"]["en"]
    assert "1 failed" in crit["measured"]["en"] and "Celdas 1 " in crit["measured"]["es"], crit["measured"]


@pytest.mark.parametrize(("cid", "world", "case", "method", "tag"), [
    ("certified-price-of-integrals", shares, "nyx", "certified", "e1e-3"),  # a case that is not counted
    ("certified-price-of-integrals", shares, "swe", "certified", "e1e-2"),  # a bound with no limit
    ("residual-coding-share", shares, "swe", "tessellation", "e1e-2"),
    ("residual-coding-share", shares, "nyx", "lorenzo-classes", "e1e-3"),
    ("regional-classes-rate", regional, "era5", "lorenzo-classes", "e1e-3"),
    ("tessellation-rate", full_world, "era5", "tessellation", "e1e-3")])
def test_a_failed_cell_outside_the_scope_of_a_criterion_does_not_decide_it(cid, world, case, method, tag) -> None:
    crit = with_a_failed_cell(world(), case, method, tag)[cid]
    assert crit["met"] is True, crit["measured"]["en"]


@pytest.mark.parametrize(("cid", "world", "method"), [
    ("tessellation-rate", full_world, "set-field"), ("residual-coding-share", shares, "lorenzo-classes"),
    ("regional-classes-rate", regional, "lorenzo-classes")])
def test_a_counted_case_that_was_not_compared_leaves_the_criterion_unmet(cid, world, method) -> None:
    w = world()
    del w.results[("swe", method, "e1e-3")]
    crit = w.criteria()[cid]
    assert crit["met"] is False and "swe not compared" in crit["measured"]["en"], crit["measured"]["en"]


def test_every_row_of_the_attribution_is_compared_with_the_lorenzo_predictor() -> None:
    declared = set(export.pairs_of_comparison())
    assert {(m, "lorenzo") for m in ("tessellation", "tessellation-plain-residual", "tessellation-no-symbols", "set-field",
                                     "set-field-classes", "lorenzo-classes")} <= declared
    assert len(export.pairs_of_comparison()) == len(declared)


# ---- cells the registry declares and the matrix lacks --------------------------------------------------------------------------

SNAPSHOT = "bc1b04dab70b29c464f8a174b6ca7be2c1a203032235979044f3073c6017fd62"  # the criteria of full_world() before absent cells


def digest(crit: list[dict]) -> str:
    blob = json.dumps(crit, sort_keys=True, ensure_ascii=False).replace("learned-bound-cuda", "learned-decoders-agree")
    return hashlib.sha256(blob.encode()).hexdigest()


def declared_of(w: Planted) -> list[tuple[str, str, str]]:
    return [(c, m, t) for c, m, t in w.results]


def by_id(cells, comparisons, declared) -> dict[str, dict]:
    return {c["id"]: c for c in export.criteria(cells, comparisons, declared=declared)}


def without(w: Planted, **gone) -> Planted:
    out = Planted()
    out.results = {k: v for k, v in w.results.items()
                   if not all(k[{"case": 0, "method": 1, "tag": 2}[name]] == value for name, value in gone.items())}
    return out


def test_a_complete_matrix_keeps_its_verdicts_and_sentences_byte_for_byte() -> None:
    cells, comparisons = full_world().build()
    assert digest(export.criteria(cells, comparisons)) == SNAPSHOT
    assert digest(export.criteria(cells, comparisons, declared=declared_of(full_world()))) == SNAPSHOT


def test_an_absent_case_is_counted_as_not_measured_and_named_once_in_both_languages() -> None:
    cells, comparisons = without(full_world(certified_bits=100), case="swe").build()
    assert by_id(cells, comparisons, None)["certified-overhead"]["met"] is True, "without the declared cells nothing changes"
    crit = by_id(cells, comparisons, declared_of(full_world()))
    for cid in ("certified-bound-cpu", "certified-bound-cuda", "certified-integrals", "certified-overhead",
                "certified-rate-vs-tightened", "tessellation-rate", "tessellation-prefix-bounds", "tessellation-bound-tightness",
                "tessellation-bound-holds", "lorenzo-bound-holds", "tesela-recovery", "certified-sz3-recovery",
                "certified-set-field-recovery", "learned-bound-cuda", "set-field-bound-holds"):
        sent = crit[cid]["measured"]
        assert crit[cid]["met"] is False, (cid, sent["en"])
        assert sent["en"].endswith("Absent from the matrix: swe."), (cid, sent["en"])
        assert sent["es"].endswith("Faltan en la matriz: swe."), (cid, sent["es"])
        assert sent["en"].count("Absent from the matrix") == 1
    assert "not measured" in crit["certified-overhead"]["measured"]["en"]
    assert "18 of 18 comparisons" in crit["certified-overhead"]["measured"]["en"], "the counts given before stay"


def test_an_absent_bound_or_row_of_a_present_case_names_the_case() -> None:
    declared = declared_of(full_world())
    for gone in ({"case": "darcy", "tag": "e1e-4", "method": "certified"}, {"case": "darcy", "method": "certified"}):
        cells, comparisons = without(full_world(certified_bits=100), **gone).build()
        crit = by_id(cells, comparisons, declared)["certified-overhead"]
        assert crit["met"] is False and crit["measured"]["en"].endswith("Absent from the matrix: darcy."), crit["measured"]["en"]


def test_an_absent_cell_outside_a_criterion_s_scope_does_not_decide_it() -> None:
    declared = declared_of(full_world())
    cells, comparisons = without(full_world(tess_ratio=0.8), case="era5").build()
    crit = by_id(cells, comparisons, declared)
    assert crit["tessellation-rate"]["met"] is True, crit["tessellation-rate"]["measured"]["en"]
    assert "Absent" not in crit["tessellation-rate"]["measured"]["en"]
    assert crit["certified-bound-cpu"]["met"] is False and "era5" in crit["certified-bound-cpu"]["measured"]["en"]
    # the price of the integrals is judged at 1e-3 and 1e-4 on the six counted cases only
    offsets = [("trl2d", "lorenzo-offsets", "e1e-2"), ("era5", "lorenzo-offsets", "e1e-3")]
    crit = by_id(*full_world().build(), declared + offsets)["certified-price-of-integrals"]
    assert "Absent" not in crit["measured"]["en"]
    crit = by_id(*full_world().build(), declared + [("trl2d", "lorenzo-offsets", "e1e-3")])["certified-price-of-integrals"]
    assert crit["measured"]["en"].endswith("Absent from the matrix: trl2d.")


def test_a_prefix_level_whose_violations_were_not_counted_is_not_zero() -> None:
    w = full_world()
    w.put("darcy", "tessellation", "e1e-3", [rec("darcy", "tessellation", i, 800 + 3 * i,
                                                 prefixes=[prefix(0, violations=None), prefix(1)]) for i in range(N)])
    crit = w.criteria()["tessellation-prefix-bounds"]
    assert crit["met"] is False and "1 not measured" in crit["measured"]["en"], crit["measured"]["en"]


def test_an_empty_matrix_with_declared_cells_meets_nothing() -> None:
    crit = export.criteria([], [], declared=declared_of(full_world()))
    assert crit and not any(c["met"] for c in crit)


def test_the_declared_cells_of_the_registry_follow_the_domain_and_the_bounds_of_each_row() -> None:
    cells = set(export.declared_cells(registry.list_cases()))
    assert {c for c, _, _ in cells} == {c.id for c in registry.list_cases()} and len(registry.list_cases()) == 10
    nyx = {(m, t) for c, m, t in cells if c == "nyx"}
    assert ("lorenzo", "e1e-2") in nyx and not any(m == "tessellation" for m, _ in nyx), "a row not applicable to the case is not declared"
    ablated = {t for c, m, t in cells if c == "trl2d" and m == "set-field-p8"}
    assert ablated == {methods.ABLATION_BOUND}, "a row measured at one bound is expected at that bound only"


def test_the_written_matrix_counts_the_registry_s_cells_only_when_it_holds_a_case_of_the_product(tmp_path) -> None:
    w = full_world()
    cells, comparisons = w.build()
    case = registry.get_case("trl2d")
    mine = [c for c in cells if c["case_id"] == "trl2d"]
    doc = export.write_matrix(tmp_path / "product", case, mine, [c for c in comparisons if c["case_id"] == "trl2d"], N)
    crit = {c["id"]: c for c in doc["criteria"]}["certified-overhead"]
    assert crit["met"] is False and "darcy" in crit["measured"]["en"] and "nyx" in crit["measured"]["en"]
    toy = dataclasses.replace(case, id="fx-toy")
    doc = export.write_matrix(tmp_path / "toy", toy, [{**c, "case_id": "fx-toy"} for c in mine], [], N)
    assert not any("Absent from the matrix" in c["measured"]["en"] for c in doc["criteria"])
