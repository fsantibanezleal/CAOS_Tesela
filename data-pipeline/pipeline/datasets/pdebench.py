"""Reader of PDEBench HDF5 files (https://github.com/pdebench/PDEBench; DaRUS doi:10.18419/darus-2986). Two layouts:

* ``flat`` (2D Darcy flow): ``tensor`` (draw, 1, x, y) holds the solution of each independent draw, ``x-coordinate`` and
  ``y-coordinate`` the grid; a sample is a draw.
* ``trajectories`` (2D shallow water, 2D diffusion-reaction): a group per trajectory with ``data`` (time, x, y, channel) and
  ``grid/x``, ``grid/y``; a sample is one (trajectory, time) pair numbered trajectory first, ``index = trajectory * n_time +
  time``, trajectories in the order of the group names.

A field is returned in the stored axis order (x, y), which is the domain's. ``channel`` picks one scalar of a multi-channel
``data`` (the activator of diffusion-reaction is channel 0).

Groups that start from the same stored field are one flow (``group_flows``): the simulations of a file differ in their initial
state only, and the shallow-water file draws the radius of its dam at random and rounds it to the grid, so that its 1,000
trajectories are 81 different runs."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Sequence

import h5py
import numpy as np
from teselado.domain import Domain

UNIFORM_RTOL = 1e-4


def _step(coord: np.ndarray, label: str, path: str | Path) -> float:
    d = np.diff(np.asarray(coord, dtype=np.float64))
    if d.size == 0 or not np.allclose(d, d.mean(), rtol=UNIFORM_RTOL, atol=0.0):
        raise ValueError(f"{Path(path).name}: {label} is not uniform (steps {d.min()} to {d.max()})")
    return float(d.mean())


class PDEBenchReader:
    def __init__(self, layout: str, dataset: str, channel: int = 0) -> None:
        if layout not in ("flat", "trajectories"):
            raise ValueError(f"layout must be 'flat' or 'trajectories', got {layout!r}")
        self.layout, self.dataset, self.channel = layout, dataset, channel
        self._keys: dict[str, list[str]] = {}

    def _groups(self, f: h5py.File, path: str | Path) -> list[str]:
        key = str(path)
        if key not in self._keys:
            self._keys[key] = sorted(f.keys())
        return self._keys[key]

    def _shape(self, path: str | Path) -> tuple[int, int, int]:
        """(trajectories or draws, samples per group, number of samples) of the file."""
        with h5py.File(path, "r") as f:
            if self.layout == "flat":
                if self.dataset not in f:
                    raise KeyError(f"{Path(path).name}: no dataset {self.dataset!r}; known: {sorted(f.keys())}")
                n = int(f[self.dataset].shape[0])
                return n, 1, n
            groups = self._groups(f, path)
            first = f[groups[0]]
            if self.dataset not in first:
                raise KeyError(f"{Path(path).name}: no dataset {self.dataset!r} in group {groups[0]}; known: {sorted(first.keys())}")
            n_time = int(first[self.dataset].shape[0])
            return len(groups), n_time, len(groups) * n_time

    def n_samples(self, path: str | Path) -> int:
        return self._shape(path)[2]

    def group_sizes(self, path: str | Path) -> list[int]:
        n_groups, per_group, _ = self._shape(path)
        return [per_group] * n_groups

    def group_kinds(self, path: str | Path) -> list[str]:
        """The kind of every group: a file holds one."""
        return ["draw" if self.layout == "flat" else "trajectory"] * self._shape(path)[0]

    def group_flows(self, path: str | Path) -> list[int]:
        """The flow of every group: the number of the first group that starts from the same field, every channel compared bit by
        bit. The equation, its constants and the solver are those of the file, so the same start is the same run."""
        first: dict[bytes, int] = {}
        flows = []
        with h5py.File(path, "r") as f:
            starts = f[self.dataset] if self.layout == "flat" else (f[g][self.dataset][0] for g in self._groups(f, path))
            for g, a in enumerate(starts):
                flows.append(first.setdefault(hashlib.sha256(np.ascontiguousarray(a).tobytes()).digest(), g))
        return flows

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        n_groups, per_group, total = self._shape(path)
        with h5py.File(path, "r") as f:
            groups = self._groups(f, path) if self.layout == "trajectories" else []
            probe = f[self.dataset] if self.layout == "flat" else f[groups[0]][self.dataset]
            shape = probe.shape[1:] if self.layout == "flat" else probe.shape[1:]
            spatial = shape[1:] if (self.layout == "flat" and len(shape) == 3) else (shape[:2] if self.layout == "trajectories" else shape)
            out = np.empty((len(indices), *spatial), dtype=probe.dtype)
            for k, i in enumerate(indices):
                i = int(i)
                if not 0 <= i < total:
                    raise IndexError(f"{Path(path).name}: sample {i} outside 0..{total - 1}")
                if self.layout == "flat":
                    a = f[self.dataset][i]
                    out[k] = a[self.channel] if a.ndim == 3 else a
                else:
                    a = f[groups[i // per_group]][self.dataset][i % per_group]
                    out[k] = a[..., self.channel] if a.ndim == 3 else a
        return out

    def domain(self, path: str | Path) -> Domain:
        with h5py.File(path, "r") as f:
            if self.layout == "flat":
                coords = (f["x-coordinate"][:], f["y-coordinate"][:])
            else:
                g = f[self._groups(f, path)[0]]
                coords = (g["grid/x"][:], g["grid/y"][:])
        steps = tuple(_step(c, label, path) for c, label in zip(coords, ("x-coordinate", "y-coordinate")))
        return Domain.grid(tuple(len(c) for c in coords), steps)
