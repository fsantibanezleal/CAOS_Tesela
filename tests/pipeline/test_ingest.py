"""The ingest stage: the plan of a split's files, the download with its size and SHA-256 checks, the verification of
present files and the reports of absent ones."""
from __future__ import annotations

import copy
import functools
import hashlib
import http.server
import json
import threading
from pathlib import Path

import pytest

from pipeline.stages import ingest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = json.loads((ROOT / "data" / "sources" / "the-well-trl2d.json").read_text(encoding="utf-8"))
SPLIT = json.loads((ROOT / "data" / "splits" / "trl2d.json").read_text(encoding="utf-8"))


def manifest_for(url_base: str, payloads: dict[str, bytes]) -> dict:
    doc = copy.deepcopy(SOURCE)
    doc["files"] = [
        {"name": name, "url": f"{url_base}/{name}", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
         "md5": None, "role": "test"}
        for name, raw in payloads.items()
    ]
    return doc


@pytest.fixture
def host(tmp_path):
    """A local HTTP host serving ``tmp_path/www`` for the length of one test (a thread of this process)."""
    www = tmp_path / "www"
    www.mkdir()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(www))
    handler.log_message = lambda *a, **k: None  # type: ignore[attr-defined]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield www, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_the_files_a_split_needs_are_the_files_its_selectors_name() -> None:
    needed = ingest.needed_files(SOURCE, SPLIT)
    assert len(needed) == 27 and [f["name"] for f in needed] == [f["name"] for f in SOURCE["files"]]
    only_test = {**SPLIT, "train": [], "val": [], "counts": {**SPLIT["counts"], "train": 0, "val": 0}}
    assert {f["role"] for f in ingest.needed_files(SOURCE, only_test)} == {"test"}
    assert len(ingest.needed_files(SOURCE, only_test)) == 9


def test_ingest_plans_any_valid_manifest(tmp_path) -> None:
    payloads = {"a/one.bin": b"x" * 10, "a/two.bin": b"y" * 20}
    doc = manifest_for("https://example.invalid", payloads)
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "one.bin").write_bytes(payloads["a/one.bin"])
    plan = ingest.plan(doc, None, tmp_path)
    assert [(f.name, f.state) for f in plan.files] == [("a/one.bin", "present"), ("a/two.bin", "absent")]
    assert [f.name for f in plan.absent] == ["a/two.bin"] and not plan.complete
    (tmp_path / "a" / "two.bin").write_bytes(b"short")
    plan = ingest.plan(doc, None, tmp_path)
    assert [f.state for f in plan.files] == ["present", "wrong-size"]
    assert "wrong-size" in plan.report() and "a/two.bin" in plan.report()


def test_the_committed_manifest_is_planned_against_an_empty_root(tmp_path) -> None:
    plan = ingest.plan(SOURCE, SPLIT, tmp_path)
    assert len(plan.absent) == 27 and plan.total_bytes == sum(f["bytes"] for f in SOURCE["files"])


def test_a_download_is_streamed_checked_and_renamed(tmp_path, host) -> None:
    www, base = host
    payloads = {"d/f.bin": bytes(range(256)) * 400}
    (www / "d").mkdir()
    (www / "d" / "f.bin").write_bytes(payloads["d/f.bin"])
    doc = manifest_for(base, payloads)
    raw = tmp_path / "raw"
    plan = ingest.run(doc, None, raw, download=True)
    assert plan.complete and (raw / "d" / "f.bin").read_bytes() == payloads["d/f.bin"]
    assert not list(raw.rglob("*.part"))


def test_a_hash_mismatch_stops_the_dataset_and_leaves_no_file(tmp_path, host) -> None:
    www, base = host
    good = b"a" * 1000
    (www / "f.bin").write_bytes(b"b" * 1000)  # the host serves other bytes of the same size
    doc = manifest_for(base, {"f.bin": good})
    with pytest.raises(ingest.IngestError, match=r"f\.bin.*sha256"):
        ingest.run(doc, None, tmp_path / "raw", download=True)
    assert not (tmp_path / "raw" / "f.bin").exists() and not list((tmp_path / "raw").rglob("*.part"))


def test_a_size_mismatch_is_refused(tmp_path, host) -> None:
    www, base = host
    (www / "f.bin").write_bytes(b"c" * 999)
    doc = manifest_for(base, {"f.bin": b"c" * 1000})
    with pytest.raises(ingest.IngestError, match=r"f\.bin.*bytes"):
        ingest.run(doc, None, tmp_path / "raw", download=True)


def test_an_unreachable_host_stops_with_the_reason(tmp_path) -> None:
    doc = manifest_for("http://127.0.0.1:9", {"f.bin": b"c" * 10})
    with pytest.raises(ingest.IngestError, match=r"f\.bin.*(unreachable|refused|failed)"):
        ingest.run(doc, None, tmp_path / "raw", download=True)


def test_plan_only_reports_without_downloading(tmp_path, host) -> None:
    www, base = host
    (www / "f.bin").write_bytes(b"z" * 5)
    doc = manifest_for(base, {"f.bin": b"z" * 5})
    plan = ingest.run(doc, None, tmp_path / "raw", download=False)
    assert [f.state for f in plan.files] == ["absent"] and not (tmp_path / "raw" / "f.bin").exists()


def test_verify_rehashes_the_present_files(tmp_path) -> None:
    payloads = {"v.bin": b"q" * 64}
    doc = manifest_for("https://example.invalid", payloads)
    (tmp_path / "v.bin").write_bytes(payloads["v.bin"])
    assert ingest.plan(doc, None, tmp_path, verify=True).files[0].state == "present"
    (tmp_path / "v.bin").write_bytes(b"r" * 64)
    assert ingest.plan(doc, None, tmp_path, verify=True).files[0].state == "wrong-hash"
    assert ingest.plan(doc, None, tmp_path, verify=False).files[0].state == "present"  # size only


def test_a_zarr_store_is_not_downloaded() -> None:
    doc = copy.deepcopy(SOURCE)
    doc["access"] = "zarr-https"
    doc["files"] = [{"name": "t2m", "url": "https://example.invalid/t2m", "bytes": None, "sha256": None, "md5": None,
                     "role": "all"}]
    plan = ingest.plan(doc, None, Path("."))
    assert plan.files[0].state == "remote"  # read in place: nothing to download or hash
