"""fx-grid, the synthetic case of the provider tree: a 32 x 32 field on a unit grid, the sum of two smooth modes and
seeded low-amplitude noise. One held-out field, one bound; it stands in for a real case wherever a consumer needs a
document before the real producer has run, and it is never registered as a case of the product."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from teselado.domain import Domain

from .base import Case
from .trl2d import METHODS, _expect

SHAPE = (32, 32)
SEED = 0


def generate(seed: int = SEED, shape: tuple[int, int] = SHAPE) -> np.ndarray:
    """The field: two modes plus noise of one thousandth of the amplitude, float32, from a seeded generator."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float64)
    smooth = 2.0 + np.sin(2 * np.pi * x / shape[1]) + 0.5 * np.cos(2 * np.pi * 3 * y / shape[0] + 0.3)
    return (smooth + 0.001 * rng.standard_normal(shape)).astype(np.float32)


class GeneratedReader:
    """Reads a raw float32 array of ``shape`` written by the fixtures stage (one field per file)."""

    def __init__(self, shape: tuple[int, ...] = SHAPE) -> None:
        self.shape = shape

    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray:
        data = np.fromfile(path, dtype="<f4").reshape(-1, *self.shape)
        return data[list(indices)].astype(np.float32)

    def domain(self, path: str | Path) -> Domain:
        return Domain.grid(self.shape)

    def group_sizes(self, path: str | Path) -> list[int]:
        return [1] * (Path(path).stat().st_size // (4 * int(np.prod(self.shape))))


def _expect_one() -> dict[str, tuple[float, float]]:
    return _expect()


CASE = Case(
    id="fx-grid",
    title={"en": "Fixture field on a unit grid", "es": "Campo de prueba en una malla unitaria"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="synthetic",
    dataset_id="fx-grid",
    variable="field",
    unit="arbitrary",
    domain_kind="grid",
    shape=SHAPE,
    bounds=(("e1e-3", 1e-3),),
    default_bound="e1e-3",
    methods=METHODS,
    expect=_expect_one(),
    publish="fields",
    reader=GeneratedReader(SHAPE),
)
