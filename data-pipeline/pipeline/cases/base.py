"""A case: one field of one dataset measured by every method at every bound. Declarative: what the data is, how to read
it, which bounds and methods it is measured with and what a reader should see (the expectations the bake checks)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence

import numpy as np
from teselado.domain import Domain


class Reader(Protocol):
    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray: ...

    def domain(self, path: str | Path) -> Domain: ...


@dataclass(frozen=True)
class Case:
    id: str
    title: dict[str, str]
    category: dict[str, str]
    real_or_synthetic: str
    dataset_id: str
    variable: str
    unit: str
    domain_kind: str
    shape: tuple[int, ...]
    bounds: tuple[tuple[str, float], ...]
    default_bound: str
    methods: tuple[str, ...]
    expect: dict[str, tuple[float, float]]
    publish: str
    reader: Any = field(repr=False, compare=False, default=None)

    def domain(self, raw_file: str | Path) -> Domain:
        return self.reader.domain(raw_file)

    def bound_rel(self, tag: str) -> float:
        return dict(self.bounds)[tag]
