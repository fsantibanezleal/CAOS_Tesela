# Case `cavity`, velocity in a lid-driven cavity

- **Category:** `regular-grid` (simulation on a uniform grid)
- **Source:** real dataset, [CFDBench](https://huggingface.co/datasets/chen-yingfa/CFDBench) lid-driven cavity, interpolated to a 64 by 64 grid, solved by its authors with ANSYS Fluent
- **One line:** the horizontal velocity u of a fluid in a closed container whose lid slides, one field per time step of many runs.

## Why this case exists

A fluid fills a closed rectangular container whose lid slides at constant speed and drags the fluid by viscosity until a main vortex and corner vortices form. It is a standard test problem of computational fluid dynamics, with uses such as surface coating and wind-driven ocean flow. Sets of runs that differ in lid speed, fluid and container are a common source of data for machine learning on flows, and they are a lot of fields to keep.

On the coverage axes this is the small grid (4,096 values) with a boundary layer, where a narrow region next to the lid holds most of the change, and it is the one case whose runs differ in the very conditions that set the scale of the field. It is also the case stored in double precision, so the lossless reference and every rate are read against 64 bits per value and not 32.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/cfdbench-cavity.json`: one archive, `cavity.zip`, 786,403,674 bytes, with SHA-256 |
| Field | `u.npy` of each case folder, shape (time, y, x); `v.npy` is not coded |
| Index rule | cases in the order the archive lists their `u.npy` members, then time step; a different number of steps per run; 0.1 s between frames (paper) |
| Grid | 64 by 64 values, first axis y, the lid is the last row; the files carry no coordinates |
| Precision | float64 |
| Unit | m/s |
| Spacing and weights | unit spacing: weight 1 per cell, so the region integral is a sum over cells in index units |
| Regions | blocks of 16 by 16 values, 16 regions |
| Split | interleaved by whole flows within each kind: 9,804 training, 1,466 validation, 1,411 test time steps; 36 evaluated fields, three or four from one run of each of 10 test flows |
| Training range | -22.195 to 50.0 m/s, so R = 72.195 (mean 0.368, standard deviation 7.433) |
| Bound `e1e-2` | eps = 0.722 m/s; tau = 1.848 |
| Bound `e1e-3` (default) | eps = 0.0722 m/s; tau = 0.1848 |
| Bound `e1e-4` | eps = 0.00722 m/s; tau = 0.01848 |

The paper (Luo et al. 2023, equation 2) solves the incompressible Navier-Stokes equations,

```math
\partial_x u+\partial_y v=0,
```
```math
\partial_t u+u\,\partial_x u+v\,\partial_y u=-\tfrac1\rho\partial_x p+\tfrac\mu\rho\,(\partial_{xx}u+\partial_{yy}u),
```

with the matching equation for $`v`$, the lid at speed $`u_{\rm top}`$ and the other three walls at rest. The codec keeps $`\max_i|v_i-u_i|\le\varepsilon`$ and $`|\sum_{i\in R}(v_i-u_i)|\le\tau`$ per block.

## Expected results

The velocity is smooth inside the cavity and changes sharply in the thin layer next to the lid and at the corners, so the errors of a method are likely to be hardest to control there. The other difficulty is the scale. The range of -22.195 to 50 m/s is set by the fastest runs, while the lid speeds run from 1 to 50 m/s. At the loosest bound eps is 0.72 m/s, a large part of the velocity of a slow run. A reader comparing runs should keep in mind that the same eps is a different accuracy for each.

The region quantity is **not** physical here. The grid has no coordinates, so the sum over a block of cells is not a mass, an energy or a flux; it is a sum of velocities in index units. The reason to keep it is to hold the average of each zone, and the difficulty is the same sign bias as elsewhere: tau is one hundredth of eps times 256 cells. The physical size of a cell is the length and width of the container over 64, which changes from run to run and can differ between the two directions, and the case grid does not carry it.

Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site. The frames of a run resemble each other and the 36 fields come from 10 flows, three or four from each, so read the medians with that in mind. The parameters are sampled densely, so a learned method interpolates between neighbours here: up to a scale, the closest training field to an evaluated one differs from it by 0.2 to 4.6 percent (relative L2) in the square containers and by 29 to 39 percent in the two of another shape.

## Validation anchor

- **Source integrity:** size and SHA-256 of the archive are verified at ingestion.
- **Split:** `data/splits/cavity.json` takes whole flows at fixed positions within each kind (boundary conditions, geometries, fluid properties), one of every ten to validation and one to test, so each selection holds all three kinds. The 158 runs are 108 flows: the dataset varies density and viscosity apart, while the velocity depends on them only through the Reynolds number $`\mathrm{Re}=\rho\,u_{\rm top}L/\mu`$, with $`L`$ the width, so 30 flows appear in two to six runs, exact copies or copies up to a scale. All runs of a flow go to one selection and only its first run is evaluated. A split by runs would have trained on copies of evaluated fields. `tests/contracts/test_split_coverage.py` reads the archive and checks it; the counts, disjointness and containment are checked too.
- **Physics:** the flow is incompressible, but the case codes only u, so the divergence condition cannot be checked on a recovered field.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0), as the tag of the Hugging Face repository states; it is a software licence applied to data, with attribution and notice. Publish mode: fields.
- Cite: Luo, Chen and Zhang, CFDBench ([arXiv:2310.05963](https://doi.org/10.48550/arXiv.2310.05963)).
- **Lid velocity of the geometry runs:** the metadata of the 24 runs that vary the geometry declare a lid speed of 1 m/s, a density of 100 and a viscosity of 0.1, while the last row of every one of their fields reads 10.0 m/s, the speed of the paper's baseline run (density 1 kg/m3, viscosity 1e-5 Pa s). In the other 134 runs the declared speed agrees with the fields. The product follows the paper and the fields.
- Each cell of the dataset is the average of the solver points that fall in it, with empty cells filled from their neighbours.
- Declared in `data-pipeline/pipeline/cases/cavity.py`, read by `data-pipeline/pipeline/datasets/cfdbench.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
