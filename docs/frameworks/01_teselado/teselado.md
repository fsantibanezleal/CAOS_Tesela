# Framework card, `teselado` (the method engine)

## What and why

[`teselado`](https://pypi.org/project/teselado/) is the engine of the product: domains with quadrature weights, trees, quantizers, entropy coding, the codecs, the learned tokenizers, certified recovery, the bound-targeted tessellation and the metrics. Its source is [CAOS_Teselado](https://github.com/fsantibanezleal/CAOS_Teselado). It is a separate, published package and not a folder of this repository, because the product declares no package of its own: a method that the pipeline needs is developed, tested and versioned in the engine and consumed here as a dependency. The alternative, an internal package inside the product, was rejected for that reason.

Two of its methods are the product's own: the certified conservative recovery (an error-bounded description whose recovery keeps the pointwise bound and every region integral within a tolerance) and the bound-targeted tessellation (a tree and symbol levels chosen to spend as few bits as possible under the bound).

## Install

The pin lives in `data-pipeline/requirements.txt`, so read the file instead of this page for the current value. At the commit this card was written from it is `teselado[learned]==0.1.6`; the learned extra needs `torch` and `vector-quantize-pytorch`.

```bash
pip install "teselado[learned]==0.1.6"
```

## Usage

A certified round trip on a small synthetic field: encode, serialise, parse, decode, check.

```python
import numpy as np
from teselado import codecs, __version__
from teselado.description import Description
from teselado.domain import Domain

x, y = np.meshgrid(np.linspace(0, 1, 32), np.linspace(0, 1, 32), indexing="ij")
field = (np.sin(6 * x) * np.cos(4 * y)).astype(np.float32)
domain = Domain.grid(field.shape, (1 / 31, 1 / 31))

span = float(field.max() - field.min())
eps = 1e-3 * span
tau = 0.01 * eps * 16 * 16 * (1 / 31) ** 2
codec = codecs.get("certified", base="lorenzo", regions="blocks", block=16)
desc = codec.encode(field, domain, eps, value_range=(float(field.min()), float(field.max())), tau=tau, delta=1e-3 * eps)
parsed = Description.from_bytes(desc.to_bytes())
recovered = codec.decode(parsed, domain)

print(__version__)
print("bits per value:", round(desc.payload_bits / domain.n_values, 3))
print("max error / eps <= 1:", bool(np.abs(recovered - field).max() <= eps))
```

Output at 0.1.6: `0.1.6`, `bits per value: 4.453`, `max error / eps <= 1: True`. At 0.1.3 the same script gave 4.625 bits per value, so the rate of a method depends on the engine version that produced it.

## Applying it here

`data-pipeline/pipeline/methods.py` turns each row of the method ladder into an engine codec and the arguments of its `encode`. The evaluate stage (`data-pipeline/pipeline/stages/evaluate.py`) encodes a held-out field, serialises the description, parses it back, decodes it from the parsed bytes and measures bits per value, the error over eps, relative L2, PSNR and the largest region-integral error over tau. A description follows the description container contract, and each measurement becomes a `result-record` (see the [contract catalog](../../contracts/catalog.md)). The dataset readers use the engine's `Domain` to carry the grid spacing, the cell solid angles or the node areas.

## Caveats and licence

- Licence: MIT.
- A decode of a method that guarantees its bound is checked on every field; a violation stops the bake and names the case, method, bound and sample.
- A rate measured with one release is not comparable with another without rerunning, as the two outputs above show.
- Learned codecs need the `learned` extra and a released checkpoint; a missing model is a cell marked as not measured, never replaced by another model.
- No measured rate or ranking is given here: see the method matrix (`data/derived/matrix.json`) and the Benchmark page of the site.
