# Framework card, `zfpy` (ZFP)

## What and why

[`zfpy`](https://zfp.llnl.gov) is the Python binding of ZFP, a compressor that splits an array into blocks of 4 values per axis, applies a near-orthogonal transform and codes the coefficients bit plane by bit plane (Lindstrom 2014, [doi:10.1109/TVCG.2014.2346458](https://doi.org/10.1109/TVCG.2014.2346458)). It is the reference block-transform codec, and it works in three modes; the product uses fixed accuracy, the one that takes an absolute tolerance. The other binding found in the survey, `pyzfp`, is distributed as source only.

## Install

Pin: `zfpy==1.0.1.post0` (wheels for CPython 3.11 to 3.13 on Windows, Linux and macOS).

```bash
pip install zfpy==1.0.1.post0
```

## Usage

```python
import numpy as np
import zfpy

x = np.sin(np.linspace(0, 6, 64 * 64, dtype=np.float32)).reshape(64, 64).copy()
data = zfpy.compress_numpy(x, tolerance=1e-3)
recovered = zfpy.decompress_numpy(data)
print("within bound:", bool(np.abs(recovered - x).max() <= 1e-3), "compressed smaller:", len(data) < x.nbytes)
```

Output: `within bound: True compressed smaller: True`.

## Applying it here

The engine wraps it as the codec `zfp` with `tolerance=eps`, listed in `data-pipeline/pipeline/methods.py`. The fixed-accuracy mode is conservative: the measured error stays below eps, so its error over eps in the matrix is read as a measured number and not as the nominal tolerance. That has a consequence for comparisons: at equal tolerance, a codec that uses more of the allowed error can write fewer bits.

The mode's bound carries a caveat in ZFP's own documentation about values below machine epsilon relative to the largest value of a block; the engine therefore checks every value of its decode and stores exactly any value that is outside eps. On a mesh the values are coded as a one-dimensional sequence, along a Morton curve or in the order of the file, chosen on validation fields as for SZ3.

## Caveats and licence

- Licence: BSD (package classifier); the ZFP repository states BSD-3-Clause, and the wheel ships a `NOTICE` file that goes with redistribution.
- The `.post0` suffix of this version breaks `numcodecs`, which parses the installed zfpy version as integers. The product's WeatherBench 2 reader hides the suffix during its import; see the readers card.
- ZFP gives a pointwise bound only, no promise on region integrals.
- Rates are in the method matrix, not here.
