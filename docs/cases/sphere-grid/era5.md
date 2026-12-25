# Case `era5`, ERA5 air temperature at 2 m on a sphere grid

- **Category:** `sphere-grid` (reanalysis on a latitude-longitude grid)
- **Source:** real dataset, the ECMWF ERA5 reanalysis regridded by [WeatherBench 2](https://weatherbench2.readthedocs.io/en/latest/data-guide.html) (Google Research)
- **One line:** the air temperature two metres above the ground on a 32 by 64 equiangular grid without poles, one global field every six hours.

## Why this case exists

The 2 m temperature is among the most consulted variables of a reanalysis, which blends observations from all over the world with a forecast model into a coherent state of the atmosphere. Whoever trains or evaluates weather and climate models handles decades of global fields every six hours and needs reduced copies that do not move any point beyond a bound and that keep area-weighted zone means within a tolerance, because a biased regional mean contaminates a climate diagnostic.

On the coverage axes this is the curved domain: values on a latitude-longitude grid whose cells have different areas, so the region integral weighs each value by its cell. It is also the smallest field of the ten (2,048 values), which makes any per-field side information, such as a per-region offset or anchor, weigh more in bits per value than on any other case.

## Formalization

| Item | Value |
|---|---|
| Source record | `data/sources/wb2-era5-t2m.json`: 951 files (the Zarr store of `2m_temperature` with its coordinates), 542,695,229 bytes, each with MD5 and SHA-256 |
| Field | `2m_temperature`, stored (time, longitude, latitude), read as (time, latitude, longitude) |
| Index rule | a sample is a time step, 6-hourly from 1959-01-01 |
| Grid | 32 latitudes by 64 longitudes, equiangular, without poles |
| Precision | float32 |
| Unit | K |
| Spacing and weights | weight of a value is the solid angle of its cell, $`w_i=\cos\varphi_i\,\Delta\varphi\,\Delta\vartheta`$ (steradians); relative, no radius of the Earth enters |
| Regions | blocks of 16 by 16 values, 2 by 4 = 8 regions |
| Split | by time: 54,056 training steps (1979-2015), 2,924 validation (2016-2017), 7,304 test (2018-2022); 36 evaluated steps from index 86200 at a step of 202 samples |
| Training range | 196.04 to 321.94 K, so R = 125.90 K (mean 278.56, standard deviation 20.93) |
| Bound `e1e-2` | eps = 1.259 K; tau = 0.01978 K sr |
| Bound `e1e-3` (default) | eps = 0.1259 K; tau = 0.001978 K sr |
| Bound `e1e-4` | eps = 0.01259 K; tau = 0.0001978 K sr |

The variable is not the solution of an equation the case solves: it is an analysed parameter of ERA5 (ECMWF parameter 2t, identifier 167). What a codec keeps of the original $`T`$ and recovered $`v`$ is

```math
\max_i|v_i-T_i|\le\varepsilon,\qquad \Big|\sum_{i\in R}w_i(v_i-T_i)\Big|\le\tau .
```

Because the weights vary with latitude, the weight of a block differs between blocks, and $`\tau=0.01\,\varepsilon\,W`$ takes $`W`$ as the weight of the **heaviest** region.

## Expected results

The field is smooth at large scales and carries fine structure along coasts, mountains and the edge of sea ice, where temperature changes over a few cells of this coarse grid. The bounds are fractions of the whole range from the coldest to the warmest value, so at `e1e-2` a value may move by 1.26 K, which is large for a climate diagnostic, and at `e1e-4` by 0.0126 K. A grid of 5.6 degrees is coarse, so neighbouring values differ more than they would on a fine grid, and a method that relies on smoothness between neighbours has less of it here.

The region sum is an area-weighted mean up to a constant, not an energy or a heat content (those would need density and specific heat). It is the quantity users want preserved, but it is the strict part: tau falls with the bound while the sum collects errors of up to 256 cells, and near the poles cells weigh little while the same 16 by 16 block near the equator weighs most. A single tolerance, set by the heaviest block, is therefore loose for the light blocks and tight for the heavy ones.

Measured rates and errors are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site. The predictors, ZFP and SPERR run on this grid as on a regular one; the certified recovery over SZ3 does not.

## Validation anchor

- **Source integrity:** every one of the 951 files is checked by size, MD5 and SHA-256 at ingestion.
- **Split:** `data/splits/era5.json` splits by time, so no test field comes before a training field and neighbouring times, strongly alike, never straddle selections; counts, disjointness and containment are checked. The 36 evaluated steps are more than seven weeks apart.
- **Physics:** no conservation law is checked. The data are a reanalysis, not a conservative simulation.
- **Field record:** `field-record` in the [contract catalog](../../contracts/catalog.md).

## Notes

- Licence: [Licence to Use Copernicus Products](https://apps.ecmwf.int/datasets/licences/copernicus/). Publish mode: fields, with this notice: "Contains modified Copernicus Climate Change Service information 2026. Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains."
- Cite: ERA5 (Hersbach et al. 2020, Q. J. R. Meteorol. Soc. 146, 1999-2049) and WeatherBench 2 (Rasp et al. 2024, [doi:10.1029/2023MS004019](https://doi.org/10.1029/2023MS004019)).
- The first and last rows of the grid are near 90 degrees but not at them. Other variables, pressure levels, finer grids and forecasting are not covered.
- Declared in `data-pipeline/pipeline/cases/era5.py`, read by `data-pipeline/pipeline/datasets/weatherbench2.py`.

See also the [case index](../../cases.md) and the [coverage page](../README.md).
