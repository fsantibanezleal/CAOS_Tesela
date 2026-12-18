"""Reader of the WeatherBench 2 ERA5 Zarr v2 store (https://weatherbench2.readthedocs.io/): the 64 x 32 equiangular grid
without poles, one array per variable, blosc-compressed chunks along time. The array is stored (time, longitude, latitude);
the reader returns (time, latitude, longitude), the order of the latitude-longitude domain, using the dimension names the
store declares. The sample axis is time (6-hourly). The path names the array's ``.zarray`` file; its chunks, the coordinate
arrays ``latitude`` and ``longitude`` and the ``time`` array sit in the folders next to it, as ingest downloads them."""
from __future__ import annotations

import importlib.metadata
import json
from functools import lru_cache
from pathlib import Path
from typing import Sequence

import numpy as np
from teselado.domain import Domain

DIMS = ("time", "latitude", "longitude")
UNIFORM_RTOL = 1e-4


@lru_cache(maxsize=1)
def blosc_codec():
    """The numcodecs Blosc class. ``import numcodecs`` reads the installed zfpy version and parses every dot-separated part as an
    integer, which stops on a release such as ``1.0.1.post0``; the version is shown to it without the ``.post`` suffix for the
    length of the import (no package is changed)."""
    real = importlib.metadata.version

    def shown(name: str) -> str:
        v = real(name)
        return v.split(".post")[0] if name == "zfpy" else v

    importlib.metadata.version = shown  # type: ignore[assignment]
    try:
        from numcodecs import Blosc
    finally:
        importlib.metadata.version = real  # type: ignore[assignment]
    return Blosc


def _meta(array_dir: Path) -> tuple[dict, list[str]]:
    zarray = json.loads((array_dir / ".zarray").read_text(encoding="utf-8"))
    attrs_path = array_dir / ".zattrs"
    dims = json.loads(attrs_path.read_text(encoding="utf-8")).get("_ARRAY_DIMENSIONS") if attrs_path.is_file() else None
    return zarray, list(dims) if dims else []


def _decode(array_dir: Path, zarray: dict, key: str) -> np.ndarray:
    chunk = array_dir / key
    if not chunk.is_file():
        raise FileNotFoundError(f"{array_dir.name}: chunk {key} is absent ({chunk}); run ingest for the case")
    raw = chunk.read_bytes()
    comp = zarray["compressor"]
    if comp is not None:
        if comp.get("id") != "blosc":
            raise ValueError(f"{array_dir.name}: compressor {comp.get('id')!r} is not supported (blosc only)")
        raw = blosc_codec().from_config({k: v for k, v in comp.items() if k != "id"}).decode(raw)
    return np.frombuffer(raw, dtype=np.dtype(zarray["dtype"])).reshape(zarray["chunks"])


def read_array(array_dir: Path) -> np.ndarray:
    """A whole (small) array: the coordinates and the time axis."""
    zarray, _ = _meta(array_dir)
    chunks, shape = zarray["chunks"], zarray["shape"]
    out = np.empty(shape, dtype=np.dtype(zarray["dtype"]))
    for k in range(-(-shape[0] // chunks[0])):
        block = _decode(array_dir, zarray, ".".join([str(k)] + ["0"] * (len(shape) - 1)))
        out[k * chunks[0]:(k + 1) * chunks[0]] = block[: min(chunks[0], shape[0] - k * chunks[0])]
    return out


class WeatherBench2Reader:
    def __init__(self, variable: str = "2m_temperature") -> None:
        self.variable = variable
        self._chunk: tuple[str, int, np.ndarray] | None = None

    def _array(self, path: str | Path) -> tuple[Path, dict, tuple[int, ...]]:
        """The array's folder, its metadata and the axes that turn the stored order into (time, latitude, longitude)."""
        folder = Path(path).parent
        zarray, dims = _meta(folder)
        if sorted(dims) != sorted(DIMS):
            raise ValueError(f"{folder.name}: dimensions {dims}, expected a permutation of {list(DIMS)}")
        return folder, zarray, tuple(dims.index(d) for d in DIMS)

    def n_samples(self, path: str | Path) -> int:
        _, zarray, _ = self._array(path)
        return int(zarray["shape"][0])

    def group_sizes(self, path: str | Path) -> list[int]:
        return [1] * self.n_samples(path)

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        folder, zarray, axes = self._array(path)
        n = int(zarray["shape"][0])
        step = int(zarray["chunks"][0])
        out = np.empty((len(indices), *(zarray["shape"][a] for a in axes[1:])), dtype=np.dtype(zarray["dtype"]))
        for k, i in enumerate(indices):
            i = int(i)
            if not 0 <= i < n:
                raise IndexError(f"{Path(path).parent.name}: time step {i} outside 0..{n - 1}")
            c = i // step
            if self._chunk is None or self._chunk[:2] != (str(folder), c):
                self._chunk = (str(folder), c, _decode(folder, zarray, ".".join([str(c)] + ["0"] * (len(zarray["shape"]) - 1))))
            sample = self._chunk[2][i - c * step]
            out[k] = np.transpose(sample, [a - 1 for a in axes[1:]])
        return out

    def coordinates(self, path: str | Path) -> tuple[np.ndarray, np.ndarray]:
        root = Path(path).parent.parent
        return read_array(root / "latitude").astype(np.float64), read_array(root / "longitude").astype(np.float64)

    def domain(self, path: str | Path) -> Domain:
        lat, lon = self.coordinates(path)
        for name, c in (("latitude", lat), ("longitude", lon)):
            d = np.diff(c)
            if d.size == 0 or not np.allclose(d, d.mean(), rtol=UNIFORM_RTOL, atol=0.0):
                raise ValueError(f"{Path(path).parent.name}: {name} is not uniform (steps {d.min()} to {d.max()})")
        return Domain.latlon(lat, lon)

    def times(self, path: str | Path) -> np.ndarray:
        """The time axis as datetime64[m] (hours since the epoch the store declares)."""
        root = Path(path).parent.parent
        _, attrs = _meta(root / "time")[0], json.loads((root / "time" / ".zattrs").read_text(encoding="utf-8"))
        units = attrs["units"]
        if not units.startswith("hours since "):
            raise ValueError(f"time units {units!r} are not hours since an epoch")
        epoch = np.datetime64(units[len("hours since "):].strip(), "m")
        return epoch + read_array(root / "time").astype("timedelta64[h]").astype("timedelta64[m]")

    def index_range(self, path: str | Path, start: str, stop: str) -> tuple[int, int]:
        """The sample range of the time steps from ``start`` (inclusive) to ``stop`` (exclusive), dates as ISO strings."""
        t = self.times(path)
        return int(np.searchsorted(t, np.datetime64(start, "m"), side="left")), int(np.searchsorted(t, np.datetime64(stop, "m"), side="left"))
