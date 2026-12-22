"""Shared pieces of the method gates. A gate has two parts. The committed part reads ``data/derived/matrix.json`` and asserts the
row's acceptance criterion on every case and bound the row covers; while the committed matrix predates the full bake the rows are
absent and the gate fails naming them, which is the honest state. The live part runs the engine on a small fixture field, so the
gate tests the code and not only the numbers; it needs no data root, no model and no GPU."""
from __future__ import annotations

import inspect
import json
import pathlib
from collections.abc import Callable

import numpy as np
import pytest
from teselado import certify
from teselado.domain import Domain

from pipeline import bounds as bounds_mod

ROOT = pathlib.Path(__file__).resolve().parents[2]
MATRIX = ROOT / "data" / "derived" / "matrix.json"
EPS = 1e-2
SLACK = 1e-9


def field(n: int = 32) -> np.ndarray:
    """A smooth two-dimensional field on the unit square, with a little structure at both scales."""
    g = np.linspace(0.0, 1.0, n)
    x, y = np.meshgrid(g, g, indexing="ij")
    return np.sin(6.0 * x) * np.cos(5.0 * y) + 0.3 * np.sin(23.0 * x * y)


def err_over_eps(truth: np.ndarray, decoded: np.ndarray, eps: float = EPS) -> float:
    return float(np.abs(np.asarray(decoded, dtype=np.float64) - truth).max() / eps)


@pytest.fixture(scope="session")
def domain() -> Domain:
    return Domain.grid((32, 32))


@pytest.fixture(scope="session")
def truth() -> np.ndarray:
    return field()


@pytest.fixture(scope="session")
def bound() -> bounds_mod.Bound:
    """The pointwise bound at 1e-2 of the fixture's range, with its integral tolerance and delta."""
    span = float(np.ptp(field()))
    return bounds_mod.Bound.make("e1e-2", EPS / span, span=span, spacing=(1.0, 1.0))


def integral_err(domain: Domain, truth: np.ndarray, decoded: np.ndarray, bound: bounds_mod.Bound) -> float:
    from teselado import metrics

    labels, n_regions = certify.regions_for(domain, "blocks", bounds_mod.BLOCK)
    return float(metrics.integral_error_over_tau(truth, decoded, domain.weights(), labels, n_regions, bound.tau))


@pytest.fixture(scope="session")
def committed() -> dict:
    """The committed method matrix."""
    return json.loads(MATRIX.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def gate(committed: dict) -> Callable[..., None]:
    """``gate(method_id, cell_check, criteria)``: the committed part of a method gate.

    Fails naming every missing piece: a row with no cell at all, a (case, bound) cell that is failed or not measured, a measured
    cell that does not satisfy ``cell_check(cell)`` (returns a reason or None), and every named criterion that is absent from the
    matrix or not met. Cells marked not applicable (a codec that does not run on that domain) are not part of the row's cover."""

    def check(method_id: str, cell_check: Callable[[dict], str | None], criteria: tuple[str, ...] = ()) -> None:
        cells = [c for c in committed["cells"] if c["method_id"] == method_id]
        problems: list[str] = []
        if not cells:
            problems.append(f"the committed matrix has no row {method_id!r} (it predates the full bake)")
        for c in cells:
            where = f"{c['case_id']} {c['bound']}"
            if c["status"] in ("failed", "not-measured"):
                problems.append(f"{method_id} {where}: {c['status']}")
            elif c["status"] == "measured":
                why = cell_check(c)
                if why:
                    problems.append(f"{method_id} {where}: {why}")
        by_id = {c["id"]: c for c in committed.get("criteria", [])}
        for cid in criteria:
            if cid not in by_id:
                problems.append(f"the committed matrix has no criterion {cid!r}")
            elif not by_id[cid]["met"]:
                problems.append(f"criterion {cid!r} is not met: {by_id[cid]['measured']['en']}")
        assert not problems, "\n".join(problems)

    return check


def within_bound(cell: dict) -> str | None:
    """The acceptance of a row that guarantees the pointwise bound: no value above it on any field."""
    if cell["max_err_over_eps"] is None or cell["max_err_over_eps"] > 1.0 + SLACK:
        return f"max error {cell['max_err_over_eps']} eps"
    if cell["bound_violations"]:
        return f"{cell['bound_violations']} fields above the bound"
    return None


def run_live(live: Callable[..., None], request: pytest.FixtureRequest) -> None:
    """Run the live part of a gate with the fixtures its signature names."""
    live(**{name: request.getfixturevalue(name) for name in inspect.signature(live).parameters})
