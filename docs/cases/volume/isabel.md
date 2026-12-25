# Case `isabel`, pressure of Hurricane ISABEL

- **Category:** `volume` (three-dimensional field from a simulation)
- **Source:** real dataset, [SDRBench](https://huggingface.co/datasets/sdrbench/hurricane-isabel) distribution of the Hurricane Isabel simulation (NCAR, Weather Research and Forecasting model, released for the IEEE Visualization 2004 contest)
- **One line:** the pressure field at time step 48 of a simulated hurricane, 100 levels by 500 by 500 cells, measured in blocks of 100 by 125 by 125.

## Why this case exists

Hurricane Isabel was the strongest storm of the 2003 Atlantic season, and the US National Center for Atmospheric Research simulated it with the WRF model. Whoever studies storms stores many time steps of volumes like this one and cares about the structure of the pressure around the eye and that zone sums, used to average, do not drift.

On the coverage axes this is the atmospheric volume: smooth in the large, but with a flat region introduced by the file itself, and with both positive and negative values. The grid is also anisotropic, a thin vertical direction against two wide horizontal ones, which the other volumes do not have.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/sdrbench-isabel.json`: one raw float32 file, `Pf48` (pressure at time step 48), 100,000,000 bytes, with SHA-256 |
| Field | pressure, float32, order (z, y, x), time step 48 |
| Index rule | the volume is cut into blocks of 100x125x125 in C order of the block grid; a sample is a block, 16 blocks |
| Unit | Pa (as the source record states; the contest page prints no unit for this variable) |
| Spacing and weights | unit spacing, weight 1 per cell, although the physical cells are about 4.28 km by 4.0 km by 0.198 km (domain 2,139 km east to west at the southern edge, 1,741 km at the northern, 2,004 km north to south, 19.8 km high) |
| Regions | blocks of 16 per axis, 7 by 8 by 8 = 448 per sample; those at the far edges are smaller because 100 and 125 are not multiples of 16 |
| Split | spatial, mid plane of axis 1: the lower blocks give 7 training and 1 validation, the 8 upper blocks are test and all evaluated (indices 8 to 15) |
| Training range | -3411.74 to 2375.92 Pa, so R = 5787.66 Pa (mean 194.0, standard deviation 417.8) |
| Bound `e1e-2` | eps = 57.88 Pa; tau = 2370.6 |
| Bound `e1e-3` (default) | eps = 5.788 Pa; tau = 237.1 |
| Bound `e1e-4` | eps = 0.5788 Pa; tau = 23.71 |

The contest names WRF as the origin of the data. The description of the WRF research solver (Skamarock et al. 2008, equations 2.6, 2.7 and 2.10) writes conservation of dry-air mass and potential temperature and the equation of state:

```math
\partial_t\mu+\nabla\cdot\mathbf V=0,\qquad \partial_t\Theta+\nabla\cdot(\mathbf V\theta)=F_\Theta,\qquad p=p_0\Big(\frac{R_d\theta}{p_0\alpha}\Big)^{\gamma}.
```

Whether the 2003 run used exactly this solver version is not stated by the sources read, so these are the published equations of the model and not a transcription of the run. A codec keeps $`\max_i|v_i-p_i|\le\varepsilon`$ and $`|\sum_{i\in R}(v_i-p_i)|\le\tau`$. Tau is set from the weight of a full block of 4,096 cells, also for the smaller edge blocks.

## Expected results

The pressure is smooth in the large, so neighbouring cells differ little except near the storm. The distributed file fills the background where there is ground with zero in place of the special value of the original, which makes a flat region at a value unrelated to the atmosphere around it. A predictor or transform can code a flat patch cheaply, but the edge between the flat region and the field is a step, which is what a smooth description handles worst.

At `e1e-2` eps is 57.9 Pa against a standard deviation of 418 Pa; at `e1e-4` it is 0.58 Pa. Because the grid carries no spacing, the integral over a block is a **sum of pressures in index units**, not a mass of air nor a force. The two halves of the volume do not contain the same thing, since the storm does not fill the volume uniformly, so the training range of the lower half need not describe the upper half and the medians should be read with that in mind.

All eight evaluated blocks come from one time step. Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site; only methods that run on three-dimensional grids have values here.

## Validation anchor

- **Source integrity:** size and SHA-256 of the file are verified at ingestion.
- **Split:** `data/splits/isabel.json` cuts at the mid plane of axis 1, which keeps test blocks away from training blocks without making them independent.
- **Physics:** no conservation property can be checked from one pressure field.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: **none stated** for redistributing the fields. SDRBench asks to cite Zhao et al. ([arXiv:2101.03201](https://doi.org/10.48550/arXiv.2101.03201)), acknowledge the dataset source and the DOE NNSA ECP CODAR project and check publication conditions; the data are courtesy of NCAR and the US National Science Foundation.
- Publish mode: **metrics only**, never a field or a reconstruction.
- The zero-filled ground is a property of the distributed file: it does not represent the atmosphere.
- Not covered: the other twelve variables, the other 47 hourly steps.
- Declared in `data-pipeline/pipeline/cases/isabel.py`, read by `data-pipeline/pipeline/datasets/sdrbench.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
