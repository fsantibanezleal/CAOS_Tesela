"""Small files in the layout each host of the nine remaining cases publishes, for the tests of the readers and stages: PDEBench
HDF5 (a flat Darcy file and a group-per-trajectory file), a CFDBench archive of NPY arrays in a zip, a WeatherBench 2 Zarr v2
store, an AirfRANS archive of VTU meshes with its manifest, and an SDRBench raw array."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import h5py
import numpy as np


def write_pdebench_flat(path: Path, *, n: int = 6, shape=(8, 8), seed: int = 0) -> np.ndarray:
    """Darcy layout: ``tensor`` (n, 1, x, y), ``nu`` (n, x, y) and the coordinates ``x-coordinate``, ``y-coordinate``."""
    rng = np.random.default_rng(seed)
    tensor = rng.random((n, 1, *shape)).astype("float32")
    with h5py.File(path, "w") as f:
        f.create_dataset("tensor", data=tensor)
        f.create_dataset("nu", data=rng.random((n, *shape)).astype("float32"))
        f.create_dataset("x-coordinate", data=(np.arange(shape[0]) + 0.5) / shape[0])
        f.create_dataset("y-coordinate", data=(np.arange(shape[1]) + 0.5) / shape[1])
    return tensor[:, 0]


def write_pdebench_trajectories(path: Path, *, n_traj: int = 3, n_time: int = 4, shape=(8, 8), channels: int = 1,
                                seed: int = 0) -> np.ndarray:
    """Shallow-water and diffusion-reaction layout: a group per trajectory, ``<k>/data`` (time, x, y, channel) and
    ``<k>/grid/{x,y,t}``. Returns the array (trajectory, time, x, y, channel)."""
    rng = np.random.default_rng(seed)
    data = rng.random((n_traj, n_time, *shape, channels)).astype("float32")
    with h5py.File(path, "w") as f:
        for k in range(n_traj):
            g = f.create_group(f"{k:04d}")
            g.create_dataset("data", data=data[k])
            g.create_dataset("grid/x", data=(np.arange(shape[0]) + 0.5) * (1.0 / shape[0]))
            g.create_dataset("grid/y", data=(np.arange(shape[1]) + 0.5) * (1.0 / shape[1]))
            g.create_dataset("grid/t", data=np.arange(n_time, dtype="float32"))
    return data


def cavity_parameters(**changed) -> dict:
    """What CFDBench writes in the ``case.json`` of a lid-driven cavity run, the baseline run by default."""
    return {"vel_top": 10.0, "density": 1.0, "viscosity": 1e-5, "height": 0.01, "width": 0.01, "rotated": False} | changed


def write_cfdbench(path: Path, *, cases=(("bc0", 5), ("bc1", 5), ("bc2", 5)), shape=(8, 8), seed: int = 0) -> dict[str, np.ndarray]:
    """A zip with, per case folder, ``u.npy`` and ``v.npy`` of shape (time, x, y) and ``case.json``."""
    rng = np.random.default_rng(seed)
    arrays: dict[str, np.ndarray] = {}
    with zipfile.ZipFile(path, "w") as zf:
        for name, n_time in cases:
            u = rng.random((n_time, *shape)).astype("float32")
            v = rng.random((n_time, *shape)).astype("float32")
            arrays[name] = u
            for key, arr in (("u", u), ("v", v)):
                buf = io.BytesIO()
                np.save(buf, arr)
                zf.writestr(f"cavity/{name}/{key}.npy", buf.getvalue())
            zf.writestr(f"cavity/{name}/case.json", json.dumps(cavity_parameters()))
    return arrays


def write_zarr_v2(root: Path, name: str, data: np.ndarray, *, chunk: int, dims: list[str], attrs: dict | None = None) -> None:
    """One Zarr v2 array under ``root/<name>``: blosc-lz4 chunks along the first axis, the files WeatherBench 2 stores."""
    from pipeline.datasets.weatherbench2 import blosc_codec

    codec = blosc_codec()(cname="lz4", clevel=5, shuffle=1, blocksize=0)
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    zarray = {"chunks": [chunk, *data.shape[1:]], "compressor": codec.get_config(), "dtype": data.dtype.str, "fill_value": "NaN",
              "filters": None, "order": "C", "shape": list(data.shape), "zarr_format": 2}
    (folder / ".zarray").write_text(json.dumps(zarray), encoding="utf-8")
    (folder / ".zattrs").write_text(json.dumps({"_ARRAY_DIMENSIONS": dims, **(attrs or {})}), encoding="utf-8")
    for k in range(-(-data.shape[0] // chunk)):
        block = np.zeros((chunk, *data.shape[1:]), dtype=data.dtype)
        part = data[k * chunk:(k + 1) * chunk]
        block[: part.shape[0]] = part
        (folder / ".".join([str(k)] + ["0"] * (data.ndim - 1))).write_bytes(codec.encode(np.ascontiguousarray(block)))


def write_era5(root: Path, *, n_time: int = 12, n_lat: int = 4, n_lon: int = 8, start_hours: int = 0, seed: int = 0,
               chunk: int = 5) -> np.ndarray:
    """A WeatherBench 2 store: ``2m_temperature`` (time, longitude, latitude), ``latitude``, ``longitude``, ``time`` in hours
    since 1959-01-01 at 6-hour steps. Returns the field as the reader should give it, (time, latitude, longitude)."""
    rng = np.random.default_rng(seed)
    root.mkdir(parents=True, exist_ok=True)
    (root / ".zgroup").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
    t2m = (250.0 + 40.0 * rng.random((n_time, n_lon, n_lat))).astype("float32")
    lat = np.linspace(-90.0, 90.0, n_lat + 2)[1:-1]  # no poles
    lon = np.arange(n_lon) * (360.0 / n_lon)
    time = start_hours + 6 * np.arange(n_time, dtype="int64")
    write_zarr_v2(root, "2m_temperature", t2m, chunk=chunk, dims=["time", "longitude", "latitude"], attrs={"units": "K"})
    write_zarr_v2(root, "latitude", lat, chunk=n_lat, dims=["latitude"])
    write_zarr_v2(root, "longitude", lon, chunk=n_lon, dims=["longitude"])
    write_zarr_v2(root, "time", time, chunk=n_time, dims=["time"], attrs={"units": "hours since 1959-01-01", "calendar": "proleptic_gregorian"})
    return np.transpose(t2m, (0, 2, 1))


def vtu_text(points: np.ndarray, cells: list[list[int]], pressure: np.ndarray) -> str:
    """An ASCII VTU of quadrilaterals and triangles with a point field ``p`` (what meshio reads and writes)."""
    n = points.shape[0]
    conn = " ".join(str(i) for c in cells for i in c)
    offs, total = [], 0
    for c in cells:
        total += len(c)
        offs.append(str(total))
    types = " ".join("9" if len(c) == 4 else "5" for c in cells)
    pts = " ".join(f"{float(x)!r} {float(y)!r} 0.0" for x, y in points)
    p = " ".join(repr(float(v)) for v in pressure)
    return ('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">\n'
            f'<UnstructuredGrid>\n<Piece NumberOfPoints="{n}" NumberOfCells="{len(cells)}">\n'
            f'<PointData><DataArray type="Float64" Name="p" format="ascii">{p}</DataArray></PointData>\n'
            f'<Points><DataArray type="Float64" NumberOfComponents="3" format="ascii">{pts}</DataArray></Points>\n'
            f'<Cells><DataArray type="Int64" Name="connectivity" format="ascii">{conn}</DataArray>'
            f'<DataArray type="Int64" Name="offsets" format="ascii">{" ".join(offs)}</DataArray>'
            f'<DataArray type="UInt8" Name="types" format="ascii">{types}</DataArray></Cells>\n'
            '</Piece>\n</UnstructuredGrid>\n</VTKFile>\n')


def write_airfrans(path: Path, *, names=("airFoil2D_a", "airFoil2D_b", "airFoil2D_c", "airFoil2D_d"), n_train: int = 3,
                   seed: int = 0) -> dict[str, dict]:
    """``Dataset.zip`` with ``Dataset/manifest.json`` (``full_train``, ``full_test``) and per simulation
    ``<name>/<name>_internal.vtu`` of one unit square split in two quadrilaterals and one triangle, a different size each.
    Returns, per simulation, ``{"points", "cells", "p"}`` as the reader should give them."""
    rng = np.random.default_rng(seed)
    out: dict[str, dict] = {}
    with zipfile.ZipFile(path, "w") as zf:
        for k, name in enumerate(names):
            m = 12 + 2 * k  # a grid of (m+1) x (m+1) points: quadrilaterals plus one extra triangle
            xs, ys = np.meshgrid(np.linspace(0.0, 1.0, m + 1), np.linspace(0.0, 0.5, m + 1), indexing="ij")
            points = np.stack([xs.ravel(), ys.ravel()], axis=1)
            cells = [[i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1]
                     for i in range(m) for j in range(m)]
            cells.append([0, 1, m + 1])  # a triangle (duplicate area is harmless for the tests)
            pressure = np.sin(3.0 * points[:, 0]) * np.cos(4.0 * points[:, 1]) + 0.01 * rng.random(points.shape[0])
            zf.writestr(f"Dataset/{name}/{name}_internal.vtu", vtu_text(points, cells, pressure))
            out[name] = {"points": points, "cells": cells, "p": pressure}
        manifest = {"full_train": list(names[:n_train]), "full_test": list(names[n_train:]), "scarce_train": list(names[:1])}
        zf.writestr("Dataset/manifest.json", json.dumps(manifest))
    return out


def write_sdrbench(path: Path, *, shape=(8, 12, 12), dtype="<f4", plant_nan_at: tuple[int, int, int] | None = None) -> np.ndarray:
    """A raw C-order array: values are the flat index, so a block's content is known."""
    a = np.arange(int(np.prod(shape)), dtype=dtype).reshape(shape)
    if plant_nan_at is not None:
        a[plant_nan_at] = np.nan
    path.parent.mkdir(parents=True, exist_ok=True)
    a.tofile(path)
    return a
