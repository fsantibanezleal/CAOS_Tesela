# Case `miranda`, density of a Rayleigh-Taylor mixing layer

- **Category:** `volume` (three-dimensional field from a simulation)
- **Source:** real dataset, [SDRBench](https://huggingface.co/datasets/sdrbench/miranda) distribution of a subdomain of a direct numerical simulation made with the Miranda code (Lawrence Livermore National Laboratory)
- **One line:** the density of two mixing fluids in a 256 by 384 by 384 volume, measured in blocks of 128 per side.

## Why this case exists

When a heavy fluid sits above a light one in a gravitational field, the interface is unstable: fingers of heavy fluid sink, fingers of light fluid rise and a turbulent mixing layer forms. This Rayleigh-Taylor instability matters in type Ia supernovae and in fluid mixing. Simulations of it reach billions of cells, and the mixing is measured with integrals of the density.

On the coverage axes this is the turbulent volume: structure at many scales, in three dimensions and in double precision, on a field whose values lie between the two fluid densities (relative density one and three). It is the volume case with a range of the size of the field itself, so it is the opposite of the skewed cosmological density.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/sdrbench-miranda.json`: one file, `256x384x384/density.d64`, 301,989,888 bytes, with SHA-256 |
| Field | density, float64, C order, little-endian |
| Index rule | blocks of 128x128x128 numbered in C order of the block grid; a sample is a block |
| Unit | dimensionless |
| Spacing and weights | unit spacing, weight 1 per cell; the simulation grid is uniform but the spacing length is not stated in the sources read |
| Regions | blocks of 16 by 16 by 16 values, 512 regions per sample |
| Split | spatial, mid plane of axis 0: the lower blocks give 8 training and 1 validation, the 9 upper blocks are test and all are evaluated (indices 9 to 17) |
| Training range | 0.99999 to 2.8886, so R = 1.8886 (mean 1.0539, standard deviation 0.2206) |
| Bound `e1e-2` | eps = 0.01889; tau = 0.7736 |
| Bound `e1e-3` (default) | eps = 0.001889; tau = 0.07736 |
| Bound `e1e-4` | eps = 0.0001889; tau = 0.007736 |

The problem has a low Mach number, so Cabot and Cook (2006, equations 1 to 3) solve two incompressible miscible fluids in an accelerating frame, with density $`\rho`$ and velocity $`u_j`$:

```math
\frac{\partial\rho}{\partial t}+u_j\frac{\partial\rho}{\partial x_j}=\rho\,\frac{\partial}{\partial x_j}\Big(\frac{D}{\rho}\frac{\partial\rho}{\partial x_j}\Big),\qquad A=\frac{\rho_H-\rho_L}{\rho_H+\rho_L}=\tfrac12 \ \text{ for } \rho_H/\rho_L=3 .
```

SDRBench's volume is a subset, around the mixing layer, of an early time step of a run on a uniform grid of 3,072 per side, with Grashof and Schmidt numbers equal to one. A codec keeps $`\max_i|v_i-\rho_i|\le\varepsilon`$ and $`|\sum_{i\in R}(v_i-\rho_i)|\le\tau`$.

## Expected results

The volume holds two kinds of content: almost uniform fluid on each side and a turbulent mixing layer between them with detail at many scales. The statistics of the training half show how unbalanced they are there: the minimum is essentially 1 (the light fluid) and the mean is 1.054, so much of the training blocks is close to the light fluid value. That is a reading of the two statistics, not a measured share. The test blocks are the other half of axis 0, and the two halves do not have the same degree of mixing, so the training range is not guaranteed to describe them.

At `e1e-2` eps is 0.019 on a field of values near 1 to 3; at `e1e-4` it is 0.00019. The tight bounds ask for the turbulent detail wherever the layer passes through a block. The block sum runs over 4,096 cells, and tau is one hundredth of what eps allows over that weight, so a method that smooths the filaments while respecting eps point by point is likely to drift in the block sum. The sums are in index units, **not** a mass of fluid.

All nine evaluated blocks come from one snapshot, so their spread describes this volume only. Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site; only methods that run on three-dimensional grids appear with values here.

## Validation anchor

- **Source integrity:** size and SHA-256 of the file are verified at ingestion.
- **Split:** `data/splits/miranda.json` cuts at a mid plane, which keeps test blocks away from training blocks without making them independent.
- **Physics:** no conservation check is possible from a single snapshot in index units.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: **none stated** for redistributing the fields. SDRBench asks to cite Zhao et al. ([arXiv:2101.03201](https://doi.org/10.48550/arXiv.2101.03201)), acknowledge the dataset source and the DOE NNSA ECP CODAR project, and check publication conditions.
- Publish mode: **metrics only**, never a field or a reconstruction.
- Not covered: the other fields of the subdomain (SDRBench metadata notes that three carry legacy names that do not match their content), the large late-time volume SDRBench offers separately, other times or Reynolds numbers.
- Declared in `data-pipeline/pipeline/cases/miranda.py`, read by `data-pipeline/pipeline/datasets/sdrbench.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
