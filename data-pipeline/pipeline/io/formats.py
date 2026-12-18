"""Standard-format readers and writers: deterministic JSON out (sorted keys, two-space indent, LF, a trailing newline,
never NaN or infinity), JSON lines for the result records, and raw little-endian arrays that are memory-mapped back."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np


def write_json(path: str | Path, obj: Any) -> int:
    """Write a JSON document; return its byte size (the manifests record it)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    data = text.encode("utf-8")
    p.write_bytes(data)
    return len(data)


def write_compact_json(path: str | Path, obj: Any) -> int:
    """Compact JSON, no trailing newline: the form of the readiness document, which a guard compares byte for byte."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    p.write_bytes(data)
    return len(data)


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def append_jsonl(path: str | Path, record: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, ensure_ascii=False, allow_nan=False)
    with open(p, "ab") as f:
        f.write(line.encode("utf-8") + b"\n")


def read_jsonl(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def write_raw(path: str | Path, array: np.ndarray) -> dict:
    """Write ``array`` little endian in C order; return ``{"bytes", "sha256"}``."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    a = np.ascontiguousarray(array)
    data = a.astype(a.dtype.newbyteorder("<"), copy=False).tobytes()
    p.write_bytes(data)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_raw(path: str | Path, dtype: str, shape: tuple[int, ...]) -> np.memmap:
    """Memory-map a raw array; refuse a file whose size is not the shape's."""
    dt = np.dtype(dtype).newbyteorder("<")
    want = int(np.prod(shape)) * dt.itemsize
    got = Path(path).stat().st_size
    if got != want:
        raise ValueError(f"{path}: size {got} bytes, expected {want} for {dtype} {tuple(shape)}")
    return np.memmap(path, dtype=dt, mode="r", shape=tuple(shape))
