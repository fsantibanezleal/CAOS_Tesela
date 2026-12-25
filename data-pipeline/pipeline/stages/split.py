"""The split stage: the committed split manifest of a case (data/splits/<case_id>.json) checked against its source
manifest and expanded to sample ids. A selector is ``{file, start, stop, step}`` over the sample indices of one file; the
four selections must be consistent with the declared counts and the three training-time splits must not share a sample
(the evaluate selection is a subset of the test one). A sample id is ``<split>-<k>-<i>``: the split, the position of the
file in the source manifest (two digits) and the index in the file (five digits); a dataset of one file leaves out the
position (``<split>-<i>``, four digits)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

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


def file_positions(source: dict) -> dict[str, int]:
    """The position of each file in the source manifest."""
    return {f["name"]: k for k, f in enumerate(source["files"])}


def run_id(position: int, sizes: list[int], index: int) -> str:
    """The id of the independent run of sample ``index`` of the file at ``position``, ``<k>-<g>``: ``sizes`` is the file's
    ``reader.group_sizes``, the number of consecutive samples of each run."""
    if index >= 0:
        end = 0
        for g, size in enumerate(sizes):
            end += size
            if index < end:
                return f"{position:02d}-{g:04d}"
    raise IndexError(f"sample {index} is outside the {sum(sizes)} samples of the file's runs")


def _expand(split: dict, source: dict) -> dict[str, list[Sample]]:
    position = file_positions(source)
    single = len({sel["file"] for key in SPLIT_NAMES for sel in split[key]}) == 1  # one data file: no position to state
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


# ---- the builder: a split manifest derived from the files by the policy a case declares -------------------------------------

VAL_SHARE = 0.1


def runs(start: int, stop: int, bad: list[int]) -> list[tuple[int, int]]:
    """The sample runs of ``[start, stop)`` that remain when the samples in ``bad`` are left out."""
    out: list[tuple[int, int]] = []
    cur = start
    for b in sorted(x for x in bad if start <= x < stop):
        if b > cur:
            out.append((cur, b))
        cur = b + 1
    if cur < stop:
        out.append((cur, stop))
    return out


def evaluate_selector(file: str, start: int, stop: int, n: int, bad: list[int]) -> dict:
    """The held-out choice as one range ``start, start+step, ...`` of the test samples ``[start, stop)``: ``n`` samples spread by
    a constant step (all of them when the test selection is smaller), the start moved up until no stepped sample is excluded."""
    total = stop - start
    if total <= n:
        step, count = 1, total
    else:
        step, count = total // n, n
    badset = set(bad)
    first = start
    while first + step * (count - 1) < stop:
        picked = range(first, first + step * (count - 1) + 1, step)
        if not badset.intersection(picked):
            return {"file": file, "start": first, "stop": first + step * (count - 1) + 1, "step": step}
        first += 1
    raise ValueError(f"{file}: no range of {count} samples with step {step} avoids the excluded samples inside [{start}, {stop})")


def scan_non_finite(reader, path: str | Path, batch: int = 64) -> list[int]:
    """The samples of the file with a non-finite value, in index order (the file is read once, ``batch`` samples at a time)."""
    n = reader.n_samples(path)
    bad: list[int] = []
    for first in range(0, n, batch):
        idx = list(range(first, min(n, first + batch)))
        for i, a in zip(idx, reader.read(path, idx)):
            if not np.isfinite(a).all():
                bad.append(i)
    return bad


def _share(n: int, fractions: tuple[float, float]) -> tuple[int, int, int]:
    n_train, n_val = round(fractions[0] * n), round(fractions[1] * n)
    return n_train, n_val, n - n_train - n_val


def _interleaved(reader, path: Path, spec: dict, bad: list[int], n_evaluate: int) -> tuple[dict[str, list[tuple[int, int]]], list[tuple[int, int, int]]]:
    """Whole flows taken at fixed positions: within each kind, in the file's order, the flow at position ``test`` of every
    ``every`` goes to test and the one at position ``val`` to validation, each with every run that repeats it
    (``reader.group_flows``), so no selection holds a copy of a field of another. A flow has the kind and the place of its
    first run. For a collection listed in parameter order, where the last tenth of the file is one corner of the parameters, and
    for one that repeats its flows. Returns the ``[start, stop)`` ranges of each selection and the ``(start, stop, step)`` ranges
    to evaluate: the first runs of the test flows share ``n_evaluate`` as evenly as they can, the longer runs
    first, each with a constant step that ends at its last time step and never takes its first, the initial condition."""
    seen: dict[str, int] = {}
    ranges: dict[str, list[tuple[int, int]]] = {"train": [], "val": [], "test": []}
    held: list[list[int]] = []
    badset, start = set(bad), 0
    part_of: dict[int, str] = {}
    for g, (size, kind, flow) in enumerate(zip(reader.group_sizes(path), reader.group_kinds(path), reader.group_flows(path))):
        if flow == g:
            position = seen.get(kind, 0) % spec["every"]
            seen[kind] = seen.get(kind, 0) + 1
            part_of[flow] = {spec["test"]: "test", spec["val"]: "val"}.get(position, "train")
        name = part_of[flow]
        if ranges[name] and ranges[name][-1][1] == start:
            ranges[name][-1] = (ranges[name][-1][0], start + size)
        else:
            ranges[name].append((start, start + size))
        if name == "test" and flow == g:
            held.append([i for i in range(start + 1, start + size) if i not in badset])
        start += size
    take = [0] * len(held)
    longest_first = sorted(range(len(held)), key=lambda k: -len(held[k]))
    while sum(take) < n_evaluate and any(take[k] < len(held[k]) for k in longest_first):
        for k in longest_first:
            if sum(take) < n_evaluate and take[k] < len(held[k]):
                take[k] += 1
    evaluate: list[tuple[int, int, int]] = []
    for steps, n in zip(held, take):
        if n:
            stride = len(steps) // n
            picked = sorted(steps[len(steps) - 1 - j * stride] for j in range(n))
            gaps = {b - a for a, b in zip(picked, picked[1:])}
            if len(gaps) <= 1:
                evaluate.append((picked[0], picked[-1] + 1, gaps.pop() if gaps else 1))
            else:  # an excluded sample lies between the picks
                evaluate += [(i, i + 1, 1) for i in picked]
    return ranges, evaluate


def _ranges(policy: str, reader, path: Path, spec: dict) -> dict[str, tuple[int, int]]:
    """The ``[start, stop)`` sample range of train, val and test before the excluded samples are removed."""
    if policy == "contiguous":
        sizes = reader.group_sizes(path)
        n_train, n_val, _ = _share(len(sizes), (0.8, 0.1))
        edge = [0, sum(sizes[:n_train]), sum(sizes[:n_train + n_val]), sum(sizes)]
        return {"train": (edge[0], edge[1]), "val": (edge[1], edge[2]), "test": (edge[2], edge[3])}
    if policy == "temporal":
        return {k: reader.index_range(path, *spec[k]) for k in ("train", "val", "test")}
    if policy == "official":
        n_train_all, n_test = reader.split_sizes(path)
        n_val = round(spec.get("val_share", VAL_SHARE) * n_train_all)
        return {"train": (0, n_train_all - n_val), "val": (n_train_all - n_val, n_train_all),
                "test": (n_train_all, n_train_all + n_test)}
    if policy == "spatial":
        grid = reader.block_grid
        axis = spec["axis"]
        per = int(np.prod(grid[axis + 1:]))  # blocks in one slab of the split axis, in C order
        half = grid[axis] // 2
        if axis != 0 and int(np.prod(grid[:axis])) != 1:
            raise ValueError(f"a spatial split along axis {axis} needs one block along the axes before it, the grid is {grid}")
        lower = half * per
        n_val = max(1, math.floor(VAL_SHARE * lower))
        return {"train": (0, lower - n_val), "val": (lower - n_val, lower), "test": (lower, int(np.prod(grid)))}
    raise ValueError(f"unknown split policy {policy!r}; known: contiguous, interleaved, temporal, official, spatial")


def build_split(case_id: str, source: dict, reader, path: str | Path, spec: dict, *, bad: list[int], n_evaluate: int = 36) -> dict:
    """The split manifest of a one-file case: ``spec`` names the policy and its parameters and the file; ``bad`` lists the
    samples with a non-finite value, which no selection contains. ``spec['evaluate'] == 'all'`` evaluates every test sample."""
    policy, file = spec["policy"], spec["file"]
    if policy == "interleaved":
        parts, held = _interleaved(reader, Path(path), spec, bad, n_evaluate)
    else:
        parts, held = {k: [r] for k, r in _ranges(policy, reader, Path(path), spec).items()}, []
    sel = {k: [{"file": file, "start": a, "stop": b, "step": 1} for lo, hi in part for a, b in runs(lo, hi, bad)] for k, part in parts.items()}
    test_runs = [(s["start"], s["stop"]) for s in sel["test"]]
    if not test_runs:
        raise ValueError(f"{case_id}: no test sample is left after the exclusions")
    if policy == "interleaved":
        evaluate = [{"file": file, "start": a, "stop": b, "step": step} for a, b, step in held]
    elif spec.get("evaluate") == "all" or sum(b - a for a, b in test_runs) <= n_evaluate:
        evaluate = [{"file": file, "start": a, "stop": b, "step": 1} for a, b in test_runs]
    else:
        evaluate = [evaluate_selector(file, *parts["test"][0], n_evaluate, bad)]
    doc = {
        "schema": "tesela.split/v1", "case_id": case_id, "dataset_id": source["dataset_id"], "policy": policy, "seed": None,
        "train": sel["train"], "val": sel["val"], "test": sel["test"], "evaluate": evaluate,
        "counts": {k: sum(len(range(s["start"], s["stop"], s["step"])) for s in sel[k]) for k in ("train", "val", "test")}
        | {"evaluate": sum(len(range(s["start"], s["stop"], s["step"])) for s in evaluate)},
        "note": spec.get("note") or {"en": f"Split by the {policy} policy.", "es": f"Partición de política {policy}."},
    }
    if bad:
        shown = ", ".join(str(b) for b in bad[:20]) + (f" and {len(bad) - 20} more" if len(bad) > 20 else "")
        doc["note"] = {"en": doc["note"]["en"] + f" Samples with a non-finite value are in no selection: {shown}.",
                       "es": doc["note"]["es"] + f" Las muestras con un valor no finito no están en ninguna selección: {shown}."}
    return doc


def write_split(path: str | Path, doc: dict) -> None:
    from ..io import formats

    formats.write_json(path, doc)
