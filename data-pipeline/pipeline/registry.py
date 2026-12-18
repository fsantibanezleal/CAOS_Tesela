"""The case registry, cases grouped by CATEGORY. The App shows ONE selected case; Experiments/Benchmark show
cross-case summaries by category."""
from __future__ import annotations

from .cases.airfrans import CASE as AIRFRANS
from .cases.base import Case
from .cases.cavity import CASE as CAVITY
from .cases.darcy import CASE as DARCY
from .cases.diffreact import CASE as DIFFREACT
from .cases.era5 import CASE as ERA5
from .cases.isabel import CASE as ISABEL
from .cases.miranda import CASE as MIRANDA
from .cases.nyx import CASE as NYX
from .cases.swe import CASE as SWE
from .cases.trl2d import CASE as TRL2D
from .cases.trl2d import DEFAULT_CASE

CASES: tuple[Case, ...] = (TRL2D, DARCY, SWE, DIFFREACT, CAVITY, ERA5, AIRFRANS, NYX, MIRANDA, ISABEL)
_BY_ID: dict[str, Case] = {c.id: c for c in CASES}


def list_cases() -> list[Case]:
    return list(CASES)


def get_case(case_id: str) -> Case:
    if case_id not in _BY_ID:
        raise KeyError(f"unknown case: {case_id!r}. known: {sorted(_BY_ID)}")
    return _BY_ID[case_id]


def default_case() -> str:
    return DEFAULT_CASE


def list_categories() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for c in CASES:
        out.setdefault(c.category["en"], []).append(c.id)
    return out
