"""Reader of the AirfRANS archive (https://github.com/Extrality/AirfRANS; Bonnet et al., NeurIPS 2022): ``Dataset.zip`` holds
``Dataset/manifest.json`` and one folder per simulation with ``<name>_internal.vtu``, the Reynolds-averaged solution at the nodes
of the internal mesh. The sample axis is the official ``full`` task's train list followed by its test list, in the order the
manifest gives (``full_train`` then ``full_test``). Each simulation has its own mesh: ``read`` returns a list of 1D arrays, one
per sample, in the node order of the file, and ``domain_at`` the triangle mesh of one sample (its quadrilaterals split along
their shorter diagonal), whose nodal weights are the lumped areas. meshio reads a path, so the ``_internal.vtu`` of a simulation
is unpacked on first use into ``<archive>.members/`` next to the archive in the raw directory (the archive stays); the
other members are never unpacked."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Sequence

import meshio
import numpy as np
from teselado.domain import Domain

ROOT = "Dataset"
TASK = "full"


def triangulate(points: np.ndarray, cells: Sequence[Sequence[int]]) -> np.ndarray:
    """Display and quadrature triangles over the value points: triangles as given, quadrilaterals split along their shorter
    diagonal (the first diagonal on a tie)."""
    out: list[list[int]] = []
    for c in cells:
        if len(c) == 3:
            out.append([int(i) for i in c])
        elif len(c) == 4:
            a, b, cc, d = (int(i) for i in c)
            d_ac = float(np.hypot(*(points[a] - points[cc])))
            d_bd = float(np.hypot(*(points[b] - points[d])))
            out += ([[a, b, cc], [a, cc, d]] if d_ac <= d_bd else [[a, b, d], [b, cc, d]])
        else:
            raise ValueError(f"a cell of {len(c)} nodes is neither a triangle nor a quadrilateral")
    return np.asarray(out, dtype=np.int64).reshape(-1, 3)


class AirfRANSReader:
    def __init__(self, field: str = "p") -> None:
        self.field = field
        self._names: dict[str, tuple[list[str], int]] = {}

    def _listing(self, path: str | Path) -> tuple[list[str], int]:
        key = f"{path}|{Path(path).stat().st_mtime_ns}"
        if key not in self._names:
            with zipfile.ZipFile(path) as zf:
                manifest = json.loads(zf.read(f"{ROOT}/manifest.json"))
            train, test = list(manifest[f"{TASK}_train"]), list(manifest[f"{TASK}_test"])
            self._names = {key: (train + test, len(train))}
        return self._names[key]

    def names(self, path: str | Path) -> list[str]:
        return list(self._listing(path)[0])

    def split_sizes(self, path: str | Path) -> tuple[int, int]:
        names, n_train = self._listing(path)
        return n_train, len(names) - n_train

    def n_samples(self, path: str | Path) -> int:
        return len(self._listing(path)[0])

    def group_sizes(self, path: str | Path) -> list[int]:
        return [1] * self.n_samples(path)

    def _mesh(self, path: str | Path, index: int) -> meshio.Mesh:
        names, _ = self._listing(path)
        if not 0 <= int(index) < len(names):
            raise IndexError(f"{Path(path).name}: sample {index} outside 0..{len(names) - 1}")
        name = names[int(index)]
        folder = Path(str(path) + ".members")
        target = folder / f"{name}_internal.vtu"
        if not target.is_file():
            folder.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            with zipfile.ZipFile(path) as zf:
                part.write_bytes(zf.read(f"{ROOT}/{name}/{name}_internal.vtu"))
            part.replace(target)
        return meshio.read(target, file_format="vtu")

    def read(self, path: str | Path, indices: Sequence[int]) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        for i in indices:
            mesh = self._mesh(path, int(i))
            if self.field not in mesh.point_data:
                raise KeyError(f"{self._listing(path)[0][int(i)]}: no point field {self.field!r}; known: {sorted(mesh.point_data)}")
            out.append(np.asarray(mesh.point_data[self.field]))
        return out

    def domain_at(self, path: str | Path, index: int) -> Domain:
        mesh = self._mesh(path, index)
        cells = [c for block in mesh.cells if block.type in ("triangle", "quad") for c in block.data.tolist()]
        points = np.asarray(mesh.points[:, :2], dtype=np.float64)
        return Domain.mesh2d(points, triangulate(points, cells))

    def domain(self, path: str | Path) -> Domain:
        return self.domain_at(path, 0)
