"""trl2d, the first case: the gas density of the turbulent radiative layer in two dimensions (The Well, Polymathic AI;
128 x 384 cells, 101 time steps per simulation). Measured at three bounds on 36 held-out fields (time steps 25, 50, 75
and 100 of the nine test simulations)."""
from __future__ import annotations

from ..datasets.the_well import TheWellReader
from .base import Case

METHODS = ("lorenzo", "certified", "lsq-projection", "tightened-bound")


def _expect() -> dict[str, tuple[float, float]]:
    e: dict[str, tuple[float, float]] = {}
    for m in ("lorenzo", "certified", "tightened-bound"):
        e[f"max_err_over_eps.{m}"] = (0.0, 1.0)
    for m in ("certified", "tightened-bound"):
        e[f"integral_err_over_tau.{m}"] = (0.0, 1.0)
    for m in METHODS:
        e[f"bpv.{m}"] = (0.0, 32.0)
    return e


CASE = Case(
    id="trl2d",
    title={"en": "Turbulent radiative layer, 2D", "es": "Capa radiativa turbulenta, 2D"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="real",
    dataset_id="the-well-trl2d",
    variable="density",
    unit="code units",
    domain_kind="grid",
    shape=(128, 384),
    bounds=(("e1e-2", 1e-2), ("e1e-3", 1e-3), ("e1e-4", 1e-4)),
    default_bound="e1e-3",
    methods=METHODS,
    expect=_expect(),
    publish="fields",
    reader=TheWellReader("density"),
)
DEFAULT_CASE = CASE.id
