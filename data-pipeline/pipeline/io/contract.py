"""Validation of documents against the contract schemas (docs/contracts/schemas/, one file per catalog row). The schema
files are the single source of every shape: nothing here re-declares one."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "contracts" / "schemas"


class ContractError(ValueError):
    """A document departs from its schema."""


@lru_cache(maxsize=None)
def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def validate(doc: Any, name: str) -> list[str]:
    """Every way ``doc`` departs from schema ``name`` as ``path: message``; empty when it conforms."""
    found = sorted(_validator(name).iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path])
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '$'}: {e.message}" for e in found]


def require(doc: Any, name: str, what: str | None = None) -> None:
    errs = validate(doc, name)
    if errs:
        label = f" ({what})" if what else ""
        raise ContractError(f"document{label} departs from {name}: " + "; ".join(errs[:6]))
