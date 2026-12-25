# Framework card, `zstandard` (lossless reference)

## What and why

[`zstandard`](https://github.com/indygreg/python-zstandard) is the Python binding of Zstandard, a lossless compressor. It provides the reference for the rate scale: every lossy method is read against what the raw values cost when nothing is lost. It was chosen over gzip, which is slower and weaker. It is a reference and not a competitor: it honours a bound trivially, since its error is zero, and it says nothing about how to use a tolerance.

## Install

Pin: `zstandard==0.26.0`.

```bash
pip install zstandard==0.26.0
```

## Usage

```python
import numpy as np
import zstandard

raw = np.zeros((64, 64), dtype="<f4").tobytes()
packed = zstandard.ZstdCompressor(level=19).compress(raw)
back = zstandard.ZstdDecompressor().decompress(packed, max_output_size=len(raw))
print("lossless:", back == raw, "smaller:", len(packed) < len(raw))
```

Output: `lossless: True smaller: True`.

## Applying it here

The engine wraps it as the codec `zstd` (the lossless reference row): the raw little-endian values of the field in the precision of the source are compressed at level 19 into one frame, and the decode is checked for the expected length. Precision matters when reading the row. The cavity and Miranda fields are float64, so their reference is against 64 bits per value, while the others are float32, against 32; a bits-per-value figure is not comparable across cases without that. The rate expectations of the cases are bounded by the width of the stored type for the same reason.

On a mesh the reference codes the values in the node order of the file.

## Caveats and licence

- Licence: BSD-3-Clause.
- Level 19 trades encode time for size; it is the setting of the reference row, so its timing is not representative of faster levels.
- Lossless compression of floating-point data is limited by the noise in the low bits, so the reference is high on turbulent or noisy fields; that is a property of the data.
- The description container and the matrix carry the reference like any other row; it guarantees the bound but not anything further, and it is not integral-certified.
