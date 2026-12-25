# Case coverage

This page states which axis each case covers, which families of methods run on which kind of domain, and how to add a case. The [case index](../cases.md) has the table of the ten cases; each case has its own page, grouped by category.

## Coverage by axis

| Case | Dimension | Geometry | Smoothness and structure | Dynamic range (training) | Values per field |
|---|---|---|---|---|---|
| [trl2d](regular-grid/trl2d.md) | 2 | uniform grid | turbulent mixing layer, localized | 0.32 to 196.39 | 49,152 |
| [darcy](regular-grid/darcy.md) | 2 | uniform grid | smooth elliptic solution | 0.0002 to 1.24 | 16,384 |
| [swe](regular-grid/swe.md) | 2 | uniform grid | flat water with a moving front | 0.26 to 2.0 | 16,384 |
| [diffreact](regular-grid/diffreact.md) | 2 | uniform grid | fine patterns changing sign, noise at the start | -5.28 to 5.26, standard deviation 0.14 | 16,384 |
| [cavity](regular-grid/cavity.md) | 2 | uniform grid, index units | smooth with a boundary layer at the lid | -22.2 to 50 m/s | 4,096 |
| [era5](sphere-grid/era5.md) | 2 | sphere grid, cell areas vary | large-scale smooth, fine along coasts and mountains | 196.0 to 321.9 K | 2,048 |
| [airfrans](mesh/airfrans.md) | 2 | unstructured mesh per sample | nearly uniform far away, strong near the airfoil | -97,490 to 4,386 | 155,727 to 210,412 |
| [nyx](volume/nyx.md) | 3 | uniform grid, index units | heavy-tailed, clumped | 0.063 to 115,862 | 2,097,152 |
| [miranda](volume/miranda.md) | 3 | uniform grid, index units | turbulent mixing layer | 1.0 to 2.89 | 2,097,152 |
| [isabel](volume/isabel.md) | 3 | uniform grid, index units | smooth with a zero-filled flat region | -3,412 to 2,376 Pa | 1,562,500 |

## Which methods run where

A method declares the domain kinds and dimensions it runs on in `data-pipeline/pipeline/methods.py`. The evaluate stage (`applicability` in `data-pipeline/pipeline/stages/evaluate.py`) marks a cell as not applicable, with a reason, when the case's domain kind is not among the method's, or when the case's dimension is not among its dimensions; a method is never silently dropped. The table is by family, since rows are being added to the ladder.

| Family | Regular grid, 2D | Regular grid, 3D | Sphere grid | Mesh |
|---|---|---|---|---|
| Lossless reference | yes | yes | yes | yes |
| Predictors (Lorenzo, SZ3) | yes | yes | yes | yes |
| Block transform (ZFP) | yes | yes | yes | yes |
| Wavelet coder (SPERR) | yes | yes | yes | no |
| Legendre patch fits | yes | no | yes | yes |
| Patch methods (principal components, shape-gain codebook) | yes | no | yes | no |
| Convolutional tokenizers and autoencoder predictor | yes | no | yes | no |
| Set-field tokenizer | yes | no | yes | yes |
| Certified recovery over the Lorenzo base, and the same recovery by projection | yes | yes | yes | yes |
| Certified recovery over SZ3 | yes | yes | no | no |
| Certified recovery over the set-field tokenizer | yes | no | yes | yes |
| Integral-constraint methods (least-squares projection, tightened bound, running budget of the region error, exact restore of regions out of tolerance) | yes | yes | yes | yes |
| Tessellation, and the certified recovery over it | yes | no | yes | yes |

Why some do not run:

- SPERR needs an array of at least two dimensions and is declared for regular grids and the sphere grid; the certified recovery over SZ3 is declared for regular grids only. On a mesh, Lorenzo, SZ3 and ZFP code the values as a one-dimensional sequence. Lorenzo takes them along a Morton (space-filling) curve, which the engine builds from the node positions; SZ3 and ZFP take that order, or the one of the file where it wrote at least 0.5 percent fewer bits on validation fields at the bound.
- Patches are cut from grids, so the patch methods, the convolutional tokenizers and the autoencoder predictor do not run on a mesh.
- Learned methods, Legendre fits and patch methods are declared for two-dimensional cases only, so the three volumes compare the methods that work on 3D grids.
- A row that needs a fitted state or a released model whose file is absent is a not-measured cell with its reason, not a different model.

Every case measures the two ablations of the region offsets at all three bounds: the certified recovery choosing the offset of the smallest region error, and the Lorenzo predictor with offsets chosen for rate with no integral held. What the integrals cost is the ratio of the certified recovery to the second, and it changes with the case and the bound. The other ablation rows are measured on six cases (the five regular-grid cases and airfrans), at the bound 1e-3.

## How to add a case

1. Write the module `data-pipeline/pipeline/cases/<case_id>.py`, declaring a `Case`: variable and unit, domain kind and shape, the three bounds, the methods (`declared(kind)`), the publish mode that the licence allows, the reader and the split specification. Add it to the tuple in `data-pipeline/pipeline/registry.py`.
2. When the source format is new, add a reader under `data-pipeline/pipeline/datasets/` with `read`, `domain` and `group_sizes`.
3. Write the source record `data/sources/<dataset_id>.json` (contract `source-manifest`): files with sizes and checksums, the licence with its attribution, and whether fields may be published.
4. Write the split `data/splits/<case_id>.json` (contract `split-manifest`): training, validation, test and evaluated selections by independent run. The test selections are never used for tuning.
5. Write the pages: a copy of [the case template](00_TEMPLATE.md) under `docs/cases/<category>/`, the case's write-up in `frontend/src/content/cases/`, and the rows of the [case index](../cases.md) and of this page.

The checks in `tests/pipeline/test_cases_declared.py` compare each declared case with its source record.
