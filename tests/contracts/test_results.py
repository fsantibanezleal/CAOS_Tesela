"""Catalog row result-record 3.0.0 (boundary B6, evaluate to the matrix and the manuscripts): evaluate writes valid records,
the matrix aggregates any valid records, and the example is swappable for what evaluate writes."""
from __future__ import annotations

import copy

import pytest
from pipeline import methods
from pipeline.stages import export

from contract_schemas import ROOT, errors, load_json

EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "result-record.json"


def test_evaluate_writes_valid_records(world):
    for (mid, tag), rows in world.results.items():
        assert rows, (mid, tag)
        for r in rows:
            assert errors("result-record", r) == [], (mid, tag)
            assert r["bpv"] == pytest.approx(r["payload_bits"] / r["n_values"])
    keys = [(r["sample_id"], r["method_id"], r["bound"]) for rows in world.results.values() for r in rows]
    assert len(keys) == len(set(keys)), "one record per (case, sample, method, bound)"


def test_the_example_conforms():
    assert errors("result-record", load_json(EXAMPLE)) == []


def test_matrix_aggregates_any_valid_records():
    base = load_json(EXAMPLE)
    rows = []
    for i in range(7):
        r = copy.deepcopy(base)
        r["sample_id"] = f"test-{i:04d}"
        r["run"] = f"00-{i:04d}"
        r["payload_bits"] = base["payload_bits"] + 40 * i
        r["bpv"] = r["payload_bits"] / r["n_values"]
        assert errors("result-record", r) == []
        rows.append(r)
    cell = export.build_cell(base["case_id"], base["method_id"], base["bound"], rows, n_expected=7, failure=None)
    assert cell["status"] == "measured" and cell["n"] == 7
    assert cell["bpv"]["ci_low"] <= cell["bpv"]["median"] <= cell["bpv"]["ci_high"]
    assert cell["bpv"]["median"] == pytest.approx(rows[3]["bpv"])
    assert methods.get(base["method_id"]).name["en"]


def test_adversarial_partial_records_make_a_failed_cell_that_states_the_count():
    base = load_json(EXAMPLE)
    cell = export.build_cell(base["case_id"], base["method_id"], base["bound"], [base] * 3, n_expected=5, failure=None)
    assert cell["status"] == "failed" and cell["n"] == 3 and "3 of 5" in cell["reason"]["en"]


def test_adversarial_an_invalid_record_is_named():
    base = load_json(EXAMPLE)
    for mutate, field in ((lambda d: d.update(bound="1e-3"), "bound"), (lambda d: d.update(bpv=-1), "bpv"),
                          (lambda d: d["decoders"].pop("cuda"), "decoders"), (lambda d: d.pop("seed"), "seed")):
        bad = copy.deepcopy(base)
        mutate(bad)
        assert any(field in e for e in errors("result-record", bad)), field


def test_swap_fixture_and_evaluated_records(world):
    """The example and what evaluate wrote carry the same fields."""
    example = load_json(EXAMPLE)
    written = world.results[("lorenzo", "e1e-3")][0]
    assert set(example) == set(written) and set(example["decoders"]) == set(written["decoders"])


def test_version_1_1_0_fields_are_required_and_typed():
    base = load_json(EXAMPLE)
    for field in ("model", "units", "decoders_integral", "stream_bits"):
        bad = copy.deepcopy(base)
        del bad[field]
        assert any(field in e for e in errors("result-record", bad)), field
    bad = copy.deepcopy(base)
    bad["units"]["out_of_range"] = "yes"
    assert errors("result-record", bad)
    bad = copy.deepcopy(base)
    bad["stream_bits"]["codes"] = -1
    assert errors("result-record", bad)


def test_a_record_of_a_released_model_names_the_weights_behind_it():
    ok = load_json(EXAMPLE)
    ok["model"] = {"key": "set-field-p16", "weights_sha256": "a" * 64, "bytes": 1234}
    assert errors("result-record", ok) == []
    bad = copy.deepcopy(ok)
    bad["model"]["weights_sha256"] = "xyz"
    assert errors("result-record", bad)
    bad = copy.deepcopy(ok)
    del bad["model"]["bytes"]
    assert errors("result-record", bad)


def test_the_swap_a_cell_from_records_carries_units_and_the_model_bytes():
    base = load_json(EXAMPLE)
    base["model"] = {"key": "tessellation", "weights_sha256": "b" * 64, "bytes": 4096}
    base["units"] = {"non_finite": False, "out_of_range": True, "constant": False}
    cell = export.build_cell(base["case_id"], base["method_id"], base["bound"], [base] * 3, n_expected=3, failure=None)
    assert cell["status"] == "measured" and cell["units_violations"] == {"out_of_range": 3, "constant": 0}


def test_version_1_2_0_prefixes_and_learned_stats_are_optional_typed_and_bounded():
    base = load_json(EXAMPLE)
    assert errors("result-record", base) == [], "a 1.1.0 record stays valid"
    ok = copy.deepcopy(base)
    ok["prefixes"] = [{"level": 0, "bits": 120, "max_err_over_eps": 3.5, "bound_over_eps": 4.0, "violations": 0, "tightness": 1.1},
                      {"level": 1, "bits": 300, "max_err_over_eps": 1.0, "bound_over_eps": None, "violations": None, "tightness": None}]
    ok["learned_stats"] = {"codebook_size": 512, "n_symbols": 192, "n_used": 77, "perplexity": 60.5}
    assert errors("result-record", ok) == []
    for mutate, field in ((lambda d: d["prefixes"][0].pop("bits"), "bits"),
                          (lambda d: d["prefixes"][0].update(violations=-1), "violations"),
                          (lambda d: d["prefixes"][0].update(tightness=0.0), "tightness"),
                          (lambda d: d["prefixes"][0].update(extra=1), "extra"),
                          (lambda d: d["learned_stats"].pop("perplexity"), "learned_stats"),
                          (lambda d: d["learned_stats"].update(n_used=0), "learned_stats")):
        bad = copy.deepcopy(ok)
        mutate(bad)
        assert any(field in e for e in errors("result-record", bad)), field
    none = copy.deepcopy(ok)
    none["learned_stats"] = None
    assert errors("result-record", none) == []


def test_the_swap_a_cell_from_records_carries_prefixes_integrals_and_learned_stats():
    base = load_json(EXAMPLE)
    base["decoders_integral"] = {"cpu": 0.4, "cuda": 0.5, "browser": None}
    base["prefixes"] = [{"level": 0, "bits": 100, "max_err_over_eps": 2.0, "bound_over_eps": 2.5, "violations": 0, "tightness": 1.25}]
    base["learned_stats"] = {"codebook_size": 8, "n_symbols": 16, "n_used": 4, "perplexity": 3.0}
    rows = [{**base, "run": f"00-{i:04d}"} for i in range(3)]
    cell = export.build_cell(base["case_id"], base["method_id"], base["bound"], rows, n_expected=3, failure=None)
    assert cell["decoders_integral"] == {"cpu": 0.4, "cuda": 0.5, "browser": None}
    assert cell["prefixes"] == [{"level": 0, "bits": 100.0, "max_err_over_eps": 2.0, "bound_over_eps": 2.5, "violations": 0,
                                 "tightness": 1.25}]
    assert cell["learned_stats"]["codebook_size"] == 8 and cell["learned_stats"]["perplexity"]["median"] == 3.0
    assert cell["interval_reason"] is None
    one = export.build_cell(base["case_id"], base["method_id"], base["bound"], [base], n_expected=1, failure=None)
    assert one["interval_reason"]["en"] and one["interval_reason"]["es"]


def test_version_1_3_0_guard_is_optional_and_typed():
    base = load_json(EXAMPLE)
    cands = [{"tree": "pruned", "patch": None, "payload_bits": 900}, {"tree": "fixed", "patch": 16, "payload_bits": 800}]
    old = {k: v for k, v in base.items() if k != "guard"}
    assert errors("result-record", old) == [], "a 1.2.0 record stays valid"
    for guard in (None, {"kept": "fixed", "patch": 16, "candidates": cands}, {"kept": "pruned", "patch": None, "candidates": None}):
        assert errors("result-record", {**base, "guard": guard}) == [], guard
    for guard in ({"kept": "other", "patch": None, "candidates": None},
                  {"kept": "pruned", "patch": None, "candidates": [{"tree": "pruned", "patch": None, "payload_bits": -1}]},
                  {"kept": "pruned", "patch": None}):
        assert any("guard" in e for e in errors("result-record", {**base, "guard": guard})), guard


def test_a_guard_candidate_may_say_what_its_tree_was_priced_on_and_nothing_else_is_accepted() -> None:
    base = load_json(EXAMPLE)
    cand = {"tree": "fixed", "patch": 8, "payload_bits": 5296, "priced_on": "differences"}
    guard = {"kept": "fixed", "patch": 8, "candidates": [cand, {**cand, "priced_on": "codes"}]}
    assert errors("result-record", {**base, "guard": guard}) == []
    for bad in ({**cand, "priced_on": "bits"}, {**cand, "other": 1}):
        assert errors("result-record", {**base, "guard": {**guard, "candidates": [bad]}}), bad
