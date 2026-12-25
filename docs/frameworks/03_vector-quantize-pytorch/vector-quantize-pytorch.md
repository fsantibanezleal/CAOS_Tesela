# Framework card, `vector-quantize-pytorch`

## What and why

[`vector-quantize-pytorch`](https://github.com/lucidrains/vector-quantize-pytorch) provides the discrete bottlenecks of the learned tokenizers: vector quantization with an exponential-moving-average codebook, finite scalar quantization (FSQ) and residual FSQ. The reason to use it is that reference implementations exist and would otherwise have to be rewritten and re-verified; own implementations were rejected. It matters which bottleneck is used: the literature surveyed for the product reports codebook collapse as the main failure of plain vector quantization (in some cases only 2 to 4 % of the codes used), and FSQ avoids it by construction, since its codes are the product of fixed levels per channel (Mentzer et al. 2023, [arXiv:2309.15505](https://arxiv.org/abs/2309.15505)). Vector quantization with EMA codebook updates follows van den Oord et al. (2017, [arXiv:1711.00937](https://arxiv.org/abs/1711.00937)), and residual levels follow SoundStream (Zeghidour et al. 2021, [arXiv:2107.03312](https://arxiv.org/abs/2107.03312)).

## Install

Pin: `vector-quantize-pytorch==1.34.1`, on top of `torch==2.16.0`.

```bash
pip install vector-quantize-pytorch==1.34.1
```

## Usage

```python
import torch
from vector_quantize_pytorch import FSQ, ResidualFSQ, VectorQuantize

torch.manual_seed(0)
z = torch.randn(1, 16, 4)  # (batch, tokens, dim)

fsq = FSQ(levels=[8, 5, 5, 5], dim=4)
_, idx = fsq(z)
rfsq = ResidualFSQ(levels=[8, 5, 5, 5], num_quantizers=3, dim=4)
_, ridx = rfsq(z)
vq = VectorQuantize(dim=4, codebook_size=64, decay=0.99)
vq.eval()
_, vidx, _ = vq(z)

print("FSQ codes:", fsq.codebook_size, tuple(idx.shape))
print("residual FSQ (one index per level):", tuple(ridx.shape))
print("VQ:", tuple(vidx.shape))
```

Output: `FSQ codes: 1000 (1, 16)`, `residual FSQ (one index per level): (1, 16, 3)`, `VQ: (1, 16)`. The FSQ codebook size of 1000 is 8 x 5 x 5 x 5.

## Applying it here

The library is used by the engine (`teselado.learned`), not imported by the pipeline code of this repository. The convolutional tokenizers use `VectorQuantize` (decay 0.99, k-means initialization, restart of rarely used codes, straight-through estimator), `FSQ` and `ResidualFSQ`; residual levels make every prefix of the symbols decodable, which is what the prefix measurements of the tessellation rows read. The method matrix records, for the vector-quantized row, how much of the codebook the symbols use.

## Caveats and licence

- Licence: MIT.
- A vector-quantized codebook can collapse; the usage of the codebook is measured and reported instead of assumed.
- FSQ replaces the learned codebook with a fixed grid of levels, so its codebook size is a product of the levels and not a free parameter.
- The layers are training-time building blocks: what is serialised is the index stream, which the engine codes with `constriction`, and the checkpoint manifest, which records the training fingerprint of the engine that produced the model.
- A change of this library's version can change the codes a checkpoint produces; the pin and the checkpoint manifest go together.
