"""Reader of the CFDBench archives (https://huggingface.co/datasets/chen-yingfa/CFDBench): a zip with one folder per case
(``<problem>/caseNNNN/``) holding ``u.npy`` and ``v.npy`` of shape (time, y, x) interpolated to 64 x 64, and ``case.json``.
The groups are the cases in the order the archive lists their ``u.npy`` members; a sample is a case then a time step, so
sample ``i`` is the step ``i - offset(case)`` of the case whose cumulative range holds it. Several cases can be one flow
(``group_flows``). The first axis of a field is y (the lid of a cavity is its last row); the grid carries no coordinates, so the
domain is in index units."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Sequence

import numpy as np
from teselado.domain import Domain


class CFDBenchReader:
    def __init__(self, variable: str = "u") -> None:
        self.variable = variable
        self.member = f"{variable}.npy"
        self._cache: dict[str, list[tuple[str, int, tuple[int, ...]]]] = {}

    def _index(self, path: str | Path) -> list[tuple[str, int, tuple[int, ...]]]:
        """``(member name, time steps, grid shape)`` per case, in archive order; read from the NPY headers only."""
        key = f"{path}|{Path(path).stat().st_mtime_ns}"
        if key not in self._cache:
            out: list[tuple[str, int, tuple[int, ...]]] = []
            with zipfile.ZipFile(path) as zf:
                for name in zf.namelist():
                    if name.endswith("/" + self.member) or name == self.member:
                        with zf.open(name) as fh:
                            version = np.lib.format.read_magic(fh)
                            header = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
                            shape, _, _ = header(fh)
                        if len(shape) != 3:
                            raise ValueError(f"{Path(path).name}: {name} has shape {shape}, expected (time, y, x)")
                        if out and shape[1:] != out[0][2]:
                            raise ValueError(f"{Path(path).name}: {name} has a grid of {', '.join(map(str, shape[1:]))}, "
                                             f"{out[0][0]} has {', '.join(map(str, out[0][2]))}")
                        out.append((name, int(shape[0]), tuple(int(n) for n in shape[1:])))
            if not out:
                raise ValueError(f"{Path(path).name}: no {self.member} member")
            self._cache = {key: out}
        return self._cache[key]

    def group_sizes(self, path: str | Path) -> list[int]:
        return [n for _, n, _ in self._index(path)]

    def group_kinds(self, path: str | Path) -> list[str]:
        """The folder that holds each case: ``bc``, ``geo`` or ``prop``, what the run varies."""
        return [name.split("/")[-3] if name.count("/") >= 2 else "" for name, _, _ in self._index(path)]

    def group_flows(self, path: str | Path) -> list[int]:
        """For each case, the first case of the archive that is the same flow of a lid-driven cavity: the same Reynolds number
        ``density vel_top width / viscosity`` in a container of the same aspect ratio and orientation. The velocity over the lid speed
        then follows one equation, so the fields of such cases are copies up to a scale: exact copies when only density and
        viscosity differ, as in the archive's fluid properties, which vary one apart from the other. A case of the kind ``geo`` is a
        flow of its own: its ``case.json`` declares another lid speed than its fields hold, and no field of another run comes
        within 3 percent of its last one up to a scale."""
        first: dict[tuple, int] = {}
        out: list[int] = []
        with zipfile.ZipFile(path) as zf:
            for g, ((name, _, _), kind) in enumerate(zip(self._index(path), self.group_kinds(path))):
                if kind == "geo":
                    out.append(g)
                    continue
                member = name[: -len(self.member)] + "case.json"
                try:
                    p = json.loads(zf.read(member))
                    flow = (f"{p['density'] * p['vel_top'] * p['width'] / p['viscosity']:.6g}", f"{p['height'] / p['width']:.6g}",
                            bool(p.get("rotated", False)))
                except KeyError as exc:  # zipfile's own error for an absent member, or a parameter that is not there
                    raise ValueError(f"{Path(path).name}: {name}: the parameters of the case cannot be read from case.json ({exc})") from exc
                out.append(first.setdefault(flow, g))
        return out

    def n_samples(self, path: str | Path) -> int:
        return sum(self.group_sizes(path))

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        index = self._index(path)
        starts = np.concatenate([[0], np.cumsum([n for _, n, _ in index])])
        total = int(starts[-1])
        out = np.empty((len(indices), *index[0][2]), dtype=np.float64)
        dtype = None
        loaded: tuple[int, np.ndarray] | None = None
        with zipfile.ZipFile(path) as zf:
            for k, i in enumerate(indices):
                if not 0 <= int(i) < total:
                    raise IndexError(f"{Path(path).name}: sample {i} outside 0..{total - 1}")
                c = int(np.searchsorted(starts, int(i), side="right")) - 1
                if loaded is None or loaded[0] != c:
                    with zf.open(index[c][0]) as fh:
                        loaded = (c, np.load(fh))
                    dtype = loaded[1].dtype
                out[k] = loaded[1][int(i) - int(starts[c])]
        return out.astype(dtype if dtype is not None else np.float64, copy=False)

    def domain(self, path: str | Path) -> Domain:
        shape = self._index(path)[0][2]
        return Domain.grid(shape, (1.0,) * len(shape))
