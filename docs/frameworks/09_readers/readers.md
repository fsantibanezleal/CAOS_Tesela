# Framework card, the source readers: `h5py`, `zarr`, `meshio`

One card for three libraries that do one job: opening the files of the public sources and handing the pipeline plain arrays and a domain.

## What and why

- [`h5py`](https://www.h5py.org/) 3.16.0 reads the HDF5 files of The Well and PDEBench. The datasets are HDF5, so there is no alternative to choose from.
- [`zarr`](https://github.com/zarr-developers/zarr-python) 3.4.2 is pinned for the Zarr store of ERA5 on WeatherBench 2 (xarray was rejected as a large dependency for reading one variable). Note what the code does: the reader `data-pipeline/pipeline/datasets/weatherbench2.py` reads the Zarr version 2 metadata and chunks itself, decoding the Blosc chunks with `numcodecs` 0.17.1, and does not import `zarr`.
- [`meshio`](https://github.com/nschloe/meshio) 5.3.5 reads the VTK meshes of AirfRANS. pyvista was rejected because it is a rendering stack, more than reading needs.

## Install

The pins are in `data-pipeline/requirements.txt`.

```bash
pip install h5py==3.16.0 zarr==3.4.2 numcodecs==0.17.1 meshio==5.3.5
```

## Usage

HDF5 and a VTK mesh:

```python
import io
import tempfile
from pathlib import Path

import h5py
import meshio
import numpy as np

# HDF5: a field stored (trajectory, time, x, y), as in The Well
with h5py.File(io.BytesIO(), "w") as f:
    f.create_dataset("t0_fields/density", data=np.arange(2 * 3 * 4 * 5, dtype="f4").reshape(2, 3, 4, 5))
    print("h5py sample shape:", f["t0_fields/density"][1, 2].shape)

# VTK: a small quadrilateral mesh with a point field, as in AirfRANS
points = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float)
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "one_internal.vtu"
    meshio.write(path, meshio.Mesh(points, [("quad", [[0, 1, 2, 3]])], point_data={"p": np.arange(4.0)}))
    mesh = meshio.read(path, file_format="vtu")
print("meshio cells:", [c.type for c in mesh.cells], "p:", mesh.point_data["p"].tolist())
```

Output: `h5py sample shape: (4, 5)`, then `meshio cells: ['quad'] p: [0.0, 1.0, 2.0, 3.0]`.

A Zarr version 2 array in memory, with the workaround for the zfpy version:

```python
import importlib.metadata

# numcodecs, which zarr imports, parses the zfpy version as integers and stops on 1.0.1.post0;
# show it the version without the suffix for the length of the import (as the product's reader does)
real = importlib.metadata.version
importlib.metadata.version = lambda n: real(n).split(".post")[0] if n == "zfpy" else real(n)
try:
    import zarr
finally:
    importlib.metadata.version = real

store = zarr.storage.MemoryStore()
a = zarr.create_array(store, shape=(4, 8), chunks=(2, 8), dtype="f4", zarr_format=2)
a[:] = 1.0
print(a.shape, a.chunks, float(a[3, 7]))
```

Output: `(4, 8) (2, 8) 1.0`.

## Applying it here

The readers in `data-pipeline/pipeline/datasets/` implement `read`, `domain` and `group_sizes`. The HDF5 readers take spacing from the coordinates in the file and refuse a non-uniform axis. The WeatherBench 2 reader reorders the stored axes to latitude by longitude. The AirfRANS reader unpacks one simulation's mesh from the archive, splits each quadrilateral into two triangles along its shorter diagonal and returns lumped-area weights. Their outputs feed the `field-record` contract of the [contract catalog](../../contracts/catalog.md), and the downloaded files are checked against the `source-manifest`.

## Caveats and licence

- Licences: h5py BSD-3-Clause (its wheel also carries HDF5's own licence), zarr MIT, meshio MIT.
- Importing `zarr` or `numcodecs` fails with `zfpy==1.0.1.post0` installed, with a `ValueError` on the version suffix; hide the suffix during the import, as above and as the reader does.
- meshio reads a path, so the AirfRANS members are unpacked next to the archive on first use.
