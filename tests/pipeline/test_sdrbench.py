"""The reader of SDRBench raw arrays (data-pipeline/pipeline/datasets/sdrbench.py): a volume cut into blocks in C order of
the block grid, the dtype of the file kept, a file whose size is not the declared shape refused."""
from __future__ import annotations

import numpy as np
import pytest
from hostfiles import write_sdrbench

from pipeline.datasets.sdrbench import SDRBenchReader


def reader(dtype="<f4") -> SDRBenchReader:
    return SDRBenchReader((8, 12, 12), (4, 6, 6), dtype, "density")


def test_the_block_grid_and_the_number_of_samples(tmp_path) -> None:
    path = tmp_path / "v.f32"
    write_sdrbench(path)
    r = reader()
    assert r.block_grid == (2, 2, 2) and r.n_samples(path) == 8 and r.group_sizes(path) == [8]


def test_a_block_is_read_in_c_order_of_the_grid(tmp_path) -> None:
    path = tmp_path / "v.f32"
    a = write_sdrbench(path)
    got = reader().read(path, [5, 0])
    assert got.dtype == np.float32 and got.shape == (2, 4, 6, 6)
    assert np.array_equal(got[0], a[4:8, 0:6, 6:12])  # block 5 of a (2, 2, 2) grid is (1, 0, 1)
    assert np.array_equal(got[1], a[0:4, 0:6, 0:6])


def test_a_known_value_is_where_the_host_documents_it(tmp_path) -> None:
    path = tmp_path / "v.f32"
    a = write_sdrbench(path)
    block = reader().read(path, [7])[0]  # the last block: (1, 1, 1)
    assert block[1, 2, 3] == a[4 + 1, 6 + 2, 6 + 3]


def test_float64_data_stays_float64(tmp_path) -> None:
    path = tmp_path / "m.d64"
    write_sdrbench(path, dtype="<f8")
    got = reader("<f8").read(path, [3])
    assert got.dtype == np.float64


def test_the_domain_is_a_unit_grid_of_the_block(tmp_path) -> None:
    path = tmp_path / "v.f32"
    write_sdrbench(path)
    d = reader().domain(path)
    assert d.kind == "grid" and d.shape == (4, 6, 6) and d.spacing == (1.0, 1.0, 1.0)


def test_a_file_of_another_size_names_the_file_and_the_variable(tmp_path) -> None:
    path = tmp_path / "bad.f32"
    path.write_bytes(b"\x00" * 100)
    with pytest.raises(ValueError, match=r"bad\.f32.*density"):
        reader().n_samples(path)


def test_an_index_outside_the_grid_is_refused(tmp_path) -> None:
    path = tmp_path / "v.f32"
    write_sdrbench(path)
    with pytest.raises(IndexError, match=r"v\.f32.*8"):
        reader().read(path, [8])


def test_the_blocks_must_tile_the_volume() -> None:
    with pytest.raises(ValueError, match="tile"):
        SDRBenchReader((8, 12, 12), (3, 6, 6), "<f4", "density")
