"""Gates of the integral-preserving rows built on the Lorenzo base: the least-squares projection and the tightened bound (SDD S-6 to S-9)."""
from __future__ import annotations

import numpy as np
import pytest
from conftest import EPS, SLACK, err_over_eps, integral_err, run_live, within_bound
from teselado.description import Description

from pipeline import methods


def _decode(mid: str, domain, truth, bound):
    codec, kwargs = methods.get(mid).build(bound)
    desc = Description.from_bytes(codec.encode(truth, domain, bound.eps, **kwargs).to_bytes())
    return np.asarray(codec.decode(desc, domain))


def live_least_squares_projection_keeps_integrals(domain, truth, bound) -> None:
    decoded = _decode("lsq-projection", domain, truth, bound)
    assert integral_err(domain, truth, decoded, bound) <= 1.0 + SLACK, "every region integral is within tau"
    # the pointwise bound is not guaranteed by the projection: it is measured, reported and finite
    assert np.isfinite(err_over_eps(truth, decoded, bound.eps))


def test_least_squares_projection_keeps_integrals(gate, domain, truth, bound) -> None:
    live_least_squares_projection_keeps_integrals(domain, truth, bound)
    gate("lsq-projection", lambda c: None if c["integral_err_over_tau"] is not None and c["integral_err_over_tau"] <= 1.0 + SLACK
         else f"integral error {c['integral_err_over_tau']} tau", ("lsq-projection-integrals",))


def live_tightened_bound_keeps_integrals(domain, truth, bound) -> None:
    decoded = _decode("tightened-bound", domain, truth, bound)
    assert integral_err(domain, truth, decoded, bound) <= 1.0 + SLACK
    assert err_over_eps(truth, decoded, bound.eps) <= 1.0 + SLACK, "the error stays inside the pointwise bound as well"


def test_tightened_bound_keeps_integrals(gate, domain, truth, bound) -> None:
    live_tightened_bound_keeps_integrals(domain, truth, bound)
    gate("tightened-bound", lambda c: within_bound(c) or (None if c["integral_err_over_tau"] <= 1.0 + SLACK
                                                         else f"integral error {c['integral_err_over_tau']} tau"),
         ("tightened-bound-bound-holds", "tightened-bound-integrals"))


def live_running_budget_keeps_bound_and_integrals(domain, truth, bound) -> None:
    _live_both_guarantees("running-budget", domain, truth, bound)


def test_running_budget_keeps_bound_and_integrals(gate, domain, truth, bound) -> None:
    live_running_budget_keeps_bound_and_integrals(domain, truth, bound)
    _gate_both_guarantees(gate, "running-budget")


def live_restore_keeps_bound_and_integrals(domain, truth, bound) -> None:
    _live_both_guarantees("restore", domain, truth, bound)


def test_restore_keeps_bound_and_integrals(gate, domain, truth, bound) -> None:
    live_restore_keeps_bound_and_integrals(domain, truth, bound)
    _gate_both_guarantees(gate, "restore")


def _live_both_guarantees(mid: str, domain, truth, bound) -> None:
    decoded = _decode(mid, domain, truth, bound)
    assert err_over_eps(truth, decoded, bound.eps) <= 1.0 + SLACK, "every value is within eps"
    assert integral_err(domain, truth, decoded, bound) <= 1.0 + SLACK, "every region integral is within tau"


def _gate_both_guarantees(gate, mid: str) -> None:
    gate(mid, lambda c: within_bound(c) or (None if c["integral_err_over_tau"] is not None
                                            and c["integral_err_over_tau"] <= 1.0 + SLACK
                                            else f"integral error {c['integral_err_over_tau']} tau"),
         (f"{mid}-bound-holds", f"{mid}-integrals"))


LIVE = [live_least_squares_projection_keeps_integrals, live_tightened_bound_keeps_integrals,
        live_running_budget_keeps_bound_and_integrals, live_restore_keeps_bound_and_integrals]


@pytest.mark.parametrize("live", LIVE, ids=lambda f: f.__name__)
def test_the_engine_check_of_the_gate_passes_on_its_own(live, request) -> None:
    run_live(live, request)


def test_the_fixture_bound_is_the_one_the_gates_state(bound) -> None:
    assert bound.eps == pytest.approx(EPS, rel=1e-9)
