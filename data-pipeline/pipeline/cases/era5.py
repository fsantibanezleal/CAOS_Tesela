"""era5: the 2 m temperature of ERA5 on WeatherBench 2's 64 x 32 equiangular latitude-longitude grid (Copernicus licence, no poles,
6-hourly). The domain weights each value by the cosine of its latitude. The split is by time: 1979-2015 train, 2016-2017
validation, 2018-2022 test; 36 held-out fields are chosen by a step over the test steps. The Lorenzo predictor is defined on
regular grids, so the sphere grid is measured with the three conserving methods."""
from __future__ import annotations

from ..datasets.weatherbench2 import WeatherBench2Reader
from .base import BOUNDS, Case, declared, make_expect

CASE = Case(
    id="era5",
    title={"en": "ERA5 2 m temperature", "es": "Temperatura a 2 m de ERA5"},
    category={"en": "Reanalysis on a sphere grid", "es": "Reanálisis en una malla esférica"},
    real_or_synthetic="real",
    dataset_id="wb2-era5-t2m",
    variable="2m_temperature",
    unit="K",
    domain_kind="latlon",
    shape=(32, 64),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("latlon"),
    expect=make_expect(declared("latlon")),
    publish="fields",
    reader=WeatherBench2Reader("2m_temperature"),
    weights="cos-latitude",
    split_spec={"policy": "temporal", "file": "era5/2m_temperature/.zarray",
                "train": ["1979-01-01", "2016-01-01"], "val": ["2016-01-01", "2018-01-01"], "test": ["2018-01-01", "2023-01-01"],
                "note": {
                    "en": "WeatherBench 2 ERA5, 64 x 32 grid, 6-hourly: 1979-2015 train, 2016-2017 validation, 2018-2022 test (2022 ends at the last step before 2023-01-01). 36 held-out fields: a constant step over the test time steps.",
                    "es": "ERA5 de WeatherBench 2, malla de 64 x 32, cada 6 horas: 1979-2015 entrenamiento, 2016-2017 validación, 2018-2022 prueba (2022 termina en el último paso antes de 2023-01-01). 36 campos reservados: un paso constante sobre los pasos de tiempo de prueba."}},
)
