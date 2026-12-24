"""``pack-models`` and ``fetch-models``: the archive of the trained weights files and its verified install. Three small
manifests of two datasets and weights files of random bytes, in temporary roots; the download test serves the archive from a
local ``http.server`` thread."""
from __future__ import annotations

import hashlib
import json
import os
import random
import threading
import zipfile
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlunsplit

import pytest

from pipeline import models_archive, pipeline
from pipeline.stages import split

MODELS = (("darcy", "fsq"), ("darcy", "vqvae"), ("trl2d", "set-field-p8"))
METHODS = {"fsq": "fsq", "vqvae": "vqvae", "set-field-p8": "set-field"}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _manifest(case: str, key: str, data: bytes) -> dict:
    return {"schema": "tesela.checkpoint/v1", "slot": "tokenizer", "method_id": METHODS[key], "key": key, "case_id": case,
            "architecture": {"name": METHODS[key], "params": {}, "n_parameters": 10},
            "training": {"split_sha256": "0" * 64, "epochs": 1, "steps": 1, "batch": 1, "lr": 0.001, "seed": 0,
                         "device": "cpu", "precision": "fp32"},
            "metrics": {"val_rel_l2": 0.5},
            "weights": {"file": f"{case}-{key}.pt", "bytes": len(data), "sha256": _sha(data)},
            "engine": {"package": "teselado", "version": "0.1.3", **({"training_abi": 2} if key == "fsq" else {})}}


class World:
    def __init__(self, base: Path) -> None:
        self.manifests, self.models, self.temp = base / "manifests", base / "models-root", base / "temp-root"
        self.archive = base / "out" / "models.zip"
        self.data: dict[tuple[str, str], bytes] = {}
        for i, (case, key) in enumerate(MODELS):
            data = random.Random(i).randbytes(3000 + i)
            self.data[case, key] = data
            path = self.manifests / case / f"{key}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(_manifest(case, key, data)), encoding="utf-8")
            weights = self.weights(case, key, self.models)
            weights.parent.mkdir(parents=True, exist_ok=True)
            weights.write_bytes(data)

    def weights(self, case: str, key: str, root: Path) -> Path:
        return root / "tesela" / case / key / f"{case}-{key}.pt"

    def member(self, case: str, key: str) -> str:
        return f"tesela/{case}/{key}/{case}-{key}.pt"


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def _installed(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def _rewrite(src: Path, dst: Path, *, drop=(), replace=None, extra=None) -> Path:
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w") as b:
        for name in a.namelist():
            if name not in drop:
                b.writestr(name, (replace or {}).get(name, a.read(name)))
        for name, data in (extra or {}).items():
            b.writestr(name, data)
    return dst


# a. pack
def test_pack_writes_the_members_the_listing_and_the_licences(world: World) -> None:
    info = models_archive.pack(world.manifests, world.models, world.archive)
    assert info["models"] == 3
    assert info["bytes"] == world.archive.stat().st_size
    assert info["sha256"] == _sha(world.archive.read_bytes())
    with zipfile.ZipFile(world.archive) as z:
        names = z.namelist()
        assert names == sorted([world.member(c, k) for c, k in MODELS] + ["tesela/LICENSES.txt", "tesela/MODELS.json"])
        assert {i.date_time for i in z.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        assert {i.compress_type for i in z.infolist()} == {zipfile.ZIP_DEFLATED}
        for (case, key), data in world.data.items():
            assert z.read(world.member(case, key)) == data
        listing = json.loads(z.read("tesela/MODELS.json"))
        licences = z.read("tesela/LICENSES.txt").decode("utf-8")
    darcy, trl2d = split.load_source("pdebench-darcy")["licence"], split.load_source("the-well-trl2d")["licence"]
    assert [(e["case_id"], e["key"]) for e in listing] == list(MODELS)
    assert listing[0] == {"case_id": "darcy", "key": "fsq", "method_id": "fsq", "file": "darcy-fsq.pt",
                          "bytes": len(world.data["darcy", "fsq"]), "sha256": _sha(world.data["darcy", "fsq"]),
                          "dataset_id": "pdebench-darcy", "licence_id": darcy["id"], "licence_url": darcy["url"],
                          "engine_version": "0.1.3", "training_abi": 2}
    assert "training_abi" not in listing[1]
    paragraphs = [p for p in licences.split("\n\n") if p.strip()]
    assert len(paragraphs) == 2
    for paragraph, dataset, licence, trained in ((paragraphs[0], "pdebench-darcy", darcy, "darcy/fsq, darcy/vqvae"),
                                                 (paragraphs[1], "the-well-trl2d", trl2d, "trl2d/set-field-p8")):
        assert all(t in paragraph for t in (dataset, licence["attribution"], licence["url"], trained))


def test_two_packs_of_the_same_weights_give_the_same_bytes(world: World) -> None:
    first = models_archive.pack(world.manifests, world.models, world.archive)
    for case, key in MODELS:
        os.utime(world.weights(case, key, world.models), (1_000_000_000, 1_000_000_000))
    second = models_archive.pack(world.manifests, world.models, world.archive.with_name("again.zip"))
    assert first["sha256"] == second["sha256"]
    assert world.archive.read_bytes() == world.archive.with_name("again.zip").read_bytes()


# b. pack refuses
def test_pack_refuses_and_names_every_absent_or_changed_weights_file(world: World) -> None:
    world.weights("darcy", "fsq", world.models).unlink()
    changed = world.weights("trl2d", "set-field-p8", world.models)
    changed.write_bytes(bytes(len(world.data["trl2d", "set-field-p8"])))
    with pytest.raises(models_archive.ArchiveError) as err:
        models_archive.pack(world.manifests, world.models, world.archive)
    message = str(err.value)
    assert "darcy/fsq" in message and "trl2d/set-field-p8" in message and "darcy/vqvae" not in message
    assert not world.archive.parent.exists() or not list(world.archive.parent.iterdir())


def test_pack_leaves_nothing_when_a_file_changes_between_the_check_and_the_write(world: World, monkeypatch) -> None:
    real = models_archive._file_state

    def change_after_check(path: Path):
        state = real(path)
        path.write_bytes(b"x" * state[0])
        return state

    monkeypatch.setattr(models_archive, "_file_state", change_after_check)
    with pytest.raises(models_archive.ArchiveError):
        models_archive.pack(world.manifests, world.models, world.archive)
    assert not list(world.archive.parent.iterdir())


# c. fetch from a local archive
def test_fetch_installs_then_keeps_and_force_rewrites(world: World, tmp_path: Path) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    root = tmp_path / "fetched"
    first = models_archive.fetch(world.archive, world.manifests, root, None)
    assert len(first["installed"]) == 3 and not first["kept"] and not first["absent"] and not first["refused"]
    assert _installed(root) == sorted(world.member(c, k) for c, k in MODELS)
    for (case, key), data in world.data.items():
        assert world.weights(case, key, root).read_bytes() == data
    for case, key in MODELS:
        os.utime(world.weights(case, key, root), (1_000_000_000, 1_000_000_000))
    second = models_archive.fetch(world.archive, world.manifests, root, None)
    assert len(second["kept"]) == 3 and not second["installed"]
    assert world.weights("darcy", "fsq", root).stat().st_mtime == 1_000_000_000
    forced = models_archive.fetch(world.archive, world.manifests, root, None, force=True)
    assert len(forced["installed"]) == 3 and not forced["kept"]
    assert world.weights("darcy", "fsq", root).stat().st_mtime != 1_000_000_000
    assert world.archive.is_file()


def test_fetch_replaces_a_present_file_with_the_wrong_hash(world: World, tmp_path: Path) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    root = tmp_path / "fetched"
    stale = world.weights("darcy", "fsq", root)
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"stale")
    report = models_archive.fetch(world.archive, world.manifests, root, None)
    assert "darcy/fsq" in report["installed"]
    assert stale.read_bytes() == world.data["darcy", "fsq"]


# d. refused, absent and extra members
def test_fetch_refuses_a_changed_member_reports_an_absent_one_and_counts_an_extra_one(world: World, tmp_path: Path, monkeypatch,
                                                                                     capsys) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    data = world.data["darcy", "fsq"]
    wrong = bytes(len(data))
    bad = _rewrite(world.archive, tmp_path / "bad.zip", drop=(world.member("darcy", "vqvae"),),
                   replace={world.member("darcy", "fsq"): wrong}, extra={"tesela/other/thing.pt": b"extra"})
    root = tmp_path / "fetched"
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(root))
    code = pipeline.main(["fetch-models", "--from", str(bad), "--manifests-dir", str(world.manifests)])
    out = capsys.readouterr().out
    assert code == 1
    assert _installed(root) == [world.member("trl2d", "set-field-p8")]
    assert "refused darcy/fsq" in out and _sha(wrong) in out and _sha(data) in out
    assert "absent from the archive darcy/vqvae" in out
    assert "installed trl2d/set-field-p8" in out
    assert "1 members named by no manifest ignored" in out


@pytest.mark.parametrize("size", [10, 5000])
def test_fetch_refuses_a_member_of_another_size(world: World, tmp_path: Path, size: int) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    bad = _rewrite(world.archive, tmp_path / "bad.zip", replace={world.member("darcy", "fsq"): b"y" * size})
    root = tmp_path / "fetched"
    report = models_archive.fetch(bad, world.manifests, root, None)
    (entry,) = report["refused"]
    assert entry["model"] == "darcy/fsq"
    assert str(size) in entry["reason"] and str(len(world.data["darcy", "fsq"])) in entry["reason"]
    assert not world.weights("darcy", "fsq", root).parent.exists() or not list(world.weights("darcy", "fsq", root).parent.iterdir())


@pytest.mark.parametrize("name", ["tesela/../../escape.pt", "/abs/escape.pt", "C" + ":" + "/escape.pt", "tesela\\..\\escape.pt"])
def test_fetch_refuses_a_member_path_that_leaves_the_models_root(world: World, tmp_path: Path, name: str) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    bad = _rewrite(world.archive, tmp_path / "bad.zip", extra={name: b"escape"})
    root = tmp_path / "deep" / "fetched"
    report = models_archive.fetch(bad, world.manifests, root, None)
    assert len(report["unsafe"]) == 1 and report["ignored"] == 0 and len(report["installed"]) == 3
    assert not list(tmp_path.rglob("escape.pt"))


def test_an_interrupted_install_leaves_no_file_under_any_name(world: World, tmp_path: Path, monkeypatch) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)

    def interrupted(src, dst):
        raise KeyboardInterrupt

    root = tmp_path / "fetched"
    monkeypatch.setattr(models_archive.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        models_archive.fetch(world.archive, world.manifests, root, None)
    assert _installed(root) == []


# e. fetch from a URL
class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


class _Truncated(BaseHTTPRequestHandler):
    """Announces more bytes than it sends."""

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", "100000")
        self.end_headers()
        self.wfile.write(b"z" * 100)

    def log_message(self, *args) -> None:
        pass


@pytest.fixture
def serve():
    started: list[ThreadingHTTPServer] = []

    def start(handler, name: str = "models.zip") -> str:
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        started.append(server)
        return urlunsplit(("http", f"127.0.0.1:{server.server_port}", f"/{name}", "", ""))

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


def test_fetch_from_a_url_downloads_installs_and_deletes_the_download(world: World, tmp_path: Path, serve, monkeypatch,
                                                                     capsys) -> None:
    models_archive.pack(world.manifests, world.models, world.archive)
    url = serve(partial(_Quiet, directory=str(world.archive.parent)))
    root = tmp_path / "fetched"
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(root))
    monkeypatch.setenv("CAOS_TEMP_ROOT", str(world.temp))
    assert pipeline.main(["fetch-models", "--from", url, "--manifests-dir", str(world.manifests)]) == 0
    assert _installed(root) == sorted(world.member(c, k) for c, k in MODELS)
    folder = world.temp / "tesela" / "models-archive"
    assert folder.is_dir() and not list(folder.iterdir())
    assert "100%" in capsys.readouterr().err


def test_a_truncated_download_installs_nothing_and_is_deleted(world: World, tmp_path: Path, serve) -> None:
    root = tmp_path / "fetched"
    with pytest.raises(models_archive.ArchiveError):
        models_archive.fetch(serve(_Truncated), world.manifests, root, world.temp)
    assert not root.exists() or _installed(root) == []
    assert not list((world.temp / "tesela" / "models-archive").iterdir())


def test_fetch_from_a_url_without_a_temp_root_exits_2(world: World, tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(tmp_path / "fetched"))
    monkeypatch.delenv("CAOS_TEMP_ROOT", raising=False)
    url = urlunsplit(("http", "127.0.0.1:9", "/models.zip", "", ""))
    assert pipeline.main(["fetch-models", "--from", url, "--manifests-dir", str(world.manifests)]) == 2
    assert "CAOS_TEMP_ROOT" in capsys.readouterr().err


# f. no source while the release URL is unset
def test_fetch_without_a_source_exits_2_while_the_release_url_is_unset(capsys, monkeypatch) -> None:
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    assert models_archive.RELEASE_ARCHIVE_URL is None
    assert pipeline.main(["fetch-models"]) == 2
    err = capsys.readouterr().err
    assert "published with the release" in err and "run.py train" in err


# the command line of pack-models
def test_pack_models_command_prints_the_archive_and_refuses_with_exit_1(world: World, monkeypatch, capsys) -> None:
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(world.models))
    args = ["pack-models", "--output", str(world.archive), "--manifests-dir", str(world.manifests)]
    assert pipeline.main(args) == 0
    out = capsys.readouterr().out
    assert str(world.archive) in out and _sha(world.archive.read_bytes()) in out and "3 models" in out
    world.archive.unlink()
    world.weights("darcy", "fsq", world.models).unlink()
    assert pipeline.main(args) == 1
    assert "darcy/fsq" in capsys.readouterr().err
    assert not world.archive.exists()
    assert pipeline.main(["pack-models"]) == 2
