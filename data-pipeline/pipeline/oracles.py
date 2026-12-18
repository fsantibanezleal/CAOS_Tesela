"""Oracles: two analytic checks the engine's methods are held to, run in the tests and read by the notebooks.

An oracle shares no code with the pipeline's stages: it builds a field whose answer is known without running a codec and
states what every method must do with it.

Constant field: every method decodes it within eps, and the certified recovery keeps every region integral within tau
(the integral of a constant over a block is the constant times the block's weight, and the quantized target is exact up
to the integral's own step).

Affine ramp ``x[i, j] = a i + b j + c`` with the coefficients on the quantization lattice (multiples of ``2 eps``): the
first-order Lorenzo predictor ``x[i-1, j] + x[i, j-1] - x[i-1, j-1]`` reproduces it exactly, so the integer residuals
beyond the first row and column are all zero, and along the first row (column) every residual is the same step.
"""
from __future__ import annotations

import numpy as np
from teselado import certify, metrics
from teselado.domain import Domain

from . import bounds as bounds_mod
from . import methods


def constant_field(method_id: str, value: float, shape: tuple[int, int]) -> dict:
    """Encode and decode a constant field with one method; report what the guarantees are about."""
    span = max(abs(value), 1.0)
    domain = Domain.grid(shape)
    bound = bounds_mod.Bound.make("e1e-3", 1e-3, span=span, spacing=domain.spacing)
    codec, kwargs = methods.get(method_id).build(bound)
    x = np.full(shape, value, dtype=np.float32)
    desc = codec.encode(x, domain, bound.eps, **kwargs)
    y = codec.decode(desc, domain)
    labels, n_regions = certify.regions_for(domain, "blocks", bounds_mod.BLOCK)
    return {
        "max_err_over_eps": metrics.max_err_over_eps(x, y, bound.eps),
        "integral_err_over_tau": metrics.integral_error_over_tau(x, y, domain.weights(), labels, n_regions, bound.tau),
        "finite": bool(np.isfinite(y).all()),
        "n_regions": int(n_regions),
    }


def affine_ramp_residuals(shape: tuple[int, int], a: float, b: float, c: float, eps: float) -> np.ndarray:
    """The integer residuals of the first-order Lorenzo predictor on the affine ramp ``a i + b j + c``, the
    coefficients snapped to the ``2 eps`` lattice; the neighbours outside the field count as zero."""
    step = 2.0 * eps
    qa, qb, qc = (int(np.rint(v / step)) for v in (a, b, c))
    ii, jj = np.mgrid[0:shape[0], 0:shape[1]]
    q = np.rint((qa * ii + qb * jj + qc) * step / step).astype(np.int64)
    padded = np.zeros((shape[0] + 1, shape[1] + 1), dtype=np.int64)
    padded[1:, 1:] = q
    return q - (padded[:-1, 1:] + padded[1:, :-1] - padded[:-1, :-1])

