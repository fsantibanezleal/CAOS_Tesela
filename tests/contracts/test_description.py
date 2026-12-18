"""Catalog row description 1.1.0 (boundary B4, the container the engine writes): the engine's headers validate against the
vendored schema, which is held identical to the installed engine's, and the provider tree's description is swappable."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import teselado
from pipeline import methods
from pipeline.bounds import Bound
from teselado import codecs
from teselado.description import Description
from teselado.domain import Domain

from contract_schemas import ROOT, errors, load_json

FIXTURES = ROOT / "docs" / "contracts" / "fixtures"


def engine_schema() -> Path:
    return Path(teselado.__file__).parent / "schemas" / "description.schema.json"


def test_engine_headers_validate():
    domain = Domain.grid((32, 32))
    x = np.random.default_rng(3).random((32, 32)).astype("float32")
    bound = Bound.make("e1e-3", 1e-3, span=1.0, spacing=domain.spacing)
    for mid in methods.ids():
        codec, kwargs = methods.get(mid).build(bound)
        desc = codec.encode(x, domain, bound.eps, **kwargs)
        assert errors("description", desc.header) == [], mid
        assert Description.from_bytes(desc.to_bytes()).header == desc.header, mid


def test_the_example_is_an_engine_header():
    assert errors("description", load_json(ROOT / "docs" / "contracts" / "examples" / "description-header.json")) == []


def test_vendored_schema_is_the_engine_schema():
    assert json.loads(engine_schema().read_text(encoding="utf-8")) == load_json(ROOT / "docs" / "contracts" / "schemas" / "description.schema.json")


def test_swap_fixture_and_engine_descriptions(world):
    """The fixture description parses and decodes within the bound, and is the container the evaluate stage wrote."""
    raw = (FIXTURES / "descriptions" / "fx-grid-lorenzo.tsd").read_bytes()
    desc = Description.from_bytes(raw)
    assert errors("description", desc.header) == []
    assert desc.header["codec"]["id"] == "lorenzo" and codecs.get("lorenzo").decode(desc, Domain.grid((32, 32))).shape == (32, 32)
    written = world.tree.descriptions_dir("fx-grid", "lorenzo", "e1e-3") / "test-0000.tsd"
    assert raw == written.read_bytes()
