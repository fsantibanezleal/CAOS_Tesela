"""The split builder (data-pipeline/pipeline/stages/split.py): the committed split manifests of the nine remaining cases are
derived from the files by the policy each case declares; they expand to the declared counts, are disjoint, take the evaluate
choice from the test selection and leave out every sample with a non-finite value."""
from __future__ import annotations

import numpy as np
import pytest
from hostfiles import (cavity_parameters, write_airfrans, write_cfdbench, write_era5, write_pdebench_flat, write_pdebench_trajectories,
                       write_sdrbench)

from pipeline.datasets.airfrans import AirfRANSReader
from pipeline.datasets.cfdbench import CFDBenchReader
from pipeline.datasets.pdebench import PDEBenchReader
from pipeline.datasets.sdrbench import SDRBenchReader
from pipeline.datasets.weatherbench2 import WeatherBench2Reader
from pipeline.stages import split


def source_for(name: str) -> dict:
    return {"dataset_id": "toy", "access": "https", "files": [{"name": name, "url": "https://example.invalid/x", "bytes": 1,
                                                                "sha256": None, "md5": None, "role": "all"}]}


def build(reader, path, name, spec, bad=(), n_eval=4):
    src = source_for(name)
    doc = split.build_split("toy-case", src, reader, path, spec | {"file": name}, bad=list(bad), n_evaluate=n_eval)
    samples = split.check(doc, src)  # the committed form validates and expands to its counts
    return doc, samples


def indices(samples, name):
    return [s.index for s in samples[name]]


def test_the_evaluate_choice_is_a_range_of_the_test_selection() -> None:
    assert split.evaluate_selector("f", 100, 200, 36, bad=[]) == {"file": "f", "start": 100, "stop": 100 + 2 * 35 + 1, "step": 2}
    sel = split.evaluate_selector("f", 0, 10, 36, bad=[])
    assert (sel["step"], len(range(sel["start"], sel["stop"], sel["step"]))) == (1, 10)  # fewer test samples than asked: all
    sel = split.evaluate_selector("f", 0, 100, 4, bad=[0, 25, 50])  # a planted sample on the stepped indices moves the start
    picked = list(range(sel["start"], sel["stop"], sel["step"]))
    assert len(picked) == 4 and not set(picked) & {0, 25, 50}


def test_runs_around_the_excluded_samples() -> None:
    assert split.runs(0, 10, [3, 4, 9]) == [(0, 3), (5, 9)]
    assert split.runs(0, 10, []) == [(0, 10)] and split.runs(2, 4, [2, 3]) == []


def test_contiguous_draws_are_80_10_10_in_file_order(tmp_path) -> None:
    path = tmp_path / "darcy.hdf5"
    write_pdebench_flat(path, n=20)
    doc, s = build(PDEBenchReader("flat", "tensor"), path, "darcy.hdf5", {"policy": "contiguous"})
    assert doc["policy"] == "contiguous" and doc["counts"]["train"] == 16 and doc["counts"]["val"] == 2 and doc["counts"]["test"] == 2
    assert indices(s, "train") == list(range(16)) and indices(s, "val") == [16, 17] and indices(s, "test") == [18, 19]
    assert doc["counts"]["evaluate"] == 2 and set(indices(s, "evaluate")) <= set(indices(s, "test"))


def test_contiguous_trajectories_keep_every_time_step_in_one_split(tmp_path) -> None:
    path = tmp_path / "swe.h5"
    write_pdebench_trajectories(path, n_traj=10, n_time=4)
    doc, s = build(PDEBenchReader("trajectories", "data"), path, "swe.h5", {"policy": "contiguous"})
    assert (doc["counts"]["train"], doc["counts"]["val"], doc["counts"]["test"]) == (32, 4, 4)
    for name in ("train", "val", "test"):
        trajs = {i // 4 for i in indices(s, name)}
        assert all(len([i for i in indices(s, name) if i // 4 == t]) == 4 for t in trajs)
    assert not {i // 4 for i in indices(s, "train")} & {i // 4 for i in indices(s, "test")}


def test_cases_are_the_groups_of_cfdbench_in_listed_order(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_cfdbench(path, cases=tuple((f"c{k}", 2 + k % 3) for k in range(10)))
    doc, s = build(CFDBenchReader("u"), path, "cavity.zip", {"policy": "contiguous"})
    sizes = CFDBenchReader("u").group_sizes(path)
    assert doc["counts"]["train"] == sum(sizes[:8]) and doc["counts"]["val"] == sizes[8] and doc["counts"]["test"] == sizes[9]


INTERLEAVED = {"policy": "interleaved", "every": 10, "val": 2, "test": 7}


def write_kinds(path, bc=20, geo=10, steps=lambda k: 5 + k % 4, parameters=lambda k: {"vel_top": 1.0 + k}):
    """An archive whose members are ``<kind>/<case>/u.npy``, listed kind by kind as CFDBench lists them; ``parameters`` gives what
    run ``k`` changes of the baseline (by default the lid speed, so that every run is another flow)."""
    import io
    import json
    import zipfile

    names = [f"bc/case{k:04d}" for k in range(bc)] + [f"geo/case{k:04d}" for k in range(geo)]
    with zipfile.ZipFile(path, "w") as zf:
        for k, name in enumerate(names):
            buf = io.BytesIO()
            np.save(buf, np.full((steps(k), 4, 4), float(k)))
            zf.writestr(f"{name}/u.npy", buf.getvalue())
            zf.writestr(f"{name}/case.json", json.dumps(cavity_parameters(**parameters(k))))
    return names


def test_interleaved_runs_put_every_kind_in_every_selection(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    names = write_kinds(path)
    reader = CFDBenchReader("u")
    assert reader.group_kinds(path) == ["bc"] * 20 + ["geo"] * 10
    doc, s = build(reader, path, "cavity.zip", dict(INTERLEAVED), n_eval=8)
    group_of = [g for g, n in enumerate(reader.group_sizes(path)) for _ in range(n)]
    runs_in = {k: sorted({group_of[i] for i in indices(s, k)}) for k in ("train", "val", "test")}
    assert runs_in["test"] == [7, 17, 27] and runs_in["val"] == [2, 12, 22]  # the position counts within the kind
    assert not set(runs_in["train"]) & {2, 7, 12, 17, 22, 27} and len(runs_in["train"]) == 24
    assert sum(doc["counts"][k] for k in ("train", "val", "test")) == len(group_of)  # every step of every run, once
    assert {names[g].split("/")[0] for g in runs_in["test"]} == {"bc", "geo"}


def test_interleaved_held_out_fields_are_shared_by_the_test_runs_without_their_first_step(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_kinds(path, steps=lambda k: {7: 5, 17: 40, 27: 12}.get(k, 6))
    reader = CFDBenchReader("u")
    doc, s = build(reader, path, "cavity.zip", dict(INTERLEAVED), n_eval=8)
    sizes = reader.group_sizes(path)
    starts = np.concatenate([[0], np.cumsum(sizes)])
    steps = {g: [i - starts[g] for i in indices(s, "evaluate") if starts[g] <= i < starts[g + 1]] for g in (7, 17, 27)}
    assert {g: len(v) for g, v in steps.items()} == {7: 2, 17: 3, 27: 3}  # eight fields over three runs, the longer runs first
    assert steps == {7: [2, 4], 17: [13, 26, 39], 27: [5, 8, 11]}  # a constant step that ends at the last step of the run
    assert doc["counts"]["evaluate"] == 8 and set(indices(s, "evaluate")) <= set(indices(s, "test"))


def test_interleaved_runs_of_one_flow_go_to_one_selection_and_are_evaluated_once(tmp_path) -> None:
    """Runs 7 and 9 repeat the flow of run 3 (another density and viscosity, another lid speed and viscosity): a copy of a held-out
    field may not be trained on, nor counted twice. Run 25 varies the geometry, whose declared parameters are not those of its
    fields: it is a flow of its own whatever they say."""
    copies = {3: {"vel_top": 8.0}, 7: {"vel_top": 8.0, "density": 5.0, "viscosity": 5e-5}, 9: {"vel_top": 16.0, "viscosity": 2e-5},
              25: {"vel_top": 0.8, "height": 0.1, "width": 0.1}}
    path = tmp_path / "cavity.zip"
    write_kinds(path, parameters=lambda k: copies.get(k, {"vel_top": 100.0 + k}))
    reader = CFDBenchReader("u")
    assert reader.group_flows(path) == [3 if k in (7, 9) else k for k in range(30)]
    doc, s = build(reader, path, "cavity.zip", dict(INTERLEAVED, test=3), n_eval=8)
    group_of = [g for g, n in enumerate(reader.group_sizes(path)) for _ in range(n)]
    runs_in = {k: sorted({group_of[i] for i in indices(s, k)}) for k in ("train", "val", "test", "evaluate")}
    # the positions count flows: bc holds the flows of runs 0 to 6, 8, 10 to 19 (runs 7 and 9 repeat run 3), geo those of 20 to 29
    assert runs_in["test"] == [3, 7, 9, 15, 23] and runs_in["val"] == [2, 14, 22]
    assert runs_in["evaluate"] == [3, 15, 23]  # the copies of a held-out flow are kept out of training and not measured again
    assert sum(doc["counts"][k] for k in ("train", "val", "test")) == len(group_of)


def test_interleaved_trajectories_of_one_initial_field_stay_together(tmp_path) -> None:
    import h5py

    path = tmp_path / "swe.h5"
    write_pdebench_trajectories(path, n_traj=16, n_time=7)
    with h5py.File(path, "r+") as f:
        keys = sorted(f.keys())
        for copy, of in ((4, 3), (9, 3), (15, 0)):  # 13 flows: 0 to 3, 5 to 8, 10 to 14
            f[keys[copy]]["data"][...] = f[keys[of]]["data"][...]
    spec = {"policy": "interleaved", "every": 7, "test": 3, "val": 5}
    doc, s = build(PDEBenchReader("trajectories", "data"), path, "swe.h5", spec, n_eval=6)
    runs_in = {k: sorted({i // 7 for i in indices(s, k)}) for k in ("train", "val", "test", "evaluate")}
    assert runs_in["test"] == [3, 4, 9, 12] and runs_in["val"] == [6, 14] and 15 in runs_in["train"]
    assert runs_in["evaluate"] == [3, 12] and [i % 7 for i in indices(s, "evaluate")] == [2, 4, 6] * 2
    assert sum(doc["counts"][k] for k in ("train", "val", "test")) == 16 * 7


def test_interleaved_short_runs_give_what_they_hold(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_kinds(path, steps=lambda k: 2)
    doc, s = build(CFDBenchReader("u"), path, "cavity.zip", dict(INTERLEAVED), n_eval=8)
    assert doc["counts"]["evaluate"] == 3  # one step after the first in each of the three test runs


def test_interleaved_leaves_out_a_non_finite_sample_and_refuses_a_selection_without_test_runs(tmp_path) -> None:
    path = tmp_path / "cavity.zip"
    write_kinds(path, steps=lambda k: 10)
    doc, s = build(CFDBenchReader("u"), path, "cavity.zip", dict(INTERLEAVED), bad=[79, 5], n_eval=8)
    assert 79 not in indices(s, "test") + indices(s, "evaluate") and 5 not in indices(s, "train")
    assert "79" in doc["note"]["en"] and doc["counts"]["test"] == 29
    write_kinds(path, bc=5, geo=0)
    with pytest.raises(ValueError, match="no test"):
        build(CFDBenchReader("u"), path, "cavity.zip", dict(INTERLEAVED))


def test_temporal_ranges_come_from_the_time_coordinate(tmp_path) -> None:
    root = tmp_path / "era5"
    write_era5(root, n_time=40, start_hours=0)  # 6-hourly from 1959-01-01: ten days
    path = root / "2m_temperature" / ".zarray"
    spec = {"policy": "temporal", "train": ["1959-01-01", "1959-01-05"], "val": ["1959-01-05", "1959-01-07"], "test": ["1959-01-07", "1959-01-11"]}
    doc, s = build(WeatherBench2Reader(), path, "era5/2m_temperature/.zarray", spec)
    assert doc["policy"] == "temporal" and indices(s, "train") == list(range(0, 16)) and indices(s, "val") == list(range(16, 24))
    assert indices(s, "test") == list(range(24, 40))


def test_official_airfrans_takes_the_train_list_then_the_test_list(tmp_path) -> None:
    path = tmp_path / "Dataset.zip"
    write_airfrans(path, names=tuple(f"s{k}" for k in range(10)), n_train=8)
    doc, s = build(AirfRANSReader("p"), path, "Dataset.zip", {"policy": "official", "val_share": 0.25})
    assert doc["policy"] == "official" and (doc["counts"]["train"], doc["counts"]["val"], doc["counts"]["test"]) == (6, 2, 2)
    assert indices(s, "train") == list(range(6)) and indices(s, "val") == [6, 7] and indices(s, "test") == [8, 9]


@pytest.mark.parametrize("axis, shape, block, lower, upper", [
    (0, (8, 12, 12), (4, 6, 6), [0, 1, 2, 3], [4, 5, 6, 7]),
    (1, (4, 24, 24), (4, 6, 6), [0, 1, 2, 3, 4, 5, 6, 7], [8, 9, 10, 11, 12, 13, 14, 15]),
])
def test_spatial_blocks_are_the_halves_either_side_of_the_mid_plane(tmp_path, axis, shape, block, lower, upper) -> None:
    path = tmp_path / "v.f32"
    write_sdrbench(path, shape=shape)
    doc, s = build(SDRBenchReader(shape, block, "<f4", "density"), path, "v.f32", {"policy": "spatial", "axis": axis, "evaluate": "all"})
    assert doc["policy"] == "spatial"
    assert indices(s, "test") == upper
    assert indices(s, "train") + indices(s, "val") == lower
    assert len(indices(s, "val")) == max(1, int(0.1 * len(lower)))
    assert indices(s, "val") == lower[-len(indices(s, "val")):]
    assert doc["counts"]["evaluate"] == len(upper)  # every test block is evaluated


def test_a_non_finite_sample_is_in_no_split_and_is_named_in_the_note(tmp_path) -> None:
    path = tmp_path / "darcy.hdf5"
    write_pdebench_flat(path, n=20)
    doc, s = build(PDEBenchReader("flat", "tensor"), path, "darcy.hdf5", {"policy": "contiguous"}, bad=[3, 19])
    every = indices(s, "train") + indices(s, "val") + indices(s, "test")
    assert 3 not in every and 19 not in every and len(every) == 18
    assert "3" in doc["note"]["en"] and "19" in doc["note"]["en"] and "3" in doc["note"]["es"]


def test_the_scan_finds_the_samples_with_non_finite_values(tmp_path) -> None:
    path = tmp_path / "v.f32"
    write_sdrbench(path, plant_nan_at=(5, 7, 7))  # in block (1, 1, 1) = 7
    assert split.scan_non_finite(SDRBenchReader((8, 12, 12), (4, 6, 6), "<f4", "density"), path) == [7]
    clean = tmp_path / "w.f32"
    write_sdrbench(clean)
    assert split.scan_non_finite(SDRBenchReader((8, 12, 12), (4, 6, 6), "<f4", "density"), clean) == []


def test_an_unknown_policy_is_refused(tmp_path) -> None:
    path = tmp_path / "darcy.hdf5"
    write_pdebench_flat(path)
    with pytest.raises(ValueError, match="policy"):
        split.build_split("c", source_for("darcy.hdf5"), PDEBenchReader("flat", "tensor"), path, {"policy": "shuffled", "file": "darcy.hdf5"}, bad=[])
