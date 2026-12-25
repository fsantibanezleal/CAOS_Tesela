"""The reader of PDEBench HDF5 files (data-pipeline/pipeline/datasets/pdebench.py): the flat Darcy layout and the group-per-
trajectory layout of shallow water and diffusion-reaction, the channel chosen, the spacing taken from the file's coordinates."""
from __future__ import annotations

import h5py
import numpy as np
import pytest
from hostfiles import write_pdebench_flat, write_pdebench_trajectories

from pipeline.datasets.pdebench import PDEBenchReader


def test_a_flat_file_has_one_sample_per_draw(tmp_path) -> None:
    path = tmp_path / "darcy.hdf5"
    tensor = write_pdebench_flat(path, n=6, shape=(8, 8))
    r = PDEBenchReader("flat", "tensor")
    assert r.n_samples(path) == 6 and r.group_sizes(path) == [1] * 6
    got = r.read(path, [5, 0, 3])
    assert got.dtype == np.float32 and got.shape == (3, 8, 8)
    assert np.array_equal(got, tensor[[5, 0, 3]])


def test_a_trajectory_file_numbers_the_samples_trajectory_then_time(tmp_path) -> None:
    path = tmp_path / "swe.h5"
    data = write_pdebench_trajectories(path, n_traj=3, n_time=4, shape=(8, 8))
    r = PDEBenchReader("trajectories", "data")
    assert r.n_samples(path) == 12 and r.group_sizes(path) == [4, 4, 4]
    got = r.read(path, [0, 5, 11, 4])
    assert got.shape == (4, 8, 8)
    assert np.array_equal(got[0], data[0, 0, :, :, 0]) and np.array_equal(got[1], data[1, 1, :, :, 0])
    assert np.array_equal(got[2], data[2, 3, :, :, 0]) and np.array_equal(got[3], data[1, 0, :, :, 0])


def test_the_trajectories_that_start_from_one_field_are_one_flow(tmp_path) -> None:
    """PDEBench draws the dam's radius at random and the grid rounds it: many trajectories of shallow water are the same run. A flow
    is named by the first trajectory with its initial state; a state that differs in one value, or in the other channel, is another."""
    path = tmp_path / "swe.h5"
    write_pdebench_trajectories(path, n_traj=6, n_time=3, shape=(8, 8), channels=2)
    with h5py.File(path, "r+") as f:
        keys = sorted(f.keys())
        f[keys[3]]["data"][...] = f[keys[1]]["data"][...]
        f[keys[4]]["data"][0] = f[keys[1]]["data"][0]  # the same start: kept with its flow whatever follows
        a = f[keys[1]]["data"][0]
        a[7, 7, 1] += 1
        f[keys[5]]["data"][0] = a
    r = PDEBenchReader("trajectories", "data")
    assert r.group_flows(path) == [0, 1, 2, 1, 1, 5] and r.group_kinds(path) == ["trajectory"] * 6
    flat = tmp_path / "darcy.hdf5"
    write_pdebench_flat(flat, n=4, shape=(8, 8))
    with h5py.File(flat, "r+") as f:
        f["tensor"][2] = f["tensor"][0]
    r = PDEBenchReader("flat", "tensor")
    assert r.group_flows(flat) == [0, 1, 0, 3] and r.group_kinds(flat) == ["draw"] * 4


def test_the_channel_is_the_one_asked(tmp_path) -> None:
    path = tmp_path / "dr.h5"
    data = write_pdebench_trajectories(path, n_traj=2, n_time=3, shape=(8, 8), channels=2)
    assert np.array_equal(PDEBenchReader("trajectories", "data", channel=0).read(path, [4])[0], data[1, 1, :, :, 0])
    assert np.array_equal(PDEBenchReader("trajectories", "data", channel=1).read(path, [4])[0], data[1, 1, :, :, 1])


def test_the_axes_are_x_then_y_as_the_file_stores_them(tmp_path) -> None:
    path = tmp_path / "swe.h5"
    data = write_pdebench_trajectories(path, n_traj=1, n_time=2, shape=(8, 12))
    got = PDEBenchReader("trajectories", "data").read(path, [1])[0]
    assert got.shape == (8, 12) and got[3, 7] == data[0, 1, 3, 7, 0]
    assert PDEBenchReader("trajectories", "data").domain(path).shape == (8, 12)


def test_the_spacing_comes_from_the_coordinates_of_each_layout(tmp_path) -> None:
    flat, traj = tmp_path / "d.hdf5", tmp_path / "s.h5"
    write_pdebench_flat(flat, shape=(8, 16))
    write_pdebench_trajectories(traj, shape=(8, 16))
    assert PDEBenchReader("flat", "tensor").domain(flat).spacing == pytest.approx((1 / 8, 1 / 16))
    assert PDEBenchReader("trajectories", "data").domain(traj).spacing == pytest.approx((1 / 8, 1 / 16))


def test_a_non_uniform_coordinate_is_refused(tmp_path) -> None:
    path = tmp_path / "d.hdf5"
    write_pdebench_flat(path)
    with h5py.File(path, "r+") as f:
        del f["x-coordinate"]
        f.create_dataset("x-coordinate", data=np.array([0, 1, 3, 4, 8, 9, 10, 11], dtype=float))
    with pytest.raises(ValueError, match=r"d\.hdf5.*x-coordinate"):
        PDEBenchReader("flat", "tensor").domain(path)


def test_an_unknown_dataset_names_the_known_ones(tmp_path) -> None:
    path = tmp_path / "d.hdf5"
    write_pdebench_flat(path)
    with pytest.raises(KeyError, match="tensor"):
        PDEBenchReader("flat", "pressure").read(path, [0])


def test_an_index_outside_the_file_is_refused(tmp_path) -> None:
    path = tmp_path / "s.h5"
    write_pdebench_trajectories(path, n_traj=2, n_time=3)
    with pytest.raises(IndexError, match=r"s\.h5.*6"):
        PDEBenchReader("trajectories", "data").read(path, [6])
