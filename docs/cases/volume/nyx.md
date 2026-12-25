# Case `nyx`, baryon density of a cosmological simulation

- **Category:** `volume` (three-dimensional field from a simulation)
- **Source:** real dataset, [SDRBench](https://huggingface.co/datasets/sdrbench/nyx) distribution of one snapshot of the Nyx code (data provider Z. Lukic, Lawrence Berkeley National Laboratory)
- **One line:** the density of ordinary gas in a cosmological volume of 512 by 512 by 512 cells, measured in blocks of 128 per side.

## Why this case exists

Under gravity the matter of the universe clumps into filaments, voids and clusters. Nyx is a hydrodynamics code with adaptive mesh refinement and dark-matter particles, coupled by gravity in an expanding universe. Runs of this kind produce huge volumes that are stored and reanalysed many times, and analyses such as the gas content of a region depend on the density.

On the coverage axes this is the three-dimensional case with the most extreme dynamic range of the set: the values of the training blocks go from 0.063 to 115,862 around a mean of 1.28. No other case has a range this far above its typical value, so it is the case that shows what a range-relative bound means on a heavy-tailed field.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/sdrbench-nyx.json`: one raw float32 file of the `baryon_density` field (512x512x512), 536,870,912 bytes, with SHA-256 |
| Field | baryon density, float32, C order, little-endian |
| Index rule | the volume is cut into blocks of 128x128x128, numbered in C order of the block grid; a sample is a block |
| Unit | dimensionless (normalized by the mean, as SDRBench distributes it) |
| Spacing and weights | unit spacing, weight 1 per cell: the files carry no coordinates and the dataset pages state no physical extent |
| Regions | blocks of 16 by 16 by 16 values, 512 regions per sample |
| Split | spatial, at the mid plane of axis 0: blocks of the lower half give 29 training and 3 validation, the 32 blocks of the upper half are test, and all are evaluated (indices 32 to 63) |
| Training range | 0.0631 to 115862.29, so R = 115862.23 (mean 1.276, standard deviation 34.93) |
| Bound `e1e-2` | eps = 1158.6; tau = 47457 |
| Bound `e1e-3` (default) | eps = 115.9; tau = 4746 |
| Bound `e1e-4` | eps = 11.59; tau = 474.6 |

Nyx evolves the gas as an inviscid ideal fluid in coordinates that move with the expansion, the dark matter as particles, and both through gravity (Almgren et al. 2013, equations 2, 3 and 11):

```math
\frac{\partial\rho_b}{\partial t}=-\frac1a\nabla\cdot(\rho_bU),\qquad \nabla^2\phi=\frac{4\pi G}{a}(\rho_b+\rho_{dm}-\rho_0),
```

where $`\rho_b`$ is the comoving baryon density (the field coded), $`U`$ the peculiar velocity, $`a`$ the scale factor and $`\rho_{dm}`$ the dark-matter density. A codec keeps $`\max_i|v_i-\rho_{b,i}|\le\varepsilon`$ and $`|\sum_{i\in R}(v_i-\rho_{b,i})|\le\tau`$.

## Expected results

Read the bounds against the mean, not against the maximum. Even the tightest bound allows an error of 11.6, nine times the training mean density of 1.28, and the loosest one 1,159. A large part of the cells of a cosmological density field lies near the mean, so at all three bounds the pointwise condition is weak for them and binds mainly in the dense clumps. How large that part is has not been measured in the sources of this page, so no share is stated.

The block sum is where the case is demanding in another way: its weight is 4,096 cells, and tau is one hundredth of eps times that weight. A codec that replaces the voids by a constant within eps may pass the pointwise test and still move the sum of a block far from the original, because the error of thousands of small cells has a common sign. Those sums are in index units, **not** a gas mass, because the files carry no spacing.

All 32 evaluated blocks come from one simulated volume, so their spread describes that volume only. Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site; learned and patch-based rows are measured on two-dimensional cases only, so this case compares the codecs that run on three-dimensional grids.

## Validation anchor

- **Source integrity:** size and SHA-256 of the file are checked at ingestion.
- **Split:** `data/splits/nyx.json` cuts the volume at a mid plane, so test blocks are away from training blocks, although the two halves are not independent of one another.
- **Physics:** no conservation check is possible on one snapshot in index units.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: **none stated** for redistributing the fields. SDRBench asks users to cite its paper (Zhao et al., [arXiv:2101.03201](https://doi.org/10.48550/arXiv.2101.03201)), to acknowledge the dataset source and the DOE NNSA ECP CODAR project, and to check publication conditions.
- Publish mode: **metrics only**. The product publishes measured metrics, never a field or a reconstruction.
- Not covered: the other fields of the snapshot, the logarithmic version of the density, other snapshots or cosmologies.
- Declared in `data-pipeline/pipeline/cases/nyx.py`, read by `data-pipeline/pipeline/datasets/sdrbench.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
