"""Gates of the established codecs: the lossless reference and the error-bounded and transform rows (SDD C-0 to C-7)."""
from __future__ import annotations

import numpy as np
import pytest
from conftest import EPS, SLACK, err_over_eps, field, run_live, within_bound
from teselado import codecs
from teselado.domain import Domain

from pipeline import methods


def _round_trip(codec, truth: np.ndarray, domain: Domain, **kw) -> np.ndarray:
    from teselado.description import Description

    desc = Description.from_bytes(codec.encode(truth, domain, EPS, **kw).to_bytes())
    return np.asarray(codec.decode(desc, domain))


def _fields(n: int = 4) -> list[np.ndarray]:
    return [field() * (1.0 + 0.1 * k) + 0.05 * k for k in range(n)]


def live_lossless_reference_is_exact(domain, truth) -> None:
    codec = codecs.get("zstd")
    from teselado.description import Description

    desc = Description.from_bytes(codec.encode(truth, domain, EPS).to_bytes())
    assert np.array_equal(np.asarray(codec.decode(desc, domain)), truth), "the lossless row decodes every value bit for bit"


def test_lossless_reference_is_exact(gate, domain, truth) -> None:
    live_lossless_reference_is_exact(domain, truth)
    gate("zstd", lambda c: None if c["max_err_over_eps"] == 0.0 else f"max error {c['max_err_over_eps']} eps", ("zstd-exact",))


def live_lorenzo_bound_holds(domain, truth) -> None:
    assert err_over_eps(truth, _round_trip(codecs.get("lorenzo"), truth, domain)) <= 1.0 + SLACK


def test_lorenzo_bound_holds(gate, domain, truth) -> None:
    live_lorenzo_bound_holds(domain, truth)
    gate("lorenzo", within_bound, ("lorenzo-bound-holds",))


def live_classed_residual_bound_holds(domain, truth, bound) -> None:
    classed, _ = methods.get("lorenzo-classes").build(bound)
    assert classed.encode(truth, domain, EPS).header["codec"]["params"]["residual_coding"] == "adaptive"
    assert err_over_eps(truth, _round_trip(classed, truth, domain)) <= 1.0 + SLACK
    assert classed.encode(truth, domain, EPS).payload_bits <= codecs.get("lorenzo").encode(truth, domain, EPS).payload_bits


def test_classed_residual_bound_holds(gate, domain, truth, bound) -> None:
    live_classed_residual_bound_holds(domain, truth, bound)
    gate("lorenzo-classes", within_bound, ("regional-classes-never-longer", "regional-classes-rate"))


def live_sz3_bound_holds(domain, truth) -> None:
    assert err_over_eps(truth, _round_trip(codecs.get("sz3"), truth, domain)) <= 1.0 + SLACK


def test_sz3_bound_holds(gate, domain, truth) -> None:
    live_sz3_bound_holds(domain, truth)
    gate("sz3", within_bound, ("sz3-bound-holds",))


def live_zfp_bound_holds(domain, truth) -> None:
    assert err_over_eps(truth, _round_trip(codecs.get("zfp"), truth, domain)) <= 1.0 + SLACK


def test_zfp_bound_holds(gate, domain, truth) -> None:
    live_zfp_bound_holds(domain, truth)
    gate("zfp", within_bound, ("zfp-bound-holds",))


def live_sperr_bound_holds(domain, truth) -> None:
    assert err_over_eps(truth, _round_trip(codecs.get("sperr"), truth, domain)) <= 1.0 + SLACK


def test_sperr_bound_holds(gate, domain, truth) -> None:
    live_sperr_bound_holds(domain, truth)
    gate("sperr", within_bound, ("sperr-bound-holds",))


def live_patch_pca_bound_holds(domain, truth) -> None:
    codec = codecs.get("patch-pca", patch=8).fit(_fields(), domain, seed=0)
    assert err_over_eps(truth, _round_trip(codec, truth, domain)) <= 1.0 + SLACK


def test_patch_pca_bound_holds(gate, domain, truth) -> None:
    live_patch_pca_bound_holds(domain, truth)
    gate("patch-pca", within_bound, ("patch-pca-bound-holds",))


def live_shape_gain_vq_bound_holds(domain, truth) -> None:
    codec = codecs.get("shape-gain-vq", patch=8, codebook_bits=3).fit(_fields(), domain, seed=0)
    assert err_over_eps(truth, _round_trip(codec, truth, domain)) <= 1.0 + SLACK


def test_shape_gain_vq_bound_holds(gate, domain, truth) -> None:
    live_shape_gain_vq_bound_holds(domain, truth)
    gate("shape-gain-vq", within_bound, ("shape-gain-vq-bound-holds",))


def live_legendre_exact_on_polynomials(domain) -> None:
    """A field that is a tensor polynomial of degree at most the codec's maximum is reproduced inside the bound with the Legendre
    coefficients alone: the residual stream codes nothing but zeros."""
    from teselado.entropy import decode_ints

    g = np.linspace(-1.0, 1.0, 32)
    x, y = np.meshgrid(g, g, indexing="ij")
    poly = 0.4 + 0.8 * x - 0.5 * y + 0.3 * x * y - 0.6 * x**2 + 0.2 * y**2 * x
    codec = codecs.get("legendre", patch=16)
    desc = codec.encode(poly, domain, EPS)
    assert err_over_eps(poly, codec.decode(desc, domain)) <= 1.0 + SLACK
    streams = dict(desc.streams)
    name = next(n for n in streams if "residual" in n)
    assert not decode_ints(streams[name], domain.n_values).any(), "no residual is needed on a polynomial of the codec's degree"


def test_legendre_exact_on_polynomials(gate, domain) -> None:
    live_legendre_exact_on_polynomials(domain)
    gate("legendre", within_bound, ("legendre-bound-holds",))


LIVE = [live_lossless_reference_is_exact, live_lorenzo_bound_holds, live_classed_residual_bound_holds, live_sz3_bound_holds, live_zfp_bound_holds, live_sperr_bound_holds,
        live_patch_pca_bound_holds, live_shape_gain_vq_bound_holds, live_legendre_exact_on_polynomials]


@pytest.mark.parametrize("live", LIVE, ids=lambda f: f.__name__)
def test_the_engine_check_of_the_gate_passes_on_its_own(live, request) -> None:
    """The live part of each gate, apart from the committed matrix: it passes whatever the state of the bake."""
    run_live(live, request)


def test_the_established_rows_are_the_ones_the_gates_cover() -> None:
    covered = {"zstd", "lorenzo", "lorenzo-classes", "sz3", "zfp", "sperr", "patch-pca", "shape-gain-vq", "legendre"}
    assert covered <= set(methods.all_ids())


@pytest.mark.parametrize("mid", ["lorenzo", "sz3", "zfp", "sperr"])
def test_the_engine_checks_hold_on_a_second_field(mid, domain) -> None:
    other = np.cos(np.linspace(0, 9, 32))[:, None] * np.sin(np.linspace(0, 4, 32))[None, :]
    assert err_over_eps(other, _round_trip(codecs.get(mid), other, domain)) <= 1.0 + SLACK
