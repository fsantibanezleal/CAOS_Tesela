"""The preprocess stage (boundary field-record): the training statistics of a case and one field record per held-out
field. Statistics are streamed over the train selection in batches (Chan's parallel update of the mean and the sum of
squares), so a split of thousands of fields never sits in memory; a case with no train selection takes the range of its
evaluate fields and says so. A field record is a JSON header plus a raw little-endian float32 array in the data root; a
record whose array fails its size, hash or finiteness check is rejected with the reason and derived again from the raw
file, which is itself reported with the ingest message when it is absent."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..cases.base import Case
from ..io import contract, formats
from ..roots import Tesela
from .split import Sample, file_positions, run_id, sample_ids

BATCH = 64
STATS_SCHEMA = "tesela.stats/v1"


class FieldRecordError(ValueError):
    """A field record is corrupt, or a field cannot become one."""


class RawMissing(FileNotFoundError):
    """A raw file the split needs is not in the data root."""


@dataclass
class Record:
    header: dict
    values: np.ndarray


def _raw_path(tree: Tesela, source: dict, name: str) -> Path:
    path = tree.raw_dir(source["dataset_id"]) / name
    if not path.is_file():
        raise RawMissing(f"{name} is absent from the raw directory of {source['dataset_id']}: run ingest for the case first")
    return path


def _by_file(samples: list[Sample]) -> dict[str, list[Sample]]:
    out: dict[str, list[Sample]] = {}
    for s in samples:
        out.setdefault(s.file, []).append(s)
    return out


def training_statistics(case: Case, source: dict, split: dict, tree: Tesela) -> dict:
    """min, max, mean, std of the train selection (or of the evaluate fields when there is none); written to the stats file."""
    samples = sample_ids(split, source)
    chosen, origin = (samples["train"], "train") if samples["train"] else (samples["evaluate"], "evaluate")
    n = 0
    mean = m2 = 0.0
    lo, hi = math.inf, -math.inf
    for name, group in _by_file(chosen).items():
        path = _raw_path(tree, source, name)
        for start in range(0, len(group), BATCH):
            idx = [s.index for s in group[start:start + BATCH]]
            read = case.reader.read(path, idx)
            for batch in ([read] if isinstance(read, np.ndarray) else read):  # a case with a mesh per sample reads a list
                batch = np.asarray(batch, dtype=np.float64)
                if not np.isfinite(batch).all():
                    raise FieldRecordError(f"non-finite value in {name} (samples {idx[0]} to {idx[-1]}) of the {origin} selection")
                k = batch.size
                b_mean = float(batch.mean())
                b_m2 = float(((batch - b_mean) ** 2).sum())
                delta = b_mean - mean
                total = n + k
                mean += delta * k / total
                m2 += b_m2 + delta * delta * n * k / total
                n = total
                lo, hi = min(lo, float(batch.min())), max(hi, float(batch.max()))
    stats = {
        "schema": STATS_SCHEMA, "case_id": case.id, "range_from": origin, "n_fields": len(chosen), "n_values": n,
        "min": lo, "max": hi, "mean": mean, "std": math.sqrt(m2 / n),
        "split_sha256": hashlib.sha256(json.dumps(split, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    formats.write_json(tree.stats_path(case.id), stats)
    return stats


def ensure_statistics(case: Case, source: dict, split: dict, tree: Tesela) -> dict:
    """The stored statistics when they were computed from this split, else computed again."""
    path = tree.stats_path(case.id)
    sha = hashlib.sha256(json.dumps(split, sort_keys=True).encode("utf-8")).hexdigest()
    if path.is_file():
        stored = formats.read_json(path)
        if stored.get("split_sha256") == sha and stored.get("schema") == STATS_SCHEMA:
            return stored
    return training_statistics(case, source, split, tree)


def value_range(stats: dict) -> float:
    return float(stats["max"]) - float(stats["min"])


def _record_paths(tree: Tesela, case_id: str, sample_id: str) -> tuple[Path, Path]:
    d = tree.fields_dir(case_id)
    return d / f"{sample_id}.json", d / f"{sample_id}.bin"


def _write_record(case: Case, source: dict, tree: Tesela, sample: Sample, values: np.ndarray, domain, run: str) -> dict:
    if not np.isfinite(values).all():
        raise FieldRecordError(f"non-finite value in {sample.file} sample {sample.index} ({sample.sample_id})")
    json_path, bin_path = _record_paths(tree, case.id, sample.sample_id)
    dtype = "float64" if np.asarray(values).dtype == np.float64 else "float32"
    meta = formats.write_raw(bin_path, np.asarray(values).astype("<f8" if dtype == "float64" else "<f4"))
    v = np.asarray(values).astype(np.float64)
    header = {
        "schema": "tesela.field/v1", "case_id": case.id, "sample_id": sample.sample_id, "split": sample.split, "run": run,
        "source": {"dataset_id": source["dataset_id"], "file": sample.file, "index": [sample.index]},
        "domain": {"shape": None, **domain.to_header()},
        "variable": {"name": case.variable, "unit": case.unit}, "dtype": dtype,
        "stats": {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "std": float(v.std())},
        "array": {"path": bin_path.relative_to(tree.root).as_posix(), "format": "raw-le", "bytes": meta["bytes"],
                  "sha256": meta["sha256"]},
    }
    contract.require(header, "field-record", sample.sample_id)
    formats.write_json(json_path, header)
    return header


def _write_group(case: Case, source: dict, tree: Tesela, path: Path, samples: list[Sample]) -> dict[str, dict]:
    """The records of ``samples`` of one raw file, each with the run id the file's reader states for it."""
    fields = case.reader.read(path, [s.index for s in samples])
    sizes = case.reader.group_sizes(path)
    position = file_positions(source)[samples[0].file]
    return {s.sample_id: _write_record(case, source, tree, s, values, case.domain_at(path, s.index),
                                       run_id(position, sizes, s.index))
            for s, values in zip(samples, fields)}


def run(case: Case, source: dict, split: dict, tree: Tesela) -> dict[str, dict]:
    """Derive the record of every evaluate field from the raw files; return the headers by sample id."""
    out: dict[str, dict] = {}
    for name, group in _by_file(sample_ids(split, source)["evaluate"]).items():
        out.update(_write_group(case, source, tree, _raw_path(tree, source, name), group))
    return out


def load_record(tree: Tesela, case_id: str, sample_id: str) -> Record:
    """The record and its array, checked: schema, byte size, SHA-256 and finiteness. FieldRecordError names what failed."""
    json_path, _ = _record_paths(tree, case_id, sample_id)
    if not json_path.is_file():
        raise FieldRecordError(f"{sample_id}: no field record at {json_path.name}")
    header = formats.read_json(json_path)
    errs = contract.validate(header, "field-record")
    if errs:
        raise FieldRecordError(f"{sample_id}: the record departs from its schema: {errs[0]}")
    path = tree.root / header["array"]["path"]
    if not path.is_file():
        raise FieldRecordError(f"{sample_id}: the array file {path.name} is absent")
    if path.stat().st_size != header["array"]["bytes"]:
        raise FieldRecordError(f"{sample_id}: array size {path.stat().st_size} differs from the record's {header['array']['bytes']}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != header["array"]["sha256"]:
        raise FieldRecordError(f"{sample_id}: array sha256 differs from the record's")
    dtype = "<f8" if header["dtype"] == "float64" else "<f4"
    shape = header["domain"]["shape"] or [header["domain"]["n_values"]]
    values = np.frombuffer(raw, dtype=dtype).reshape(shape).astype(np.float64 if header["dtype"] == "float64" else np.float32)
    if not np.isfinite(values).all():
        raise FieldRecordError(f"{sample_id}: the array holds non-finite values")
    return Record(header, values)


def ensure_records(case: Case, source: dict, split: dict, tree: Tesela, log=None) -> dict[str, dict]:
    """The headers of every evaluate field; a record that is absent or rejected is derived again from the raw file."""
    out: dict[str, dict] = {}
    for name, group in _by_file(sample_ids(split, source)["evaluate"]).items():
        redo: list[Sample] = []
        for s in group:
            try:
                out[s.sample_id] = load_record(tree, case.id, s.sample_id).header
            except FieldRecordError as exc:
                if log and _record_paths(tree, case.id, s.sample_id)[0].is_file():
                    log(f"preprocess: {exc}; derived again")
                redo.append(s)
        if redo:
            out.update(_write_group(case, source, tree, _raw_path(tree, source, name), redo))
    return dict(sorted(out.items()))
