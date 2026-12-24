"""When a trained model is current: the engine's training fingerprint, not its version, and the stuck-run restart of the
train stage (a network that never left its initial output is fitted again with another seed, and never released)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_train_stage import World, _splits, grid_case, tiny_config

from pipeline.io import contract
from pipeline.model import learned
from pipeline.stages import infer, train

ABI = {"set-field": (2, "0.1.3")}


def installed(monkeypatch: pytest.MonkeyPatch, version: str = "0.1.3", abi: dict | None = None) -> None:
    monkeypatch.setattr(learned, "installed_engine_version", lambda: version)
    table = ABI if abi is None else abi
    monkeypatch.setattr(learned, "installed_training_abi", lambda codec_id: table.get(codec_id, (1, "0.1.1")))


def engine(version: str, **more) -> dict:
    return {"package": "teselado", "version": version, **more}


@pytest.fixture
def grid(tmp_path: Path) -> World:
    return World(grid_case(tmp_path), tmp_path)


# --- the rule -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("block", "codec", "current"), [
    (engine("0.1.1"), "fsq", True),                     # before the field existed, since 0.1.1
    (engine("0.1.1"), "tessellation", True),
    (engine("0.1.3"), "fsq", True),
    (engine("0.1.1"), "set-field", False),              # set-field's training changed in 0.1.3
    (engine("0.1.3"), "set-field", True),
    (engine("0.1.0"), "fsq", False),                    # before the fingerprint's first release
    (engine("9.9.9"), "fsq", False),                    # a newer engine than the installed one, no fingerprint
    (engine("0.1.3", training_abi=2), "fsq", False),    # another fingerprint, whatever the version
    (engine("0.1.1", training_abi=2), "fsq", False),
    (engine("0.1.1", training_abi=1), "set-field", False),
    (engine("9.9.9", training_abi=1), "fsq", True),
])
def test_engine_mismatch(monkeypatch, block, codec, current) -> None:
    installed(monkeypatch)
    why = learned.engine_mismatch(block, codec)
    assert (why is None) is current, why
    if why:
        assert why.endswith(".") and "\n" not in why and block["version"] in why and "0.1.3" in why
        if "training_abi" in block:
            assert f"training_abi {block['training_abi']}" in why


def test_versions_are_compared_as_numbers(monkeypatch) -> None:
    installed(monkeypatch, "0.10.0")
    assert learned.engine_mismatch(engine("0.2.0"), "fsq") is None
    assert learned.engine_mismatch(engine("0.10.1"), "fsq") is not None


def test_without_the_engine_module_the_versions_must_be_equal(monkeypatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "teselado.training_abi", None)
    assert learned.installed_training_abi("fsq") is None
    monkeypatch.setattr(learned, "installed_engine_version", lambda: "0.1.1")
    assert learned.engine_mismatch(engine("0.1.1"), "fsq") is None
    why = learned.engine_mismatch(engine("0.1.3", training_abi=1), "fsq")
    assert why and "0.1.3" in why and "0.1.1" in why


def test_the_installed_fingerprint_is_the_engines_own(monkeypatch) -> None:
    from teselado import training_abi

    assert learned.installed_training_abi("set-field") == training_abi.of("set-field") == (2, "0.1.3")
    assert learned.installed_training_abi("tessellation") == (1, "0.1.1")
    monkeypatch.delattr(training_abi, "of")  # 0.1.2: one pair for every codec
    assert learned.installed_training_abi("set-field") == (training_abi.TRAINING_ABI, training_abi.TRAINING_ABI_SINCE)


# --- the train stage -------------------------------------------------------------------------------------------------------
def test_commit_records_the_fingerprint_when_the_engine_has_one(grid: World, monkeypatch) -> None:
    grid.run(["fsq", "set-field-p8"])
    assert grid.manifest("fsq")["engine"]["training_abi"] == 1
    assert grid.manifest("set-field-p8")["engine"]["training_abi"] == 2
    monkeypatch.setattr(learned, "installed_training_abi", lambda codec_id: None)
    grid.run(["fsq"], force=True)
    assert "training_abi" not in grid.manifest("fsq")["engine"]


def test_finished_follows_the_fingerprint(grid: World, monkeypatch) -> None:
    grid.run(["fsq"])
    installed(monkeypatch)
    path = train.manifest_path(grid.manifests, "toy-darcy", "fsq")

    def finished(**block) -> bool:
        doc = grid.manifest("fsq")
        doc["engine"] = engine(**block)
        path.write_text(json.dumps(doc), encoding="utf-8")
        return train._finished(grid.toy.case, "fsq", tiny_config()["keys"]["fsq"], 4, grid.split_sha, grid.models, grid.manifests)

    assert finished(version="0.1.1") is True
    assert finished(version="9.9.9") is False
    assert finished(version="0.1.1", training_abi=2) is False


def test_the_loader_follows_the_fingerprint(grid: World, monkeypatch) -> None:
    grid.run(["fsq"])
    installed(monkeypatch)
    path = train.manifest_path(grid.manifests, "toy-darcy", "fsq")

    def load(**block):
        doc = grid.manifest("fsq")
        doc["engine"] = engine(**block)
        path.write_text(json.dumps(doc), encoding="utf-8")
        return infer.load_released("toy-darcy", "fsq", grid.manifests, grid.models, splits_dir=_splits(grid))

    codec, reason = load(version="0.1.1")
    assert reason is None and codec.id == "fsq"
    codec, reason = load(version="0.1.1", training_abi=2)
    assert codec is None and "fsq.json" in reason and "training_abi 2" in reason and "ABI 1" in reason
    assert reason.count("\n") == 0 and reason.endswith(".")


# --- the stuck run ---------------------------------------------------------------------------------------------------------
def rec(curve: list[float], mean: float | None = None) -> dict:
    out = {"curve": [[500 * (i + 1), v] for i, v in enumerate(curve)]}
    if mean is not None:
        out["val_rel_l2_mean"] = mean
    return out


def test_is_stuck() -> None:
    rules = train.Rules()
    assert rules.stuck_drop == 0.05 and rules.max_restarts == 2
    assert train.is_stuck(rec([0.62858, 0.62830]), rules)
    assert train.is_stuck(rec([1.0, 0.96]), rules)
    assert not train.is_stuck(rec([1.0, 0.95]), rules)          # above, not at, (1 - drop) times the first
    assert not train.is_stuck(rec([1.0, 1.2, 0.5, 0.9]), rules)  # the best of the curve counts
    assert train.is_stuck(rec([1.0, 0.5], mean=0.5), rules)     # fell by half and still not under the patch means
    assert not train.is_stuck(rec([1.0, 0.4], mean=0.5), rules)
    assert train.is_stuck(rec([1.0]), rules)


FLAT, FALLING = [0.63, 0.6297], [0.63, 0.2]


def planted(monkeypatch, curves: list[list[float]]) -> list[dict]:
    """Every fit really runs (the checkpoint needs a state) and reports the next planted curve; returns what each fit saw."""
    seen: list[dict] = []
    real = learned.codec_for

    def make(key):
        codec = real(key)
        inner = codec.fit

        def fit(samples, domain, **kw):
            fields = list(samples)
            out = dict(inner(fields, domain, **kw))
            seen.append({"seed": kw["seed"], "fields": b"".join(f.tobytes() for f in fields)})
            curve = curves[min(len(seen), len(curves)) - 1]
            out.update(rec(curve))
            out.pop("val_rel_l2_mean", None)
            return out

        codec.fit = fit
        return codec

    monkeypatch.setattr(learned, "codec_for", make)
    return seen


def restarting(grid: World, keys, **kw):
    return grid.run(keys, config=tiny_config(seed=7), rules=train.Rules(), **kw)


def test_a_stuck_fit_is_fitted_again_with_the_next_seed_on_the_same_fields(grid: World, monkeypatch) -> None:
    seen = planted(monkeypatch, [FLAT, FALLING])
    entries = restarting(grid, ["fsq"])
    assert entries[0]["status"] == "trained" and entries[0]["restarts"] == 1
    assert entries[0]["discarded_curves"] == [rec(FLAT)["curve"]]
    assert [s["seed"] for s in seen] == [7, 8] and seen[0]["fields"] == seen[1]["fields"]
    doc = grid.manifest("fsq")
    assert doc["training"]["restarts"] == 1 and doc["training"]["seed"] == 8
    assert contract.validate(doc, "checkpoint-manifest") == []
    assert [e["status"] for e in restarting(grid, ["fsq"])] == ["skipped"] and len(seen) == 2

    settings = tiny_config(seed=7)["keys"]["fsq"]
    args = (grid.toy.case, "fsq", settings, 4, grid.split_sha, grid.models, grid.manifests)
    assert train._finished(*args) is True
    doc["training"]["restarts"] = 2  # the seed is no longer seed + restarts
    train.manifest_path(grid.manifests, "toy-darcy", "fsq").write_text(json.dumps(doc), encoding="utf-8")
    assert train._finished(*args) is False


def test_three_flat_fits_release_nothing_and_fail_the_job(grid: World, monkeypatch) -> None:
    seen = planted(monkeypatch, [FLAT])
    entries = restarting(grid, ["fsq"])
    assert [s["seed"] for s in seen] == [7, 8, 9]
    e = entries[0]
    assert e["status"] == "stuck" and e["restarts"] == 2 and len(e["discarded_curves"]) == 3
    assert "0.63" in e["message"] and "0.6297" in e["message"]
    assert train.exit_code(entries) == 1 and "stuck" in train.failure_report(entries)
    assert not train.manifest_path(grid.manifests, "toy-darcy", "fsq").exists() and not grid.weights("fsq").exists()
    assert grid.log()[0]["status"] == "stuck"


def test_a_falling_fit_needs_no_restart(grid: World, monkeypatch) -> None:
    seen = planted(monkeypatch, [FALLING])
    entries = restarting(grid, ["fsq"])
    assert entries[0]["status"] == "trained" and entries[0]["restarts"] == 0 and entries[0]["discarded_curves"] == []
    assert len(seen) == 1 and grid.manifest("fsq")["training"]["restarts"] == 0


def test_the_calibration_fits_a_stuck_curve_again_before_it_reads_the_plateau(tmp_path: Path, monkeypatch) -> None:
    w = World(grid_case(tmp_path), tmp_path)
    path = tmp_path / "training.json"
    train.save_config(path, train.load_config())
    rules = train.Rules(timing_steps=4, unit=4, s_cap_min=8, s_cap_max=8, min_steps=4)
    seen = planted(monkeypatch, [FALLING, FLAT, [0.63, 0.1]])  # the timing fit, the stuck fit, its restart
    out = train.calibrate_case(w.toy.case, w.toy.source, w.toy.split, w.split_sha, w.toy.tree, w.models, w.manifests, path,
                               keys=["fsq"], device="cpu", cap_minutes=0.01, rules=rules, log=lambda m: None)
    assert out[0]["status"] == "trained" and out[0]["restarts"] == 1 and len(seen) == 3
    assert train.load_config(path)["keys"]["fsq"]["calibration"]["curve"] == rec([0.63, 0.1])["curve"]
