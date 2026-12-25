# Framework card, `pysz` (SZ3)

## What and why

[`pysz`](https://pypi.org/project/pysz/) is the official Python interface of [SZ3](https://github.com/szcompressor/SZ3), an error-bounded lossy compressor that predicts each value (by interpolation or a Lorenzo stencil), quantizes the residual into bins of width twice the bound and codes the bins (Liang et al. 2022, [arXiv:2111.02925](https://arxiv.org/abs/2111.02925)). It is the reference prediction-based codec of scientific data, and without it a comparison of error-bounded methods would miss the obvious competitor. The SZ3 command line was rejected as the way to run it, because it means one subprocess per field.

## Install

Pin: `pysz==1.1.0`, which ships wheels for Windows x86_64, Linux x86_64 and macOS (no Linux aarch64).

```bash
pip install pysz==1.1.0
```

## Usage

```python
import numpy as np
import pysz

x = np.sin(np.linspace(0, 6, 64 * 64, dtype=np.float32)).reshape(64, 64).copy()
cfg = pysz.szConfig()
cfg.errorBoundMode = pysz.szErrorBoundMode.ABS
cfg.absErrorBound = 1e-3
comp, ratio = pysz.sz.compress(x, cfg)
recovered, _ = pysz.sz.decompress(np.asarray(comp, dtype=np.uint8).copy(), np.float32, x.shape)
print("within bound:", bool(np.abs(recovered - x).max() <= 1e-3), "compressed smaller:", len(comp) < x.nbytes)
```

Output: `within bound: True compressed smaller: True`.

## Applying it here

The engine wraps it as the codec `sz3`, in absolute error mode with the bound set to eps, and `data-pipeline/pipeline/methods.py` lists it as the SZ3 row. The pipeline sets the absolute bound itself from the training range, so SZ3's own relative modes are not used. The wrapper decodes inside `encode` and stores separately any value still outside eps in the source precision. SZ3 is also the base of one certified row, the certified recovery over SZ3, on regular grids.

On a mesh the engine hands SZ3 the values as a one-dimensional sequence, along a Morton curve of the node positions or in the order in which the file stores the nodes (parameter `value_order`). Neither wins at every bound, so the pipeline chooses on validation fields, bound by bound (see the [coverage page](../../cases/README.md)).

## Caveats and licence

- Licence: BSD-3-Clause (package metadata); the SZ3 repository carries its own BSD-style copyright text.
- SZ3 bounds each value in absolute terms; it gives no promise about region integrals, which the constraint rows and the certified recovery add.
- The wrapper's decode is not treated as bit-exact across platforms, so the pipeline measures the decode it reports.
- A corrupt stream raises an error from the library, which the wrapper turns into a value error.
- Rates on a field are in the method matrix and on the Benchmark page, not here.
