"""The ingest stage against the hosts of the nine remaining cases: an MD5 published by the host (DaRUS, Google Cloud
Storage) checked before the SHA-256 is recorded, a refusal retried once, the companions of a Zarr array and of the
coordinate files, and the extraction of the zip and tar.gz archives."""
from __future__ import annotations

import hashlib
import http.server
import io
import json
import tarfile
import threading
import zipfile

import pytest

from pipeline.stages import ingest


def entry(name: str, raw: bytes, base: str = "https://example.invalid", *, sha: bool = False, md5: bool = False,
          role: str = "all") -> dict:
    return {"name": name, "url": f"{base}/{name}", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest() if sha else None,
            "md5": hashlib.md5(raw).hexdigest() if md5 else None, "role": role}


def source(files: list[dict], access: str = "https") -> dict:
    return {"dataset_id": "toy", "access": access, "files": files}


class Flaky(http.server.BaseHTTPRequestHandler):
    """Serves ``files``; the paths in ``refuse_once`` answer 403 on their first request."""
    files: dict[str, bytes] = {}
    refuse_once: set[str] = set()

    def do_GET(self):  # noqa: N802
        name = self.path.lstrip("/")
        if name in self.refuse_once:
            self.refuse_once.discard(name)
            self.send_response(403)
            self.end_headers()
            return
        body = self.files[name]
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # noqa: D401
        pass


@pytest.fixture
def host():
    Flaky.files, Flaky.refuse_once = {}, set()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Flaky)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Flaky, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_md5_is_checked_and_the_sha256_is_recorded_at_the_first_download(tmp_path, host) -> None:
    h, base = host
    raw = b"darcy" * 1000
    h.files["f.h5"] = raw
    doc = source([entry("f.h5", raw, base, md5=True)])
    ingest.run(doc, None, tmp_path, download=True)
    assert doc["files"][0]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert (tmp_path / "f.h5").read_bytes() == raw


def test_a_wrong_md5_stops_the_dataset_and_records_nothing(tmp_path, host) -> None:
    h, base = host
    h.files["f.h5"] = b"b" * 100
    doc = source([entry("f.h5", b"a" * 100, base, md5=True)])
    with pytest.raises(ingest.IngestError, match=r"f\.h5.*md5"):
        ingest.run(doc, None, tmp_path, download=True)
    assert doc["files"][0]["sha256"] is None and not (tmp_path / "f.h5").exists()


def test_a_host_with_no_hash_has_its_first_download_recorded(tmp_path, host) -> None:
    h, base = host
    raw = b"airfoil" * 300
    h.files["Dataset.zip"] = raw
    doc = source([entry("Dataset.zip", raw, base)])
    ingest.run(doc, None, tmp_path, download=True)
    assert doc["files"][0]["sha256"] == hashlib.sha256(raw).hexdigest()
    # a later download is checked against the recorded hash
    (tmp_path / "Dataset.zip").unlink()
    h.files["Dataset.zip"] = b"x" * len(raw)
    with pytest.raises(ingest.IngestError, match="sha256"):
        ingest.run(doc, None, tmp_path, download=True)


def test_a_refusal_is_retried_once_and_a_second_refusal_stops(tmp_path, host) -> None:
    h, base = host
    raw = b"swe" * 100
    h.files["a.bin"] = raw
    h.refuse_once.add("a.bin")
    doc = source([entry("a.bin", raw, base, sha=True)])
    ingest.run(doc, None, tmp_path, download=True, retry_wait=0.0)
    assert (tmp_path / "a.bin").read_bytes() == raw
    (tmp_path / "a.bin").unlink()
    doc2 = source([entry("gone.bin", raw, base, sha=True)])
    with pytest.raises(ingest.IngestError, match=r"gone\.bin"):
        ingest.run(doc2, None, tmp_path, download=True, retry_wait=0.0)


def test_verify_checks_the_md5_of_a_present_file_without_a_sha256(tmp_path) -> None:
    raw = b"m" * 50
    doc = source([entry("m.bin", raw, md5=True)])
    (tmp_path / "m.bin").write_bytes(raw)
    assert ingest.plan(doc, None, tmp_path, verify=True).files[0].state == "present"
    (tmp_path / "m.bin").write_bytes(b"n" * 50)
    assert ingest.plan(doc, None, tmp_path, verify=True).files[0].state == "wrong-hash"


def test_the_coordinates_and_the_array_companions_come_with_the_split(tmp_path) -> None:
    files = [entry("era5/time/0", b"t", role="grid"), entry("era5/t2m/.zarray", b"{}", role="metadata"),
             entry("era5/t2m/0.0.0", b"c1"), entry("era5/t2m/1.0.0", b"c2"), entry("era5/other/.zarray", b"{}", role="metadata"),
             entry("era5/other/0.0.0", b"o")]
    doc = source(files)
    split = {k: [] for k in ("train", "val", "test", "evaluate")} | {"test": [{"file": "era5/t2m/.zarray", "start": 0, "stop": 1, "step": 1}]}
    names = [f["name"] for f in ingest.needed_files(doc, split)]
    assert names == ["era5/time/0", "era5/t2m/.zarray", "era5/t2m/0.0.0", "era5/t2m/1.0.0", "era5/other/.zarray"]


def test_extract_a_zip_and_a_tar_gz_records_sizes_and_refuses_traversal(tmp_path) -> None:
    z = tmp_path / "a.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("d/one.txt", "1" * 10)
        zf.writestr("two.txt", "2" * 20)
    out = ingest.extract(z, tmp_path / "zip-out")
    assert out == [("d/one.txt", 10), ("two.txt", 20)] and (tmp_path / "zip-out" / "d" / "one.txt").read_text() == "1" * 10
    t = tmp_path / "a.tar.gz"
    with tarfile.open(t, "w:gz") as tf:
        info = tarfile.TarInfo("sub/x.f32")
        info.size = 8
        tf.addfile(info, io.BytesIO(b"\x00" * 8))
    assert ingest.extract(t, tmp_path / "tar-out") == [("sub/x.f32", 8)]
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("../escape.txt", "x")
    with pytest.raises(ingest.IngestError, match="escape"):
        ingest.extract(bad, tmp_path / "bad-out")
    assert not (tmp_path / "escape.txt").exists()


def test_record_hashes_rewrites_a_manifest_in_the_committed_form(tmp_path) -> None:
    doc = source([entry("f", b"abc", sha=False)])
    doc["files"][0]["sha256"] = hashlib.sha256(b"abc").hexdigest()
    path = tmp_path / "toy.json"
    ingest.write_manifest(path, doc)
    again = json.loads(path.read_text(encoding="utf-8"))
    assert again == doc and path.read_text(encoding="utf-8").endswith("\n")
