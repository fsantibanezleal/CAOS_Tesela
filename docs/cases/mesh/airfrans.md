# Case `airfrans`, pressure around airfoils on unstructured meshes

- **Category:** `mesh` (simulation on an unstructured mesh)
- **Source:** real dataset, [AirfRANS](https://github.com/Extrality/AirfRANS) (ISIR, Sorbonne Universite), steady Reynolds-averaged flows around airfoils solved with OpenFOAM
- **One line:** the kinematic pressure at the nodes of each simulation's own mesh, between 155,727 and 210,412 nodes.

## Why this case exists

Air flows around an airfoil at sea-level conditions and a Reynolds number of two to six million, so the boundary layer is turbulent. Whoever designs airfoils looks for the most lift per drag, and the pressure on and around the airfoil is where those forces come from. The dataset publishes one thousand simulations, each with its own airfoil, Reynolds number and angle of attack.

On the coverage axes this is the only case without a regular array. A codec cannot assume that a value has a left and a right neighbour, the sample changes geometry from one simulation to the next, and the quadrature weights differ by orders of size across one mesh. Methods built for arrays can still code the values as a sequence: Lorenzo takes them along a Morton (space-filling) curve of the node positions, and SZ3 and ZFP take that order or the one in which the file stores the nodes, chosen on validation fields at each bound.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/airfrans.json`: one archive, `Dataset.zip`, 10,029,067,577 bytes, with SHA-256 |
| Field | point field `p` of `<name>_internal.vtu` in the archive |
| Index rule | the official `full` task's train list followed by its test list, in the order of `manifest.json`; a sample is one simulation |
| Mesh | a C-shaped mesh of quadrilaterals per simulation, 155,727 to 210,412 nodes (median 180,583) and 154,637 to 208,955 cells (median 179,322), covering about 6.4 m along the flow by 3.2 m across for a chord of 1 m |
| Unit | m2/s2 (pressure divided by density) |
| Weights | lumped nodal area: a third of the area of the triangles at each node, after splitting each quadrilateral along its shorter diagonal |
| Regions | leaves of a k-d tree over the node positions, at most 256 nodes each |
| Split | official: 720 training, 80 validation (the last 10 % of the train list), 200 test; 36 evaluated simulations from index 800 at a step of 5 |
| Training range | -97490.15 to 4385.94, so R = 101876.08 (mean -452.4, standard deviation 2963.3) |
| Bound `e1e-2` | eps = 1018.8; tau = 13.86 |
| Bound `e1e-3` (default) | eps = 101.9; tau = 1.386 |
| Bound `e1e-4` | eps = 10.19; tau = 0.1386 |

The values of tau above are those of the bundled mesh: tau is computed on each mesh from the weight of its heaviest region, so it differs between simulations.

With a Mach number below 0.3 the flow is treated as incompressible and the paper (Bonnet et al. 2022, equations 1 and 2) solves, with $`\nu_t`$ from the k-omega SST model,

```math
\partial_i\bar u_i=0,\qquad \partial_j(\bar u_i\bar u_j)=-\partial_i\Big(\frac{\bar p}{\rho}\Big)+(\nu+\nu_t)\,\partial^2_{jj}\bar u_i .
```

The case codes $`p=\bar p/\rho`$. What a codec keeps is $`\max_i|v_i-p_i|\le\varepsilon`$ and $`|\sum_{i\in R}a_i(v_i-p_i)|\le\tau`$, with $`a_i`$ the lumped area of node $`i`$.

## Expected results

The pressure is nearly uniform far from the airfoil and varies strongly at the leading edge and on the suction side, and the nodes are concentrated where it varies. Two consequences follow. First, the range is set by the suction peak (down to -97,490), far from the typical value (standard deviation 2,963), so at `e1e-2` eps is 1,019, about a third of a standard deviation and large against the gentle pressure toward the outer boundary of the files. Second, most nodes sit where the field changes, so the error budget is spent mainly near the airfoil.

The region integral is **not** a force on the airfoil and not a conserved quantity: it is a budget of the reduced pressure per region, in m4/s2. What makes it hard is the spread of weights. The regions have equal node counts but very unequal areas: a region near the wall covers a tiny area, one near the outer boundary a large one. The tolerance follows the heaviest region, so light regions near the airfoil are held only loosely by it while the heavy far-field regions, where nodes are few per unit area, decide the tolerance.

Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site. SPERR, the patch methods, the convolutional tokenizers, the autoencoder predictor and the certified recovery over SZ3 say on this case that they do not apply. When reading the rows of the predictors and ZFP, keep in mind that they see a sequence and not the plane.

## Validation anchor

- **Source integrity:** size and SHA-256 of the archive are verified at ingestion.
- **Split:** `data/splits/airfrans.json` keeps the dataset's own lists; simulations are independent units; counts, disjointness and containment are checked.
- **Mesh:** each sample's weights are computed from its own triangles; the domain is part of the description's input.
- **Physics:** no conservation law applies to the pressure budget.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/), **share-alike**: an adaptation of the database that is used publicly stays under the ODbL. Publish mode: fields, with the notice "Contains information from AirfRANS (Bonnet et al., NeurIPS 2022 Datasets and Benchmarks, arXiv:2212.07564), made available under the Open Database License (ODbL) 1.0." Whether trained model weights fall under the licence is not settled by its text and is not claimed.
- **Clipped mesh:** the paper simulates out to 200 chords with 250,000 to 300,000 cells ([arXiv:2212.07564](https://doi.org/10.48550/arXiv.2212.07564)); the published files hold quadrilaterals only, clipped to the box above. The "outer boundary" in this page is the boundary of the clipped files, not of the computation.
- Not covered: the other tasks of the dataset (scarce data, extrapolation in Reynolds number or angle), velocity and turbulent viscosity, or lift and drag.
- Declared in `data-pipeline/pipeline/cases/airfrans.py`, read by `data-pipeline/pipeline/datasets/airfrans.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
