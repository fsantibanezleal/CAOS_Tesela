"""The step-budget calibration: the plateau rule, the clamped cap and the block written to training.json."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from toycases import grid_case

from pipeline.io import contract
from pipeline.stages import train


def test_plateau_rule() -> None:
    curve = [[500, 0.50], [1000, 0.305], [1500, 0.301], [2000, 0.300], [2500, 0.302]]
    assert train.plateau_step(curve) == 1000  # 0.305 is within 2% of the minimum 0.300 (limit 0.306)
    assert train.plateau_step([[500, 0.5], [1000, 0.4], [1500, 0.3]]) == 1500  # still falling: the last point
    assert train.plateau_step([[500, 1.02], [1000, 1.0]]) == 500  # exactly 1.02 times the minimum is within
    assert train.plateau_step([[500, 1.0215], [1000, 1.0]]) == 1000
    assert train.chosen_steps(1000, s_cap=20000) == 2000  # floored at 2,000
    assert train.chosen_steps(7300, s_cap=20000) == 7500  # rounded up to the evaluation grid
    assert train.chosen_steps(7300, s_cap=5000) == 5000  # capped at what the calibration could afford
    assert train.chosen_steps(500, s_cap=1000) == 1000  # the cap wins over the floor


def test_s_cap_clamped() -> None:
    assert train.s_cap(0.027, 20) == 40000  # 44,000 steps fit in 20 minutes: clamped to the maximum
    assert train.s_cap(0.089, 20) == 13000  # floor(1200 / 0.089 / 500) * 500
    assert train.s_cap(5.0, 20) == 1000  # 240 steps fit: raised to the minimum
    assert train.s_cap(0.089, 10) == 6500


def test_calibration_writes_its_block(tmp_path: Path) -> None:
    toy = grid_case(tmp_path)
    cfg = train.load_config()
    path = tmp_path / "training.json"
    train.save_config(path, cfg)
    sha = hashlib.sha256(json.dumps(toy.split, sort_keys=True).encode()).hexdigest()
    rules = train.Rules(timing_steps=4, unit=4, s_cap_min=8, s_cap_max=12, min_steps=4,
                        stuck_drop=-10.0)  # a fit of 8 to 12 steps does not leave its initial output
    models, manifests = tmp_path / "models-root", tmp_path / "manifests"
    out = train.calibrate_case(toy.case, toy.source, toy.split, sha, toy.tree, models, manifests, path, keys=["fsq"],
                               device="cpu", cap_minutes=0.01, rules=rules, log=lambda m: None)
    assert [e["status"] for e in out] == ["trained"]
    saved = train.load_config(path)
    entry = saved["keys"]["fsq"]
    block = entry["calibration"]
    assert train.validate_config(saved) == []
    assert block["case"] == "toy-darcy" and block["device"] == "cpu"
    import torch
    assert block["torch"] == torch.__version__ and block["cuda"] is None
    assert block["s_per_step"] > 0 and 8 <= block["s_cap"] <= 12 and block["s_cap"] % 4 == 0
    assert all(len(p) == 2 for p in block["curve"]) and [p[0] for p in block["curve"]][-1] == block["s_cap"]
    assert block["plateau"] in [p[0] for p in block["curve"]]
    assert entry["steps"] == block["steps"] == train.chosen_steps(block["plateau"], block["s_cap"], rules)
    assert block["steps"] <= block["s_cap"]
    # every other key keeps the settings it had
    assert {k: v for k, v in saved["keys"].items() if k != "fsq"} == {k: v for k, v in cfg["keys"].items() if k != "fsq"}
    # the calibration model is the case's released model, with its own manifest whose steps are s_cap
    man = json.loads(train.manifest_path(manifests, "toy-darcy", "fsq").read_text(encoding="utf-8"))
    assert contract.validate(man, "checkpoint-manifest") == [] and man["training"]["steps"] == block["s_cap"]
    assert train.weights_path(models, "toy-darcy", "fsq").is_file()
    # the case it was calibrated on is skipped by `train` (its released steps are s_cap), other cases train at `steps`
    again = train.train_case(toy.case, toy.source, toy.split, sha, toy.tree, models, manifests, saved, keys=["fsq"],
                             log=lambda m: None)
    assert [e["status"] for e in again] == ["skipped"]


def test_calibration_refuses_a_key_the_case_lacks(tmp_path: Path) -> None:
    from pipeline.model import learned
    toy = grid_case(tmp_path)
    path = tmp_path / "training.json"
    train.save_config(path, train.load_config())
    with pytest.raises(learned.NoLearnedKeys):
        train.calibrate_case(toy.case, toy.source, toy.split, "0" * 64, toy.tree, tmp_path / "m", tmp_path / "mm", path,
                             keys=["set-field-l64"], device="cpu", log=lambda m: None)
