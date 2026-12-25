# Framework card, the source readers: `h5py`, `numcodecs`, `meshio`

One card for three libraries that do one job: opening the files of the public sources and handing the pipeline plain arrays and a domain.

## What and why

- [`h5py`](https://www.h5py.org/) 3.16.0 reads the HDF5 files of The Well and PDEBench. The datasets are HDF5, so there is no alternative to choose from.
- [`numcodecs`](https://github.com/zarr-developers/numcodecs) 0.17.1 decodes the Blosc chunks of the Zarr store of ERA5 on WeatherBench 2. The pipeline downloads the chunks of one variable as files, and the reader `data-pipeline/pipeline/datasets/weatherbench2.py` reads the store's own metadata (`.zarray`, `.zattrs`) and puts the chunks together, so no Zarr library is needed; xarray was rejected as a large dependency for reading one variable.
- [`meshio`](https://github.com/nschloe/meshio) 5.3.5 reads the VTK meshes of AirfRANS. pyvista was rejected because it is a rendering stack, more than reading needs.

## Install

The pins are in `data-pipeline/requirements.txt`.

```bash
pip install h5py==3.16.0 numcodecs==0.17.1 meshio==5.3.5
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

A compressed chunk of a Zarr version 2 array, with the workaround for the zfpy version:

```python
import importlib.metadata

import numpy as np

# numcodecs parses the installed zfpy version as integers and stops on 1.0.1.post0; show it the version without the
# suffix for the length of the import (as the product's reader does)
real = importlib.metadata.version
importlib.metadata.version = lambda n: real(n).split(".post")[0] if n == "zfpy" else real(n)
try:
    from numcodecs import Blosc
finally:
    importlib.metadata.version = real

# a chunk of a Zarr version 2 array is one compressed block of bytes; the .zarray file states its compressor, type and shape
compressor = {"id": "blosc", "cname": "lz4", "clevel": 5, "shuffle": 1, "blocksize": 0}
codec = Blosc.from_config({k: v for k, v in compressor.items() if k != "id"})
values = np.repeat(np.arange(32, dtype="<f4"), 256).reshape(2, 4096)
stored = codec.encode(values.tobytes())
back = np.frombuffer(codec.decode(stored), dtype="<f4").reshape(2, 4096)
print("numcodecs:", values.nbytes, "bytes,", len(stored), "stored, equal:", np.array_equal(back, values))
```

Output: `numcodecs: 32768 bytes, 289 stored, equal: True`.

## Applying it here

The readers in `data-pipeline/pipeline/datasets/` implement `read`, `domain` and `group_sizes`. The HDF5 readers take spacing from the coordinates in the file and refuse a non-uniform axis. The WeatherBench 2 reader reorders the stored axes to latitude by longitude. The AirfRANS reader unpacks one simulation's mesh from the archive, splits each quadrilateral into two triangles along its shorter diagonal and returns lumped-area weights. Their outputs feed the `field-record` contract of the [contract catalog](../../contracts/catalog.md), and the downloaded files are checked against the `source-manifest`.

## Caveats and licence

- Licences: h5py BSD-3-Clause (its wheel also carries HDF5's own licence), numcodecs MIT, meshio MIT.
- Importing `numcodecs` fails with `zfpy==1.0.1.post0` installed, with a `ValueError` on the version suffix; hide the suffix during the import, as above and as the reader does.
- meshio reads a path, so the AirfRANS members are unpacked next to the archive on first use.
