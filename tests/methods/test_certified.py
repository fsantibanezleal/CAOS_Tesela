"""Gate of the certified conservative recovery (SDD BS-1): the pointwise bound and every region integral hold on every platform,
and still hold when the decoder's own arithmetic is perturbed within delta."""
from __future__ import annotations

import numpy as np
import pytest
from conftest import SLACK, err_over_eps, integral_err, run_live
from teselado.description import Description

from pipeline import methods

PLATFORM_CRITERIA = ("certified-bound-cpu", "certified-bound-cuda", "certified-bound-browser", "certified-integrals",
                     "certified-overhead", "certified-rate-vs-tightened")


def _perturbation(delta: float, seed: int):
    """The engine's test hook: called as ``fn(name, array)`` with ``"v0"`` and ``"lambda"``, it adds noise of amplitude at most delta."""
    rng = np.random.default_rng(seed)

    def fn(name: str, array: np.ndarray) -> np.ndarray:
        a = np.asarray(array, dtype=np.float64)
        return a + rng.uniform(-delta, delta, size=a.shape)

    return fn


def live_bound_and_integrals_hold_under_decoder_perturbation(domain, truth, bound) -> None:
    codec, kwargs = methods.get("certified").build(bound)
    desc = Description.from_bytes(codec.encode(truth, domain, bound.eps, **kwargs).to_bytes())
    clean = np.asarray(codec.decode(desc, domain))
    assert err_over_eps(truth, clean, bound.eps) <= 1.0 + SLACK and integral_err(domain, truth, clean, bound) <= 1.0 + SLACK
    seen: list[str] = []
    for seed in range(4):
        hook = _perturbation(bound.delta, seed)

        def spy(name, array, hook=hook):
            seen.append(name)
            return hook(name, array)

        decoded = np.asarray(codec.decode(desc, domain, _perturb=spy))
        assert not np.array_equal(decoded, clean) or bound.delta == 0.0
        assert err_over_eps(truth, decoded, bound.eps) <= 1.0 + SLACK, f"the pointwise bound holds under perturbation (seed {seed})"
        assert integral_err(domain, truth, decoded, bound) <= 1.0 + SLACK, f"the region integrals hold under perturbation (seed {seed})"
    assert {"v0", "lambda"} <= set(seen), "the hook reaches the decoder's two inputs"


def test_bound_and_integrals_hold_under_decoder_perturbation(gate, domain, truth, bound) -> None:
    live_bound_and_integrals_hold_under_decoder_perturbation(domain, truth, bound)

    def cell(c: dict) -> str | None:
        if c["max_err_over_eps"] is None or c["max_err_over_eps"] > 1.0 + SLACK or c["bound_violations"]:
            return f"max error {c['max_err_over_eps']} eps"
        if c["integral_err_over_tau"] is None or c["integral_err_over_tau"] > 1.0 + SLACK:
            return f"integral error {c['integral_err_over_tau']} tau"
        return None

    gate("certified", cell, PLATFORM_CRITERIA)


@pytest.mark.parametrize("live", [live_bound_and_integrals_hold_under_decoder_perturbation], ids=lambda f: f.__name__)
def test_the_engine_check_of_the_gate_passes_on_its_own(live, request) -> None:
    run_live(live, request)
