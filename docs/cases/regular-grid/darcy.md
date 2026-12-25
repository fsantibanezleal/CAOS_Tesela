# Case `darcy`, pressure of a flow through a random porous medium

- **Category:** `regular-grid` (simulation on a uniform grid)
- **Source:** real dataset, [PDEBench](https://darus.uni-stuttgart.de/dataset.xhtml?persistentId=doi:10.18419/darus-2986) two-dimensional Darcy flow with beta = 1.0 (University of Stuttgart, DaRUS)
- **One line:** the steady pressure that a constant source produces on the unit square when the permeability is random, one independent draw per field, 128 by 128 values.

## Why this case exists

A fluid crosses a porous medium whose permeability varies from point to point, and in steady state the pressure is fixed by that permeability and by the source. Anyone who simulates aquifers, reservoirs or porous fills needs many draws of the permeability to measure uncertainty, and each draw leaves a pressure field to store and revisit.

On the coverage axes this is the smooth, elliptic, two-dimensional case. The samples are independent fields with no time order, so nothing a codec could exploit between consecutive samples exists here, and a codec is judged only on what it does inside one field. It is the control on the easy side of the set: if a method does badly on a smooth steady pressure, the cause is in the method, not in turbulence or a discontinuity.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/pdebench-darcy.json`: one file, `2D_DarcyFlow_beta1.0_Train.hdf5`, 1,310,724,488 bytes, with MD5 and SHA-256 |
| Field | dataset `tensor`, the solution of each draw; `nu`, the permeability of the draw, is not coded |
| Index rule | a sample is a draw; 10,000 draws per file |
| Grid | 128 by 128 values on the unit square, stored x by y |
| Unit | dimensionless |
| Spacing and weights | spacing from `x-coordinate` and `y-coordinate` (a non-uniform axis is refused); weight of a value is the cell area, about 6.10e-5 |
| Regions | blocks of 16 by 16 values, 64 regions |
| Split | contiguous in file order: 8,000 training, 1,000 validation, 1,000 test; 36 evaluated draws from index 9000 at a step of 27 |
| Training range | 0.000178 to 1.2352, so R = 1.2350 (mean 0.161, standard deviation 0.141) |
| Bound `e1e-2` | eps = 0.01235; tau = 1.930e-6 |
| Bound `e1e-3` (default) | eps = 0.001235; tau = 1.930e-7 |
| Bound `e1e-4` | eps = 0.0001235; tau = 1.930e-8 |

The dataset paper (Takamoto et al. 2022, equations 13 to 15) states the problem as

```math
-\nabla\cdot\big(a(x)\,\nabla u(x)\big)=\beta,\quad x\in(0,1)^2,\qquad u=0 \text{ on the boundary},
```

and obtains $`u`$ by evolving $`\partial_t u-\nabla\cdot(a\nabla u)=\beta`$ from a random initial field until the steady state. Here $`a`$ is the permeability and $`\beta`$ the constant source (1.0 in the file used). What the case adds is the quantity kept per region $`R`$, with $`w_i`$ the cell area,

```math
I_R(v)=\sum_{i\in R}w_i v_i,\qquad |I_R(v)-I_R(u)|\le\tau,\qquad \max_i|v_i-u_i|\le\varepsilon .
```

## Expected results

The pressure is smooth, so neighbouring values are close to one another and a predictor or a transform has little to correct. The loosest bound therefore asks for little beyond the large-scale shape, and each tenfold tightening asks for more of the fine structure that the irregular permeability leaves in the solution. Because the boundary is held at zero, the values near the edges of the square are small compared with the range (the training minimum is 0.000178), so the same eps is, relatively, far looser there than in the interior.

The region integral has a plain reading in this case. Its sum of pressure times cell area is **not** a conserved quantity of the elliptic problem; it is a budget of pressure per block, kept so that an analyst who averages the pressure by zone gets the same average as from the original. What makes it demanding is that tau is one hundredth of what eps would allow over 256 cells, so errors that lean the same way over a block fail it even though each of them is inside eps. A smooth field is where such a lean is most likely to go unnoticed by eye.

The measured rates and errors of the methods are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site. Look there at how the cost grows from one bound to the next and at which methods keep the integral.

## Validation anchor

- **Source integrity:** the file is checked against the size and checksums of the source record at ingestion.
- **Split:** `data/splits/darcy.json` cuts the draws in file order. The draws are independent, so cutting in order leaks nothing from one selection to another; the counts, disjointness and the containment of the evaluated draws in the test selection are checked.
- **Field:** the problem fixes the value on the boundary at zero; it is a property of the source, not a check the pipeline runs. No conservation law applies to the region sum.
- **Field record:** each evaluated field is stored as a raw array with its hash and refused if a value is not finite (`field-record` in the [contract catalog](../../contracts/catalog.md)).

## Notes

- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), stated by the DaRUS record ([doi:10.18419/darus-2986](https://doi.org/10.18419/DARUS-2986)); the PDEBench code is under MIT, which is a different thing. Publish mode: fields.
- Cite: Takamoto et al., PDEBench: An Extensive Benchmark for Scientific Machine Learning, NeurIPS 2022 Datasets and Benchmarks ([arXiv:2210.07182](https://doi.org/10.48550/arXiv.2210.07182)).
- One value of beta and one kind of random permeability are used. The learning task of the dataset (pressure from permeability) is not the task here.
- Declared in `data-pipeline/pipeline/cases/darcy.py`, read by `data-pipeline/pipeline/datasets/pdebench.py` (flat layout).

See also the [case index](../../cases.md) and the [coverage page](../README.md).
