"""Contract recovery-fixture 2.0.0 (export to the browser) and the conservation blocks of result-record and method-matrix: a valid
document of each mechanism, a mixed one and one with a missing field refused, and the runner's input of both."""
from __future__ import annotations

import copy
from pathlib import Path

import contract_schemas as cs
import numpy as np
import pytest
from teselado import certify
from teselado.description import Description

from pipeline import methods
from pipeline.stages import evaluate, export, preprocess


def platform_document(world, method_id: str, directory: Path) -> dict:
    """The browser platform's input of the fixture field for one certified row."""
    bound = world.bound("e1e-3")
    codec, _ = methods.get(method_id).build(bound)
    path = world.tree.descriptions_dir(world.case.id, method_id, "e1e-3") / f"{world.sample_id}.tsd"
    domain = world.case.domain(world.raw_file)
    inputs = certify.recovery_inputs(Description.from_bytes(path.read_bytes()), domain, codec=codec)
    truth = preprocess.load_record(world.tree, world.case.id, world.sample_id).values
    row = next(r for r in world.results[(method_id, "e1e-3")] if r["sample_id"] == world.sample_id)
    directory.mkdir(parents=True, exist_ok=True)
    return cs.load_json(export.write_platform_input(directory, bound, inputs, np.asarray(truth), row))


@pytest.fixture(scope="module")
def documents(world, tmp_path_factory) -> dict[str, dict]:
    root = tmp_path_factory.mktemp("platform")
    return {"offset": platform_document(world, "certified", root / "o"),
            "projection": platform_document(world, "certified-projection", root / "p")}


def test_a_valid_document_of_each_mechanism(documents) -> None:
    for mechanism, doc in documents.items():
        assert doc["mechanism"] == mechanism and cs.errors("recovery-fixture", doc) == [], mechanism
    offset = documents["offset"]
    assert offset["tolerance"] == 0 and offset["step"] > 0 and offset["offset_count"] >= 1 and "solver" not in offset
    dtypes = {a["name"]: a["dtype"] for a in offset["arrays"]}
    assert (dtypes["prediction"], dtypes["residual.codes"], dtypes["offsets"]) == ("float64", "int32", "uint16")
    assert "solver" in documents["projection"] and "step" not in documents["projection"]


def test_a_document_that_mixes_the_mechanisms_is_refused(documents) -> None:
    offset, projection = documents["offset"], documents["projection"]
    for mixed in ({**offset, "solver": projection["solver"]}, {**projection, "step": offset["step"]},
                  {**offset, "arrays": offset["arrays"] + [a for a in projection["arrays"] if a["name"] == "v0"]},
                  {**offset, "mechanism": "projection"}, {**projection, "mechanism": "offset"}):
        assert cs.errors("recovery-fixture", mixed), mixed.get("mechanism")


def test_a_missing_field_is_refused(documents) -> None:
    for key in ("mechanism", "step", "offset_count", "n_regions", "arrays"):
        doc = copy.deepcopy(documents["offset"])
        doc.pop(key)
        assert cs.errors("recovery-fixture", doc), key
    doc = copy.deepcopy(documents["offset"])
    doc["arrays"] = [a for a in doc["arrays"] if a["name"] != "offsets"]
    assert cs.errors("recovery-fixture", doc)


def test_the_records_and_cells_say_what_conservation_costs(world) -> None:
    record = {m: world.results[(m, "e1e-3")][0] for m in ("certified", "certified-projection", "lorenzo")}
    assert record["lorenzo"]["conservation"] is None
    assert record["certified-projection"]["conservation"] == {"mechanism": "projection", "offset_count": None, "offset_bits": None,
                                                             "distinct_offsets": None, "conserving_share": None}
    cost = record["certified"]["conservation"]
    assert cost["mechanism"] == "offset" and cost["offset_bits"] == record["certified"]["stream_bits"].get("offsets", 0)
    assert 1 <= cost["distinct_offsets"] <= cost["offset_count"] and 0 < cost["conserving_share"] <= 1
    cells = {c["method_id"]: c for c in world.matrix["cells"]}
    assert cells["lorenzo"]["conservation"] is None
    assert cells["certified"]["conservation"]["offset_count"] == {"min": cost["offset_count"], "max": cost["offset_count"]}
    assert cells["certified-projection"]["conservation"]["offset_share"] is None
    for bad in ({**cost, "offset_bits": None}, {**record["certified-projection"]["conservation"], "offset_count": 3}):
        assert cs.errors("result-record", {**record["certified"], "conservation": bad})
    assert cs.errors("result-record", {k: v for k, v in record["certified"].items() if k != "conservation"})


def test_with_one_offset_the_fixture_still_holds_the_indices(world, tmp_path) -> None:
    from teselado import codecs

    bound = world.bound("e1e-3")
    domain = world.case.domain(world.raw_file)
    truth = preprocess.load_record(world.tree, world.case.id, world.sample_id).values
    codec = codecs.get("certified", base="lorenzo", regions="blocks", block=16, functionals=1, mechanism="offset", offset_count=1)
    desc = codec.encode(truth, domain, bound.eps, tau=bound.tau * 1e4, delta=bound.delta)
    cost = evaluate.conservation_of(codec, desc, truth, domain, bound.tau * 1e4)
    assert cost["offset_count"] == 1 and cost["offset_bits"] == 0
    inputs = certify.recovery_inputs(desc, domain, codec=codec)
    assert np.array_equal(inputs["offsets"], np.zeros(len(inputs["offsets"])))
