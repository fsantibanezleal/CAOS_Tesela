"""Catalog row tokenizer 1.0.0 (boundary B5, train to infer; the model slot): the committed checkpoint manifests validate,
the inference side takes a valid released checkpoint or answers with the baseline, and the two honor one input and output."""
from __future__ import annotations

import numpy as np
from pipeline.model import baseline
from pipeline.stages import infer, train

from contract_schemas import ROOT, errors, load_json

EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "checkpoint-manifest.json"


def test_trained_checkpoint_manifests_validate():
    paths = sorted((ROOT / "models" / "tokenizer").glob("*.json"))  # none is released yet: the baseline answers
    for path in paths:
        doc = load_json(path)
        assert errors("checkpoint-manifest", doc) == [], path.name
        assert doc["case_id"] == path.stem and doc["slot"] == "tokenizer"
    assert errors("checkpoint-manifest", load_json(EXAMPLE)) == []


def test_infer_loads_any_valid_checkpoint_or_the_baseline(tmp_path):
    assert train.released("trl2d", tmp_path) is None and infer.models_used() == {"tokenizer": "baseline"}
    (tmp_path / "tokenizer").mkdir()
    (tmp_path / "tokenizer" / "trl2d.json").write_bytes(EXAMPLE.read_bytes())
    assert train.released("trl2d", tmp_path)["method_id"] == "residual-vq"
    (tmp_path / "tokenizer" / "trl2d.json").write_text('{"schema":"tesela.checkpoint/v1"}', encoding="utf-8")
    assert train.released("trl2d", tmp_path) is None  # an invalid manifest is not a checkpoint
    (tmp_path / "tokenizer" / "trl2d.json").write_text("not json", encoding="utf-8")
    assert train.released("trl2d", tmp_path) is None


def test_adversarial_swap_baseline_and_trained():
    """The catalog's model io: a P x P float32 patch in, L token indices of K codes and a P x P float32 patch out."""
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[0:16, 0:16] / 16
    patches = np.stack([(a * xx + b * yy + c).astype("float32") for a, b, c in rng.normal(size=(64, 3))])
    tok = baseline.fit(patches, value_range=(float(patches.min()), float(patches.max())), seed=0)
    tokens = tok.encode(patches[0])
    out = tok.decode(tokens)
    arch = load_json(EXAMPLE)["architecture"]["params"]
    assert tokens.shape == (arch["levels"],) and tokens.max() < arch["codes"]
    assert out.shape == patches[0].shape == (arch["patch"], arch["patch"]) and out.dtype == np.float32


def test_adversarial_no_train_without_a_checkpoint_reports_the_baseline(tmp_path, monkeypatch):
    """A bake without training and without a released checkpoint never fits a tokenizer and names the baseline."""
    from pipeline import fixtures

    def refuse(*args, **kwargs):
        raise AssertionError("the bake trained although it was asked not to")

    monkeypatch.setattr(train, "run", refuse)
    world = fixtures.sandbox(tmp_path)
    assert train.released(world.case.id, world.models) is None
    assert world.manifest["models"] == {"tokenizer": "baseline"}
