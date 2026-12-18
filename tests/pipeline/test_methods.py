"""The methods of this unit: four entries with names, references and a factory each."""
from __future__ import annotations

import re

import numpy as np
import pytest

from pipeline import bounds as bounds_mod
from pipeline import methods

IDS = ("lorenzo", "certified", "lsq-projection", "tightened-bound")
RANKING = re.compile(r"\b(best|better|worse|worst|optimal|superior|state of the art|sota|classical|beyond)\b", re.I)


def test_four_methods_in_ladder_order() -> None:
    assert tuple(methods.ids()) == IDS


def test_every_method_names_itself_and_its_reference_in_both_languages() -> None:
    for mid in IDS:
        m = methods.get(mid)
        assert set(m.name) == {"en", "es"} and m.name["en"] and m.name["es"]
        assert m.reference["text"] and set(m.reference) == {"text", "doi", "url"}
        assert m.reference["url"] is None or m.reference["url"].startswith("https://")
        assert not RANKING.search(m.name["en"]) and not RANKING.search(m.name["es"]), m.name
        assert m.domains and set(m.domains) <= {"grid", "latlon", "mesh2d", "pointcloud"}


def test_the_names_describe_the_methods() -> None:
    names = {i: methods.get(i).name["en"] for i in IDS}
    assert names == {"lorenzo": "Lorenzo predictor", "certified": "Certified conservative recovery",
                     "lsq-projection": "Least-squares integral projection", "tightened-bound": "Tightened pointwise bound"}


def test_families_and_flags() -> None:
    fam = {i: methods.get(i).family for i in IDS}
    assert fam == {"lorenzo": "predictive", "certified": "certified", "lsq-projection": "constraint",
                   "tightened-bound": "constraint"}
    assert [methods.get(i).conservation for i in IDS] == [False, True, True, True]
    # the projection is the one method whose pointwise bound is not guaranteed: a violation is counted, not fatal
    assert [methods.get(i).bound_guaranteed for i in IDS] == [True, True, False, True]


def test_the_certified_factory_asks_for_blocks_of_16_with_the_automatic_box_share() -> None:
    codec, kwargs = methods.get("certified").build(bounds_mod.Bound.make("e1e-3", 1e-3, span=10.0, spacing=(1.0, 1.0)))
    assert codec.id == "certified"
    assert codec.params["base"] == "lorenzo" and codec.params["beta"] == "auto"
    assert (codec.params["regions"], codec.params["block"], codec.params["functionals"]) == ("blocks", 16, 1)
    assert kwargs["tau"] > 0


@pytest.mark.parametrize("mid", ["certified", "lsq-projection", "tightened-bound"])
def test_conserving_factories_pass_tau_and_the_declared_delta(mid) -> None:
    b = bounds_mod.Bound.make("e1e-3", 1e-3, span=10.0, spacing=(1.0, 1.0))
    codec, kwargs = methods.get(mid).build(b)
    assert kwargs["tau"] == b.tau and kwargs["delta"] == b.delta
    assert codec.params["base"] == "lorenzo"


def test_the_lorenzo_factory_takes_no_tau() -> None:
    codec, kwargs = methods.get("lorenzo").build(bounds_mod.Bound.make("e1e-3", 1e-3, span=10.0, spacing=(1.0, 1.0)))
    assert codec.id == "lorenzo" and "tau" not in kwargs


def test_bound_tag_and_tolerances_follow_the_brief() -> None:
    b = bounds_mod.Bound.make("e1e-3", 1e-3, span=40.0, spacing=(0.5, 0.25))
    assert b.eps == pytest.approx(0.04)
    w16 = 256 * 0.5 * 0.25
    assert b.tau == pytest.approx(0.01 * b.eps * w16)
    assert b.delta == pytest.approx(min(1e-6 * 40.0, 1e-3 * b.eps))
    assert bounds_mod.tag_of(1e-2) == "e1e-2" and bounds_mod.tag_of(1e-4) == "e1e-4" and bounds_mod.tag_of(5e-3) == "e5e-3"
    with pytest.raises(ValueError):
        bounds_mod.Bound.make("e1e-3", 1e-3, span=0.0, spacing=(1.0, 1.0))
    assert np.isfinite(b.delta)


def test_an_unknown_method_names_the_known_ones() -> None:
    with pytest.raises(KeyError, match="lorenzo"):
        methods.get("sz3")
