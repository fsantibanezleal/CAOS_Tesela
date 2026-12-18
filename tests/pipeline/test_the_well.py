"""The reader of The Well HDF5 files (data-pipeline/pipeline/datasets/the_well.py)."""
from __future__ import annotations

import numpy as np
import pytest
from wellfile import write_well

from pipeline.datasets import the_well


def test_lists_the_scalar_variables_and_the_shapes(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path, n_traj=3, n_time=4, shape=(8, 12))
    assert the_well.variables(path) == ["density", "pressure"]
    assert the_well.n_samples(path, "density") == 12
    assert the_well.spatial_shape(path, "density") == (8, 12)


def test_reads_fields_at_flattened_indices_trajectory_then_time(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    data = write_well(path, n_traj=3, n_time=4, shape=(8, 12))
    got = the_well.read_fields(path, "density", [0, 5, 11, 4])
    assert got.dtype == np.float32 and got.shape == (4, 8, 12)
    assert np.array_equal(got[0], data[0, 0]) and np.array_equal(got[1], data[1, 1])
    assert np.array_equal(got[2], data[2, 3]) and np.array_equal(got[3], data[1, 0])


def test_an_index_outside_the_file_names_the_file_and_the_index(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path, n_traj=1, n_time=3, shape=(4, 4))
    with pytest.raises(IndexError, match=r"f\.hdf5.*3"):
        the_well.read_fields(path, "density", [3])


def test_an_unknown_variable_names_the_known_ones(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path)
    with pytest.raises(KeyError, match="density"):
        the_well.read_fields(path, "temperature", [0])


def test_the_spacing_comes_from_the_coordinates(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path, shape=(16, 32))
    assert the_well.spacing(path) == pytest.approx((0.5, 0.25), rel=1e-12)


def test_a_non_uniform_coordinate_is_refused(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    x = np.arange(16, dtype="float32") * 0.5
    x[7] += 0.2
    write_well(path, shape=(16, 32), x=x)
    with pytest.raises(ValueError, match="uniform"):
        the_well.spacing(path)


def test_the_domain_of_a_file_is_a_grid_with_the_files_spacing(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path, shape=(16, 32))
    dom = the_well.TheWellReader("density").domain(path)
    assert dom.kind == "grid" and dom.shape == (16, 32) and dom.spacing == pytest.approx((0.5, 0.25))
