# Framework card, `torch` (PyTorch)

## What and why

[PyTorch](https://pytorch.org/) is the tensor and automatic differentiation library the learned tokenizers are written and trained in: the convolutional autoencoders, the set-field encoder and decoder, and the tessellation models. It was chosen over JAX because JAX has no Windows CUDA wheels, and the pipeline trains on a Windows machine with a GPU. The vector-quantization layers it hosts come from `vector-quantize-pytorch`, which is itself built on it.

## Install

Pin: `torch==2.16.0`. The GPU lane takes the CUDA 13.2 wheel from the PyTorch index (`requirements-gpu.txt`); the build present in the pipeline environment is 2.16.0+cu132.

```bash
pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cu132
```

## Usage

A small encoder on one patch, on the processor, with one thread and deterministic algorithms.

```python
import torch

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
torch.manual_seed(0)

patch = torch.linspace(0.0, 1.0, 16 * 16).reshape(1, 1, 16, 16)
encoder = torch.nn.Sequential(torch.nn.Conv2d(1, 8, 4, stride=4), torch.nn.GELU(), torch.nn.Conv2d(8, 4, 1))
with torch.no_grad():
    latent = encoder(patch)
print(torch.__version__.split("+")[0], tuple(latent.shape))
```

Output: `2.16.0 (1, 4, 4, 4)` (a batch of one, 4 channels, 4 by 4 latent positions).

## Applying it here

The train stage fits each tokenizer on the training selection of a case and writes a checkpoint with its manifest; the infer and evaluate stages load released checkpoints with their hashes checked and encode the held-out fields. The learned decode paths are run with one intra-operation thread so that the processor decode is deterministic. The certified rows are also decoded a second time when a CUDA device with enough free memory exists: the base decode stays on the processor, and the recovery step that follows it (the projection, in float64) is computed with a torch backend on the device. That decode must hold the bound and the integrals like the processor one, and without a device the value is recorded as not measured rather than copied.

Training happens on the development machine only: continuous integration runs the tests and the checks of the baked data and never trains. The contract a checkpoint follows is `tokenizer` in the [contract catalog](../../contracts/catalog.md).

## Caveats and licence

- Licence: the wheel's metadata states `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib`, because it bundles third-party code; keep the licence files with any redistribution.
- The CUDA wheel is large and specific to a CUDA version; a different GPU stack needs a different index.
- Identical results across devices are not assumed: the pipeline measures every decoder platform it reports.
- Learned descriptions are measured on two-dimensional cases only.
