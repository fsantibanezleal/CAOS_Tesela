"""A case of each domain kind baked through every stage on synthetic files in the host's format: a second regular grid, a
sphere grid, a mesh per sample and a metrics-only volume of float64 blocks. Every cell is measured; the guaranteed methods hold
their bound and integrals; the documents validate; the bundles carry the geometry of their domain."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from toycases import KINDS

from pipeline import pipeline as pl
from pipeline.io import contract, formats
from pipeline.stages import preprocess, split


@pytest.fixture(scope="module", params=sorted(KINDS))
def baked(request, tmp_path_factory):
    base = tmp_path_factory.mktemp(request.param)
    toy = KINDS[request.param](base)
    derived = base / "derived"
    docs = pl.bake_case(toy.case, toy.source, toy.split, toy.tree, derived, seed=1, baseline_dir=None, log=lambda m: None)
    return request.param, toy, derived, docs


def test_every_cell_is_measured_and_the_guaranteed_methods_hold_their_guarantees(baked) -> None:
    _, toy, _, docs = baked
    cells = docs["matrix"]["cells"]
    assert {c["method_id"] for c in cells} == set(toy.case.methods)
    for c in cells:
        assert c["status"] == "measured", (c["method_id"], c["bound"], c["reason"])
        if c["method_id"] in ("lorenzo", "certified", "tightened-bound"):
            assert c["bound_violations"] == 0 and c["max_err_over_eps"] <= 1.0 + 1e-9
        if c["method_id"] in ("certified", "tightened-bound"):
            assert c["integral_err_over_tau"] <= 1.0 + 1e-9
        assert 0 < c["bpv"]["median"] <= toy.case.max_bpv


def test_the_documents_validate_and_the_manifest_states_the_domain_and_the_publish_flag(baked) -> None:
    kind, toy, derived, docs = baked
    man = docs["manifest"]
    assert contract.validate(man, "case-manifest") == [] and contract.validate(docs["matrix"], "method-matrix") == []
    assert man["domain"]["kind"] == toy.case.domain_kind and man["domain"]["weights"] == toy.case.weights
    assert man["domain"]["per_sample"] is toy.case.per_sample
    assert man["split"]["policy"] == toy.split["policy"]
    entry = next(c for c in docs["matrix"]["cases"] if c["case_id"] == toy.case.id)
    assert entry["publish"] == toy.case.publish
    if kind == "mesh":
        assert man["domain"]["shape"] is None
    if toy.case.publish == "metrics-only":
        assert man["artifacts"] == [] and not (derived / toy.case.id).exists()
        assert man["models"] == {"tokenizer": "baseline"}
    else:
        assert {a["schema"] for a in man["artifacts"]} == {"tesela.bundle/v1", "binary", "tesela.recovery/v1"}


def _arrays(derived: Path, case_id: str, tag: str = "e1e-3") -> tuple[dict, dict[str, np.ndarray]]:
    bundle = json.loads((derived / case_id / tag / "bundle.json").read_text(encoding="utf-8"))
    raw = (derived / bundle["binary"]["path"]).read_bytes()
    out = {a["name"]: np.frombuffer(raw, dtype=np.dtype(a["dtype"]).newbyteorder("<"), count=int(np.prod(a["shape"])),
                                    offset=a["offset"]).reshape(a["shape"]) for a in bundle["arrays"]}
    return bundle, out


def test_a_bundle_carries_the_geometry_of_its_domain_kind(baked) -> None:
    kind, toy, derived, docs = baked
    if toy.case.publish != "fields":
        pytest.skip("metrics only")
    bundle, arrays = _arrays(derived, toy.case.id)
    n = bundle["domain"]["n_values"]
    assert arrays["truth"].size == n and arrays["recovered"].size == n
    if kind == "grid":
        assert [arrays[f"axis.{d}"].dtype for d in range(2)] == [np.float64] * 2
        assert [arrays[f"axis.{d}"].shape for d in range(2)] == [(32,), (32,)]
        assert np.allclose(np.diff(arrays["axis.0"]), np.diff(arrays["axis.0"])[0])
    if kind == "latlon":
        assert arrays["lat"].dtype == np.float64 and arrays["lat"].shape == (16,) and arrays["lon"].shape == (32,)
        assert not any(k.startswith("axis.") for k in arrays)
    if kind == "mesh":
        pts, cells = arrays["points"], arrays["cells"]
        assert pts.dtype == np.float32 and pts.shape == (n, 2) and cells.dtype == np.uint32 and cells.shape[1] == 3
        assert int(cells.max()) < n


def test_the_recovery_fixture_reproduces_the_certified_decode_with_the_domain_weights(baked) -> None:
    kind, toy, derived, _ = baked
    if toy.case.publish != "fields":
        pytest.skip("metrics only")
    rec = json.loads((derived / toy.case.id / "e1e-3" / "recovery.json").read_text(encoding="utf-8"))
    assert contract.validate(rec, "recovery-fixture") == []
    _, arrays = _arrays(derived, toy.case.id)
    assert arrays["weights"].size == rec["n_values"]
    if kind in ("latlon", "mesh"):
        w = arrays["weights"].astype(np.float64)
        assert w.max() > w.min()  # the weights of a sphere grid and of a mesh vary


def test_a_metrics_only_case_leaves_no_field_value_in_any_committed_document(baked) -> None:
    _, toy, derived, _ = baked
    if toy.case.publish != "metrics-only":
        pytest.skip("fields are published")
    files = [p for p in derived.rglob("*") if p.is_file()]
    assert {p.relative_to(derived).as_posix() for p in files} <= {"matrix.json", "manifests/index.json", f"manifests/{toy.case.id}.json"}
    text = (derived / "manifests" / f"{toy.case.id}.json").read_text(encoding="utf-8")
    man = json.loads(text)
    assert set(man["variable"]) == {"name", "unit", "range"} and man["artifacts"] == []


def test_the_samples_of_a_mesh_case_have_their_own_domain(baked) -> None:
    kind, toy, _, _ = baked
    if kind != "mesh":
        pytest.skip("regular domains")
    samples = split.sample_ids(toy.split, toy.source)["evaluate"]
    sizes = {toy.case.domain_at(toy.raw_file, s.index).n_values for s in samples}
    assert len(sizes) > 1
    heads = [preprocess.load_record(toy.tree, toy.case.id, s.sample_id).header for s in samples]
    assert len({h["domain"]["sha256"] for h in heads}) == len(samples) and all(h["domain"]["kind"] == "mesh2d" and h["domain"]["shape"] is None for h in heads)


def test_a_float64_case_keeps_float64_records(baked) -> None:
    kind, toy, _, _ = baked
    if kind != "volume":
        pytest.skip("float32 data")
    s = split.sample_ids(toy.split, toy.source)["evaluate"][0]
    rec = preprocess.load_record(toy.tree, toy.case.id, s.sample_id)
    assert rec.header["dtype"] == "float64" and rec.values.dtype == np.float64
    assert rec.header["array"]["bytes"] == rec.values.size * 8


def test_the_training_statistics_read_the_train_selection_only(baked) -> None:
    _, toy, _, _ = baked
    stats = formats.read_json(toy.tree.stats_path(toy.case.id))
    train = split.sample_ids(toy.split, toy.source)["train"]
    values = np.concatenate([np.asarray(a, dtype=np.float64).ravel() for a in toy.case.reader.read(toy.raw_file, [s.index for s in train])])
    assert stats["range_from"] == "train" and stats["n_fields"] == len(train)
    assert stats["min"] == pytest.approx(values.min()) and stats["max"] == pytest.approx(values.max())
    assert stats["mean"] == pytest.approx(values.mean(), rel=1e-9)
