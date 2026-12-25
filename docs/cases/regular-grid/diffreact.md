# Case `diffreact`, activator of a reaction-diffusion system

- **Category:** `regular-grid` (simulation on a uniform grid)
- **Source:** real dataset, [PDEBench](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi:10.18419/darus-2986) two-dimensional diffusion-reaction (University of Stuttgart, DaRUS)
- **One line:** the activator of a FitzHugh-Nagumo system started from random noise, 128 by 128 values, 101 time steps per trajectory.

## Why this case exists

Two substances that diffuse and react with each other, an activator and an inhibitor, form patterns, spots and fronts that emerge from an initial noise. It is a model for biological pattern formation, and the dataset paper treats it as a demanding problem because the two variables are coupled non-linearly. People who explore such systems run many simulations from different initial noises and compare the patterns, which leaves many fields to store.

On the coverage axes this is the two-dimensional case with fine structure and changes of sign over short distances, and with the widest gap between the size of the range and the size of typical values. It is the case that tests what a range-relative bound means when most values are small.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/pdebench-diffreact.json`: one file, `2D_diff-react_NA_NA.h5`, 13,243,560,688 bytes, with MD5 and SHA-256 |
| Field | `data` of each trajectory group, channel 0 (activator); channel 1 is the inhibitor, not coded |
| Index rule | `index = trajectory * n_time + time`, 1,000 trajectories of 101 steps |
| Grid | 128 by 128 values, stored x by y, over (-1, 1) on each side (paper) |
| Unit | dimensionless |
| Spacing and weights | spacing from the file's coordinates; weight of a value is the cell area, about 2.441e-4 |
| Regions | blocks of 16 by 16 values, 64 regions |
| Split | by trajectory in file order: 80,800 training, 10,100 validation, 10,100 test fields; 36 evaluated fields from index 90900 at a step of 280 |
| Training range | -5.280 to 5.258, so R = 10.538 (mean -0.031, standard deviation 0.144) |
| Bound `e1e-2` | eps = 0.1054; tau = 6.586e-5 |
| Bound `e1e-3` (default) | eps = 0.01054; tau = 6.586e-6 |
| Bound `e1e-4` | eps = 0.001054; tau = 6.586e-7 |

The paper (Takamoto et al. 2022, equations 24 to 26) couples the activator $`u`$ and inhibitor $`v`$:

```math
\partial_t u=D_u(\partial_{xx}u+\partial_{yy}u)+R_u,\quad \partial_t v=D_v(\partial_{xx}v+\partial_{yy}v)+R_v,
```
```math
R_u=u-u^3-k-v,\quad R_v=u-v,\quad k=5\times10^{-3},\ D_u=10^{-3},\ D_v=5\times10^{-3},
```

on $`(-1,1)^2`$ for $`t\in(0,5]`$, from standard normal noise, with no-flow boundaries, integrated by finite volumes and fourth-order Runge-Kutta. The paper simulates at 512 by 512 and reduces to 128 by 128. A codec keeps $`|v_i-u_i|\le\varepsilon`$ for every value and $`|\sum_{i\in R}w_i(v_i-u_i)|\le\tau`$ for every block $`R`$.

## Expected results

The thing to notice before reading any result is the ratio between the range and the typical size of the field: the training range is 10.54 while the standard deviation is 0.144. At `e1e-2`, eps is 0.105, about three quarters of a standard deviation, so the loosest bound is coarse for most of the pattern; at `e1e-4`, eps is 0.001. The extremes that stretch the range are consistent with the initial noise (unit-variance normal values over tens of thousands of fields reach about five), although the field statistics were not separated by time step to confirm it.

The samples are unlike one another in structure. Early steps are close to noise, which offers little for a predictor or a transform to exploit, and later steps carry organized patterns with sign changes over short distances. The evaluated fields are picked at a step of 280 samples from the test trajectories, so they fall at different time steps.

The region integral is **not** a conserved quantity: the reaction creates and destroys activator. It is a budget per block, the mean activator per zone that an analyst uses to describe the pattern. Because the field changes sign, block sums cancel and are small relative to the values that make them, while tau stays proportional to eps and the block area. A method must therefore keep the signed errors of a block from accumulating even where the values themselves are large.

Measured rates and errors of the methods are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site; the comparison with the smoother cases is the thing to look at there.

## Validation anchor

- **Source integrity:** size and checksums of the file are verified at ingestion.
- **Split:** `data/splits/diffreact.json` cuts by trajectory in file order, so no near-identical neighbouring steps cross selections; counts, disjointness and containment are checked.
- **Physics:** there is no conservation law for the activator; no independent physical check exists for this case beyond the checks on the data.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (DaRUS record, [doi:10.18419/darus-2986](https://doi.org/10.18419/DARUS-2986)). Publish mode: fields.
- Cite: Takamoto et al. ([arXiv:2210.07182](https://doi.org/10.48550/arXiv.2210.07182)).
- The file is the largest of the grid sources at 13.2 GB.
- Not tested: the inhibitor, other parameters or boundary conditions, or a finer grid.
- Declared in `data-pipeline/pipeline/cases/diffreact.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
