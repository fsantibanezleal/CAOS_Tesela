"""The archive of the trained weights. ``pack`` writes one zip of every weights file the committed checkpoint manifests name,
with a listing (``tesela/MODELS.json``) and the licences of the datasets the models were trained on (``tesela/LICENSES.txt``);
the same weights give the same bytes with the same Python and zlib. ``fetch`` reads such an archive, from a file or a URL,
and installs each weights file into the models root only after its size and SHA-256 match its committed manifest: it is
written under a temporary name in the destination folder and renamed. No member path is taken from the archive; every
destination comes from a validated manifest."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import urllib.request
import uuid
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import registry
from .io import contract
from .stages import split

# the download fetch-models reads when no source is named; None until a release publishes the archive
RELEASE_ARCHIVE_URL: str | None = None

PREFIX = "tesela"
LISTING = f"{PREFIX}/MODELS.json"
LICENSES = f"{PREFIX}/LICENSES.txt"
_EPOCH = (1980, 1, 1, 0, 0, 0)
_CHUNK = 1 << 20
_TIMEOUT_S = 60


class ArchiveError(RuntimeError):
    """The archive cannot be written or read; the message names every cause."""


@dataclass(frozen=True)
class Model:
    """One committed manifest: the case and key of a model and its document."""

    case: str
    key: str
    doc: dict

    @property
    def name(self) -> str:
        return f"{self.case}/{self.key}"

    @property
    def member(self) -> str:
        return f"{PREFIX}/{self.case}/{self.key}/{self.doc['weights']['file']}"


def is_url(source: str | Path) -> bool:
    return urlsplit(str(source)).scheme in ("http", "https")


def _models(manifests_dir: str | Path) -> list[Model]:
    """Every manifest ``<manifests_dir>/<case>/<key>.json``, validated, in the order of case and key."""
    out: list[Model] = []
    bad: list[str] = []
    for path in Path(manifests_dir).glob("*/*.json"):
        case, key = path.parent.name, path.stem
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            contract.require(doc, "checkpoint-manifest", f"{case}/{key}")
        except (OSError, ValueError) as exc:
            bad.append(f"{case}/{key}: {exc}")
            continue
        if doc["case_id"] != case or doc.get("key", key) != key:
            bad.append(f"{case}/{key}: the manifest is for case {doc['case_id']} and key {doc.get('key')}")
            continue
        out.append(Model(case, key, doc))
    if bad:
        raise ArchiveError("invalid checkpoint manifests, listed below\n  " + "\n  ".join(sorted(bad)))
    if not out:
        raise ArchiveError(f"no checkpoint manifest under {manifests_dir}")
    return sorted(out, key=lambda m: (m.case, m.key))


def _file_state(path: Path) -> tuple[int, str]:
    """The size and SHA-256 of a file."""
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _difference(size: int, sha: str, weights: dict) -> str | None:
    """How a file of ``size`` and ``sha`` departs from the manifest's weights entry, with both values; None when it does not."""
    if size != weights["bytes"]:
        return f"size {size} differs from the manifest's {weights['bytes']}"
    if sha != weights["sha256"]:
        return f"sha256 {sha} differs from the manifest's {weights['sha256']}"
    return None


def _part(path: Path) -> Path:
    """A temporary name beside ``path``."""
    return path.with_name(f".{path.name}.{uuid.uuid4().hex}.part")


# ---- pack ------------------------------------------------------------------------------------------------------------------------


def _licence_documents(models: list[Model]) -> tuple[list[dict], str]:
    """The listing of the models and the licence text of their datasets."""
    sources: dict[str, dict] = {}
    trained: dict[str, list[str]] = {}
    listing: list[dict] = []
    for m in models:
        try:
            dataset = registry.get_case(m.case).dataset_id
            if dataset not in sources:
                sources[dataset] = split.load_source(dataset)
        except (KeyError, OSError, ValueError) as exc:
            raise ArchiveError(f"{m.name}: the dataset and its licence cannot be read: {exc}") from exc
        licence, weights, engine = sources[dataset]["licence"], m.doc["weights"], m.doc["engine"]
        trained.setdefault(dataset, []).append(m.name)
        entry = {"case_id": m.case, "key": m.key, "method_id": m.doc["method_id"], "file": weights["file"],
                 "bytes": weights["bytes"], "sha256": weights["sha256"], "dataset_id": dataset, "licence_id": licence["id"],
                 "licence_url": licence["url"], "engine_version": engine["version"]}
        if "training_abi" in engine:
            entry["training_abi"] = engine["training_abi"]
        listing.append(entry)
    paragraphs = [f"{d}: {sources[d]['licence']['id']}, {sources[d]['licence']['url']}\n"
                  f"{sources[d]['licence']['attribution']}\n"
                  f"Models trained on this dataset: {', '.join(trained[d])}.\n" for d in sorted(trained)]
    return listing, "\n".join(paragraphs)


def _add(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=_EPOCH)
    info.create_system = 3  # the same header bytes on every operating system
    info.external_attr = 0o644 << 16
    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def pack(manifests_dir: str | Path, models_root: str | Path, output: str | Path) -> dict:
    """Write the archive of every weights file the manifests name. Every file is checked before anything is written, and the
    bytes written are checked again; a missing or different file raises ArchiveError and leaves no archive. Returns
    ``{"path", "bytes", "sha256", "models"}``."""
    models = _models(manifests_dir)
    root, output = Path(models_root), Path(output)
    files = {m.member: root / m.member for m in models}
    bad: list[str] = []
    for m in models:
        path = files[m.member]
        if not path.is_file():
            bad.append(f"{m.name}: {path.name} is absent from the models root")
        elif problem := _difference(*_file_state(path), m.doc["weights"]):
            bad.append(f"{m.name}: {problem}")
    if bad:
        raise ArchiveError("nothing packed, weights files are absent or differ from their manifests (listed below)\n  " + "\n  ".join(bad))
    listing, licences = _licence_documents(models)
    by_member = {m.member: m for m in models}
    documents = {LISTING: (json.dumps(listing, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"),
                 LICENSES: licences.encode("utf-8")}
    output.parent.mkdir(parents=True, exist_ok=True)
    part = _part(output)
    try:
        with zipfile.ZipFile(part, "x") as archive:
            for name in sorted([*by_member, *documents]):
                if name in documents:
                    _add(archive, name, documents[name])
                    continue
                data = files[name].read_bytes()
                if problem := _difference(len(data), hashlib.sha256(data).hexdigest(), by_member[name].doc["weights"]):
                    raise ArchiveError(f"nothing packed, {by_member[name].name} changed while it was read: {problem}")
                _add(archive, name, data)
        size, sha = _file_state(part)
        os.replace(part, output)
    finally:
        part.unlink(missing_ok=True)
    return {"path": output, "bytes": size, "sha256": sha, "models": len(models)}


# ---- fetch -----------------------------------------------------------------------------------------------------------------------


def _download(url: str, temp_root: str | Path, log: Callable[[str], None]) -> Path:
    """Download ``url`` into ``<temp_root>/tesela/models-archive/``; a failed or short download is deleted."""
    folder = Path(temp_root) / PREFIX / "models-archive"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{uuid.uuid4().hex}.zip"
    received, shown, complete = 0, 0, False
    try:
        with urllib.request.urlopen(url, timeout=_TIMEOUT_S) as response, target.open("xb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            while chunk := response.read(min(_CHUNK, total // 10 or _CHUNK)):
                out.write(chunk)
                received += len(chunk)
                if total and (percent := received * 100 // total // 10 * 10) > shown:
                    shown = percent
                    log(f"fetch-models: downloaded {percent}% of {total} bytes")
        if total and received != total:
            raise ArchiveError(f"the download stopped after {received} of {total} bytes")
        complete = True
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise ArchiveError(f"the download failed: {exc}") from exc
    finally:
        if not complete:
            target.unlink(missing_ok=True)
    return target


def _unsafe(name: str) -> bool:
    """A member name that would leave the folder it is unpacked into."""
    parts = name.replace("\\", "/").split("/")
    return parts[0] == "" or ".." in parts or ":" in name


def _install(archive: zipfile.ZipFile, info: zipfile.ZipInfo, weights: dict, target: Path) -> str | None:
    """Write the member to a temporary name beside ``target`` and rename it once its size and SHA-256 match the manifest; else
    the reason it is refused. Nothing is left behind, whatever stops it."""
    if info.file_size != weights["bytes"]:
        return f"size {info.file_size} differs from the manifest's {weights['bytes']}"
    target.parent.mkdir(parents=True, exist_ok=True)
    part = _part(target)
    try:
        digest, size = hashlib.sha256(), 0
        try:
            with archive.open(info) as member, part.open("xb") as out:
                while size <= weights["bytes"] and (chunk := member.read(_CHUNK)):
                    out.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as exc:
            return f"the member cannot be read: {exc}"
        if problem := _difference(size, digest.hexdigest(), weights):
            return problem
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)
    return None


def fetch(source: str | Path, manifests_dir: str | Path, models_root: str | Path, temp_root: str | Path | None,
          force: bool = False, log: Callable[[str], None] = lambda _: None) -> dict:
    """Install the weights of every manifest from the archive ``source`` (a path, or a URL downloaded into ``temp_root`` and
    deleted afterwards). A file already present with the manifest's hash is kept unless ``force``. Returns ``{"installed",
    "kept", "absent", "refused", "unsafe", "ignored"}``: lists of model names (``refused``: ``{"model", "reason"}``), the
    member names that would leave the models root, and the count of other members no manifest names."""
    models = _models(manifests_dir)
    downloaded: Path | None = None
    if is_url(source):
        if temp_root is None:
            raise ArchiveError("a download needs a temp root")
        downloaded = _download(str(source), temp_root, log)
    report: dict = {"installed": [], "kept": [], "absent": [], "refused": [], "unsafe": [], "ignored": 0}
    try:
        try:
            archive = zipfile.ZipFile(downloaded or source)
        except (OSError, zipfile.BadZipFile) as exc:
            raise ArchiveError(f"the archive cannot be read: {exc}") from exc
        with archive:
            named = {m.member for m in models} | {LISTING, LICENSES}
            for name in archive.namelist():
                if _unsafe(name):
                    report["unsafe"].append(name)
                elif name not in named:
                    report["ignored"] += 1
            for m in models:
                target = Path(models_root) / m.member
                weights = m.doc["weights"]
                if not force and target.is_file() and _difference(*_file_state(target), weights) is None:
                    report["kept"].append(m.name)
                    continue
                try:
                    info = archive.getinfo(m.member)
                except KeyError:
                    report["absent"].append(m.name)
                    continue
                if reason := _install(archive, info, weights, target):
                    report["refused"].append({"model": m.name, "reason": reason})
                else:
                    report["installed"].append(m.name)
    finally:
        if downloaded is not None:
            downloaded.unlink(missing_ok=True)
    return report
