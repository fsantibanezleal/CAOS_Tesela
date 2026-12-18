"""The split stage: the committed split manifest of a case (data/splits/<case_id>.json) checked against its source
manifest and expanded to sample ids. A selector is ``{file, start, stop, step}`` over the sample indices of one file; the
four selections must be consistent with the declared counts and the three training-time splits must not share a sample
(the evaluate selection is a subset of the test one). A sample id is ``<split>-<k>-<i>``: the split, the position of the
file in the source manifest (two digits) and the index in the file (five digits); a dataset of one file leaves out the
position (``<split>-<i>``, four digits)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..io import contract

REPO = Path(__file__).resolve().parents[3]
SPLITS_DIR = REPO / "data" / "splits"
SOURCES_DIR = REPO / "data" / "sources"
SPLIT_NAMES = ("train", "val", "test", "evaluate")


class SplitError(ValueError):
    """A split manifest is inconsistent with its source or with itself."""


class SplitMissing(FileNotFoundError):
    """A case has no split manifest: it is not baked."""


@dataclass(frozen=True)
class Sample:
    sample_id: str
    split: str
    file: str
    index: int


def _expand(split: dict, source: dict) -> dict[str, list[Sample]]:
    position = {f["name"]: k for k, f in enumerate(source["files"])}
    single = len(position) == 1  # a one-file dataset has no file position to state
    out: dict[str, list[Sample]] = {}
    for name in SPLIT_NAMES:
        label = "test" if name == "evaluate" else name
        samples: list[Sample] = []
        for sel in split[name]:
            if sel["file"] not in position:
                raise SplitError(f"{name}: file {sel['file']} is not in the source manifest of {source['dataset_id']}")
            k = position[sel["file"]]
            for i in range(sel["start"], sel["stop"], sel["step"]):
                sid = f"{label}-{i:04d}" if single else f"{label}-{k:02d}-{i:05d}"
                samples.append(Sample(sid, label, sel["file"], i))
        out[name] = samples
    return out


def sample_ids(split: dict, source: dict) -> dict[str, list[Sample]]:
    """The samples of each selection, in selector order."""
    return _expand(split, source)


def check(split: dict, source: dict) -> dict[str, list[Sample]]:
    """Validate ``split`` against ``source``; return the expanded samples. Raises SplitError naming what is wrong."""
    errs = contract.validate(split, "split-manifest")
    if errs:
        raise SplitError("the split manifest departs from its schema: " + "; ".join(errs[:5]))
    if split["dataset_id"] != source["dataset_id"]:
        raise SplitError(f"the split is for dataset {split['dataset_id']}, the source is {source['dataset_id']}")
    samples = _expand(split, source)
    seen: dict[tuple[str, int], str] = {}
    for name in ("train", "val", "test"):
        for s in samples[name]:
            key = (s.file, s.index)
            if key in seen:
                raise SplitError(f"the selections overlap: {s.file} sample {s.index} is in {seen[key]} and {name}")
            seen[key] = name
    test_keys = {(s.file, s.index) for s in samples["test"]}
    outside = [s for s in samples["evaluate"] if (s.file, s.index) not in test_keys]
    if outside:
        raise SplitError(f"evaluate must select from test: {outside[0].file} sample {outside[0].index} is not in test")
    for name in SPLIT_NAMES:
        if len(samples[name]) != split["counts"][name]:
            raise SplitError(f"{name}: the manifest declares {split['counts'][name]} samples, its selectors expand to "
                             f"{len(samples[name])}")
    return samples


def load(case_id: str, directory: str | Path | None = None) -> dict:
    """The validated split manifest of ``case_id``; SplitMissing when the case has none."""
    path = Path(directory) / f"{case_id}.json" if directory else SPLITS_DIR / f"{case_id}.json"
    if not path.is_file():
        raise SplitMissing(f"{case_id}: no split manifest at {path.name}; the case is not baked")
    doc = json.loads(path.read_text(encoding="utf-8"))
    errs = contract.validate(doc, "split-manifest")
    if errs:
        raise SplitError(f"{path.name} departs from its schema: " + "; ".join(errs[:5]))
    return doc


def load_source(dataset_id: str, directory: str | Path | None = None) -> dict:
    path = Path(directory) / f"{dataset_id}.json" if directory else SOURCES_DIR / f"{dataset_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"no source manifest {path.name}")
    doc = json.loads(path.read_text(encoding="utf-8"))
    contract.require(doc, "source-manifest", path.name)
    return doc
