"""Reader of The Well's HDF5 files (https://github.com/PolymathicAI/the_well). A file holds ``t0_fields/<name>`` with
shape (trajectory, time, x, y), the coordinates under ``dimensions`` and the time axis; a sample is one (trajectory,
time) pair, numbered trajectory first: ``index = trajectory * n_time + time``."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import h5py
import numpy as np
from teselado.domain import Domain

UNIFORM_RTOL = 1e-4


def variables(path: str | Path) -> list[str]:
    """The scalar variables of the file (those under ``t0_fields``), sorted."""
    with h5py.File(path, "r") as f:
        return sorted(f["t0_fields"].keys())


def _dataset(f: h5py.File, name: str, path: str | Path):
    group = f["t0_fields"]
    if name not in group:
        raise KeyError(f"{Path(path).name}: no variable {name!r}; known: {sorted(group.keys())}")
    return group[name]


def n_samples(path: str | Path, name: str) -> int:
    with h5py.File(path, "r") as f:
        ds = _dataset(f, name, path)
        return int(ds.shape[0] * ds.shape[1])


def group_sizes(path: str | Path, name: str) -> list[int]:
    """The time steps of each trajectory: the runs of the file, in sample order."""
    with h5py.File(path, "r") as f:
        ds = _dataset(f, name, path)
        return [int(ds.shape[1])] * int(ds.shape[0])


def spatial_shape(path: str | Path, name: str) -> tuple[int, ...]:
    with h5py.File(path, "r") as f:
        return tuple(int(n) for n in _dataset(f, name, path).shape[2:])


def read_fields(path: str | Path, name: str, indices: Sequence[int]) -> np.ndarray:
    """The fields at ``indices`` (float32, shape (len(indices), *spatial)), in the order asked."""
    with h5py.File(path, "r") as f:
        ds = _dataset(f, name, path)
        n_traj, n_time = int(ds.shape[0]), int(ds.shape[1])
        out = np.empty((len(indices), *ds.shape[2:]), dtype=np.float32)
        for k, i in enumerate(indices):
            if not 0 <= int(i) < n_traj * n_time:
                raise IndexError(f"{Path(path).name}: sample {i} outside 0..{n_traj * n_time - 1}")
            out[k] = ds[int(i) // n_time, int(i) % n_time]
        return out


def spacing(path: str | Path) -> tuple[float, ...]:
    """The grid spacing of each spatial axis from the file's coordinates; a non-uniform axis is refused."""
    steps: list[float] = []
    with h5py.File(path, "r") as f:
        for axis in sorted(k for k in f["dimensions"].keys() if k != "time"):
            coord = np.asarray(f["dimensions"][axis], dtype=np.float64)
            d = np.diff(coord)
            if d.size == 0 or not np.allclose(d, d.mean(), rtol=UNIFORM_RTOL, atol=0.0):
                raise ValueError(f"{Path(path).name}: axis {axis} is not uniform (steps {d.min()} to {d.max()})")
            steps.append(float(d.mean()))
    return tuple(steps)


class TheWellReader:
    """The surface the stages use: the fields of one variable of a file and the domain they live on."""

    def __init__(self, variable: str) -> None:
        self.variable = variable

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        return read_fields(path, self.variable, indices)

    def domain(self, path: str | Path) -> Domain:
        return Domain.grid(spatial_shape(path, self.variable), spacing(path))

    def n_samples(self, path: str | Path) -> int:
        return n_samples(path, self.variable)

    def group_sizes(self, path: str | Path) -> list[int]:
        return group_sizes(path, self.variable)
