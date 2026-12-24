"""Gate of the bound-targeted tessellation (SDD BS-2): the pruned tree codes the field in no more bits than a tree of one fixed
patch size, and no prefix of the description violates its certified bound."""
from __future__ import annotations

import numpy as np
import pytest
from conftest import SLACK, err_over_eps, within_bound
from teselado.domain import Domain
from teselado.learned.tessellation import TessellationCodec

from pipeline.stages import evaluate

N = 64
EPS_T = 1e-2
FIXED_PATCHES = (8, 16, 32, 64)  # the codec's p_min .. p_max


def _structured() -> np.ndarray:
    """A field with a smooth half and an oscillating half: the case where one patch size cannot fit both."""
    g = np.linspace(0.0, 1.0, N)
    x, y = np.meshgrid(g, g, indexing="ij")
    return 0.2 * np.sin(3.0 * x) + np.where(x > 0.5, 0.5 * np.sin(40.0 * y), 0.0)


def _codec(**params) -> TessellationCodec:
    return TessellationCodec(n_quantizers=3, **params).init_untrained(-1.0, 1.0, seed=3)


def live_pruning_minimizes_coded_bits_and_prefix_bounds_hold() -> None:
    domain, x = Domain.grid((N, N)), _structured()
    pruned = _codec()
    desc = pruned.encode(x, domain, EPS_T)
    assert err_over_eps(x, pruned.decode(desc, domain), EPS_T) <= 1.0 + SLACK
    bits = {p: _codec(adapt_tree=False, fixed_patch=p).encode(x, domain, EPS_T).payload_bits for p in FIXED_PATCHES}
    assert desc.payload_bits <= min(bits.values()), f"the pruned tree codes {desc.payload_bits} bits, the fixed trees {bits}"
    got = evaluate.measure_prefixes(pruned, desc, x, domain, EPS_T)
    assert [p["level"] for p in got] == [h["level"] for h in desc.header["prefixes"]] and got
    assert all(p["violations"] == 0 for p in got), "no prefix bound is violated"
    assert all(p["tightness"] is not None and p["tightness"] >= 1.0 - 1e-9 for p in got)


def test_pruning_minimizes_coded_bits_and_prefix_bounds_hold(gate) -> None:
    live_pruning_minimizes_coded_bits_and_prefix_bounds_hold()

    def cell(c: dict) -> str | None:
        why = within_bound(c)
        if why:
            return why
        if not c["prefixes"]:
            return "no prefix measured"
        bad = [p["level"] for p in c["prefixes"] if p["violations"]]
        return f"prefix levels {bad} violate their bound" if bad else None

    gate("tessellation", cell, ("tessellation-bound-holds", "tessellation-rate", "tessellation-prefix-bounds",
                                "tessellation-bound-tightness"))


@pytest.mark.parametrize("live", [live_pruning_minimizes_coded_bits_and_prefix_bounds_hold], ids=lambda f: f.__name__)
def test_the_engine_check_of_the_gate_passes_on_its_own(live) -> None:
    live()


def _bump() -> np.ndarray:
    """A localized feature on a flat background."""
    g = np.linspace(0.0, 1.0, N)
    x, y = np.meshgrid(g, g, indexing="ij")
    return np.exp(-((x - 0.3) ** 2 + (y - 0.6) ** 2) / 0.003)


def _smooth() -> np.ndarray:
    g = np.linspace(0.0, 1.0, N)
    x, y = np.meshgrid(g, g, indexing="ij")
    return np.sin(6.0 * x) * np.cos(5.0 * y)


@pytest.mark.parametrize("field", [_smooth, _bump], ids=["one-scale", "localized-bump"])
def test_the_guarded_tessellation_codes_at_most_the_best_fixed_tree(field) -> None:
    """The tree guard (``tree_guard``, on by default) also codes the field with every fixed tree of the patch range and keeps the
    description with the fewest payload bits, so the tessellation codes at most what every fixed tree of the range codes, by
    construction. Without it the pruning, which minimizes an estimate of the bits, can code more than a fixed tree."""
    domain, x = Domain.grid((N, N)), field()
    guarded = _codec().encode(x, domain, EPS_T).payload_bits
    fixed = min(_codec(adapt_tree=False, fixed_patch=p).encode(x, domain, EPS_T).payload_bits for p in FIXED_PATCHES)
    assert guarded <= fixed, f"the guarded tessellation codes {guarded} bits, the best fixed tree {fixed}"
