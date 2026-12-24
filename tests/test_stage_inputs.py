"""``stage_inputs`` of scripts/local/workflow.json lists, for every case, its split manifest and its dataset's source
manifest: a stage built without one judges the committed readiness as stale. The list is derived from the committed
files, so a new case fails here until it is listed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _needed(root: Path) -> list[str]:
    """The stage inputs the committed splits need, sorted; a dataset shared by two cases appears once."""
    splits = sorted((root / "data" / "splits").glob("*.json"))
    assert splits, "data/splits holds no split manifest"
    needed: set[str] = set()
    for split in splits:
        dataset = json.loads(split.read_text(encoding="utf-8")).get("dataset_id")
        source = f"data/sources/{dataset}.json"
        assert dataset and (root / source).is_file(), f"case {split.stem}: no committed source manifest for dataset_id {dataset!r}"
        needed.update((f"data/splits/{split.name}", source))
    return sorted(needed)


def test_stage_inputs_name_every_cases_split_and_source():
    config = json.loads((ROOT / "scripts" / "local" / "workflow.json").read_text(encoding="utf-8"))
    assert config["stage_inputs"] == _needed(ROOT)


def _plant(root: Path, case: str, dataset: str | None, *, source: bool = True) -> None:
    for folder in ("splits", "sources"):
        (root / "data" / folder).mkdir(parents=True, exist_ok=True)
    split = {"case_id": case} if dataset is None else {"case_id": case, "dataset_id": dataset}
    (root / "data" / "splits" / f"{case}.json").write_text(json.dumps(split), encoding="utf-8")
    if source and dataset:
        (root / "data" / "sources" / f"{dataset}.json").write_text("{}", encoding="utf-8")


def test_an_added_case_is_needed_and_a_shared_dataset_is_listed_once(tmp_path):
    _plant(tmp_path, "one", "set-a")
    before = _needed(tmp_path)
    _plant(tmp_path, "two", "set-a")
    assert before == ["data/sources/set-a.json", "data/splits/one.json"]
    assert _needed(tmp_path) == ["data/sources/set-a.json", "data/splits/one.json", "data/splits/two.json"]


@pytest.mark.parametrize(("dataset", "source"), [(None, False), ("set-gone", False)])
def test_a_case_whose_dataset_cannot_be_read_is_named(tmp_path, dataset, source):
    _plant(tmp_path, "lost", dataset, source=source)
    with pytest.raises(AssertionError, match="case lost"):
        _needed(tmp_path)
