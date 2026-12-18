"""The preprocess stage: training statistics streamed over the train selection and one field record per held-out
field, validated against the contract and derived again when absent or corrupt."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest
from wellfile import write_well

from pipeline import fixtures
from pipeline.io import contract, formats
from pipeline.roots import Tesela
from pipeline.stages import preprocess


@pytest.fixture
def mini(tmp_path):
    """A case on a small The Well-like dataset: two train files, one test file, evaluate = two test steps."""
    tree = Tesela(tmp_path / "tesela")
    raw = tree.raw_dir("mini")
    arrays = {n: write_well(raw / n, n_traj=2, n_time=4, shape=(16, 32), seed=i) for i, n in
              enumerate(["train/a.hdf5", "train/b.hdf5", "test/c.hdf5"])}
    case, source, split = fixtures.mini_case(raw, ["train/a.hdf5", "train/b.hdf5"], ["test/c.hdf5"])
    return tree, case, source, split, arrays


def test_the_statistics_are_those_of_the_train_selection_only(mini) -> None:
    tree, case, source, split, arrays = mini
    stats = preprocess.training_statistics(case, source, split, tree)
    train = np.concatenate([arrays["train/a.hdf5"].reshape(-1), arrays["train/b.hdf5"].reshape(-1)]).astype(np.float64)
    assert stats["n_fields"] == 16 and stats["n_values"] == 16 * 16 * 32
    assert stats["min"] == pytest.approx(train.min()) and stats["max"] == pytest.approx(train.max())
    assert stats["mean"] == pytest.approx(train.mean(), rel=1e-9) and stats["std"] == pytest.approx(train.std(), rel=1e-6)
    assert formats.read_json(tree.stats_path(case.id)) == stats
    assert stats["range_from"] == "train"


def test_the_value_range_is_max_minus_min(mini) -> None:
    tree, case, source, split, _ = mini
    stats = preprocess.training_statistics(case, source, split, tree)
    assert preprocess.value_range(stats) == pytest.approx(stats["max"] - stats["min"])


def test_a_case_without_a_train_selection_takes_the_range_of_its_evaluate_fields(tmp_path) -> None:
    world = fixtures.sandbox(tmp_path)
    assert world.stats["range_from"] == "evaluate" and world.stats["n_fields"] == 1


def test_preprocess_writes_valid_records(mini) -> None:
    tree, case, source, split, arrays = mini
    stats = preprocess.training_statistics(case, source, split, tree)
    records = preprocess.run(case, source, split, tree)
    assert len(records) == 2 and all(r["case_id"] == "mini" for r in records.values())
    for sample_id, rec in records.items():
        assert contract.validate(rec, "field-record") == [], sample_id
        assert rec["split"] == "test" and rec["dtype"] == "float32"
        assert rec["domain"]["shape"] == [16, 32] and rec["domain"]["n_values"] == 512
        bin_path = tree.root / rec["array"]["path"]
        assert bin_path.stat().st_size == rec["array"]["bytes"] == 512 * 4
        assert formats.sha256_file(bin_path) == rec["array"]["sha256"]
        arr = formats.read_raw(bin_path, "float32", (16, 32))
        assert rec["stats"]["min"] == pytest.approx(float(arr.min())) and rec["stats"]["max"] == pytest.approx(float(arr.max()))
        assert rec["source"]["file"] == "test/c.hdf5" and rec["source"]["index"] == [rec["source"]["index"][0]]
    assert stats["n_fields"] == 16


def test_reader_accepts_any_valid_record(mini) -> None:
    tree, case, source, split, arrays = mini
    preprocess.training_statistics(case, source, split, tree)
    records = preprocess.run(case, source, split, tree)
    sample_id, rec = next(iter(records.items()))
    loaded = preprocess.load_record(tree, "mini", sample_id)
    assert loaded.header == rec and loaded.values.shape == (16, 32) and loaded.values.dtype == np.float32
    flat = arrays["test/c.hdf5"].reshape(8, 16, 32)[rec["source"]["index"][0]]
    assert np.array_equal(loaded.values, flat)


def test_a_corrupt_array_is_rejected_with_the_reason_and_derived_again(mini) -> None:
    tree, case, source, split, _ = mini
    preprocess.training_statistics(case, source, split, tree)
    records = preprocess.run(case, source, split, tree)
    sample_id, rec = next(iter(records.items()))
    path = tree.root / rec["array"]["path"]
    good = path.read_bytes()
    raw = bytearray(good)
    raw[10] ^= 0xFF
    path.write_bytes(bytes(raw))
    with pytest.raises(preprocess.FieldRecordError, match="sha256"):
        preprocess.load_record(tree, "mini", sample_id)
    again = preprocess.ensure_records(case, source, split, tree)
    assert path.read_bytes() == good and sample_id in again
    path.write_bytes(good[:-4])
    with pytest.raises(preprocess.FieldRecordError, match="size"):
        preprocess.load_record(tree, "mini", sample_id)


def test_an_absent_record_is_derived_again_from_the_raw_file(mini) -> None:
    tree, case, source, split, _ = mini
    preprocess.training_statistics(case, source, split, tree)
    preprocess.run(case, source, split, tree)
    shutil.rmtree(tree.fields_dir("mini"))
    records = preprocess.ensure_records(case, source, split, tree)
    assert len(records) == 2 and all((tree.root / r["array"]["path"]).is_file() for r in records.values())


def test_an_absent_raw_file_is_reported_with_the_ingest_message(mini) -> None:
    tree, case, source, split, _ = mini
    (tree.raw_dir("mini") / "test" / "c.hdf5").unlink()
    with pytest.raises(preprocess.RawMissing, match=r"test/c\.hdf5.*ingest"):
        preprocess.run(case, source, split, tree)


def test_a_non_finite_value_in_a_held_out_field_is_refused_with_its_sample(mini) -> None:
    tree, case, source, split, _ = mini
    import h5py

    with h5py.File(tree.raw_dir("mini") / "test" / "c.hdf5", "r+") as f:
        f["t0_fields/density"][0, 2, 3, 3] = np.nan
    with pytest.raises(preprocess.FieldRecordError, match=r"non-finite.*test-"):
        preprocess.run(case, source, split, tree)


def test_the_statistics_json_is_deterministic(mini) -> None:
    tree, case, source, split, _ = mini
    a = preprocess.training_statistics(case, source, split, tree)
    raw = tree.stats_path("mini").read_bytes()
    b = preprocess.training_statistics(case, source, split, tree)
    assert a == b and tree.stats_path("mini").read_bytes() == raw
    assert json.loads(raw)["case_id"] == "mini"
