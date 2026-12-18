"""The ingest stage: the files a split needs, planned against the raw directory of the data root and downloaded from the
dataset's host with their size and SHA-256 checked. A file is written as ``<name>.part`` and renamed only when its size and
hash match the source manifest; a mismatch stops the dataset with the reason and leaves nothing behind. A dataset read
in place (access ``zarr-https``) has nothing to download."""
from __future__ import annotations

import hashlib
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..io.formats import sha256_file

CHUNK = 1 << 20
TIMEOUT_S = 60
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
    """The files of the source manifest the split's selectors name (all of them when ``split`` is None), in manifest order."""
    if split is None:
        return list(source["files"])
    names = {sel["file"] for key in ("train", "val", "test", "evaluate") for sel in split[key]}
    return [f for f in source["files"] if f["name"] in names]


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
        else:
            state = "present"
        out.files.append(FilePlan(f["name"], f["url"], f["bytes"], f["sha256"], path, state))
    return out


def _fetch(f: FilePlan) -> None:
    part = f.path.with_name(f.path.name + ".part")
    f.path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    req = urllib.request.Request(f.url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, open(part, "wb") as out:
            while block := resp.read(CHUNK):
                out.write(block)
                digest.update(block)
                size += len(block)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: the host is unreachable or the transfer failed ({exc})") from exc
    if f.bytes is not None and size != f.bytes:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: got {size} bytes, the manifest says {f.bytes}")
    if f.sha256 is not None and digest.hexdigest() != f.sha256:
        part.unlink(missing_ok=True)
        raise IngestError(f"{f.name}: sha256 is {digest.hexdigest()}, the manifest says {f.sha256}")
    part.replace(f.path)


def run(source: dict, split: dict | None, raw_dir: str | Path, *, download: bool = True, verify: bool = False,
        log=lambda msg: print(msg, file=sys.stderr, flush=True)) -> Plan:
    """Plan, then (when ``download``) fetch every absent or wrong file; return the plan as it stands afterwards."""
    p = plan(source, split, raw_dir, verify=verify)
    if not download:
        return p
    todo = p.absent
    for k, f in enumerate(todo, 1):
        if f.path.exists():
            f.path.unlink()
        log(f"ingest {k}/{len(todo)} {f.name} ({(f.bytes or 0) / 1e6:.1f} MB)")
        _fetch(f)
        f.state = "present"
    return p
