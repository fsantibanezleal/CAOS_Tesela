"""Every committed split against the samples its raw files hold. A split's counts are checked against its own selectors
elsewhere; only the files can say whether the selectors cover them. trl2d's split named six runs in each training file where
the files hold eight, and every check passed. A case whose raw files are not in the data root is skipped."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from pipeline.registry import CASES
from pipeline.roots import Tesela
from pipeline.stages import split

from contract_schemas import ROOT, load_json


def left_out(case, reader, path: Path) -> set[int]:
    """The samples a case leaves out on purpose, as its note states them."""
    if case.id != "era5":
        return set()
    first, stop = reader.index_range(path, "1979-01-01", "2023-01-01")  # the years before 1979 and the days of January 2023
    return set(range(reader.n_samples(path))) - set(range(first, stop))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_the_split_uses_every_sample_the_files_hold(case):
    root = os.environ.get("CAOS_DATA_ROOT", "").strip()
    if not root:
        pytest.skip("CAOS_DATA_ROOT is not set")
    doc = load_json(ROOT / "data" / "splits" / f"{case.id}.json")
    source = load_json(ROOT / "data" / "sources" / f"{doc['dataset_id']}.json")
    selected: dict[str, set[int]] = {}
    for name, samples in split.sample_ids(doc, source).items():
        if name == "evaluate":  # a part of test
            continue
        for s in samples:
            selected.setdefault(s.file, set()).add(s.index)
    raw = Tesela(Path(root) / "tesela").raw_dir(doc["dataset_id"])
    if not all((raw / name).exists() for name in selected):
        pytest.skip(f"the raw files of {case.id} are not in the data root")
    for name, indices in selected.items():
        path = raw / name
        held = set(range(case.reader.n_samples(path)))
        expected = held - left_out(case, case.reader, path)
        missing, beyond = sorted(expected - indices), sorted(indices - expected)
        assert not missing, f"{name}: the files hold {len(held)} samples and the split leaves out {len(missing)}, from {missing[0]}"
        assert not beyond, f"{name}: the split names {len(beyond)} samples it should not, from {beyond[0]}"
