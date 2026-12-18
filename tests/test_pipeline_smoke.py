"""Pipeline smoke and determinism: the synthetic case bakes through every stage into a sandbox, a second bake writes the
same bytes, and the CLI writes the readiness document of the outputs it is given."""
from __future__ import annotations

import hashlib
import json

import pytest
from pipeline import fixtures, pipeline, registry
from pipeline.io import formats


def sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return fixtures.sandbox(tmp_path_factory.mktemp("smoke-world"))


def test_adversarial_same_inputs_bake_identical_bytes_and_a_changed_byte_of_equal_size_is_seen(world, tmp_path):
    """Two bakes in two roots write the same bytes (not only the same size); the control is a copy of the binary with one
    byte changed, which has the size of the original and must be told apart from it."""
    again = fixtures.sandbox(tmp_path)
    first, second = world.derived / "fx-grid" / "e1e-3" / "bundle.bin", again.derived / "fx-grid" / "e1e-3" / "bundle.bin"
    assert first != second and first.read_bytes() == second.read_bytes() and sha(first) == sha(second)
    assert first.stat().st_size == world.manifest["artifacts"][1]["bytes"]
    raw = bytearray(first.read_bytes())
    raw[len(raw) // 2] ^= 0x01
    changed = tmp_path / "changed.bin"
    changed.write_bytes(bytes(raw))
    assert changed.stat().st_size == first.stat().st_size and sha(changed) != sha(first)


def test_a_bake_measures_every_method_at_every_bound(world):
    assert {(c["method_id"], c["bound"]) for c in world.matrix["cells"]} == {(m, "e1e-3") for m in world.case.methods}
    assert all(c["status"] == "measured" for c in world.matrix["cells"])


def test_a_single_bound_can_be_baked(tmp_path):
    w = fixtures.sandbox(tmp_path, bounds=["e1e-3"])
    assert [b["tag"] for b in w.manifest["bounds"]] == ["e1e-3"]


def test_the_registry_holds_the_real_cases_and_the_fixture_is_not_registered():
    ids = [c.id for c in registry.list_cases()]
    assert ids == ["trl2d", "darcy", "swe", "diffreact", "cavity", "era5", "airfrans", "nyx", "miranda", "isabel"]
    assert "fx-grid" not in ids


def test_the_readiness_command_writes_the_document_of_the_outputs_it_is_given(world, tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    import shutil

    shutil.copytree(world.derived, out, dirs_exist_ok=True)
    assert pipeline.main(["readiness", "--output", str(out)]) == 0
    doc = json.loads((out / "readiness.json").read_text(encoding="utf-8"))
    assert doc["schema"] == "tesela.readiness/v1" and "readiness ->" in capsys.readouterr().out
    assert formats.read_json(out / "manifests" / "index.json")["n_cases"] == 1


def test_a_stage_without_its_root_stops_naming_the_variable(monkeypatch, capsys):
    monkeypatch.delenv("CAOS_DATA_ROOT", raising=False)
    with pytest.raises(Exception, match="CAOS_DATA_ROOT"):
        pipeline.main(["ingest", "trl2d"])
