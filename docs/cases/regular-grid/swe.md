# Case `swe`, shallow water after a radial dam break

- **Category:** `regular-grid` (simulation on a uniform grid)
- **Source:** real dataset, [PDEBench](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi:10.18419/darus-2986) two-dimensional shallow water, radial dam break (University of Stuttgart, DaRUS), solved with the PyClaw finite-volume package
- **One line:** the water depth after a circular column of water is released into a flat pond, 128 by 128 values, 101 time steps per trajectory.

## Why this case exists

A column of water released at once spreads outward in a wave front. The shallow-water equations are the standard model of free-surface flow when the depth is small against the horizontal scale, and whoever models floods, tides or reservoir releases keeps thousands of states of such a surface. They care that no point of the depth strays beyond a bound and that the water volume of each zone stays that of the original.

On the coverage axes this is the two-dimensional case with a moving front on a flat background: a discontinuity-like structure that travels, surrounded by water near the rest level. It also is the one case of the grid group where the conserved region integral has a direct physical reading, water volume, so the region condition is not an abstract budget.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/pdebench-swe.json`: one file, `2D_rdb_NA_NA.h5`, 6,626,098,972 bytes, with MD5 and SHA-256 |
| Field | `data` of each trajectory group, channel 0 (water depth) |
| Index rule | `index = trajectory * n_time + time`, trajectories in the order of the group names, 101 time steps each |
| Grid | 128 by 128 values, stored x by y, over [-2.5, 2.5] on each side (paper) |
| Unit | depth in metres (`m` in the source record); the paper declares no length unit for the domain |
| Spacing and weights | spacing from `grid/x` and `grid/y`; weight of a value is the cell area, about 1.526e-3 in the file's length units squared |
| Regions | blocks of 16 by 16 values, 64 regions |
| Split | interleaved by whole flows: 74,437 training, 15,049 validation, 11,514 test fields; 36 evaluated fields, time steps 34, 67 and 100 of one trajectory of each of 12 test flows |
| Training range | 0.2559 to 2.0, so R = 1.7441 (mean 1.031, standard deviation 0.111) |
| Bound `e1e-2` | eps = 0.01744 m; tau = 6.813e-5 |
| Bound `e1e-3` (default) | eps = 0.001744 m; tau = 6.813e-6 |
| Bound `e1e-4` | eps = 0.0001744 m; tau = 6.813e-7 |

The dataset paper (Takamoto et al. 2022, equations 20 and 21) gives the system, with $`h`$ the depth, $`(u,v)`$ the velocities, $`g_r`$ gravity and $`b`$ the bathymetry:

```math
\partial_t h+\partial_x(hu)+\partial_y(hv)=0,
```
```math
\partial_t(hu)+\partial_x\big(u^2h+\tfrac12 g_r h^2\big)+\partial_y(uvh)=-g_rh\,\partial_x b,\qquad \partial_t(hv)+\partial_y\big(v^2h+\tfrac12 g_r h^2\big)+\partial_x(uvh)=-g_rh\,\partial_y b.
```

The initial condition is a circular bump: depth 2.0 inside a radius $`r`$ drawn uniformly in (0.3, 0.7) for each trajectory and 1.0 outside (the paper prints the inequality with $`r`$ and the distance exchanged; it is read here as its text says). The codec keeps the volume of each region $`R`$ with cell area $`w_i`$: $`|\sum_{i\in R}w_i(v_i-h_i)|\le\tau`$ together with $`\max_i|v_i-h_i|\le\varepsilon`$.

## Expected results

Most of the difficulty is at the front. At early time steps much of the pond has not yet been reached and sits flat at the rest level, which costs a codec little, while the wave front concentrates the variation in a thin ring that moves outward. The depth also drops below the outer level of 1.0 as the wave evolves (the smallest training value is 0.256), so the flat background is not the only regime. Across the three bounds, the question to watch is how sharply the front must be resolved: eps at `e1e-2` is about 1.7 cm on a depth of order one metre, at `e1e-4` about 0.17 mm.

The region integral is water volume, the quantity the first equation conserves. A scheme whose errors smooth the front tends to move water from one side of it to the other, and when the front crosses a block boundary that moves volume between regions. A small systematic offset over the flat part of a block also adds up over 256 cells. Tau is set at one hundredth of what eps would permit over a whole block, so both effects matter.

Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site; look there at the integral column for the methods that do not certify it. The 36 fields come from 12 flows, three from each, so read the medians with that in mind. The flows differ in one number, the radius of the dam, and the radii of the training side are close together, so a learned method interpolates between neighbours here. The training field closest to an evaluated one differs from it by 0.011 to 0.050 m at the worst value, 0.028 m in the median; for 4 of the 36 that is within the loosest bound, for none within the other two.

## Validation anchor

- **Source integrity:** size and checksums of the file are verified at ingestion.
- **Split:** `data/splits/swe.json` takes whole flows. Only the radius of the dam changes from one trajectory to another and the grid rounds it, so the 1,000 trajectories are 81 flows, each in 1 to 38 trajectories that are the same bit by bit; the dam covers 188 to 1,020 cells. In the order in which the flows appear in the file, of every seven the fourth goes to test and the sixth to validation, with all their trajectories and time steps: 58 flows train, 11 validate, 12 test, and only the first trajectory of a test flow is evaluated. A split by trajectories would have trained on a copy of every evaluated field. Ten of the 12 test radii lie between two training radii and the two largest lie above them. `tests/contracts/test_split_coverage.py` reads the file and checks it; the counts, disjointness and containment are checked too.
- **Physics:** the depth equation is a conservation law for the volume. The pipeline checks each recovered region volume against the original's, not against a total derived from the equation (the case says nothing about boundary flux).
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (DaRUS record, [doi:10.18419/darus-2986](https://doi.org/10.18419/DARUS-2986)). Publish mode: fields.
- Cite: Takamoto et al. ([arXiv:2210.07182](https://doi.org/10.48550/arXiv.2210.07182)).
- Only the depth channel is coded; the velocities would each be a description of their own. The bathymetry and the boundary conditions are those of the dataset, and the grid is not refined beyond 128 by 128.
- Declared in `data-pipeline/pipeline/cases/swe.py`; reader `data-pipeline/pipeline/datasets/pdebench.py` (trajectory layout).

See also the [case index](../../cases.md) and the [coverage page](../README.md).
