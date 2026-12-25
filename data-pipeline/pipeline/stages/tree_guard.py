"""Which tree the tessellation inside a description kept, read from the description header: the one rule of the evaluate stage
(result-record ``guard``) and of the export stage (case-bundle ``tessellation.guard``)."""
from __future__ import annotations

from typing import Any


def base_params_of(parsed: Any) -> dict:
    """The header parameters of the tessellation: the base of a recovery, else the codec's own."""
    params = parsed.header["codec"]["params"]
    return params.get("base_params", params)


def header_tree(parsed: Any) -> dict:
    """``{kept, patch}``: a header without the tree's adaptation is one fixed tree of ``fixed_patch``; else the pruned tree."""
    base = base_params_of(parsed)
    fixed = not base.get("adapt_tree", True)
    return {"kept": "fixed" if fixed else "pruned", "patch": base["fixed_patch"] if fixed else None}
