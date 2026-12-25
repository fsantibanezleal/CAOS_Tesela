# Case `trl2d`, turbulent radiative layer in two dimensions

- **Category:** `regular-grid` (simulation on a uniform grid)
- **Source:** real dataset, [The Well](https://huggingface.co/datasets/polymathic-ai/turbulent_radiative_layer_2D) (Polymathic AI), collection `turbulent_radiative_layer_2D`, simulated with Athena++
- **One line:** the gas density of a radiatively cooling shear layer between cold dense gas and hot dilute gas, on a 128 by 384 grid.

## Why this case exists

In the gas around galaxies and in the interstellar medium, clouds of cold dense gas move through a hot dilute gas. At the interface the Kelvin-Helmholtz instability produces turbulence that mixes the two phases. The intermediate gas formed this way is not in thermal equilibrium, cools by radiation and joins the cold phase, so there is a net flux of mass from the hot side to the cold side. The case takes the density of that flow.

On the coverage axes this is the two-dimensional, uniform-grid case with a large dynamic range and strong spatial localization: the density spans from 0.32 to 196.39 in code units over the training selection, more than two orders of magnitude, and the structure sits in the mixing layer and not across the whole domain. It is also the one case of the ten whose value range is set by a contrast between two phases of one flow, which is what makes a bound expressed as a fraction of the range behave very differently in the two halves of the domain.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/the-well-trl2d.json`: 27 HDF5 files (train, valid, test folders, one file per cooling time), 7,851,737,088 bytes, each with a SHA-256 |
| Field | `t0_fields/density`, shape (trajectory, time, x, y) |
| Index rule | `index = trajectory * n_time + time`, 101 time steps per trajectory |
| Grid | 128 by 384 values, stored in the order x by y, over x in [-0.5, 0.5] and y in [-1, 2] |
| Precision | float32 |
| Unit | code units (the simulation is dimensionless) |
| Spacing and weights | uniform spacing read from the coordinates in the file (a non-uniform axis is refused); weight of a value is the cell area, about 6.17e-5 (code length squared), as the tolerance of the case implies |
| Regions | blocks of 16 by 16 values, 8 by 24 = 192 regions |
| Split | official folders: 7,272 training, 909 validation, 909 test; 36 evaluated fields (time steps 25, 50, 75 and 100 of the nine test trajectories) |
| Training range | 0.3217 to 196.3853, so R = 196.0636 |
| Bound `e1e-2` | eps = 1.961; tau = 3.096e-4 |
| Bound `e1e-3` (default) | eps = 0.1961; tau = 3.096e-5 |
| Bound `e1e-4` | eps = 0.01961; tau = 3.096e-6 |

The equations of the dataset page and of Ohana et al. (2024, appendix C.15) are those of a compressible fluid with an energy sink,

```math
\partial_t\rho+\nabla\cdot(\rho\mathbf v)=0,\qquad \partial_t(\rho\mathbf v)+\nabla\cdot(\rho\mathbf v\mathbf v+P)=0,\qquad \partial_t E+\nabla\cdot\big((E+P)\mathbf v\big)=-\frac{E}{t_{\rm cool}},
```

with $`E=P/(\gamma-1)`$ and $`\gamma=5/3`$, periodic in x and with zero gradient in y. A codec is asked to keep, for the original field $`u`$ and the recovered field $`v`$,

```math
\max_i |v_i-u_i|\le\varepsilon,\qquad \Big|\sum_{i\in R} w_i v_i-\sum_{i\in R} w_i u_i\Big|\le\tau \quad\text{for every region } R,
```

where $`\varepsilon`$ is the bound times $`R`$ and $`\tau = 0.01\,\varepsilon\,W`$, with $`W`$ the area of a region of 256 cells. The second condition is the one the conserving methods certify: the region sum is the mass per unit depth of that block of gas.

## Expected results

The dataset holds nine cooling times (0.03, 0.06, 0.1, 0.18, 0.32, 0.56, 1.00, 1.78 and 3.16), and each trajectory runs from t = 0 to t = 159.7033 in steps of 1.597033, so the 36 evaluated fields sample both the growth of the instability and the developed mixing layer across a wide span of cooling strengths.

A codec meets two regimes in one array. Away from the interface the gas is either dense and cold or dilute and hot, and the variation there is small compared with the range; inside the mixing layer turbulence produces structure at many scales, including intermediate densities that exist only there. The consequence of a range-relative bound is particular to this field: at the loosest bound, eps is about 1.96 code units, large against the dilute phase (the smallest density in the training data is 0.32) and small against the dense one. A reader should therefore look at how the hot side is rendered at `e1e-2` and compare it with `e1e-4`, not judge the three bounds by a single error figure.

The region integral is what makes the case more demanding than pointwise accuracy alone. Block sums of the dilute phase are small numbers, and tau is one hundredth of what eps would allow if every value of a block were off by eps in the same direction, so a codec whose errors have a sign bias over a block fails the integral while still passing the pointwise test. No rate, error or ranking is stated here: the measured values of each method are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site.

## Validation anchor

- **Source integrity:** ingestion refuses a file whose size or SHA-256 differs from the source record.
- **Split:** `data/splits/trl2d.json` uses the dataset's own folders, so every time step of a trajectory falls in one selection; its counts, disjointness and containment of the evaluated fields in the test selection are checked.
- **Physics:** mass conservation holds inside the solved equations. The boundaries in y let gas cross, so the total mass of the domain is not an invariant to test against. The integral checked for a recovered field is the integral of the original field over the same regions.
- **Field record:** each evaluated field is stored as raw float32 with the hash of the array, and a non-finite value is refused (see the [contract catalog](../../contracts/catalog.md), `field-record`).

## Notes

- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribution: Ohana et al., The Well: a Large-Scale Collection of Diverse Physics Simulations for Machine Learning, NeurIPS 2024 Datasets and Benchmarks ([arXiv:2412.00568](https://doi.org/10.48550/arXiv.2412.00568)). Publish mode: fields, so the case bundle holds fields and recoveries.
- The dataset also carries pressure and velocity; the case codes the density only, so conservation of momentum or energy is not tested.
- The simulations' own paper (Fielding et al. 2020) describes a three-dimensional setup; the case uses the two-dimensional collection.
- Read by `data-pipeline/pipeline/datasets/the_well.py` and declared in `data-pipeline/pipeline/cases/trl2d.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
