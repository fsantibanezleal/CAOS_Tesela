# Cases

Tesela measures every method on ten public fields, each at three bounds (1e-2, 1e-3 and 1e-4 of the training value range), which gives thirty case variants. A case is one scalar field of one source, evaluated on held-out samples that are never used for fitting or tuning. The pages below say what each field is, where it comes from, why it is in the set and what a codec meets in it. No page states a measured rate, error or ranking: those are held in the method matrix (`data/derived/matrix.json`) and shown on the Benchmark page of the site.

## Categories

Categories group cases by the domain a codec receives, because the domain decides which methods can run at all and what the region integral means.

- **Simulation on a regular grid** (`cases/regular-grid/`). A uniform two-dimensional array with cell areas as weights. Every method can use neighbours, transforms and patches. The five cases differ in what is hard: a large contrast between two phases, a smooth elliptic solution, a moving front, fine sign-changing patterns, and a boundary layer on runs of different scales.
- **Reanalysis on a sphere grid** (`cases/sphere-grid/`). A latitude-longitude array whose cells have different areas, so the region integral weighs each value and the tolerance is set by the heaviest region. The lossless reference, Lorenzo, SZ3, ZFP and SPERR run here as they do on a regular grid; the certified recovery over SZ3 does not.
- **Simulation on an unstructured mesh** (`cases/mesh/`). Points and triangles with no array structure, a different mesh per sample. Lorenzo, SZ3 and ZFP code the values as a one-dimensional sequence, along a Morton (space-filling) curve or, for SZ3 and ZFP, in the order of the file where that is at least 0.5 percent shorter on validation fields; SPERR and the patch methods and convolutional tokenizers do not run. Weights are lumped nodal areas.
- **Volume from a simulation** (`cases/volume/`). Three-dimensional arrays cut into blocks. Patch-based and learned methods are measured on two-dimensional cases only. The source states no licence for redistributing the fields, so these publish metrics only. Their grids carry unit spacing, so region integrals are sums over cells in index units.

## The ten cases

| Case | Category | Field (unit) | Domain and shape | Source | Licence | Published |
|---|---|---|---|---|---|---|
| [trl2d](cases/regular-grid/trl2d.md) | regular grid | gas density (code units) | grid, 128 by 384 | The Well | CC BY 4.0 | fields |
| [darcy](cases/regular-grid/darcy.md) | regular grid | pressure (dimensionless) | grid, 128 by 128 | PDEBench | CC BY 4.0 | fields |
| [swe](cases/regular-grid/swe.md) | regular grid | water depth (m) | grid, 128 by 128 | PDEBench | CC BY 4.0 | fields |
| [diffreact](cases/regular-grid/diffreact.md) | regular grid | activator (dimensionless) | grid, 128 by 128 | PDEBench | CC BY 4.0 | fields |
| [cavity](cases/regular-grid/cavity.md) | regular grid | velocity u (m/s) | grid, 64 by 64 | CFDBench | Apache-2.0 tag | fields |
| [era5](cases/sphere-grid/era5.md) | sphere grid | 2 m temperature (K) | latitude-longitude, 32 by 64 | WeatherBench 2 (ERA5) | Copernicus, with notice | fields |
| [airfrans](cases/mesh/airfrans.md) | mesh | kinematic pressure (m2/s2) | triangle mesh, 155,727 to 210,412 nodes | AirfRANS | ODbL 1.0, share-alike | fields |
| [nyx](cases/volume/nyx.md) | volume | baryon density (mean-normalized) | blocks of 128x128x128 | SDRBench | none stated | metrics only |
| [miranda](cases/volume/miranda.md) | volume | density (dimensionless) | blocks of 128x128x128 | SDRBench | none stated | metrics only |
| [isabel](cases/volume/isabel.md) | volume | pressure (Pa) | blocks of 100x125x125 | SDRBench | none stated | metrics only |

See the [coverage page](cases/README.md) for the axis each case covers, which families of methods run on which domain and how to add a case. The data contracts the cases use (`source-manifest`, `split-manifest`, `field-record`) are in the [contract catalog](contracts/catalog.md).
