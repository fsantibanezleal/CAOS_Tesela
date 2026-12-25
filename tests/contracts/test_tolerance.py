"""Contract tolerance-sweep 1.0.0: the fixture case's sweep (and the provider tree's) is valid and complete, its points at the
matrix's tolerance are the matrix's records, a refused tolerance is a not-measured point, the case index lists the document
whichever command ran last, and the checker refuses a point outside its guarantee."""
from __future__ import annotations

import copy
import importlib.util
import shutil

import pytest

import contract_schemas as cs

from pipeline import tolerance
from pipeline.stages import evaluate as evaluate_stage
from pipeline.io import formats

FIXTURE = cs.CONTRACTS / "fixtures" / "data" / "derived"


def checker():
    spec = importlib.util.spec_from_file_location("check_artifacts", cs.CONTRACTS.parents[1] / "scripts" / "check_artifacts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def keys(doc: dict) -> set:
    return {(p["case_id"], p["share"], p["method_id"]) for p in doc["points"]}


def test_the_fixture_case_sweep_is_valid_and_complete(world) -> None:
    doc = formats.read_json(world.derived / "tolerance.json")
    assert cs.errors("tolerance-sweep", doc) == []
    assert keys(doc) == {("fx-grid", s, m) for s in tolerance.SHARES for m in tolerance.METHODS} | {("fx-grid", None, "lorenzo")}
    assert checker().tolerance_violations(world.derived / "tolerance.json") == []


def test_at_the_matrix_tolerance_a_record_is_the_matrix_record(world) -> None:
    for method_id in tolerance.METHODS + (tolerance.REFERENCE,):
        rows = formats.read_jsonl(tolerance.records_path(world.tree, "fx-grid", 0.01, method_id))
        matrix = {r["sample_id"]: r for r in world.results[(method_id, "e1e-3")]} if (method_id, "e1e-3") in world.results else None
        if matrix is None:  # the fixture case measures the first rows only
            continue
        assert rows and all(r["payload_bits"] == matrix[r["sample_id"]]["payload_bits"] for r in rows), method_id


def test_swap_fixture_and_baked_sweeps(world) -> None:
    for root in (FIXTURE, world.derived):
        doc = formats.read_json(root / "tolerance.json")
        assert cs.errors("tolerance-sweep", doc) == [], root
        assert "tolerance.json" in formats.read_json(root / "manifests" / "index.json")["files"], root


def test_the_fields_are_the_first_of_each_run_then_the_second() -> None:
    samples = list("abcdefgh")
    runs = ["1", "1", "1", "2", "2", "3", "3", "3"]
    assert tolerance.select_fields(samples, runs, 5) == ["a", "d", "f", "b", "e"]
    assert tolerance.select_fields(samples, runs, 12) == ["a", "d", "f", "b", "e", "g", "c", "h"]


def test_a_refused_tolerance_is_a_not_measured_point_with_the_reason() -> None:
    p = tolerance.point("c", 0.003, "restore", [], [], ["s0: tau is not above the margins"] * 3, 3)  # every field has a record or a refusal
    assert p["status"] == "not-measured" and "margins" in p["reason"]["en"] and "margins" in p["reason"]["es"] and p["bpv"] is None


def test_the_index_lists_the_document_whichever_command_ran_last(world, tmp_path) -> None:
    root = tmp_path / "derived"
    shutil.copytree(world.derived, root)
    index = formats.read_json(root / "manifests" / "index.json")
    index["files"] = ["matrix.json"]
    formats.write_json(root / "manifests" / "index.json", index)
    doc = formats.read_json(root / "tolerance.json")
    tolerance.write(root, "fx-grid", doc["points"], bound_rel=doc["bound_rel"])
    assert formats.read_json(root / "manifests" / "index.json")["files"] == ["matrix.json", "tolerance.json"]
    from pipeline.core import manifest
    from pipeline.stages import evaluate, export, preprocess

    ev = evaluate.load(world.case, world.tree)
    export.run(world.case, world.source, world.split, world.tree, world.stats, ev, root, seed=0, models={})
    assert "tolerance.json" in formats.read_json(root / manifest.INDEX_REL)["files"]


def test_adversarial_a_point_outside_its_guarantee_or_absent_is_refused(world, tmp_path) -> None:
    doc = formats.read_json(world.derived / "tolerance.json")
    bad = copy.deepcopy(doc)
    bad["points"][1]["integral_err_over_tau"] = 1.5
    del bad["points"][2]
    path = tmp_path / "tolerance.json"
    formats.write_json(path, bad)
    problems = checker().tolerance_violations(path)
    assert any("integral_err_over_tau" in p for p in problems) and any("absent" in p for p in problems)


def test_points_of_another_version_are_dropped_when_a_case_is_written(world, tmp_path) -> None:
    doc = formats.read_json(world.derived / "tolerance.json")
    for field in ("engine_version", "teselado_version"):
        root = tmp_path / field
        old = copy.deepcopy(doc)
        old[field] = "0.0.001"
        old["cases"] = ["case-a"]
        old["points"] = [{**p, "case_id": "case-a"} for p in old["points"]]
        formats.write_json(root / "tolerance.json", old)
        said: list[str] = []
        new = tolerance.write(root, "fx-grid", doc["points"], bound_rel=doc["bound_rel"], log=said.append)
        assert new["cases"] == ["fx-grid"] and {p["case_id"] for p in new["points"]} == {"fx-grid"}, field
        assert any("case-a" in line for line in said), field


def test_points_of_the_same_versions_are_kept(world, tmp_path) -> None:
    doc = formats.read_json(world.derived / "tolerance.json")
    old = copy.deepcopy(doc)
    old["cases"] = ["case-a"]
    old["points"] = [{**p, "case_id": "case-a"} for p in old["points"]]
    formats.write_json(tmp_path / "tolerance.json", old)
    new = tolerance.write(tmp_path, "fx-grid", doc["points"], bound_rel=doc["bound_rel"])
    assert new["cases"] == ["case-a", "fx-grid"]


def listing(tmp_path, cases: dict[str, list[int] | None], swept: list[str], doc: dict):
    """A tree whose index lists ``cases`` (id -> grid shape, None for a 2-D mesh) and whose sweep holds ``swept``."""
    out = {**doc, "cases": swept, "points": [{**p, "case_id": c} for c in swept for p in doc["points"]]}
    formats.write_json(tmp_path / "tolerance.json", out)
    index = {"cases": [{"case_id": c, "manifest_path": f"manifests/{c}.json", "domain_kind": "mesh2d" if s is None else "grid"}
                       for c, s in cases.items()]}
    formats.write_json(tmp_path / "manifests" / "index.json", index)
    for c, s in cases.items():
        formats.write_json(tmp_path / "manifests" / f"{c}.json", {"domain": {"kind": "mesh2d" if s is None else "grid", "shape": s}})
    return tmp_path / "tolerance.json"


def test_adversarial_the_sweep_holds_every_two_dimensional_case_of_the_index_and_no_other(world, tmp_path) -> None:
    doc = formats.read_json(world.derived / "tolerance.json")
    cases = {"flat": [8, 8], "mesh": None, "volume": [8, 8, 8]}
    check = checker().tolerance_violations
    assert check(listing(tmp_path / "whole", cases, ["flat", "mesh"], doc)) == []
    lacking = check(listing(tmp_path / "lacking", cases, ["flat"], doc))
    assert any("mesh" in p and "lacks" in p for p in lacking), lacking
    extra = check(listing(tmp_path / "extra", cases, ["flat", "mesh", "elsewhere"], doc))
    assert any("elsewhere" in p and "index does not list" in p for p in extra), extra


class Failing:
    """A codec whose encoder raises ``error``."""

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.params: dict = {}

    def encode(self, *args, **kwargs):
        raise self.error

    def encode_with_record(self, *args, **kwargs):
        raise self.error


def sweep_with(world, tmp_path, monkeypatch, failing: str, error: Exception) -> list[dict]:
    from pipeline.stages import evaluate

    real = evaluate.selection_mod.materialize
    monkeypatch.setattr(evaluate.selection_mod, "materialize",
                        lambda method, plan, bound: (Failing(error), {}) if method.id == failing else real(method, plan, bound))
    monkeypatch.setattr(tolerance, "SHARES", (0.01,))
    monkeypatch.setattr(tolerance, "METHODS", ("restore",))
    monkeypatch.setattr(tolerance, "records_path", lambda tree, case_id, share, method_id: tmp_path / f"{share}" / f"{method_id}.jsonl")
    try:
        return tolerance.measure(world.case, world.source, world.split, world.tree, world.stats)
    finally:
        evaluate._reset()


def test_only_a_value_error_of_the_encoder_is_a_refusal(world, tmp_path, monkeypatch) -> None:
    points = sweep_with(world, tmp_path, monkeypatch, "restore", ValueError("tau is not above the margins"))
    refused = next(p for p in points if p["method_id"] == "restore")
    assert refused["status"] == "not-measured" and "margins" in refused["reason"]["en"]


@pytest.mark.parametrize("error", [MemoryError("out of memory"), RuntimeError("the codec failed its own verification")],
                         ids=["memory", "runtime"])
def test_adversarial_any_other_failure_stops_the_sweep(world, tmp_path, monkeypatch, error) -> None:
    with pytest.raises(evaluate_stage.EvaluationError) as caught:
        sweep_with(world, tmp_path, monkeypatch, "restore", error)
    for part in ("fx-grid", "0.01", "restore", type(error).__name__):
        assert part in str(caught.value), part


def test_adversarial_a_reference_that_fails_stops_the_sweep(world, tmp_path, monkeypatch) -> None:
    with pytest.raises(evaluate_stage.EvaluationError, match="lorenzo"):
        sweep_with(world, tmp_path, monkeypatch, "lorenzo", ValueError("refused"))


def test_adversarial_a_missing_record_stops_the_sweep() -> None:
    with pytest.raises(evaluate_stage.EvaluationError, match="restore"):
        tolerance.point("c", 0.01, "restore", [], [], [], 3)


def test_the_schema_texts_say_what_the_documents_hold() -> None:
    recovery = cs.load_json(cs.CONTRACTS / "schemas" / "recovery-fixture.schema.json")
    text = recovery["properties"]["tolerance"]["description"]
    assert "0 for the offsets" in text and "delta for the projection" in text
    bundle = cs.load_json(cs.CONTRACTS / "schemas" / "case-bundle.schema.json")["description"]
    assert "weights is float64 per value" not in bundle and "uint8" in bundle and "one weight holds everywhere" in bundle
