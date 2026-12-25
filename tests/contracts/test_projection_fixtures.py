"""The projection documents of recovery-fixture 2.0.0 the provider tree holds: a grid, a latitude-longitude grid and scattered
points, so the web's port of the projection is held to the engine whatever mechanism the committed bake uses."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import contract_schemas as cs
import numpy as np
import pytest

from pipeline import fixtures

HELD = cs.FIXTURE_ROOT / "projection"
NAMES = [f"{field}-{tag}" for field in ("grid", "latlon", "points") for tag in ("e1e-2", "e1e-4")]


def arrays_of(doc: dict, folder: Path) -> dict[str, np.ndarray]:
    raw = (folder / doc["binary"]["path"]).read_bytes()
    assert len(raw) == doc["binary"]["bytes"] and hashlib.sha256(raw).hexdigest() == doc["binary"]["sha256"]
    out = {}
    for a in doc["arrays"]:
        x = np.frombuffer(raw[a["offset"]: a["offset"] + a["bytes"]], dtype=np.dtype(a["dtype"]).newbyteorder("<"))
        out[a["name"]] = (x if a["scale"] is None else (a["origin"] or 0.0) + a["scale"] * x).reshape(a["shape"])
    return out


@pytest.mark.parametrize("name", NAMES)
def test_a_projection_fixture_is_valid_and_the_engine_reproduces_it(name) -> None:
    from teselado.certify import project

    doc = cs.load_json(HELD / f"{name}.json")
    assert cs.errors("recovery-fixture", doc) == []
    assert doc["mechanism"] == "projection" and doc["functionals"] == 1 and doc["sample_id"] == name
    a = {k: v.reshape(-1) for k, v in arrays_of(doc, HELD).items()}
    n, labels = doc["n_regions"], a["labels"].astype(np.int64)
    assert n >= 3 and set(labels) == set(range(n))
    v, _, _ = project(a["v0"], a["weights"], labels, n, a["targets"].reshape(n, 1), a["box"], 1)
    assert np.abs(v - a["expected_v"]).max() <= doc["tolerance"]
    assert np.abs(a["expected_v"] - a["truth"]).max() <= doc["bound"]["eps"]
    moved = np.bincount(labels, weights=a["weights"] * (a["expected_v"] - a["truth"]), minlength=n)
    assert np.abs(moved).max() <= doc["bound"]["tau"]
    before = np.bincount(labels, weights=a["weights"] * (a["v0"] - a["truth"]), minlength=n)
    assert np.abs(before).max() > doc["bound"]["tau"], "the projection has something to correct"


def test_the_set_covers_equal_and_unequal_weights_and_holds_nothing_else() -> None:
    assert sorted(p.name for p in HELD.iterdir()) == sorted(f"{n}.{s}" for n in NAMES for s in ("bin", "json"))
    spread = {n: np.ptp(arrays_of(cs.load_json(HELD / f"{n}.json"), HELD)["weights"]) for n in NAMES}
    assert all((spread[n] == 0) == n.startswith("grid") for n in NAMES)


def test_the_fixtures_command_writes_the_committed_bytes(tmp_path) -> None:
    fixtures.write_projection_fixtures(tmp_path / "projection")
    for n in NAMES:
        for suffix in ("json", "bin"):
            assert (tmp_path / "projection" / f"{n}.{suffix}").read_bytes() == (HELD / f"{n}.{suffix}").read_bytes(), n


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed: the browser decoder platform cannot run")
def test_the_browser_runner_decodes_every_one_of_them() -> None:
    from pipeline import pipeline as pl

    out = pl.run_runner(HELD)
    assert out["failures"] == [] and sorted(r["key"] for r in out["results"]) == sorted(NAMES)
    for r in out["results"]:
        doc = json.loads((HELD / f"{r['key']}.json").read_text(encoding="utf-8"))
        assert r["mechanism"] == "projection" and r["max_diff_expected"] <= max(r["tolerance"], 1e-12)
        assert r["max_err_over_eps"] == pytest.approx(doc["expected"]["max_err_over_eps"], abs=1e-9)
        assert r["integral_err_over_tau"] == pytest.approx(doc["expected"]["integral_err_over_tau"], abs=1e-6)
