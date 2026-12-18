"""A small file in the layout of a The Well HDF5 file, for the tests of the reader and the stages: ``t0_fields/<name>``
with shape (n_traj, n_time, nx, ny), the coordinates under ``dimensions`` and the time axis."""
from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np


def write_well(path: Path, *, n_traj: int = 2, n_time: int = 5, shape=(16, 32), seed: int = 0,
               x=None, y=None, variables=("density", "pressure")) -> np.ndarray:
    """Write the file and return the density array. The default coordinates are uniform with the steps 0.5 and 0.25."""
    rng = np.random.default_rng(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {v: (1.0 + rng.random((n_traj, n_time, *shape)) + 0.1 * i).astype("float32") for i, v in enumerate(variables)}
    xs = np.arange(shape[0], dtype="float32") * 0.5 if x is None else np.asarray(x, dtype="float32")
    ys = np.arange(shape[1], dtype="float32") * 0.25 if y is None else np.asarray(y, dtype="float32")
    with h5py.File(path, "w") as f:
        for v, a in data.items():
            f.create_dataset(f"t0_fields/{v}", data=a)
        f.create_dataset("dimensions/time", data=np.arange(n_time, dtype="float32"))
        f.create_dataset("dimensions/x", data=xs)
        f.create_dataset("dimensions/y", data=ys)
    return data["density"]
