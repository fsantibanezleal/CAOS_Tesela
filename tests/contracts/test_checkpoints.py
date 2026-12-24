"""Catalog row tokenizer 1.2.0 (boundary B5, train to infer; the model slot): the committed checkpoint manifests
(models/tokenizer/<case_id>/<key>.json) validate, the inference side takes a valid released checkpoint or answers with the
baseline and says why, and the two honor one input and output."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from pipeline.model import baseline, learned
from pipeline.stages import infer, train
from teselado.domain import Domain

from contract_schemas import ROOT, errors, load_json

EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "checkpoint-manifest.json"


def test_trained_checkpoint_manifests_validate():
    paths = sorted((ROOT / "models" / "tokenizer").glob("*/*.json"))  # none is released until the training job has run
    for path in paths:
        doc = load_json(path)
        assert errors("checkpoint-manifest", doc) == [], path
        assert doc["case_id"] == path.parent.name and doc["key"] == path.stem and doc["slot"] == "tokenizer"
        assert doc["key"] in learned.KEYS and doc["method_id"] == learned.KEYS[doc["key"]]["codec"]
    example = load_json(EXAMPLE)
    assert errors("checkpoint-manifest", example) == []
    assert example["key"] in learned.KEYS and example["method_id"] == learned.KEYS[example["key"]]["codec"]


class Released:
    """A tiny trained checkpoint of one key written the way the train stage writes it, with its split and its manifest."""

    def __init__(self, root: Path, key: str = "fsq", case_id: str = "trl2d") -> None:
        from teselado.learned import checkpoint

        self.root, self.key, self.case_id = root, key, case_id
        self.manifests, self.models, self.splits = root / "manifests", root / "models-root", root / "splits"
        self.splits.mkdir(parents=True)
        (self.splits / f"{case_id}.json").write_bytes(b'{"schema":"tesela.split/v1"}')
        self.split_sha = hashlib.sha256((self.splits / f"{case_id}.json").read_bytes()).hexdigest()
        yy, xx = np.mgrid[0:32, 0:32] / 32.0
        fields = [(np.sin((k + 1) * xx * 3) + np.cos((k + 2) * yy * 2)).astype("float32") for k in range(4)]
        self.domain = Domain.grid((32, 32))
        self.field = fields[0]
        codec = learned.codec_for(key)
        codec.fit(fields, self.domain, steps=2, batch=2, warmup=1, eval_every=2, seed=0, device="cpu")
        self.weights = self.models / "tesela" / case_id / key / f"{case_id}-{key}.pt"
        self.weights.parent.mkdir(parents=True)
        ck = checkpoint.save_checkpoint(codec, self.weights)
        self.doc = {"schema": "tesela.checkpoint/v1", "slot": "tokenizer", "method_id": codec.id, "case_id": case_id, "key": key,
                    "architecture": ck.architecture, "training": {**ck.training, "split_sha256": self.split_sha},
                    "metrics": ck.metrics, "weights": {"file": self.weights.name, "bytes": ck.bytes, "sha256": ck.sha256},
                    "engine": {"package": "teselado", "version": learned.installed_engine_version()}}
        self.write()

    @property
    def manifest(self) -> Path:
        return self.manifests / self.case_id / f"{self.key}.json"

    def write(self) -> None:
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.manifest.write_text(json.dumps(self.doc, indent=2), encoding="utf-8")

    def load(self):
        return infer.load_released(self.case_id, self.key, self.manifests, self.models, splits_dir=self.splits)


@pytest.fixture(scope="module")
def released(tmp_path_factory) -> Released:
    return Released(tmp_path_factory.mktemp("released"))


def test_the_fingerprint_and_the_restarts_are_optional_and_typed():
    """Tokenizer 1.2.0: a manifest validates with and without ``engine.training_abi`` and ``training.restarts``."""
    base = load_json(EXAMPLE)
    base["engine"].pop("training_abi", None)
    base["training"].pop("restarts", None)
    assert errors("checkpoint-manifest", base) == []
    for block, name, good, bad in (("engine", "training_abi", (1, 7), (0, "1", None)), ("training", "restarts", (0, 2), (-1, "1"))):
        for value, ok in [(v, True) for v in good] + [(v, False) for v in bad]:
            doc = load_json(EXAMPLE)
            doc[block][name] = value
            found = errors("checkpoint-manifest", doc)
            assert (found == []) is ok, (block, name, value, found)


def test_infer_loads_any_valid_checkpoint_or_the_baseline(tmp_path, released):
    assert train.released("trl2d", "fsq", tmp_path) is None and infer.models_used() == {"tokenizer": "baseline"}
    (tmp_path / "tokenizer" / "trl2d").mkdir(parents=True)
    path = tmp_path / "tokenizer" / "trl2d" / "fsq.json"
    path.write_bytes(EXAMPLE.read_bytes())
    assert train.released("trl2d", "fsq", tmp_path)["key"] == "fsq"
    path.write_text('{"schema":"tesela.checkpoint/v1"}', encoding="utf-8")
    assert train.released("trl2d", "fsq", tmp_path) is None  # an invalid manifest is not a checkpoint
    path.write_text("not json", encoding="utf-8")
    assert train.released("trl2d", "fsq", tmp_path) is None
    # a valid released checkpoint loads and is used; without the tessellation key's checkpoint the baseline answers
    codec, reason = released.load()
    assert reason is None and codec.id == "fsq"
    kw = dict(manifests_dir=released.manifests, models_root=released.models, splits_dir=released.splits)
    assert infer.models_used("trl2d", **kw) == {"tokenizer": "baseline"}
    tess = Released(tmp_path / "tess", key="tessellation")
    assert infer.models_used("trl2d", manifests_dir=tess.manifests, models_root=tess.models,
                             splits_dir=tess.splits) == {"tokenizer": "real"}
    assert infer.models_used("nyx", manifests_dir=tess.manifests, models_root=tess.models,
                             splits_dir=tess.splits) == {"tokenizer": "baseline"}  # no learned keys on a 3D case


def test_adversarial_swap_baseline_and_trained(released):
    """The catalog's model io: a P x P float32 patch in, L token indices of K codes and a P x P float32 patch out (the
    baseline); the trained codec honors the same slot contract: a field in, a description, a field within eps out."""
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[0:16, 0:16] / 16
    patches = np.stack([(a * xx + b * yy + c).astype("float32") for a, b, c in rng.normal(size=(64, 3))])
    tok = baseline.fit(patches, value_range=(float(patches.min()), float(patches.max())), seed=0)
    tokens = tok.encode(patches[0])
    out = tok.decode(tokens)
    assert tokens.shape == (baseline.LEVELS,) and tokens.max() < baseline.CODES
    assert out.shape == patches[0].shape == (baseline.PATCH, baseline.PATCH) and out.dtype == np.float32
    codec, reason = released.load()
    assert reason is None
    eps = 1e-3 * float(released.field.max() - released.field.min())
    desc = codec.encode(released.field, released.domain, eps)
    rec = codec.decode(desc, released.domain)
    assert rec.shape == released.field.shape and rec.dtype == np.float32
    assert float(np.abs(rec.astype(np.float64) - released.field).max()) <= eps * (1 + 1e-9)


def test_adversarial_no_train_without_a_checkpoint_reports_the_baseline(tmp_path, monkeypatch):
    """A bake without training and without a released checkpoint never fits a tokenizer and names the baseline."""
    from pipeline import fixtures

    def refuse(*args, **kwargs):
        raise AssertionError("the bake trained although it was asked not to")

    monkeypatch.setattr(train, "run", refuse)
    world = fixtures.sandbox(tmp_path)
    assert train.released(world.case.id, "tessellation", world.models) is None
    assert world.manifest["models"] == {"tokenizer": "baseline"}


def _mutate_doc(r: Released, fn) -> None:
    fn(r.doc)
    r.write()


def _break_hash(r: Released) -> None:
    data = bytearray(r.weights.read_bytes())
    data[len(data) // 2] ^= 0xFF
    r.weights.write_bytes(bytes(data))


def _break_size(r: Released) -> None:
    r.weights.write_bytes(r.weights.read_bytes() + b"x")


REASONS = {
    "absent-manifest": (lambda r: r.manifest.unlink(), "manifest", "absent"),
    "unreadable-manifest": (lambda r: r.manifest.write_text("not json", encoding="utf-8"), "manifest", "valid"),
    "invalid-manifest": (lambda r: _mutate_doc(r, lambda d: d.pop("weights")), "manifest", "valid"),
    "another-case": (lambda r: _mutate_doc(r, lambda d: d.update(case_id="darcy")), "case", "darcy"),
    "another-split": (lambda r: _mutate_doc(r, lambda d: d["training"].update(split_sha256="0" * 64)), "split", "differ"),
    "another-engine": (lambda r: _mutate_doc(r, lambda d: d["engine"].update(version="9.9.9")), "engine", "9.9.9"),
    "another-fingerprint": (lambda r: _mutate_doc(r, lambda d: d["engine"].update(training_abi=99)), "engine", "training_abi 99"),
    "absent-weights": (lambda r: r.weights.unlink(), "weights", "absent"),
    "wrong-size": (_break_size, "bytes", "manifest says"),
    "wrong-hash": (_break_hash, "sha256", "manifest says"),
}


@pytest.mark.parametrize("name", sorted(REASONS))
def test_loader_reasons(name, tmp_path):
    """One case per reason: the loader never raises for it, returns no codec and one sentence naming the cause and the file."""
    r = Released(tmp_path)
    mutate, *words = REASONS[name]
    mutate(r)
    codec, reason = r.load()
    assert codec is None and isinstance(reason, str) and reason
    assert reason.count("\n") == 0 and reason.endswith(".")
    for w in words:
        assert w in reason, (name, reason)
    assert (r.manifest.name in reason) or (r.weights.name in reason), reason
