"""The export stage: the method matrix with its statistics, the case bundles and recovery fixtures, the case manifest
and the index."""
from __future__ import annotations

import math

import numpy as np
import pytest

from pipeline import fixtures
from pipeline.io import contract, formats
from pipeline.stages import export


def result(sample: str, method: str, bits: int, *, tag="e1e-3", n_values=1024, err=0.5, itau=0.4, **over) -> dict:
    row = {"schema": "tesela.result/v1", "case_id": "c", "sample_id": sample, "run": f"00-{int(sample.rsplit('-', 1)[1]):04d}",
           "method_id": method, "bound": tag, "eps": 0.01,
           "tau": 0.5, "payload_bits": bits, "n_values": n_values, "bpv": bits / n_values, "max_err_over_eps": err,
           "rel_l2": 1e-3, "psnr": 60.0, "integral_err_over_tau": itau, "encode_ms": 12.3456, "decode_ms": 7.0,
           "decoders": {"cpu": err, "cuda": None, "browser": None}, "description_sha256": "0" * 64,
           "engine_version": "0.1.0", "seed": 0,
           "rel_l2_weighted": 1e-3, "spectrum_kept": 0.5, "stream_bits": {"residual": bits}}
    row.update(over)
    return row


def rows(method: str, bits: list[int], **kw) -> list[dict]:
    return [result(f"test-{i:04d}", method, b, **kw) for i, b in enumerate(bits)]


def test_matrix_aggregates_any_valid_records(world) -> None:
    case = world.case
    res = {("lorenzo", "e1e-3"): rows("lorenzo", [1000, 2000, 3000, 4000, 5000])}
    cell = export.build_cell(case.id, "lorenzo", "e1e-3", res[("lorenzo", "e1e-3")], n_expected=5, failure=None)
    assert cell["status"] == "measured" and cell["n"] == 5 and cell["reason"] is None
    assert cell["bpv"]["median"] == pytest.approx(3000 / 1024)
    assert cell["bpv"]["ci_low"] <= cell["bpv"]["median"] <= cell["bpv"]["ci_high"]
    assert cell["bpv"]["ci_low"] >= 1000 / 1024 and cell["bpv"]["ci_high"] <= 5000 / 1024
    assert cell["max_err_over_eps"] == 0.5 and cell["integral_err_over_tau"] == 0.4 and cell["bound_violations"] == 0
    assert cell["encode_ms"]["median"] == 12.3  # three significant digits
    assert contract.validate({"x": 1}, "method-matrix")  # a document that is not a matrix is refused


def test_the_bootstrap_is_seeded_and_does_not_depend_on_the_call_order() -> None:
    runs = ["00-0000", "00-0001", "00-0002", "00-0003", "00-0004"]
    a = export.bootstrap_ci([1.0, 2.0, 3.0, 4.0, 10.0], runs)
    b = export.bootstrap_ci([1.0, 2.0, 3.0, 4.0, 10.0], runs)
    export.bootstrap_ci([9.0, 9.5], runs[:2])
    assert a == b == export.bootstrap_ci([1.0, 2.0, 3.0, 4.0, 10.0], runs)
    assert export.bootstrap_ci([7.0], runs[:1]) == {"median": 7.0, "ci_low": 7.0, "ci_high": 7.0}
    assert export.N_RESAMPLES == 2000


def test_bound_violations_are_counted_and_the_worst_error_is_kept() -> None:
    data = rows("lsq-projection", [100, 100, 100], err=0.9) + [result("test-0009", "lsq-projection", 100, err=1.4, itau=0.2)]
    cell = export.build_cell("c", "lsq-projection", "e1e-3", data, n_expected=4, failure=None)
    assert cell["bound_violations"] == 1 and cell["max_err_over_eps"] == 1.4


def test_fewer_records_than_the_split_expects_is_a_failed_cell_stating_the_count() -> None:
    cell = export.build_cell("c", "lorenzo", "e1e-3", rows("lorenzo", [100, 200, 300]), n_expected=5, failure=None)
    assert cell["status"] == "failed" and cell["n"] == 3
    assert "3" in cell["reason"]["en"] and "5" in cell["reason"]["en"] and cell["reason"]["es"]
    assert cell["bpv"] is None and cell["max_err_over_eps"] is None


def test_a_recorded_failure_is_a_failed_cell_with_its_reason_and_count() -> None:
    cell = export.build_cell("c", "certified", "e1e-3", [], n_expected=5,
                             failure={"count": 5, "reason": "test-0000: the codec gave up"})
    assert cell["status"] == "failed" and "the codec gave up" in cell["reason"]["en"] and "5" in cell["reason"]["en"]


def test_a_not_applicable_method_is_a_cell_with_its_reason() -> None:
    reason = {"en": "needs a mesh2d domain", "es": "requiere un dominio mesh2d"}
    cell = export.not_applicable_cell("c", "lorenzo", "e1e-3", reason)
    assert cell["status"] == "not-applicable" and cell["reason"] == reason and cell["n"] == 0 and cell["bpv"] is None


def test_the_comparison_is_the_median_ratio_of_bits_and_a_paired_wilcoxon() -> None:
    a = rows("certified", [100, 110, 120, 130, 140, 150])
    b = rows("lorenzo", [90, 100, 100, 120, 130, 140])
    cmp = export.compare("c", "e1e-3", "certified", a, "lorenzo", b)
    assert cmp["n"] == 6 and cmp["method_a"] == "certified" and cmp["method_b"] == "lorenzo"
    assert cmp["median_ratio"] == pytest.approx(float(np.median(np.array([100, 110, 120, 130, 140, 150]) / np.array([90, 100, 100, 120, 130, 140]))))
    assert 0.0 < cmp["wilcoxon_p"] < 0.1
    same = export.compare("c", "e1e-3", "certified", a, "certified", a)
    assert same["wilcoxon_p"] == 1.0 and same["median_ratio"] == 1.0


def test_the_median_sample_is_chosen_by_lorenzo_bpv_ties_by_sample_id() -> None:
    lor = [result("test-0003", "lorenzo", 300), result("test-0001", "lorenzo", 100), result("test-0002", "lorenzo", 200),
           result("test-0004", "lorenzo", 200)]
    assert export.median_sample(lor) == "test-0002"  # sorted by (bpv, id): 100, 200 (0002), 200 (0004), 300; the lower median
    odd = lor[:3]
    assert export.median_sample(odd) == "test-0002"


def test_the_matrix_of_the_world_validates_and_lists_every_cell(world) -> None:
    m = world.matrix
    assert contract.validate(m, "method-matrix") == []
    assert [b["tag"] for b in m["bounds"]] == [t for t, _ in world.case.bounds]
    assert {(c["method_id"], c["bound"]) for c in m["cells"]} == {(x, t) for x in world.case.methods for t, _ in world.case.bounds}
    assert all(c["status"] == "measured" and c["n"] == world.case_counts["evaluate"] for c in m["cells"])
    assert {(c["method_a"], c["method_b"]) for c in m["comparisons"]} == {
        ("certified", "lsq-projection"), ("certified", "tightened-bound"), ("certified", "lorenzo"),
        ("certified", "certified-projection"), ("certified-projection", "lorenzo"), ("lorenzo-classes", "lorenzo"),
        ("certified-classes", "lorenzo"), ("certified-classes", "lorenzo-classes"), ("certified-classes", "certified"),
        ("certified-classes", "lsq-projection"), ("certified-classes", "tightened-bound")}
    assert m["cases"][0]["case_id"] == world.case.id and m["cases"][0]["publish"] == "fields"
    assert [x["method_id"] for x in m["methods"]] == list(world.case.methods)


def test_the_criteria_of_the_certified_recovery_each_with_a_measured_value(world) -> None:
    crit = {c["id"]: c for c in world.matrix["criteria"]}
    assert {"certified-bound-cpu", "certified-bound-cuda", "certified-bound-browser", "certified-integrals",
            "certified-overhead", "certified-rate-vs-tightened"} <= set(crit)  # the other criteria are in test_criteria.py
    assert crit["certified-bound-cpu"]["met"] is True
    assert crit["certified-integrals"]["met"] is False, "the integrals must hold on every platform; the fixture measures the CPU only"
    assert "CPU 0." in crit["certified-integrals"]["measured"]["en"]
    for platform in ("cuda", "browser"):
        c = crit[f"certified-bound-{platform}"]
        assert c["met"] is False and "not measured on" in c["measured"]["en"] and "sin medir en" in c["measured"]["es"]
    assert all(c["method_id"] == "certified" and c["statement"]["en"] and c["measured"]["en"]
               for k, c in crit.items() if k.startswith("certified-") and k.count("-") <= 2 and k not in ("certified-sz3-recovery", "certified-projection-recovery", "certified-sperr-recovery"))


def test_the_matrix_is_deterministic_apart_from_the_timings(world, tmp_path) -> None:
    again = fixtures.sandbox(tmp_path)

    def strip(doc: dict) -> dict:
        out = {k: v for k, v in doc.items() if k != "cells"}
        out["cells"] = [{k: v for k, v in c.items() if k not in ("encode_ms", "decode_ms")} for c in doc["cells"]]
        return out

    assert strip(world.matrix) == strip(again.matrix)


def test_three_significant_digits() -> None:
    assert export.sig3(12.3456) == 12.3 and export.sig3(0.00123456) == 0.00123 and export.sig3(0.0) == 0.0
    assert export.sig3(1234.56) == 1230.0 and math.isfinite(export.sig3(1e-9))


def array_index(doc: dict) -> dict[str, dict]:
    return {a["name"]: a for a in doc["arrays"]}


def test_bundles_validate_and_their_binary_matches_size_and_hash(world) -> None:
    for tag, _ in world.case.bounds:
        d = world.derived / world.case.id / tag
        bundle = formats.read_json(d / "bundle.json")
        assert contract.validate(bundle, "case-bundle") == []
        binary = world.derived / bundle["binary"]["path"]
        assert binary.stat().st_size == bundle["binary"]["bytes"] and formats.sha256_file(binary) == bundle["binary"]["sha256"]
        spans = sorted((a["offset"], a["offset"] + a["bytes"], a["name"]) for a in bundle["arrays"])
        assert all(s % 8 == 0 for s, _, _ in spans)
        assert all(spans[i][1] <= spans[i + 1][0] for i in range(len(spans) - 1)), "arrays overlap"
        assert spans[-1][1] <= bundle["binary"]["bytes"]
        names = array_index(bundle)
        for want in ("truth", "recovered", "labels", "prediction", "residual.codes", "offsets", "weights", "expected_v"):
            assert want in names, want
        for m in bundle["methods"]:
            assert m["error_array"] in names and names[m["error_array"]]["dtype"] == "uint8"
            assert names[m["error_array"]]["scale"] == pytest.approx(1 / 255) and names[m["error_array"]]["origin"] == 0
        assert bundle["tessellation"]["leaves"] in names and bundle["tessellation"]["n_leaves"] == bundle["tessellation"]["n_leaves"]
        n = bundle["domain"]["n_values"]
        for a in ("truth", "recovered", "labels"):
            assert int(np.prod(names[a]["shape"])) == n, a
        assert names["truth"]["dtype"] == "float32" and names["recovered"]["dtype"] == "float32"
        assert names["labels"]["dtype"] == "uint16" and names["prediction"]["dtype"] == "float64"
        assert names["residual.codes"]["dtype"] == "int32" and names["offsets"]["dtype"] == "uint16"
        assert not {"v0", "box", "targets", "expected_lambda"} & set(names), "the arrays of the projection are not written"


def read_array(derived, bundle: dict, name: str) -> np.ndarray:
    a = array_index(bundle)[name]
    raw = (derived / bundle["binary"]["path"]).read_bytes()[a["offset"]: a["offset"] + a["bytes"]]
    return np.frombuffer(raw, dtype=np.dtype(a["dtype"]).newbyteorder("<")).reshape(a["shape"])


def test_the_bundle_arrays_are_the_field_the_certified_decode_and_the_errors(world) -> None:
    tag = world.case.default_bound
    bundle = formats.read_json(world.derived / world.case.id / tag / "bundle.json")
    truth = read_array(world.derived, bundle, "truth")
    rec = preprocess_values(world, bundle["sample_id"])
    assert np.array_equal(truth.reshape(rec.shape), rec)
    recovered = read_array(world.derived, bundle, "recovered").astype(np.float64)
    eps = bundle["bound"]["eps"]
    assert np.abs(recovered.reshape(rec.shape) - rec.astype(np.float64)).max() <= eps
    for m in bundle["methods"]:
        err = read_array(world.derived, bundle, m["error_array"]).astype(np.float64) / 255.0
        assert err.max() == pytest.approx(min(m["max_err_over_eps"], 1.0), abs=1 / 255 + 1e-9)
    assert bundle["description"]["codec_id"] == "certified-classes" and bundle["prefixes"] == []
    row = next(m for m in bundle["methods"] if m["method_id"] == "certified-classes")
    assert bundle["description"]["payload_bits"] == row["payload_bits"], "the main description is certified-classes"
    main = formats.read_json(world.derived / world.case.id / tag / "bundle.json")
    assert ("classes" in main) == ("residual.class" in array_index(main))


def preprocess_values(world, sample_id: str) -> np.ndarray:
    from pipeline.stages import preprocess

    return preprocess.load_record(world.tree, world.case.id, sample_id).values


def test_the_recovery_fixture_reproduces_the_decode_from_its_arrays(world) -> None:
    from teselado.offsets import offset_of

    for tag, _ in world.case.bounds:
        d = world.derived / world.case.id / tag
        rec = formats.read_json(d / "recovery.json")
        bundle = formats.read_json(d / "bundle.json")
        assert contract.validate(rec, "recovery-fixture") == []
        assert rec["binary"] == bundle["binary"] and rec["sample_id"] == bundle["sample_id"]
        names = array_index(rec)
        assert rec["mechanism"] == "offset"
        assert set(names) == {"prediction", "residual.codes", "offsets", "weights", "labels", "expected_v"}
        prediction = read_array(world.derived, rec, "prediction").astype(np.float64).reshape(-1)
        codes = read_array(world.derived, rec, "residual.codes").astype(np.int64).reshape(-1)
        offsets = read_array(world.derived, rec, "offsets").astype(np.int64).reshape(-1)
        labels = read_array(world.derived, rec, "labels").astype(np.int64).reshape(-1)
        expected = read_array(world.derived, rec, "expected_v").astype(np.float64).reshape(-1)
        v = prediction + (rec["step"] * codes + offset_of(rec["step"], rec["offset_count"], offsets)[labels])
        assert np.array_equal(v, expected), "the same float64 operations in the same order give the same bits"
        assert labels.min() == 0 and labels.max() == rec["n_regions"] - 1 and offsets.size == rec["n_regions"]
        assert rec["expected"]["max_err_over_eps"] <= 1.0 and rec["expected"]["integral_err_over_tau"] <= 1.0
        assert rec["tolerance"] == 0.0


def test_the_manifest_names_every_artifact_with_its_measured_lane(world) -> None:
    m = world.manifest
    assert contract.validate(m, "case-manifest") == []
    got = {a["path"]: a for a in m["artifacts"]}
    for tag, _ in world.case.bounds:
        for name, fmt, lane, schema in (("bundle.json", "json", "precompute", "tesela.bundle/v1"),
                                        ("recovery.json", "json", "live", "tesela.recovery/v1"),
                                        ("bundle.bin", "binary", "precompute", "binary")):
            a = got[f"{world.case.id}/{tag}/{name}"]
            assert (a["format"], a["lane"], a["schema"], a["bound"]) == (fmt, lane, schema, tag)
            assert a["gate"]["lane"] == a["lane"] and a["bytes"] == (world.derived / a["path"]).stat().st_size
    assert m["models"] == {"tokenizer": "baseline"} and m["default_bound"] == world.case.default_bound
    assert m["engine"]["package"] == "teselado" and set(m["metrics"]) >= {"certified_bpv", "lorenzo_bpv"}
    assert set(m["expect"]) == set(world.case.expect)


def test_the_index_names_the_matrix_and_the_manifest(world) -> None:
    idx = world.index
    assert contract.validate(idx, "case-index") == []
    assert idx["files"] == ["matrix.json", "tolerance.json"] and idx["default_case"] == world.case.id and idx["n_cases"] == 1
    assert idx["cases"][0]["manifest_path"] == f"manifests/{world.case.id}.json"
    assert idx["cases"][0]["n_bounds"] == len(world.case.bounds) and idx["cases"][0]["domain_kind"] == "grid"


def test_a_cell_states_the_median_header_size_over_the_fields_that_have_one() -> None:
    sizes = (100, 140, 120)
    made = [result(f"test-{i:04d}", "lorenzo", 500, header_bytes=h) for i, h in enumerate(sizes)]
    cell = export.build_cell("c", "lorenzo", "e1e-3", made, len(made), None)
    assert cell["header_bytes"] == 120.0
    made[2].pop("header_bytes")
    assert export.build_cell("c", "lorenzo", "e1e-3", made, len(made), None)["header_bytes"] == 120.0
    for row in made:
        row.pop("header_bytes", None)
    assert "header_bytes" not in export.build_cell("c", "lorenzo", "e1e-3", made, len(made), None)
