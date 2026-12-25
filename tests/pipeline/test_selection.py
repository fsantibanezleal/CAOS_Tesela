"""The select step: the rule (smallest median, a tie to the smaller model then the smaller patch, a failed candidate never
chosen), the committed document, the evidence it keeps, and that it never reads the evaluate selection."""
from __future__ import annotations

import copy
import dataclasses
import json

import h5py
import numpy as np
import pytest
from test_evaluate_rows import TAG, desc_of, make_rig
from toycases import mesh_case

from pipeline import selection
from pipeline import methods as methods_mod
from pipeline.bounds import Bound
from pipeline.io import formats
from pipeline.stages import evaluate, preprocess, train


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
    elsewhere = {"rows": {"legendre": {"e1e-2": {"chosen": {"patch": 32}, "candidates": []}}}}
    for sel_case in (None, {"rows": {}}, elsewhere):  # a value chosen at another bound is not one for this
        with pytest.raises(selection.NotMeasured) as exc:
            selection.params_of(sel_case, row, TAG)
        assert exc.value.reason == {"en": "no validated parameters; run `select`", "es": "sin parámetros validados; ejecuta `select`"}
    none_chosen = {"rows": {"legendre": {TAG: {"chosen": None, "reason": "every candidate failed; the first: boom", "candidates": []}}}}
    with pytest.raises(selection.NotMeasured, match="boom"):
        selection.params_of(none_chosen, row, TAG)
    ok = {"rows": {"legendre": {TAG: {"chosen": {"patch": 16}, "candidates": []}, "e1e-2": {"chosen": {"patch": 32}, "candidates": []}}}}
    assert selection.params_of(ok, row, TAG) == {"patch": 16} and selection.params_of(ok, row, "e1e-2") == {"patch": 32}


def test_the_document_has_its_schema_and_is_checked(tmp_path) -> None:
    doc = selection.new_document(7, 5)
    assert doc["schema"] == "tesela.selection/v2" == selection.SCHEMA and doc["seed"] == 7 and doc["max_fields"] == 5
    assert selection.validate(doc) == []
    doc["cases"]["c"] = {"split_sha256": "0" * 64, "rows": {"legendre": {TAG: {"chosen": None, "candidates": []}}}}
    assert selection.validate(doc) == ["c/legendre/e1e-3: no chosen value and no reason"]
    doc["cases"]["c"]["rows"]["legendre"][TAG]["chosen"] = {"patch": 8}
    assert selection.validate(doc) == ["c/legendre/e1e-3: no `engine_version`, the engine the candidates were measured with"]
    doc["cases"]["c"] = {"rows": {"legendre": {}}}
    assert len(selection.validate(doc)) == 2 and "split_sha256" in selection.validate(doc)[0] and "per bound" in selection.validate(doc)[1]
    assert "schema" in selection.validate({"schema": "tesela.selection/v1", "cases": {}})[0]
    good = selection.new_document(1)
    good["cases"]["c"] = {"split_sha256": "0" * 64, "rows": {"legendre": {TAG: {"chosen": {"patch": 8}, "engine_version": "0.1.6", "candidates": []}}}}
    selection.write(tmp_path / "s.json", good)
    assert selection.load(tmp_path / "s.json") == good
    assert selection.load(tmp_path / "absent.json") is None
    with pytest.raises(ValueError):
        selection.write(tmp_path / "bad.json", {"schema": "x"})


def test_the_committed_selection_is_valid() -> None:
    doc = selection.load()
    assert doc is None or selection.validate(doc) == []
    if doc is not None:
        assert doc["schema"] == "tesela.selection/v2"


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


def at_tag(rig, name: str) -> dict:
    return rig.doc["cases"][rig.case.id]["rows"][name][TAG]


def test_every_tunable_row_has_its_candidates_and_a_chosen_value(rig) -> None:
    entry = rig.doc["cases"][rig.case.id]
    assert entry["split_sha256"] == selection.split_hash(rig.toy.split)
    rows = {name: by_bound[TAG] for name, by_bound in entry["rows"].items()}
    assert set(rows) == {"patch-pca", "shape-gain-vq", "legendre", "set-field", "tessellation-fixed-levels", "tessellation-fixed-tree"}
    assert [c["params"]["patch"] for c in rows["patch-pca"]["candidates"]] == [4, 8, 16, 32]
    assert [c["params"]["patch"] for c in rows["legendre"]["candidates"]] == [4, 8, 16, 32]
    assert len(rows["shape-gain-vq"]["candidates"]) == 12
    assert [c["params"]["levels"] for c in rows["tessellation-fixed-levels"]["candidates"]] == [0, 1, 2, 3, 4]
    for name in ("patch-pca", "legendre"):
        row = rows[name]
        assert row["chosen"] in [c["params"] for c in row["candidates"]] and row["n"] == 3
        ok = [c for c in row["candidates"] if not c["failed"]]
        assert row["median_bpv"] == min(c["median_bpv"] for c in ok) or row["chosen"] is not None
        assert all(c["n"] == 3 and c["median_bpv"] > 0 for c in ok)
    assert rows["patch-pca"]["candidates"][0]["model_bytes"] > 0  # the size of the fitted state is evidence too


def test_a_candidate_the_engine_refuses_is_recorded_with_its_reason_and_never_chosen(rig) -> None:
    row = at_tag(rig, "shape-gain-vq")
    failed = [c for c in row["candidates"] if c["failed"]]
    assert failed and all("non-constant training patches" in c["failed"] and c["median_bpv"] is None for c in failed)
    assert row["chosen"] not in [c["params"] for c in failed]


def test_the_set_field_choice_is_among_the_released_variants_and_the_missing_ones_are_recorded(rig) -> None:
    row = at_tag(rig, "set-field")
    by_key = {c["params"]["key"]: c for c in row["candidates"]}
    assert set(by_key) == {"set-field-p8", "set-field-p16", "set-field-p32"}
    assert by_key["set-field-p32"]["failed"] and "set-field-p32.json is absent" in by_key["set-field-p32"]["failed"]
    assert row["chosen"]["key"] in ("set-field-p8", "set-field-p16")
    assert by_key[row["chosen"]["key"]]["model_bytes"] > 0
    tree_row = at_tag(rig, "tessellation-fixed-tree")
    assert tree_row["chosen"] == {"patch": int(row["chosen"]["key"].split("-p")[1])} and tree_row["candidates"] == []


def test_the_same_inputs_give_the_same_selection(rig) -> None:
    again = selection.new_document(1, 3)
    selection.run_select(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, again, models_root=str(rig.models),
                         manifests_dir=str(rig.manifests), splits_dir=str(rig.splits), bounds=[TAG])
    assert again["cases"] == rig.doc["cases"]


def legendre_only(rig):
    """The case with one tunable row, whose candidates are quick to measure."""
    return dataclasses.replace(rig.case, methods=("legendre", "lorenzo"))


def test_every_bound_has_its_own_measurements_and_choice(rig) -> None:
    case, doc = legendre_only(rig), selection.new_document(1, 3)
    kw = {"models_root": str(rig.models), "manifests_dir": str(rig.manifests), "splits_dir": str(rig.splits)}
    selection.run_select(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, **kw)
    row = doc["cases"][case.id]["rows"]["legendre"]
    assert list(row) == ["e1e-2", "e1e-3", "e1e-4"]
    for i in range(4):  # a tighter bound costs every candidate more: the numbers are measured at their bound
        assert row["e1e-2"]["candidates"][i]["median_bpv"] < row["e1e-3"]["candidates"][i]["median_bpv"] < row["e1e-4"]["candidates"][i]["median_bpv"]
    for r in row.values():
        assert r["chosen"] == selection.choose(r["candidates"])[0]["params"] and r["engine_version"] == selection.TESELADO_VERSION
    assert row["e1e-3"] == at_tag(rig, "legendre")


def test_a_run_at_some_bounds_keeps_the_others_of_the_same_split_and_drops_those_of_another(rig) -> None:
    case, doc = legendre_only(rig), selection.new_document(1, 3)
    kw = {"models_root": str(rig.models), "manifests_dir": str(rig.manifests), "splits_dir": str(rig.splits)}
    mark = {**at_tag(rig, "legendre"), "from": "an earlier run"}
    doc["cases"][case.id] = {"split_sha256": selection.split_hash(rig.toy.split), "rows": {"legendre": {"e1e-4": mark, "e1e-2": mark}}}
    selection.run_select(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, bounds=["e1e-2"], **kw)
    row = doc["cases"][case.id]["rows"]["legendre"]
    assert list(row) == ["e1e-2", "e1e-4"] and row["e1e-4"] == mark and row["e1e-2"]["n"] == 3
    doc["cases"][case.id]["split_sha256"] = "0" * 64
    selection.run_select(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, bounds=["e1e-2"], **kw)
    assert list(doc["cases"][case.id]["rows"]["legendre"]) == ["e1e-2"]
    for old in ({**mark, "engine_version": "0.0.1"}, {**mark, "candidates": mark["candidates"][1:]}):  # another engine, a smaller grid
        doc["cases"][case.id]["rows"]["legendre"]["e1e-4"] = old
        selection.run_select(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, bounds=["e1e-2"], **kw)
        assert list(doc["cases"][case.id]["rows"]["legendre"]) == ["e1e-2"]
    with pytest.raises(ValueError, match="e1e-9"):
        selection.run_select(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, doc, bounds=["e1e-9"], **kw)


def test_the_values_reach_the_row_at_their_bound_and_another_split_engine_or_grid_refuses_them(rig) -> None:
    from pipeline.stages import export

    doc = copy.deepcopy(rig.doc)
    chosen = {"e1e-2": 32, "e1e-3": 16, "e1e-4": 8}
    doc["cases"][rig.case.id]["rows"]["legendre"] = {t: {**at_tag(rig, "legendre"), "chosen": {"patch": p}} for t, p in chosen.items()}
    out = rig.run(["legendre"], tags=tuple(chosen), selection=doc)
    assert not out.not_measured and not out.failures
    for tag, patch in chosen.items():
        assert desc_of(rig, "legendre", tag=tag).header["codec"]["params"]["patch"] == patch
    resolver = export.Resolver(rig.case, rig.toy.source, rig.toy.split, rig.tree, selection=doc, manifests_dir=rig.manifests,
                               models_root=rig.models, splits_dir=rig.splits, seed=1)
    for tag, patch in chosen.items():
        assert resolver.codec("legendre", Bound.make(tag, rig.case.bound_rel(tag), span=1.0, spacing=(1.0, 1.0)))[0].params["patch"] == patch
    measured = at_tag(rig, "legendre")
    for old in ({**measured, "engine_version": "0.0.1"}, {**measured, "candidates": measured["candidates"][1:]}):
        stale = copy.deepcopy(doc)
        stale["cases"][rig.case.id]["rows"]["legendre"][TAG] = old
        out = rig.run(["legendre", "lorenzo"], selection=stale)
        assert out.results[("lorenzo", TAG)] and not out.results[("legendre", TAG)]
        assert "another engine version" in out.not_measured[("legendre", TAG)]["en"] and "otra versión" in out.not_measured[("legendre", TAG)]["es"]
    doc["cases"][rig.case.id]["split_sha256"] = "0" * 64
    out = rig.run(["legendre", "lorenzo"], selection=doc)
    assert out.results[("lorenzo", TAG)] and not out.results[("legendre", TAG)]
    assert "another split" in out.not_measured[("legendre", TAG)]["en"] and "otra partición" in out.not_measured[("legendre", TAG)]["es"]


def test_the_order_of_the_values_is_chosen_on_a_mesh_and_a_grid_has_none(tmp_path, rig) -> None:
    toy = mesh_case(tmp_path)
    case = dataclasses.replace(toy.case, methods=("lorenzo", "sz3", "zfp"))
    stats = preprocess.ensure_statistics(case, toy.source, toy.split, toy.tree)
    doc = selection.new_document(1, 3)
    selection.run_select(case, toy.source, toy.split, toy.tree, stats, doc, models_root=None, manifests_dir=None)
    rows = doc["cases"][case.id]["rows"]
    assert set(rows) == {"sz3", "zfp"}
    for row in rows.values():
        for r in row.values():
            assert [c["params"] for c in r["candidates"]] == [{"value_order": "morton"}, {"value_order": "stored"}] and r["chosen"]
            assert len({c["median_bpv"] for c in r["candidates"]}) == 2  # the two orders are not the same measurement
    env = selection.Env(toy.source, toy.split, toy.tree, None, None, None, 1)
    rows["sz3"][TAG]["chosen"] = {"value_order": "stored"}
    plan = selection.plan_row(case, methods_mod.get("sz3"), doc["cases"][case.id], env, TAG)
    assert selection.materialize(methods_mod.get("sz3"), plan, None)[0].params == {"value_order": "stored"}
    only = dataclasses.replace(case, methods=("sz3", "zfp"))
    preprocess.ensure_records(case, toy.source, toy.split, toy.tree)
    out = evaluate.run(only, toy.source, toy.split, toy.tree, stats, seed=1, bounds=[TAG], method_ids=None, selection=doc)
    assert not out.not_measured and not out.failures
    assert evaluate.load(only, toy.tree, bounds=[TAG], selection=doc).results[("sz3", TAG)]
    for mid in ("sz3", "zfp"):  # the export reads the order each row ran with and refuses the other one
        turned = copy.deepcopy(doc)
        entry = turned["cases"][case.id]["rows"][mid][TAG]
        entry["chosen"] = {"value_order": {"morton": "stored", "stored": "morton"}[entry["chosen"]["value_order"]]}
        with pytest.raises(evaluate.EvaluationError, match=f"{mid} {TAG}: the row ran with"):
            evaluate.load(only, toy.tree, bounds=[TAG], selection=turned)
    with pytest.raises(selection.NotMeasured):  # on a mesh a missing choice is not replaced by a default
        selection.plan_row(case, methods_mod.get("zfp"), None, env, TAG)
    grid = selection.plan_row(rig.case, methods_mod.get("sz3"), None, env, TAG)
    assert grid.params == {} and "sz3" not in rig.doc["cases"][rig.case.id]["rows"]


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
                         manifests_dir=str(rig.manifests), splits_dir=str(rig.splits), bounds=[TAG])
    assert doc["cases"][rig.case.id] == before
    assert asked and set(asked) <= {"train", "val"} and "val" in asked
