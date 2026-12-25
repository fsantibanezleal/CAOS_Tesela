"""The reader of the CFDBench cavity archive (data-pipeline/pipeline/datasets/cfdbench.py): the cases in the archive's listed
order, then time; the dtype of the arrays kept; the shape and the case folder named when a member is wrong."""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
import pytest
from hostfiles import cavity_parameters, write_cfdbench

from pipeline.datasets.cfdbench import CFDBenchReader


def test_the_groups_are_the_cases_in_listed_order_with_their_time_steps(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_cfdbench(path, cases=(("bc0", 3), ("bc1", 5), ("bc2", 2)))
    r = CFDBenchReader("u")
    assert r.group_sizes(path) == [3, 5, 2] and r.n_samples(path) == 10


def test_a_sample_is_the_case_then_the_time_step(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    arrays = write_cfdbench(path, cases=(("bc0", 3), ("bc1", 5), ("bc2", 2)))
    got = CFDBenchReader("u").read(path, [0, 2, 3, 7, 8, 9])
    assert got.shape == (6, 8, 8) and got.dtype == np.float32
    assert np.array_equal(got[0], arrays["bc0"][0]) and np.array_equal(got[1], arrays["bc0"][2])
    assert np.array_equal(got[2], arrays["bc1"][0]) and np.array_equal(got[3], arrays["bc1"][4])
    assert np.array_equal(got[4], arrays["bc2"][0]) and np.array_equal(got[5], arrays["bc2"][1])


def test_the_asked_order_is_kept_and_float64_stays_float64(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    with zipfile.ZipFile(path, "w") as zf:
        buf = io.BytesIO()
        np.save(buf, np.arange(2 * 4 * 4, dtype="float64").reshape(2, 4, 4))
        zf.writestr("bc/case0000/u.npy", buf.getvalue())
    got = CFDBenchReader("u").read(path, [1, 0])
    assert got.dtype == np.float64 and got[0, 0, 0] == 16.0 and got[1, 0, 0] == 0.0


def test_the_domain_is_the_grid_of_the_arrays_in_index_units(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_cfdbench(path, shape=(8, 8))
    d = CFDBenchReader("u").domain(path)
    assert d.kind == "grid" and d.shape == (8, 8) and d.spacing == (1.0, 1.0)


def test_another_variable_is_read_from_its_own_member(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_cfdbench(path)
    assert not np.array_equal(CFDBenchReader("u").read(path, [0]), CFDBenchReader("v").read(path, [0]))


def test_a_case_with_another_grid_names_the_case(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name, shape in (("c0", (2, 8, 8)), ("c1", (2, 8, 9))):
            buf = io.BytesIO()
            np.save(buf, np.zeros(shape))
            zf.writestr(f"{name}/u.npy", buf.getvalue())
    with pytest.raises(ValueError, match=r"c1.*u\.npy.*8, 9"):
        CFDBenchReader("u").group_sizes(path)


def write_parameters(path, *runs, kind="prop") -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for k, parameters in enumerate(runs):
            buf = io.BytesIO()
            np.save(buf, np.zeros((2, 4, 4)))
            zf.writestr(f"{kind}/case{k:04d}/u.npy", buf.getvalue())
            if parameters is not None:
                zf.writestr(f"{kind}/case{k:04d}/case.json", json.dumps(parameters))


def test_runs_of_one_reynolds_number_and_shape_are_one_flow(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    p = cavity_parameters
    write_parameters(path, p(), p(density=5.0, viscosity=5e-5), p(vel_top=5.0), p(vel_top=5.0, height=0.02, width=0.02),
                     p(height=0.02), p(vel_top=1.0, viscosity=1e-6 * (1 + 1e-12)), p(rotated=True))
    # the same Reynolds number: run 1 (density and viscosity), 3 (half the speed, twice the size) and 5 (rounding of the ratio);
    # another flow: half the speed alone, another aspect ratio, a rotated container
    assert CFDBenchReader("u").group_flows(path) == [0, 0, 2, 0, 4, 0, 6]


def test_each_run_that_varies_the_geometry_is_a_flow_of_its_own(tmp_path) -> None:
    """Their case.json declares another lid speed than their fields hold, so what it declares cannot say which runs repeat a flow."""
    path = tmp_path / "cavity.zip"
    write_parameters(path, cavity_parameters(), cavity_parameters(), None, kind="geo")
    assert CFDBenchReader("u").group_flows(path) == [0, 1, 2]


def test_a_run_whose_parameters_are_missing_is_named(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_parameters(path, cavity_parameters(), None)
    with pytest.raises(ValueError, match=r"case0001.*case\.json"):
        CFDBenchReader("u").group_flows(path)
    write_parameters(path, {"vel_top": 1.0})
    with pytest.raises(ValueError, match="density"):
        CFDBenchReader("u").group_flows(path)


def test_an_index_outside_the_archive_is_refused(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_cfdbench(path, cases=(("a", 2),))
    with pytest.raises(IndexError, match=r"cavity\.zip.*2"):
        CFDBenchReader("u").read(path, [2])
