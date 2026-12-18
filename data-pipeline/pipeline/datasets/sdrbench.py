"""Reader of SDRBench raw volumes (https://sdrbench.github.io/): one file holds one field as a C-order array of
``shape`` (slowest axis first) in the dtype of its suffix (``.f32`` little-endian float32, ``.d64`` or ``.f64`` float64).
A sample is a block of ``block`` values cut from the volume; blocks are numbered in C order of the block grid, so block
``k`` is ``unravel_index(k, grid)`` times the block shape. The domain is the block as a grid in index units: the files
carry no coordinates."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from teselado.domain import Domain


class SDRBenchReader:
    def __init__(self, shape: tuple[int, ...], block: tuple[int, ...], dtype: str, variable: str) -> None:
        if len(shape) != len(block) or any(s % b for s, b in zip(shape, block)):
            raise ValueError(f"the blocks {block} must tile the volume {shape} exactly")
        self.shape, self.block, self.dtype, self.variable = tuple(shape), tuple(block), np.dtype(dtype), variable
        self.block_grid = tuple(s // b for s, b in zip(shape, block))

    def _volume(self, path: str | Path) -> np.memmap:
        p = Path(path)
        want = int(np.prod(self.shape)) * self.dtype.itemsize
        if p.stat().st_size != want:
            raise ValueError(f"{p.name}: {self.variable} is {p.stat().st_size} bytes, a {self.dtype.name} volume of "
                             f"{'x'.join(map(str, self.shape))} is {want}")
        return np.memmap(p, dtype=self.dtype, mode="r", shape=self.shape)

    def n_samples(self, path: str | Path) -> int:
        self._volume(path)
        return int(np.prod(self.block_grid))

    def group_sizes(self, path: str | Path) -> list[int]:
        return [self.n_samples(path)]  # one volume: its blocks are one group

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        vol = self._volume(path)
        n = int(np.prod(self.block_grid))
        out = np.empty((len(indices), *self.block), dtype=self.dtype)
        for k, i in enumerate(indices):
            if not 0 <= int(i) < n:
                raise IndexError(f"{Path(path).name}: block {i} outside 0..{n - 1}")
            origin = [c * b for c, b in zip(np.unravel_index(int(i), self.block_grid), self.block)]
            out[k] = vol[tuple(slice(o, o + b) for o, b in zip(origin, self.block))]
        return out

    def domain(self, path: str | Path) -> Domain:
        return Domain.grid(self.block, (1.0,) * len(self.block))
