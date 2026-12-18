"""The reader of the AirfRANS archive (data-pipeline/pipeline/datasets/airfrans.py): the official ``full`` task's train list
followed by its test list, the pressure at the nodes of each simulation's internal mesh, a domain per sample whose
quadrilaterals are split along their shorter diagonal."""
from __future__ import annotations

import numpy as np
import pytest
from hostfiles import write_airfrans

from pipeline.datasets.airfrans import AirfRANSReader, triangulate


def test_the_samples_are_the_full_train_list_then_the_full_test_list(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    write_airfrans(path, n_train=3)
    r = AirfRANSReader("p")
    assert r.names(path) == ["airFoil2D_a", "airFoil2D_b", "airFoil2D_c", "airFoil2D_d"]
    assert r.split_sizes(path) == (3, 1)
    assert r.n_samples(path) == 4 and r.group_sizes(path) == [1] * 4


def test_a_sample_is_the_pressure_at_the_nodes_of_its_own_mesh(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    sims = write_airfrans(path)
    got = AirfRANSReader("p").read(path, [3, 0])
    assert isinstance(got, list) and [a.shape for a in got] == [(sims["airFoil2D_d"]["p"].size,), (sims["airFoil2D_a"]["p"].size,)]
    assert np.allclose(got[0], sims["airFoil2D_d"]["p"]) and np.allclose(got[1], sims["airFoil2D_a"]["p"])
    assert got[0].size != got[1].size  # a mesh per sample


def test_the_domain_of_a_sample_is_its_mesh_with_lumped_nodal_areas(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    sims = write_airfrans(path)
    r = AirfRANSReader("p")
    d = r.domain_at(path, 1)
    pts = sims["airFoil2D_b"]["points"]
    assert d.kind == "mesh2d" and d.n_values == pts.shape[0] and np.allclose(d.coords, pts)
    assert d.triangles.shape[1] == 3 and d.triangles.max() < pts.shape[0]
    w = d.weights()
    assert w.shape == (pts.shape[0],) and (w >= 0).all()
    p, t = d.coords, d.triangles
    area = 0.5 * np.abs((p[t[:, 1], 0] - p[t[:, 0], 0]) * (p[t[:, 2], 1] - p[t[:, 0], 1]) - (p[t[:, 1], 1] - p[t[:, 0], 1]) * (p[t[:, 2], 0] - p[t[:, 0], 0]))
    assert float(w.sum()) == pytest.approx(float(area.sum()), rel=1e-12)  # lumped nodal areas keep the total area
    assert d.sha256() != r.domain_at(path, 0).sha256()


def test_quadrilaterals_are_split_along_the_shorter_diagonal() -> None:
    points = np.array([[0.0, 0.0], [3.0, 0.0], [3.0, 1.0], [0.0, 1.0]])
    tri = triangulate(points, [[0, 1, 2, 3]])
    # diagonals: 0-2 has length sqrt(10), 1-3 has length sqrt(10): a tie takes the first; make 1-3 shorter
    points = np.array([[0.0, 0.0], [2.0, 0.5], [2.0, 1.0], [0.0, 1.0]])
    tri = triangulate(points, [[0, 1, 2, 3]])
    d02, d13 = np.hypot(2, 1), np.hypot(2, 0.5)
    assert d13 < d02
    assert sorted(map(sorted, tri.tolist())) == sorted([[0, 1, 3], [1, 2, 3]])


def test_triangles_pass_through_and_other_cells_are_refused() -> None:
    pts = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    assert triangulate(pts, [[0, 1, 2]]).tolist() == [[0, 1, 2]]
    with pytest.raises(ValueError, match="5 nodes"):
        triangulate(np.zeros((5, 2)), [[0, 1, 2, 3, 4]])


def test_an_index_outside_the_task_is_refused(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    write_airfrans(path)
    with pytest.raises(IndexError, match=r"Dataset\.zip.*4"):
        AirfRANSReader("p").read(path, [4])


def test_an_unknown_field_names_the_known_ones(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    write_airfrans(path)
    with pytest.raises(KeyError, match=r"airFoil2D_a.*'p'"):
        AirfRANSReader("U").read(path, [0])
