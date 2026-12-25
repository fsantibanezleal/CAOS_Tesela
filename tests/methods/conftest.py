"""Shared pieces of the method gates. A gate has two parts. The committed part reads ``data/derived/matrix.json`` and asserts the
row's acceptance criterion on every case and bound the row covers; while the committed matrix predates the full bake the rows are
absent and the gate fails naming them, which is the honest state. The live part runs the engine on a small fixture field, so the
gate tests the code and not only the numbers; it needs no data root, no model and no GPU.

A criterion is gated as met only where it is a guarantee the product must hold (``GATED``). Every other one is a target that
is published as it came out (``REPORTED``): the matrix must state it, and no page or document may claim it while it is missed."""
from __future__ import annotations

import inspect
import json
import pathlib
import re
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

# the guarantees, by the row whose gate requires them met: the pointwise bound, the region integrals, and what holds by the way
# a description is built (lossless, never longer than the predictor, every prefix decodes within its bound)
GATED: dict[str, tuple[str, ...]] = {
    "certified": ("certified-bound-cpu", "certified-bound-cuda", "certified-bound-browser", "certified-integrals",
                  "certified-projection-recovery", "certified-sz3-recovery", "certified-sperr-recovery",
                  "certified-set-field-recovery"),
    "tessellation": ("tessellation-bound-holds", "tessellation-prefix-bounds", "tesela-recovery"),
    "zstd": ("zstd-exact",),
    "lorenzo": ("lorenzo-bound-holds",),
    "lorenzo-classes": ("lorenzo-classes-bound-holds", "regional-classes-never-longer"),
    "sz3": ("sz3-bound-holds",),
    "zfp": ("zfp-bound-holds",),
    "sperr": ("sperr-bound-holds",),
    "patch-pca": ("patch-pca-bound-holds",),
    "shape-gain-vq": ("shape-gain-vq-bound-holds",),
    "legendre": ("legendre-bound-holds",),
    "vqvae": ("vqvae-bound-holds",),
    "fsq": ("fsq-bound-holds",),
    "rfsq": ("rfsq-bound-holds", "rfsq-prefixes-decode"),
    "ae-predictor": ("ae-predictor-bound-holds",),
    "set-field": ("set-field-bound-holds", "learned-bound-cuda"),
    "lsq-projection": ("lsq-projection-integrals",),
    "tightened-bound": ("tightened-bound-bound-holds", "tightened-bound-integrals"),
    "running-budget": ("running-budget-bound-holds", "running-budget-integrals"),
    "restore": ("restore-bound-holds", "restore-integrals"),
}

# reported and not gated: (criterion, why it may be missed)
REPORTED: tuple[tuple[str, str], ...] = (
    ("certified-overhead", "a rate target of the certified recovery"),
    ("certified-rate-vs-tightened", "a rate target of the certified recovery"),
    ("certified-classes-below-lorenzo", "a rate target of the certified recovery"),
    ("certified-price-of-integrals", "a rate target of the certified recovery"),
    ("certified-offsets-below-projection", "a comparison of two mechanisms that both hold the guarantees"),
    ("regional-classes-rate", "a rate target of the regional entropy tables"),
    ("tessellation-rate", "a rate hypothesis of the tessellation"),
    ("tessellation-bound-tightness", "how close the certified bound comes, not whether it holds"),
    ("residual-coding-share", "where the tessellation's saving comes from"),
    ("learned-symbols-rare", "how often a learned symbol pays its bits"),
    ("vqvae-usage-perplexity", "codebook statistics; the gate of the row already requires them in every measured cell"),
)

_CLAIM = re.compile(r"\b(is|are|was|were) met\b|\bholds\b")


def claim_lines(root: pathlib.Path, cid: str) -> list[str]:
    """The lines that claim a criterion: a source line of the web that names it (the web takes every criterion from the
    matrix, so it has no reason to name one), or a line of a document that names it and says it is met."""
    named = re.compile(rf"(?<![\w-]){re.escape(cid)}(?![\w-])")
    web = [p for p in (root / "frontend" / "src").rglob("*.ts*") if not re.search(r"\.(test|gen)\.", p.name)]
    out = []
    for path in sorted([*web, *(root / "docs").rglob("*.md")]):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if named.search(line) and (path.suffix != ".md" or _CLAIM.search(line)):
                out.append(f"{path.relative_to(root).as_posix()}:{n}")
    return out


def criterion_problems(matrix: dict, met: tuple[str, ...] = (), stated: tuple[str, ...] = (),
                       root: pathlib.Path = ROOT) -> list[str]:
    """What is wrong with the criteria of a matrix: each of ``met`` must be there and met; each of ``stated`` must be there
    with its measured sentence in both languages and, when missed, be claimed by no page and no document."""
    by_id = {c["id"]: c for c in matrix.get("criteria", [])}
    problems = []
    for cid in (*met, *stated):
        c = by_id.get(cid)
        if c is None:
            problems.append(f"the committed matrix has no criterion {cid!r}")
        elif cid in met:
            if not c["met"]:
                problems.append(f"criterion {cid!r} is not met: {c['measured']['en']}")
        elif not (c["measured"].get("en") and c["measured"].get("es")):
            problems.append(f"criterion {cid!r} has no measured sentence in both languages")
        elif not c["met"]:
            problems += [f"criterion {cid!r} is missed and claimed at {where}" for where in claim_lines(root, cid)]
    return problems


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
    """``gate(method_id, cell_check)``: the committed part of a method gate.

    Fails naming every missing piece: a row with no cell at all, a (case, bound) cell that is failed or not measured, a measured
    cell that does not satisfy ``cell_check(cell)`` (returns a reason or None), and every criterion of ``GATED[method_id]`` that
    is absent from the matrix or not met. Cells marked not applicable (a codec that does not run on that domain) are not part of the row's cover."""

    def check(method_id: str, cell_check: Callable[[dict], str | None]) -> None:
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
        problems += criterion_problems(committed, met=GATED.get(method_id, ()))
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
