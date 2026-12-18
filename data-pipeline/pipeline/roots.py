"""The roots a stage reads and writes. Every path outside the repository is derived from two environment variables, never
from a machine path written in the code: ``CAOS_DATA_ROOT`` (raw files, fields, statistics, descriptions, results) and
``CAOS_MODELS_ROOT`` (the baseline tokenizer state). A stage that finds one unset stops with a message naming it.

Tree under the data root, ``tesela/``::

    raw/<dataset>/<file>                          the dataset's own files, as the source manifest names them
    fields/<case>/<sample>.json + .bin            the field records preprocess derives (float32, little endian)
    stats/<case>.json                             the training-split statistics (range, mean, std)
    descriptions/<case>/<method>/<bound>/<sample>.tsd
    results/<case>/<method>/<bound>.jsonl         one result record per line
"""
from __future__ import annotations

import os
from pathlib import Path


class RootError(RuntimeError):
    """A root the stage needs is not configured."""


def _root(name: str) -> Path:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RootError(f"{name} is not set: it names the root the pipeline reads and writes (see data/README.md)")
    return Path(value)


def data_root() -> Path:
    return _root("CAOS_DATA_ROOT")


def models_root() -> Path:
    return _root("CAOS_MODELS_ROOT")


class Tesela:
    """The product's tree under a base directory: ``Tesela(data_root() / "tesela")`` for the real run, a temporary
    directory for a sandbox."""

    def __init__(self, base: str | Path) -> None:
        self.base = Path(base)
        self.root = self.base

    def raw_dir(self, dataset_id: str) -> Path:
        return self.base / "raw" / dataset_id

    def fields_dir(self, case_id: str) -> Path:
        return self.base / "fields" / case_id

    def stats_path(self, case_id: str) -> Path:
        return self.base / "stats" / f"{case_id}.json"

    def descriptions_dir(self, case_id: str, method_id: str, bound_tag: str) -> Path:
        return self.base / "descriptions" / case_id / method_id / bound_tag

    def results_path(self, case_id: str, method_id: str, bound_tag: str) -> Path:
        return self.base / "results" / case_id / method_id / f"{bound_tag}.jsonl"


def tesela_root() -> Path:
    return data_root() / "tesela"


def raw_dir(dataset_id: str) -> Path:
    return Tesela(tesela_root()).raw_dir(dataset_id)


def fields_dir(case_id: str) -> Path:
    return Tesela(tesela_root()).fields_dir(case_id)


def stats_path(case_id: str) -> Path:
    return Tesela(tesela_root()).stats_path(case_id)


def descriptions_dir(case_id: str, method_id: str, bound_tag: str) -> Path:
    return Tesela(tesela_root()).descriptions_dir(case_id, method_id, bound_tag)


def results_path(case_id: str, method_id: str, bound_tag: str) -> Path:
    return Tesela(tesela_root()).results_path(case_id, method_id, bound_tag)


def baseline_dir() -> Path:
    return models_root() / "tesela" / "baseline"
