"""The ingest stage: the files a split needs, planned against the raw directory of the data root and downloaded from the
dataset's host with their size and hash checked. A file is written as ``<name>.part`` and renamed only when its size and
hash match the source manifest; a mismatch stops the dataset with the reason and leaves nothing behind. The hash is the
host's own: a SHA-256 (Hugging Face), or an MD5 (DaRUS, Google Cloud Storage) checked before the SHA-256 is recorded in the
manifest, or, when the host publishes none, the SHA-256 of the first download whose size matches the host's content
length; every later download is checked against the recorded one. A host that refuses or times out is asked once more.
A dataset read in place (access ``zarr-https``) has nothing to download. Archives (zip, tar.gz) are unpacked by ``extract``."""
from __future__ import annotations

import hashlib
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..io import formats
from ..io.formats import sha256_file

CHUNK = 1 << 20
TIMEOUT_S = 60
RETRY_WAIT_S = 5.0
ATTEMPTS = 2
USER_AGENT = "tesela-ingest/1"


class IngestError(RuntimeError):
    """A file could not be fetched or did not match its manifest."""


@dataclass
class FilePlan:
    name: str
    url: str
    bytes: int | None
    sha256: str | None
    path: Path
    state: str  # present, absent, wrong-size, wrong-hash, remote
    md5: str | None = None
    entry: dict | None = field(default=None, repr=False)  # the manifest's own dict: a first-download hash is recorded in it


@dataclass
class Plan:
    files: list[FilePlan] = field(default_factory=list)

    @property
    def absent(self) -> list[FilePlan]:
        return [f for f in self.files if f.state in ("absent", "wrong-size", "wrong-hash")]

    @property
    def complete(self) -> bool:
        return not self.absent

    @property
    def total_bytes(self) -> int:
        return sum(f.bytes or 0 for f in self.files)

    def report(self) -> str:
        lines = [f"{len(self.files)} files, {self.total_bytes / 1e9:.2f} GB, {len(self.absent)} to fetch"]
        lines += [f"  {f.state:11s} {f.name}" for f in self.files if f.state != "present"]
        return "\n".join(lines)


def needed_files(source: dict, split: dict | None) -> list[dict]:
    """The files of the source manifest the split's selectors name (all of them when ``split`` is None), in manifest order,
    with their companions: the files of role ``grid`` or ``metadata`` (coordinates, array descriptions), and, for a selector
    that names a Zarr array's ``.zarray``, every chunk file under the array's folder."""
    if split is None:
        return list(source["files"])
    names = {sel["file"] for key in ("train", "val", "test", "evaluate") for sel in split[key]}
    folders = tuple(n[: -len(".zarray")] for n in names if n.endswith("/.zarray"))
    return [f for f in source["files"]
            if f["name"] in names or f["role"] in ("grid", "metadata") or (folders and f["name"].startswith(folders))]


def plan(source: dict, split: dict | None, raw_dir: str | Path, *, verify: bool = False) -> Plan:
    out = Plan()
    remote = source.get("access") != "https"
    for f in needed_files(source, split):
        path = Path(raw_dir) / f["name"]
        if remote:
            state = "remote"
        elif not path.is_file():
            state = "absent"
        elif f["bytes"] is not None and path.stat().st_size != f["bytes"]:
            state = "wrong-size"
        elif verify and f["sha256"] is not None and sha256_file(path) != f["sha256"]:
            state = "wrong-hash"
        elif verify and f["sha256"] is None and f.get("md5") and _md5_file(path) != f["md5"]:
            state = "wrong-hash"
        else:
            state = "present"
        out.files.append(FilePlan(f["name"], f["url"], f["bytes"], f["sha256"], path, state, f.get("md5"), f))
    return out


def _md5_file(path: Path) -> str:
    h = hashlib.md5()  # noqa: S324 (the host's integrity check, never a security property)
    with open(path, "rb") as fh:
        while block := fh.read(CHUNK):
            h.update(block)
    return h.hexdigest()


def _transfer(f: FilePlan, part: Path) -> tuple[int, str, str]:
    """One transfer into ``part``: bytes, SHA-256 and MD5 of what arrived. Network failures raise IngestError (retried)."""
    sha, md5 = hashlib.sha256(), hashlib.md5()  # noqa: S324
    size = 0
    req = urllib.request.Request(f.url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, open(part, "wb") as out:
            while block := resp.read(CHUNK):
                out.write(block)
                sha.update(block)
                md5.update(block)
                size += len(block)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: the host is unreachable or the transfer failed ({exc})") from exc
    return size, sha.hexdigest(), md5.hexdigest()


def _fetch(f: FilePlan, retry_wait: float = RETRY_WAIT_S) -> None:
    part = f.path.with_name(f.path.name + ".part")
    f.path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            size, sha, md5 = _transfer(f, part)
            break
        except IngestError:
            if attempt == ATTEMPTS:
                raise
            time.sleep(retry_wait)  # a fresh request: a signed URL is issued again by the host's redirect
    if f.bytes is not None and size != f.bytes:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: got {size} bytes, the manifest says {f.bytes}")
    if f.sha256 is not None and sha != f.sha256:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: sha256 is {sha}, the manifest says {f.sha256}")
    if f.md5 is not None and md5 != f.md5:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: md5 is {md5}, the host says {f.md5}")
    part.replace(f.path)
    if f.sha256 is None and f.entry is not None:
        f.entry["sha256"] = sha  # the first verified download fixes the hash every later one is checked against
        f.sha256 = sha


def extract(archive: str | Path, dest: str | Path) -> list[tuple[str, int]]:
    """Unpack a ``.zip`` or ``.tar.gz`` into ``dest``; return ``(name, bytes)`` of every file in archive order. A member whose
    path leaves ``dest`` stops the extraction before anything is written."""
    archive, dest = Path(archive), Path(dest).resolve()
    kind = zipfile.ZipFile if archive.suffix == ".zip" else tarfile.open
    out: list[tuple[str, int]] = []
    with kind(archive) as arc:  # type: ignore[operator]
        members = arc.infolist() if isinstance(arc, zipfile.ZipFile) else [m for m in arc.getmembers()]
        for m in members:
            name = m.filename if isinstance(m, zipfile.ZipInfo) else m.name
            if not (dest / name).resolve().is_relative_to(dest):
                raise IngestError(f"{archive.name}: member {name!r} would escape the destination")
        dest.mkdir(parents=True, exist_ok=True)
        for m in members:
            if isinstance(m, zipfile.ZipInfo):
                if m.is_dir():
                    continue
                arc.extract(m, dest)  # type: ignore[union-attr]
                out.append((m.filename, m.file_size))
            else:
                if not m.isfile():
                    continue
                arc.extract(m, dest, filter="data")  # type: ignore[union-attr]
                out.append((m.name, m.size))
    return out


def write_manifest(path: str | Path, source: dict) -> None:
    """Write a source manifest in the committed form (a first-download hash has been recorded in it)."""
    formats.write_json(path, source)


def run(source: dict, split: dict | None, raw_dir: str | Path, *, download: bool = True, verify: bool = False,
        retry_wait: float = RETRY_WAIT_S, log=lambda msg: print(msg, file=sys.stderr, flush=True)) -> Plan:
    """Plan, then (when ``download``) fetch every absent or wrong file; return the plan as it stands afterwards."""
    p = plan(source, split, raw_dir, verify=verify)
    if not download:
        return p
    todo = p.absent
    for k, f in enumerate(todo, 1):
        if f.path.exists():
            f.path.unlink()
        log(f"ingest {k}/{len(todo)} {f.name} ({(f.bytes or 0) / 1e6:.1f} MB)")
        _fetch(f, retry_wait)
        f.state = "present"
    return p
