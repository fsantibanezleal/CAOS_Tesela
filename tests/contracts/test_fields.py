"""Catalog row field-record 1.0.0 (boundary B2, preprocess to the stages that read fields): preprocess writes valid records,
the reader accepts any valid record and rejects a corrupt one, and the provider tree's record is swappable."""
from __future__ import annotations

import numpy as np
import pytest
from pipeline.io import formats
from pipeline.roots import Tesela
from pipeline.stages import preprocess

from contract_schemas import ROOT, errors, load_json

FIXTURES = ROOT / "docs" / "contracts" / "fixtures"


def test_preprocess_writes_valid_records(world):
    paths = sorted(world.tree.fields_dir(world.case.id).glob("*.json"))
    assert paths
    for path in paths:
        rec = load_json(path)
        assert errors("field-record", rec) == [], path.name
        assert rec["case_id"] == world.case.id and rec["sample_id"] == path.stem and rec["dtype"] == "float32"
        arr = formats.read_raw(world.tree.root / rec["array"]["path"], rec["dtype"], tuple(rec["domain"]["shape"]))
        assert rec["domain"]["n_values"] == arr.size and np.isfinite(arr).all()
        assert (rec["stats"]["min"], rec["stats"]["max"]) == (float(arr.min()), float(arr.max()))


def test_reader_accepts_any_valid_record():
    tree = Tesela(FIXTURES)
    rec = preprocess.load_record(tree, "fx-grid", "test-0000")
    assert errors("field-record", rec.header) == [] and rec.values.shape == (32, 32) and rec.values.dtype == np.float32
    assert errors("field-record", load_json(ROOT / "docs" / "contracts" / "examples" / "field-record.json")) == []


def test_adversarial_a_corrupt_record_is_rejected(tmp_path):
    import shutil

    shutil.copytree(FIXTURES / "fields", tmp_path / "fields")
    tree = Tesela(tmp_path)
    binary = tmp_path / "fields" / "fx-grid" / "test-0000.bin"
    raw = bytearray(binary.read_bytes())
    raw[0] ^= 0x01
    binary.write_bytes(bytes(raw))
    with pytest.raises(preprocess.FieldRecordError, match="sha256"):
        preprocess.load_record(tree, "fx-grid", "test-0000")
    binary.write_bytes(bytes(raw[:-4]))
    with pytest.raises(preprocess.FieldRecordError, match="size"):
        preprocess.load_record(tree, "fx-grid", "test-0000")
    binary.unlink()
    with pytest.raises(preprocess.FieldRecordError, match="absent"):
        preprocess.load_record(tree, "fx-grid", "test-0000")


def test_swap_fixture_and_preprocessed_records(world):
    """The fixture is the record preprocess writes for the synthetic case: the same bytes."""
    fixture = preprocess.load_record(Tesela(FIXTURES), "fx-grid", "test-0000")
    fresh = preprocess.load_record(world.tree, "fx-grid", "test-0000")
    assert fixture.header == fresh.header and np.array_equal(fixture.values, fresh.values)


def test_adversarial_a_record_with_a_non_finite_value_is_rejected_not_coerced(tmp_path):
    """A NaN written into a record whose size and hash are then made consistent is still refused with its reason."""
    import hashlib
    import json
    import shutil

    shutil.copytree(FIXTURES / "fields", tmp_path / "fields")
    tree = Tesela(tmp_path)
    binary = tmp_path / "fields" / "fx-grid" / "test-0000.bin"
    header_path = tmp_path / "fields" / "fx-grid" / "test-0000.json"
    values = np.frombuffer(binary.read_bytes(), dtype="<f4").copy()
    for bad in (np.nan, np.inf):
        planted = values.copy()
        planted[len(planted) // 2] = bad
        binary.write_bytes(planted.astype("<f4").tobytes())
        header = json.loads(header_path.read_text(encoding="utf-8"))
        header["array"]["sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
        header_path.write_text(json.dumps(header), encoding="utf-8")
        with pytest.raises(preprocess.FieldRecordError, match="non-finite"):
            preprocess.load_record(tree, "fx-grid", "test-0000")
