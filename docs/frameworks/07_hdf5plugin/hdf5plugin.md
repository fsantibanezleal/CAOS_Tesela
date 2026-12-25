# Framework card, `hdf5plugin` (SPERR through an HDF5 filter)

## What and why

[`hdf5plugin`](https://github.com/silx-kit/hdf5plugin) packages compression filters for HDF5, among them SZ3, ZFP and SPERR. The product uses it for [SPERR](https://github.com/NCAR/SPERR), a wavelet coder that corrects outliers explicitly so that a pointwise bound holds (Li, Lindstrom and Clyne 2023, [doi:10.1109/IPDPS54959.2023.00104](https://doi.org/10.1109/IPDPS54959.2023.00104)); among the wavelet coders surveyed it is the one with that guarantee. No standalone SPERR package exists on PyPI under the names tried, which is why the filter route was chosen.

## Install

Pin: `hdf5plugin==7.1.0` (wheels for Windows, Linux and macOS; used together with `h5py`). The documentation of the package lists the bundled SPERR as version 0.8.5.

```bash
pip install hdf5plugin==7.1.0 h5py==3.16.0
```

## Usage

One chunk in an in-memory file; the stored chunk is what a description would keep.

```python
import io

import h5py
import hdf5plugin
import numpy as np

x = np.sin(np.linspace(0, 6, 64 * 64, dtype=np.float32)).reshape(64, 64).copy()
with h5py.File(io.BytesIO(), "w") as f:
    ds = f.create_dataset("d", data=x, chunks=x.shape, **hdf5plugin.Sperr(absolute=1e-3))
    f.flush()
    stored = ds.id.read_direct_chunk((0, 0))[1]
    recovered = ds[...]
print("within bound:", bool(np.abs(recovered - x).max() <= 1e-3), "chunk smaller:", len(stored) < x.nbytes)
```

Output: `within bound: True chunk smaller: True`.

## Applying it here

The engine wraps it as the codec `sperr`: it writes the field into an in-memory HDF5 file as a single chunk with `Sperr(absolute=eps, swap=True)`, reads the raw chunk back as the stream, and decodes by writing the chunk into an empty dataset of the same shape. No file touches disk. SPERR refuses one-dimensional arrays and arrays with an axis of length one (the library can crash on them), so the wrapper reports those as not applicable; that is why a mesh, whose values form a sequence, has no SPERR cell. It runs on regular grids in two and three dimensions and on the sphere grid.

## Caveats and licence

- The filter's `swap` option is off by default. HDF5 names the sides of a chunk slowest first and SPERR takes them fastest first, so without the option a field whose sides differ is coded as if it had the sides exchanged and its rows are cut in the wrong places: the bound holds and the rate is worse. On a square array the option changes nothing. The usage example above is square; the engine passes `swap=True` from its release 0.1.6 on and still reads older descriptions.
- Licence: the package's own code is MIT; the bundled filters keep their own licences, listed in its documentation. SPERR is Apache-2.0.
- The package documentation warns that backward compatibility of its SZ3 filter is not guaranteed; the product runs SZ3 through `pysz` instead.
- The stream is a filter chunk: reading it needs the same filter.
- Like the other codecs, it gives no promise on region integrals.
