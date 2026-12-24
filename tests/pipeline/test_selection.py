"""The select step: the rule (smallest median, a tie to the smaller model then the smaller patch, a failed candidate never
chosen), the committed document, the evidence it keeps, and that it never reads the evaluate selection."""
from __future__ import annotations

import copy
import json

import h5py
import numpy as np
import pytest
from test_evaluate_rows import make_rig

from pipeline import selection
from pipeline import methods as methods_mod
from pipeline.io import formats
from pipeline.stages import preprocess, train


def cand(params: dict, bpv: float | None, model_bytes: int | None = 0, failed: str | None = None) -> dict:
    return {"params": params, "model_bytes": model_bytes, "median_bpv": bpv, "n": 3 if bpv is not None else 0, "failed": failed}


def test_the_smallest_median_wins() -> None:
    chosen, reason = selection.choose([cand({"patch": 8}, 3.2), cand({"patch": 16}, 3.0), cand({"patch": 32}, 3.4)])
    assert chosen["params"] == {"patch": 16} and reason is None


def test_a_tie_within_half_a_percent_goes_to_the_smaller_model_then_the_smaller_patch() -> None:
    near = [cand({"patch": 16}, 3.000, 5000), cand({"patch": 8}, 3.010, 9000), cand({"patch": 32}, 3.014, 1000)]
    assert selection.choose(near)[0]["params"] == {"patch": 32}  # 3.014 is within 0.5% of 3.0: the smallest model
    same_size = [cand({"patch": 32}, 3.0), cand({"patch": 8}, 3.01), cand({"patch": 16}, 3.005)]
    assert selection.choose(same_size)[0]["params"] == {"patch": 8}
    apart = [cand({"patch": 16}, 3.000, 5000), cand({"patch": 32}, 3.020, 10)]  # 0.67% apart: not a tie
    assert selection.choose(apart)[0]["params"] == {"patch": 16}


def test_a_model_key_is_ordered_by_its_size() -> None:
    chosen, _ = selection.choose([cand({"key": "set-field-p32"}, 5.0, 100), cand({"key": "set-field-p8"}, 5.0, 100),
                                  cand({"key": "set-field-p16"}, 5.0, 100)])
    assert chosen["params"] == {"key": "set-field-p8"}


def test_a_candidate_whose_engine_raised_is_never_chosen_and_all_failing_chooses_none() -> None:
    chosen, _ = selection.choose([cand({"patch": 8}, None, None, "ValueError: no"), cand({"patch": 16}, 9.0)])
    assert chosen["params"] == {"patch": 16}
    chosen, reason = selection.choose([cand({"patch": 8}, None, None, "ValueError: needs 4096 patches"), cand({"patch": 16}, None, None, "x")])
    assert chosen is None and "every candidate failed" in reason and "4096" in reason


def test_a_missing_entry_makes_the_row_not_measured_with_the_reason_to_run_select() -> None:
    row = methods_mod.get("legendre")
    for sel_case in (None, {"rows": {}}):
        with pytest.raises(selection.NotMeasured) as exc:
            selection.params_of(sel_case, row)
        assert exc.value.reason == {"en": "no validated parameters; run `select`", "es": "sin parámetros validados; ejecute `select`"}
    none_chosen = {"rows": {"legendre": {"chosen": None, "reason": "every candidate failed; the first: boom", "candidates": []}}}
    with pytest.raises(selection.NotMeasured, match="boom"):
        selection.params_of(none_chosen, row)
    ok = {"rows": {"legendre": {"chosen": {"patch": 16}, "candidates": []}}}
    assert selection.params_of(ok, row) == {"patch": 16}


def test_the_document_has_its_schema_and_is_checked(tmp_path) -> None:
    doc = selection.new_document(7, 5)
    assert doc["schema"] == "tesela.selection/v1" == selection.SCHEMA and doc["bound"] == "e1e-3" and doc["seed"] == 7
    assert selection.validate(doc) == []
    doc["cases"]["c"] = {"rows": {"legendre": {"chosen": None, "candidates": []}}}
    assert "no chosen value and no reason" in selection.validate(doc)[0]
    assert "schema" in selection.validate({"schema": "x"})[0]
    good = selection.new_document(1)
    good["cases"]["c"] = {"rows": {"legendre": {"chosen": {"patch": 8}, "candidates": []}}}
    selection.write(tmp_path / "s.json", good)
    assert selection.load(tmp_path / "s.json") == good
    assert selection.load(tmp_path / "absent.json") is None
    with pytest.raises(ValueError):
        selection.write(tmp_path / "bad.json", {"schema": "x"})


def test_the_committed_selection_is_valid() -> None:
    doc = selection.load()
    assert doc is None or selection.validate(doc) == []
    if doc is not None:
        assert doc["schema"] == "tesela.selection/v1"


def test_the_loader_sentences_come_back_in_spanish() -> None:
    en = "The checkpoint manifest vqvae.json is absent from the manifests of trl2d, so no released vqvae model exists."
    out = selection.bilingual(en)
    assert out["en"] == en and out["es"].startswith("El manifiesto de punto de control vqvae.json") and "vqvae" in out["es"]
    stale = selection.bilingual("The checkpoint manifest tessellation.json was written by teselado 0.1.0 and the installed engine is 0.1.1.")
    assert "0.1.0" in stale["es"] and "motor instalado es 0.1.1" in stale["es"]
    abi = selection.bilingual("The checkpoint manifest fsq.json was written by teselado 0.1.3 (training_abi 2) and the installed "
                              "engine is 0.1.3 (ABI 1, 0.1.1+).")
    assert abi["es"].startswith("El manifiesto de punto de control fsq.json") and "motor instalado es 0.1.3 (ABI 1, 0.1.1+)" in abi["es"]
    odd = selection.bilingual("something the loader never says")
    assert odd["en"] == odd["es"]


@pytest.fixture(scope="module")
def rig(tmp_path_factory):
    return make_rig(tmp_path_factory.mktemp("select"))


def test_every_tunable_row_has_its_candidates_and_a_chosen_value(rig) -> None:
    rows = rig.doc["cases"][rig.case.id]["rows"]
    assert set(rows) == {"patch-pca", "shape-gain-vq", "legendre", "set-field", "tessellation-fixed-levels", "tessellation-fixed-tree"}
    assert [c["params"] for c in rows["patch-pca"]["candidates"]] == [{"patch": 8}, {"patch": 16}, {"patch": 32}]
    assert [c["params"] for c in rows["legendre"]["candidates"]] == [{"patch": 8}, {"patch": 16}, {"patch": 32}]
    assert len(rows["shape-gain-vq"]["candidates"]) == 9
    assert [c["params"]["levels"] for c in rows["tessellation-fixed-levels"]["candidates"]] == [0, 1, 2, 3, 4]
    for name in ("patch-pca", "legendre"):
        row = rows[name]
        assert row["chosen"] in [c["params"] for c in row["candidates"]] and row["n"] == 3
        ok = [c for c in row["candidates"] if not c["failed"]]
        assert row["median_bpv"] == min(c["median_bpv"] for c in ok) or row["chosen"] is not None
        assert all(c["n"] == 3 and c["median_bpv"] > 0 for c in ok)
    assert rows["patch-pca"]["candidates"][0]["model_bytes"] > 0  # the size of the fitted state is evidence too


def test_a_candidate_the_engine_refuses_is_recorded_with_its_reason_and_never_chosen(rig) -> None:
    row = rig.doc["cases"][rig.case.id]["rows"]["shape-gain-vq"]
    failed = [c for c in row["candidates"] if c["failed"]]
    assert failed and all("non-constant training patches" in c["failed"] and c["median_bpv"] is None for c in failed)
    assert row["chosen"] not in [c["params"] for c in failed]


def test_the_set_field_choice_is_among_the_released_variants_and_the_missing_ones_are_recorded(rig) -> None:
    row = rig.doc["cases"][rig.case.id]["rows"]["set-field"]
    by_key = {c["params"]["key"]: c for c in row["candidates"]}
    assert set(by_key) == {"set-field-p8", "set-field-p16", "set-field-p32"}
    assert by_key["set-field-p32"]["failed"] and "set-field-p32.json is absent" in by_key["set-field-p32"]["failed"]
    assert row["chosen"]["key"] in ("set-field-p8", "set-field-p16")
    assert by_key[row["chosen"]["key"]]["model_bytes"] > 0
    tree_row = rig.doc["cases"][rig.case.id]["rows"]["tessellation-fixed-tree"]
    assert tree_row["chosen"] == {"patch": int(row["chosen"]["key"].split("-p")[1])} and tree_row["candidates"] == []


def test_the_same_inputs_give_the_same_selection(rig) -> None:
    again = selection.new_document(1, 3)
    selection.run_select(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, again, models_root=str(rig.models),
                         manifests_dir=str(rig.manifests), splits_dir=str(rig.splits))
    assert again["cases"] == rig.doc["cases"]


def test_a_fitted_state_is_reused_not_fitted_again(rig) -> None:
    path = selection.state_path(rig.models, rig.case.id, "patch-pca", {"patch": 8}, 1)
    assert path.is_file() and path.with_suffix(".json").is_file()
    side = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert side["sha256"] == formats.sha256_file(path) and side["bytes"] == path.stat().st_size
    before = path.stat().st_mtime_ns
    recipe, nbytes = selection.ensure_fitted(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.models, "patch-pca", {"patch": 8}, 1)
    assert path.stat().st_mtime_ns == before and recipe.state_sha256 == side["sha256"] and nbytes == side["bytes"]
    other_split = copy.deepcopy(rig.toy.split)
    other_split["note"] = "another split"
    selection.ensure_fitted(rig.case, rig.toy.source, other_split, rig.tree, rig.models, "patch-pca", {"patch": 8}, 1)
    assert json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["split_sha256"] != side["split_sha256"]  # refitted
    selection.ensure_fitted(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.models, "patch-pca", {"patch": 8}, 1)  # back


def test_the_selection_never_reads_the_evaluate_selection(rig, monkeypatch) -> None:
    """A planted evaluate field that would change the choice leaves the selection as it was, and no evaluate field is opened."""
    asked: list[str] = []
    real = train.load_fields

    def spy(case, source, split, tree, which, limit, seed):
        asked.append(which)
        return real(case, source, split, tree, which, limit, seed)

    def forbidden(*a, **k):
        raise AssertionError("the selection opened a held-out field record")

    monkeypatch.setattr(train, "load_fields", spy)
    monkeypatch.setattr(preprocess, "load_record", forbidden)
    before = copy.deepcopy(rig.doc["cases"][rig.case.id])
    raw = rig.tree.raw_dir(rig.toy.source["dataset_id"]) / "darcy.hdf5"
    rng = np.random.default_rng(0)
    with h5py.File(raw, "r+") as f:
        for sel in rig.toy.split["evaluate"]:
            for i in range(sel["start"], sel["stop"], sel["step"]):
                f["tensor"][i, 0] = (1000.0 * rng.standard_normal((32, 32))).astype("float32")  # noise that no choice would survive
    doc = selection.new_document(1, 3)
    selection.run_select(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, models_root=str(rig.models),
                         manifests_dir=str(rig.manifests), splits_dir=str(rig.splits))
    assert doc["cases"][rig.case.id] == before
    assert asked and set(asked) <= {"train", "val"} and "val" in asked
