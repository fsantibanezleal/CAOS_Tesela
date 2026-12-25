# Frameworks

The libraries the product stands on, one card each (the three source readers share one). Every Python pin is in `data-pipeline/requirements.txt` and the web pin in `frontend/package.json`; those files are the authority, and the pins below are those of the commit the cards were written from.

| Package | Pin | What it does here | Card |
|---|---|---|---|
| teselado | 0.1.6 | the method engine: codecs, certified recovery, tessellation, metrics | [teselado](frameworks/01_teselado/teselado.md) |
| torch | 2.16.0 | trains and runs the learned tokenizers; second certified decode on CUDA | [torch](frameworks/02_torch/torch.md) |
| vector-quantize-pytorch | 1.34.1 | the discrete bottlenecks (VQ, FSQ, residual FSQ) | [vector-quantize-pytorch](frameworks/03_vector-quantize-pytorch/vector-quantize-pytorch.md) |
| constriction | 0.5.0 | entropy coding of symbols and residuals | [constriction](frameworks/04_constriction/constriction.md) |
| pysz | 1.1.0 | the SZ3 row | [pysz](frameworks/05_pysz/pysz.md) |
| zfpy | 1.0.1.post0 | the ZFP row | [zfpy](frameworks/06_zfpy/zfpy.md) |
| hdf5plugin | 7.1.0 | the SPERR row, through an HDF5 filter | [hdf5plugin](frameworks/07_hdf5plugin/hdf5plugin.md) |
| zstandard | 0.26.0 | the lossless reference row | [zstandard](frameworks/08_zstandard/zstandard.md) |
| h5py, numcodecs, meshio | 3.16.0, 0.17.1, 5.3.5 | read the source datasets | [readers](frameworks/09_readers/readers.md) |
| @fasl-work/caos-app-shell | 0.26.8 | the shared shell of the web companion | [caos-app-shell](frameworks/10_caos-app-shell/caos-app-shell.md) |

A new library gets a card from [the template](frameworks/00_TEMPLATE.md) and an exact pin in the matching requirements file.
