"""The reader of a WeatherBench 2 Zarr v2 store (data-pipeline/pipeline/datasets/weatherbench2.py): blosc chunks decoded,
the stored (time, longitude, latitude) order turned into the domain's (latitude, longitude), the coordinates and the time axis
read from their own arrays."""
from __future__ import annotations

import numpy as np
import pytest
from hostfiles import write_era5

from pipeline.datasets.weatherbench2 import WeatherBench2Reader


def store(tmp_path, **kw):
    root = tmp_path / "era5"
    field = write_era5(root, **kw)
    return root / "2m_temperature" / ".zarray", field


def test_the_samples_are_the_time_steps(tmp_path) -> None:
    path, _ = store(tmp_path, n_time=12)
    r = WeatherBench2Reader()
    assert r.n_samples(path) == 12 and r.group_sizes(path) == [1] * 12


def test_a_field_is_latitude_then_longitude_across_chunk_boundaries(tmp_path) -> None:
    path, field = store(tmp_path, n_time=12, n_lat=4, n_lon=8, chunk=5)
    got = WeatherBench2Reader().read(path, [11, 0, 5, 4, 10])  # the last chunk is partial; 4 and 5 straddle a boundary
    assert got.shape == (5, 4, 8) and got.dtype == np.float32
    for k, i in enumerate([11, 0, 5, 4, 10]):
        assert np.array_equal(got[k], field[i])


def test_one_known_value_is_at_its_latitude_and_longitude(tmp_path) -> None:
    path, field = store(tmp_path)
    r = WeatherBench2Reader()
    lat, lon = r.coordinates(path)
    i, j = int(np.argmin(np.abs(lat - lat[2]))), int(np.argmin(np.abs(lon - lon[6])))
    assert r.read(path, [3])[0, i, j] == field[3, 2, 6]


def test_the_domain_is_the_latlon_grid_of_the_store(tmp_path) -> None:
    path, _ = store(tmp_path, n_lat=4, n_lon=8)
    d = WeatherBench2Reader().domain(path)
    assert d.kind == "latlon" and d.shape == (4, 8)
    assert d.lat.shape == (4,) and abs(float(d.lat.min())) < 90 and float(d.lon[1] - d.lon[0]) == pytest.approx(45.0)
    w = d.weights()
    assert w.shape == (32,) and np.all(w > 0)


def test_times_are_hours_since_1959_and_the_range_is_found_by_date(tmp_path) -> None:
    # 6-hourly from 1959-01-01 00:00: day 365 of 1959 is 1960-01-01
    path, _ = store(tmp_path, n_time=12, start_hours=0)
    r = WeatherBench2Reader()
    assert str(r.times(path)[0]) == "1959-01-01T00:00" and str(r.times(path)[4]) == "1959-01-02T00:00"
    assert r.index_range(path, "1959-01-01", "1959-01-02") == (0, 4)
    assert r.index_range(path, "1959-01-02", "1959-01-03") == (4, 8)
    assert r.index_range(path, "1959-01-02", "1960-01-01") == (4, 12)


def test_an_index_outside_the_store_is_refused(tmp_path) -> None:
    path, _ = store(tmp_path, n_time=12)
    with pytest.raises(IndexError, match="12"):
        WeatherBench2Reader().read(path, [12])


def test_a_missing_chunk_names_the_file(tmp_path) -> None:
    path, _ = store(tmp_path, n_time=12, chunk=5)
    (path.parent / "1.0.0").unlink()
    with pytest.raises(FileNotFoundError, match=r"1\.0\.0"):
        WeatherBench2Reader().read(path, [6])


def test_a_non_uniform_longitude_is_refused(tmp_path) -> None:
    path, _ = store(tmp_path)
    from hostfiles import write_zarr_v2
    write_zarr_v2(path.parent.parent, "longitude", np.array([0, 10, 25, 50, 90, 100, 200, 300], dtype="float64"), chunk=8,
                  dims=["longitude"])
    with pytest.raises(ValueError, match="longitude"):
        WeatherBench2Reader().domain(path)
