"""The train stage: every learned model of the method ladder trained per case, written as a weights file in the models
root with a committed checkpoint manifest, skipped when finished, and refused or recorded (never silently dropped) when the
GPU is busy, memory runs out, steps are not calibrated or the case is 3D. The trainings here are tiny and run on the CPU."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import torch
from toycases import grid_case, mesh_case, volume_case

from pipeline import registry
from pipeline.io import contract
from pipeline.model import learned
from pipeline.stages import infer, train

TINY = {"steps": 4, "batch": 2, "warmup": 1, "eval_every": 2}
# a four-step fit does not leave its initial output, so the tiny trainings turn the stuck-run test off
NEVER_STUCK = train.Rules(stuck_drop=-10.0)


def tiny_config(keys: tuple[str, ...] | None = None, **over) -> dict:
    cfg = train.load_config()
    for k, entry in cfg["keys"].items():
        entry.update({**TINY, **over} if keys is None or k in keys else {})
    return cfg


class World:
    def __init__(self, toy, tmp_path: Path) -> None:
        self.toy = toy
        self.models = tmp_path / "models-root"
        self.manifests = tmp_path / "manifests"
        self.models.mkdir()
        self.split_sha = hashlib.sha256(json.dumps(toy.split, sort_keys=True).encode()).hexdigest()

    def run(self, keys, config=None, **kw):
        return train.train_case(self.toy.case, self.toy.source, self.toy.split, self.split_sha, self.toy.tree,
                                self.models, self.manifests, config or tiny_config(), keys=keys, log=lambda m: None,
                                **{"rules": NEVER_STUCK, **kw})

    def manifest(self, key: str) -> dict:
        return json.loads(train.manifest_path(self.manifests, self.toy.case.id, key).read_text(encoding="utf-8"))

    def weights(self, key: str) -> Path:
        return train.weights_path(self.models, self.toy.case.id, key)

    def log(self) -> list[dict]:
        p = train.log_path(self.models)
        return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines()] if p.is_file() else []


@pytest.fixture
def grid(tmp_path: Path) -> World:
    return World(grid_case(tmp_path), tmp_path)


def test_keys_per_case() -> None:
    grid_keys = ["vqvae", "fsq", "rfsq", "ae-predictor", "set-field-p8", "set-field-p16", "set-field-p32", "tessellation"]
    mesh_keys = ["set-field-l64", "set-field-l256", "set-field-l1024", "tessellation"]
    by_case = {c.id: learned.keys_for(c) for c in registry.list_cases()}
    for cid in ("trl2d", "darcy", "swe", "diffreact", "cavity", "era5"):
        assert by_case[cid] == grid_keys, cid
    assert by_case["airfrans"] == mesh_keys
    for cid in ("nyx", "miranda", "isabel"):
        assert by_case[cid] == [], cid
    assert sum(len(v) for v in by_case.values()) == 52
    assert learned.codec_for("set-field-p16")._params["patch"] == 16 and learned.codec_for("set-field-p16").id == "set-field"
    assert learned.codec_for("set-field-l256")._params["leaf"] == 256
    assert learned.codec_for("rfsq").id == "rfsq" and learned.codec_for("tessellation").id == "tessellation"
    with pytest.raises(KeyError):
        learned.codec_for("lorenzo")


def test_train_writes_weights_and_a_valid_manifest(grid: World) -> None:
    entries = grid.run(["fsq", "set-field-p8"])
    assert [e["status"] for e in entries] == ["trained", "trained"]
    for key, codec_id in (("fsq", "fsq"), ("set-field-p8", "set-field")):
        doc = grid.manifest(key)
        assert contract.validate(doc, "checkpoint-manifest") == []
        assert doc["key"] == key == train.manifest_path(grid.manifests, "toy-darcy", key).stem
        assert doc["method_id"] == codec_id and doc["case_id"] == "toy-darcy" and doc["slot"] == "tokenizer"
        weights = grid.weights(key)
        assert weights.name == f"toy-darcy-{key}.pt" == doc["weights"]["file"]
        assert doc["weights"]["sha256"] == hashlib.sha256(weights.read_bytes()).hexdigest()
        assert doc["weights"]["bytes"] == weights.stat().st_size
        assert doc["training"]["split_sha256"] == grid.split_sha and doc["training"]["steps"] == 4
        assert doc["training"]["device"] == "cpu" and doc["training"]["precision"] == "fp32"
        assert doc["engine"] == {"package": "teselado", "version": learned.installed_engine_version(),
                                 "training_abi": learned.installed_training_abi(codec_id)[0]}
        assert doc["training"]["restarts"] == 0
        assert "val_rel_l2" in doc["metrics"]
    lines = grid.log()
    assert [(ln["case"], ln["key"], ln["status"]) for ln in lines] == [("toy-darcy", "fsq", "trained"),
                                                                         ("toy-darcy", "set-field-p8", "trained")]
    assert lines[1]["val_rel_l2_mean"] > 0 and "val_rel_l2_mean" not in lines[0]
    assert all(ln["steps"] == 4 and ln["seconds"] >= 0 and ln["val_rel_l2"] > 0 for ln in lines)
    assert {"peak_cuda_memory_bytes", "free_gpu_bytes_at_start"} <= set(lines[0])


def test_same_seed_gives_the_same_weights_hash(tmp_path: Path) -> None:
    hashes = []
    for k in range(2):
        w = World(grid_case(tmp_path / f"r{k}"), tmp_path / f"r{k}")
        w.run(["fsq"])
        hashes.append(w.manifest("fsq")["weights"]["sha256"])
    assert hashes[0] == hashes[1]


def test_reload_decodes_identically(grid: World, monkeypatch: pytest.MonkeyPatch) -> None:
    made = []
    real = learned.codec_for
    monkeypatch.setattr(learned, "codec_for", lambda key: made.append(real(key)) or made[-1])
    grid.run(["fsq"])
    trained = made[0]
    toy = grid.toy
    field = np.asarray(toy.case.reader.read(toy.raw_file, [3])[0], dtype=np.float32)
    dom = toy.case.domain(toy.raw_file)
    eps = 1e-3 * float(field.max() - field.min())
    codec, reason = infer.load_released("toy-darcy", "fsq", grid.manifests, grid.models, splits_dir=_splits(grid))
    assert reason is None and codec is not None
    ours = trained.decode(trained.encode(field, dom, eps), dom)
    again = codec.decode(trained.encode(field, dom, eps), dom)
    assert np.array_equal(ours, again)
    assert np.array_equal(codec.decode(codec.encode(field, dom, eps), dom), ours)
    assert float(np.abs(again.astype(np.float64) - field).max()) <= eps * (1 + 1e-9)


def _splits(world: World) -> Path:
    d = world.models.parent / "splits"
    d.mkdir(exist_ok=True)
    (d / f"{world.toy.case.id}.json").write_text(json.dumps(world.toy.split, sort_keys=True), encoding="utf-8")
    return d


def test_rerun_skips_finished_models(grid: World) -> None:
    grid.run(["fsq"])
    before = (grid.weights("fsq").read_bytes(), grid.manifest("fsq"))
    entries = grid.run(["fsq"])
    assert [e["status"] for e in entries] == ["skipped"]
    assert (grid.weights("fsq").read_bytes(), grid.manifest("fsq")) == before
    assert [ln["status"] for ln in grid.log()] == ["trained", "skipped"]
    assert [e["status"] for e in grid.run(["fsq"], force=True)] == ["trained"]


def test_stale_split_or_engine_retrains(grid: World, monkeypatch: pytest.MonkeyPatch) -> None:
    grid.run(["fsq"])
    grid.split_sha = "0" * 64
    assert [e["status"] for e in grid.run(["fsq"])] == ["trained"]  # another split
    assert grid.manifest("fsq")["training"]["split_sha256"] == "0" * 64
    monkeypatch.setattr(learned, "installed_engine_version", lambda: "9.9.9")
    assert [e["status"] for e in grid.run(["fsq"])] == ["skipped"]  # another release with the same training
    monkeypatch.setattr(learned, "installed_training_abi", lambda codec_id: (5, "9.9.9"))
    assert [e["status"] for e in grid.run(["fsq"])] == ["trained"]  # an engine that trains differently
    assert grid.manifest("fsq")["engine"] == {"package": "teselado", "version": "9.9.9", "training_abi": 5}
    assert [e["status"] for e in grid.run(["fsq"], config=tiny_config(steps=6))] == ["trained"]  # other steps
    assert grid.manifest("fsq")["training"]["steps"] == 6
    grid.weights("fsq").unlink()  # a manifest without its weights is not a finished model
    assert [e["status"] for e in grid.run(["fsq"], config=tiny_config(steps=6))] == ["trained"]


def test_no_manifest_before_weights_complete(grid: World, monkeypatch: pytest.MonkeyPatch) -> None:
    from teselado.learned import checkpoint

    def interrupted(codec, path, training=None):
        Path(path).write_bytes(b"half a weights file")
        raise OSError("disk full")

    monkeypatch.setattr(checkpoint, "save_checkpoint", interrupted)
    entries = grid.run(["fsq"])
    assert entries[0]["status"] == "failed" and "disk full" in entries[0]["message"]
    assert not train.manifest_path(grid.manifests, "toy-darcy", "fsq").exists() and not grid.weights("fsq").exists()
    monkeypatch.undo()
    grid.run(["fsq"])
    old = (grid.manifest("fsq"), grid.weights("fsq").read_bytes())
    monkeypatch.setattr(checkpoint, "save_checkpoint", interrupted)
    assert grid.run(["fsq"], force=True)[0]["status"] == "failed"
    assert (grid.manifest("fsq"), grid.weights("fsq").read_bytes()) == old  # the finished pair is untouched
    monkeypatch.undo()
    monkeypatch.setattr(train, "write_manifest", lambda *a, **k: (_ for _ in ()).throw(OSError("killed")))
    assert grid.run(["fsq"], force=True)[0]["status"] == "failed"
    assert not train.manifest_path(grid.manifests, "toy-darcy", "fsq").exists()  # weights moved, no manifest: not released


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.slept.append(s)
        self.now += s


def test_gpu_gate_waits_then_records_busy(grid: World, monkeypatch: pytest.MonkeyPatch) -> None:
    gib = 1024 ** 3
    clock = FakeClock()
    free = {"v": 1 * gib}
    gate = train.GpuGate(mem_get_info=lambda: (free["v"], 8 * gib), sleep=clock.sleep, monotonic=clock.monotonic)
    assert gate.min_free == 3 * gib and gate.poll_s == 30 and gate.max_wait_s == 1800
    status, at_start = gate.acquire()
    assert status == "gpu-busy" and at_start == 1 * gib
    assert clock.now == 1800 and set(clock.slept) == {30}
    clock.now, clock.slept = 0.0, []
    seq = iter([2 * gib, 2 * gib, 4 * gib])
    gate2 = train.GpuGate(mem_get_info=lambda: (next(seq), 8 * gib), sleep=clock.sleep, monotonic=clock.monotonic)
    assert gate2.acquire() == ("ok", 4 * gib) and clock.slept == [30, 30]
    # in a CUDA job a busy GPU is recorded and the next model is tried; no model ever trains on the CPU
    devices: list[str] = []
    real = learned.codec_for

    def spy(key):
        codec = real(key)
        inner = codec.fit

        def fit(samples, domain, **kw):
            devices.append(kw["device"])
            raise RuntimeError("stop after the device is seen")

        codec.fit = fit
        del inner
        return codec

    monkeypatch.setattr(learned, "codec_for", spy)
    calls = {"n": 0}

    def mem():
        calls["n"] += 1
        return (1 * gib if calls["n"] <= 61 else 5 * gib, 8 * gib)  # key one stays busy for 30 minutes, key two is free

    gate3 = train.GpuGate(mem_get_info=mem, sleep=clock.sleep, monotonic=clock.monotonic)
    entries = grid.run(["fsq", "set-field-p8"], device="cuda", gate=gate3)
    assert [e["status"] for e in entries] == ["gpu-busy", "failed"]
    assert devices == ["cuda"]
    assert [ln["status"] for ln in grid.log()] == ["gpu-busy", "failed"]
    assert grid.log()[0]["free_gpu_bytes_at_start"] == 1 * gib


def test_oom_is_recorded_and_the_job_continues(grid: World, monkeypatch: pytest.MonkeyPatch) -> None:
    real = learned.codec_for

    def make(key):
        codec = real(key)
        if key == "fsq":
            def boom(*a, **k):
                raise torch.cuda.OutOfMemoryError("CUDA out of memory (test)")

            codec.fit = boom
        return codec

    monkeypatch.setattr(learned, "codec_for", make)
    entries = grid.run(["fsq", "set-field-p8"])
    assert [e["status"] for e in entries] == ["oom", "trained"]
    assert not grid.weights("fsq").exists() and not train.manifest_path(grid.manifests, "toy-darcy", "fsq").exists()
    assert [ln["status"] for ln in grid.log()] == ["oom", "trained"]
    assert train.exit_code(entries) == 1 and train.exit_code([e for e in entries if e["status"] == "trained"]) == 0
    assert "fsq" in train.failure_report(entries) and "oom" in train.failure_report(entries)


def test_null_steps_refused_with_the_calibrate_hint(grid: World) -> None:
    cfg = tiny_config()
    cfg["keys"]["fsq"]["steps"] = None
    entries = grid.run(["fsq", "set-field-p8"], config=cfg)
    assert [e["status"] for e in entries] == ["failed", "trained"]
    assert "calibrate" in entries[0]["message"] and "fsq" in entries[0]["message"]
    assert not grid.weights("fsq").exists() and not train.manifest_path(grid.manifests, "toy-darcy", "fsq").exists()
    assert [ln["key"] for ln in grid.log()] == ["fsq", "set-field-p8"]  # the refused model is in the log too


def test_mesh_case_trains_with_per_field_domains(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    w = World(mesh_case(tmp_path), tmp_path)
    seen = {}
    real = learned.codec_for

    def spy(key):
        codec = real(key)
        inner = codec.fit

        def fit(samples, domain, **kw):
            seen.update(n=len(list(samples)), domains=domain, val=kw.get("val_samples"), val_domains=kw.get("val_domains"))
            return inner(samples, domain, **kw)

        codec.fit = fit
        return codec

    monkeypatch.setattr(learned, "codec_for", spy)
    entries = w.run(["set-field-l64"])
    assert entries[0]["status"] == "trained", entries
    assert isinstance(seen["domains"], list) and len(seen["domains"]) == seen["n"] == w.toy.split["counts"]["train"] == 6
    assert len({d.n_values for d in seen["domains"]}) > 1  # meshes of different node counts train together
    assert seen["val_domains"] is not None and len(seen["val_domains"]) == len(list(seen["val"]))
    assert contract.validate(w.manifest("set-field-l64"), "checkpoint-manifest") == []
    assert w.manifest("set-field-l64")["architecture"]["params"]["leaf"] == 64


def test_mesh_fit_holds_every_domain_within_the_host_memory_budget() -> None:
    # A per-field fit holds the structures of every training and validation mesh for the whole fit (teselado 0.1.1).
    held = (train.MAX_TRAIN_FIELDS_MESH + train.MAX_VAL_FIELDS) * train.MESH_FIT_BYTES
    assert held <= train.MESH_FIT_BUDGET, f"{held / train.GIB:.1f} GiB held, the budget is {train.MESH_FIT_BUDGET / train.GIB:.0f} GiB"


def test_mesh_case_reads_at_most_the_mesh_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    w = World(mesh_case(tmp_path), tmp_path)
    seen = {}
    real = learned.codec_for

    def spy(key):
        codec = real(key)
        inner = codec.fit

        def fit(samples, domain, **kw):
            seen.update(n=len(list(samples)), domains=len(domain))
            return inner(samples, domain, **kw)

        codec.fit = fit
        return codec

    monkeypatch.setattr(learned, "codec_for", spy)
    monkeypatch.setattr(train, "MAX_TRAIN_FIELDS_MESH", 4)
    entries = w.run(["set-field-l64"])
    assert entries[0]["status"] == "trained", entries
    assert seen == {"n": 4, "domains": 4} and w.toy.split["counts"]["train"] == 6


def test_3d_case_has_no_keys(tmp_path: Path) -> None:
    for cid in ("nyx", "miranda", "isabel"):
        assert learned.keys_for(registry.get_case(cid)) == []
    w = World(volume_case(tmp_path), tmp_path)
    for keys in (["fsq"], None):
        with pytest.raises(learned.NoLearnedKeys) as err:
            w.run(keys)
        assert "toy-miranda" in str(err.value) and "3D" in str(err.value)
    assert w.log() == [] and not (w.models / "tesela").exists()


def test_a_key_the_case_lacks_is_an_error(grid: World) -> None:
    with pytest.raises(learned.NoLearnedKeys) as err:
        grid.run(["set-field-l64"])
    assert "set-field-l64" in str(err.value) and "toy-darcy" in str(err.value)


def test_train_log_has_a_line_for_every_requested_model(grid: World) -> None:
    keys = ["fsq", "set-field-p8"]
    cfg = tiny_config()
    cfg["keys"]["set-field-p8"]["steps"] = None
    entries = grid.run(keys, config=cfg)
    assert [ln["key"] for ln in grid.log()] == keys == [e["key"] for e in entries]


def test_a_missing_raw_file_stops_the_case_with_the_ingest_message(grid: World) -> None:
    grid.toy.raw_file.unlink()
    with pytest.raises(FileNotFoundError, match="run ingest"):
        grid.run(["fsq"])


def test_the_committed_training_config_is_valid() -> None:
    cfg = train.load_config()
    assert set(cfg["keys"]) == set(learned.KEYS)
    assert train.validate_config(cfg) == []
    for entry in cfg["keys"].values():
        assert entry["lr"] == 2e-4 and entry["warmup"] == 500 and entry["eval_every"] == 500
        assert entry["precision"] == "fp32" and entry["seed"] == 0


def test_train_command_refuses_3d_and_stops_a_case_without_raw_files(data_roots, capsys, tmp_path) -> None:
    from pipeline import pipeline as pl

    with pytest.raises(learned.NoLearnedKeys, match="3D"):
        pl.main(["train", "nyx", "--device", "cpu", "--manifests-dir", str(tmp_path / "m")])
    over = tmp_path / "over.json"
    over.write_text(json.dumps({"keys": {"fsq": {"steps": 4}}}), encoding="utf-8")  # the --training overlay of one run
    code = pl.main(["train", "trl2d", "--device", "cpu", "--keys", "fsq", "--manifests-dir", str(tmp_path / "m"),
                    "--training", str(over)])
    assert code == 1 and "run ingest" in capsys.readouterr().err
    assert not (data_roots["models"] / "tesela" / "train-log.jsonl").exists()
