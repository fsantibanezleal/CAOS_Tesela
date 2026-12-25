"""The evaluate stage: encode, serialise, parse, decode and measure every held-out field with every method at every
bound; a result outside its guarantee fails the bake with the case, method, bound and sample."""
from __future__ import annotations

import hashlib
import math

import numpy as np
import pytest
from teselado.description import Description
from teselado.domain import Domain

from pipeline import fixtures, methods
from pipeline.core.expect import ExpectationError
from pipeline.io import contract, formats
from pipeline.roots import Tesela
from pipeline.stages import evaluate, preprocess


def test_every_method_at_every_bound_has_one_valid_record_per_field(world) -> None:
    n_eval = world.case_counts["evaluate"]
    assert set(world.results) == {(m, t) for m in world.case.methods for t, _ in world.case.bounds}
    for (m, tag), rows in world.results.items():
        assert len(rows) == n_eval, (m, tag)
        for row in rows:
            assert contract.validate(row, "result-record") == [], (m, tag)
            assert row["bound"] == tag and row["method_id"] == m and row["case_id"] == world.case.id
            assert row["bpv"] == pytest.approx(row["payload_bits"] / row["n_values"])
            assert row["decoders"] == {"cpu": pytest.approx(row["max_err_over_eps"]), "cuda": None, "browser": None}


def test_the_records_are_in_the_jsonl_files_of_the_data_root(world) -> None:
    for (m, tag), rows in world.results.items():
        path = world.tree.results_path(world.case.id, m, tag)
        assert formats.read_jsonl(path) == rows


def test_every_description_is_written_and_parses_and_decodes_within_the_guarantee(world) -> None:
    domain = world.case.domain(world.raw_file)
    for (m, tag), rows in world.results.items():
        for row in rows:
            tsd = world.tree.descriptions_dir(world.case.id, m, tag) / f"{row['sample_id']}.tsd"
            raw = tsd.read_bytes()
            assert hashlib.sha256(raw).hexdigest() == row["description_sha256"]
            desc = Description.from_bytes(raw)
            assert desc.header["bound"]["eps"] == pytest.approx(row["eps"])
            rec = preprocess.load_record(world.tree, world.case.id, row["sample_id"])
            codec, _ = methods.get(m).build(world.bound(tag))
            decoded = codec.decode(desc, domain)
            err = np.abs(decoded.astype(np.float64) - rec.values.astype(np.float64)).max() / row["eps"]
            assert err == pytest.approx(row["max_err_over_eps"], rel=1e-9)
            if methods.get(m).bound_guaranteed:
                assert err <= 1.0, (m, tag)


def test_the_certified_recovery_keeps_every_integral_and_the_projection_does_not_break_them(world) -> None:
    for tag, _ in world.case.bounds:
        for m in ("certified", "tightened-bound", "lsq-projection"):
            for row in world.results[(m, tag)]:
                assert row["integral_err_over_tau"] is not None
                if m != "lsq-projection":
                    assert row["integral_err_over_tau"] <= 1.0, (m, tag)


def test_the_integrals_are_measured_for_a_method_that_does_not_certify_them(world) -> None:
    rows = world.results[("lorenzo", "e1e-3")]
    assert all(r["integral_err_over_tau"] is not None and r["tau"] > 0 for r in rows)


def test_timings_are_measured_and_non_negative(world) -> None:
    for rows in world.results.values():
        assert all(r["encode_ms"] >= 0.0 and r["decode_ms"] >= 0.0 for r in rows)


def test_the_result_is_a_pure_function_of_the_inputs_apart_from_the_timings(world, tmp_path) -> None:
    again = fixtures.sandbox(tmp_path)
    for key, rows in world.results.items():
        for a, b in zip(rows, again.results[key]):
            a, b = dict(a), dict(b)
            for t in ("encode_ms", "decode_ms"):
                a.pop(t), b.pop(t)
            assert a == b, key


class ShiftedCodec:
    """A codec whose decode leaves the bound: the sum of the engine's decode and two eps."""

    id = "lorenzo"

    def __init__(self, inner, shift: float) -> None:
        self.inner, self.shift = inner, shift
        self.params = inner.params

    def encode(self, values, domain: Domain, eps: float, **kw):
        return self.inner.encode(values, domain, eps, **kw)

    def decode(self, description, domain: Domain, **kw):
        return (self.inner.decode(description, domain) + np.float32(self.shift * description.header["bound"]["eps"]))


def with_codec(monkeypatch, method_id: str, wrap) -> None:
    real = methods.get(method_id)

    def build(bound):
        codec, kwargs = real.build(bound)
        return wrap(codec), kwargs

    monkeypatch.setitem(methods.METHODS, method_id, real.replace(build=build))


def test_a_decode_outside_eps_fails_the_bake_naming_case_method_bound_and_sample(world, tmp_path, monkeypatch) -> None:
    with_codec(monkeypatch, "lorenzo", lambda c: ShiftedCodec(c, 2.0))
    with pytest.raises(evaluate.EvaluationError) as exc:
        evaluate.run(world.case, world.source, world.split, world.tree, world.stats, seed=0, bounds=["e1e-3"],
                     method_ids=["lorenzo"])
    msg = str(exc.value)
    assert world.case.id in msg and "lorenzo" in msg and "e1e-3" in msg and "test-0000" in msg and "eps" in msg


def test_a_method_whose_bound_is_not_guaranteed_is_counted_not_fatal(world, monkeypatch) -> None:
    with_codec(monkeypatch, "lsq-projection", lambda c: ShiftedCodec(c, 2.0))
    out = evaluate.run(world.case, world.source, world.split, world.tree, world.stats, seed=0, bounds=["e1e-3"],
                       method_ids=["lsq-projection"])
    row = out.results[("lsq-projection", "e1e-3")][0]
    assert row["max_err_over_eps"] > 1.0


class RaisingCodec:
    id = "lorenzo"
    params: dict = {}

    def encode(self, *a, **k):
        raise RuntimeError("the codec gave up")

    decode = encode


def test_a_codec_exception_is_a_failure_with_the_reason_not_a_dropped_field(world, monkeypatch) -> None:
    with_codec(monkeypatch, "certified", lambda c: RaisingCodec())
    out = evaluate.run(world.case, world.source, world.split, world.tree, world.stats, seed=0, bounds=["e1e-3"],
                       method_ids=["certified"])
    assert out.results[("certified", "e1e-3")] == []
    f = out.failures[("certified", "e1e-3")]
    assert f["count"] == 1 and "the codec gave up" in f["reason"] and "test-0000" in f["reason"]


class GarbageCodec(ShiftedCodec):
    def encode(self, values, domain, eps, **kw):
        desc = super().encode(values, domain, eps, **kw)
        desc.header["payload_bits"] += 8  # a header that no longer matches its streams: the container refuses it
        return desc


def test_a_description_that_does_not_parse_fails_the_bake(world, monkeypatch) -> None:
    with_codec(monkeypatch, "lorenzo", lambda c: GarbageCodec(c, 0.0))
    with pytest.raises(evaluate.EvaluationError, match=r"lorenzo.*e1e-3.*test-0000"):
        evaluate.run(world.case, world.source, world.split, world.tree, world.stats, seed=0, bounds=["e1e-3"],
                     method_ids=["lorenzo"])


def test_a_non_finite_decode_fails_the_bake(world, monkeypatch) -> None:
    with_codec(monkeypatch, "lorenzo", lambda c: ShiftedCodec(c, float("nan")))
    with pytest.raises(evaluate.EvaluationError, match="non-finite"):
        evaluate.run(world.case, world.source, world.split, world.tree, world.stats, seed=0, bounds=["e1e-3"],
                     method_ids=["lorenzo"])


def test_a_method_that_cannot_run_on_the_domain_is_not_applicable(world) -> None:
    status = evaluate.applicability(world.case, "lorenzo")
    assert status is None
    spec = methods.get("lorenzo").replace(domains=("mesh2d",))
    reason = evaluate.applicability(world.case, spec)
    assert reason and "mesh2d" in reason["en"] and "grid" in reason["en"] and reason["es"]


def test_the_expectations_of_the_case_are_checked_on_the_measured_cells(world) -> None:
    ranges = evaluate.check_expectations(world.case, world.results)
    assert ranges["max_err_over_eps.lorenzo"] == [0.0, 1.0]
    broken = {k: [dict(r, max_err_over_eps=1.5) for r in v] for k, v in world.results.items()}
    with pytest.raises(ExpectationError, match=r"max_err_over_eps\.lorenzo=1\.5"):
        evaluate.check_expectations(world.case, broken)


def test_bits_per_value_is_finite_and_in_the_declared_open_interval(world) -> None:
    for rows in world.results.values():
        for r in rows:
            assert 0.0 < r["bpv"] <= 32.0 and math.isfinite(r["rel_l2"])


# ---- the header's size --------------------------------------------------------------------------------------------------------

def header_of(path) -> int:
    """The bytes of a stored description that are no stream payload, from the file itself."""
    blob = path.read_bytes()
    return len(blob) - sum(int(e["bytes"]) for e in Description.from_bytes(blob).header["streams"])


def test_every_record_states_the_bytes_of_its_header(world) -> None:
    for (m, tag), rows in world.results.items():
        for row in rows:
            tsd = world.tree.descriptions_dir(world.case.id, m, tag) / f"{row['sample_id']}.tsd"
            assert row["header_bytes"] == header_of(tsd) > 0, (m, tag)


def test_a_record_without_the_size_gets_it_from_its_stored_description_and_an_absent_one_leaves_it_out(tmp_path) -> None:
    world = fixtures.sandbox(tmp_path)
    tag = world.case.default_bound
    sizes = {}
    for m in ("lorenzo", "certified"):
        path = world.tree.results_path(world.case.id, m, tag)
        rows = formats.read_jsonl(path)
        sizes[m] = [r.pop("header_bytes") for r in rows]
        path.unlink()
        for r in rows:
            formats.append_jsonl(path, r)
    gone = world.tree.descriptions_dir(world.case.id, "certified", tag) / f"{world.results[('certified', tag)][0]['sample_id']}.tsd"
    gone.unlink()
    ev = evaluate.load(world.case, world.tree)
    assert [r["header_bytes"] for r in ev.results[("lorenzo", tag)]] == sizes["lorenzo"]
    assert "header_bytes" not in ev.results[("certified", tag)][0]


def test_the_size_of_a_recounted_row_comes_from_the_descriptions_it_recounts(world, tmp_path) -> None:
    tag = world.case.default_bound
    source = world.results[("lorenzo", tag)][0]
    blob = (world.tree.descriptions_dir(world.case.id, "lorenzo", tag) / f"{source['sample_id']}.tsd").read_bytes()
    tree = Tesela(tmp_path)
    folder = tree.descriptions_dir(world.case.id, "tessellation", tag)
    folder.mkdir(parents=True)
    (folder / f"{source['sample_id']}.tsd").write_bytes(blob)
    rows = [{k: v for k, v in source.items() if k != "header_bytes"}]
    evaluate.fill_header_bytes(tree, world.case.id, methods.get("tessellation-no-bounds"), tag, rows)
    assert rows[0]["header_bytes"] == source["header_bytes"]
    other = [{**{k: v for k, v in source.items() if k != "header_bytes"}, "description_sha256": "0" * 64}]
    evaluate.fill_header_bytes(tree, world.case.id, methods.get("tessellation-no-bounds"), tag, other)
    assert "header_bytes" not in other[0], "a description that is not the one the record measured says nothing about it"
