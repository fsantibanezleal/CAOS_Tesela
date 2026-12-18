"""A case: one field of one dataset measured by every method at every bound. Declarative: what the data is, how to read
it, which bounds and methods it is measured with and what a reader should see (the expectations the bake checks)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence

import numpy as np
from teselado.domain import Domain

from .. import bounds as bounds_mod

ALL_METHODS = ("lorenzo", "certified", "lsq-projection", "tightened-bound")
NO_PREDICTOR = ("certified", "lsq-projection", "tightened-bound")  # the Lorenzo predictor runs on regular grids only
BOUNDED = ("lorenzo", "certified", "tightened-bound")  # the methods that hold the pointwise bound
CERTIFYING = ("certified", "tightened-bound")  # the methods that hold every region integral


class Reader(Protocol):
    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray: ...

    def domain(self, path: str | Path) -> Domain: ...


@dataclass(frozen=True)
class Case:
    id: str
    title: dict[str, str]
    category: dict[str, str]
    real_or_synthetic: str
    dataset_id: str
    variable: str
    unit: str
    domain_kind: str
    shape: tuple[int, ...]
    bounds: tuple[tuple[str, float], ...]
    default_bound: str
    methods: tuple[str, ...]
    expect: dict[str, tuple[float, float]]
    publish: str
    reader: Any = field(repr=False, compare=False, default=None)
    weights: str = "cell-volume"        # the quadrature weights of the domain, as the case manifest names them
    per_sample: bool = False            # every sample carries its own domain (the AirfRANS meshes)
    split_spec: dict = field(default_factory=dict, compare=False)   # the policy and parameters ``split.build_split`` reads
    baseline_tokenizer: bool = True     # the principal-components baseline is defined for 2D grids and latitude-longitude grids
    max_bpv: float = 32.0
    publish_reason: dict = field(default_factory=dict)               # the expectation on bits per value: the width of the stored dtype

    def domain(self, raw_file: str | Path) -> Domain:
        return self.reader.domain(raw_file)

    def domain_at(self, raw_file: str | Path, index: int) -> Domain:
        """The domain of one sample: the file's own for a case whose samples share one, the sample's mesh otherwise."""
        return self.reader.domain_at(raw_file, index) if self.per_sample else self.reader.domain(raw_file)

    def bound_spacing(self, domain: Domain) -> tuple[float, ...]:
        """The grid spacing the region tolerance tau is scaled by: a grid's own; for a sphere grid or a mesh, the spacing of the
        square cell whose area is the weight of the heaviest ``BLOCK``-value region, so tau is one hundredth of what eps allows
        over that region. The certified recovery needs tau to exceed its decoder tolerance times the largest region weight, which
        a mesh graded toward its far field breaks if tau is scaled by the mean weight."""
        if domain.spacing is not None:
            return domain.spacing
        from teselado import certify

        labels, n_regions = certify.regions_for(domain, "blocks", bounds_mod.BLOCK)
        heaviest = float(np.max(np.bincount(labels, weights=domain.weights(), minlength=n_regions)))
        return ((heaviest / bounds_mod.BLOCK ** 2) ** 0.5,) * 2

    def bound_rel(self, tag: str) -> float:
        return dict(self.bounds)[tag]


def make_expect(methods: tuple[str, ...], max_bpv: float = 32.0) -> dict[str, tuple[float, float]]:
    """The expectations of a case: the methods that hold the pointwise bound stay within 1 eps, those that hold the integrals
    within 1 tau, every method's rate is above 0 and below the width of the stored dtype in bits."""
    e: dict[str, tuple[float, float]] = {}
    for m in methods:
        if m in BOUNDED:
            e[f"max_err_over_eps.{m}"] = (0.0, 1.0)
        if m in CERTIFYING:
            e[f"integral_err_over_tau.{m}"] = (0.0, 1.0)
        e[f"bpv.{m}"] = (0.0, max_bpv)
    return e


SDRBENCH_REASON = {
    "en": "SDRBench states no licence for redistributing its fields, so this build publishes the measured metrics only, "
          "never a field or a reconstruction.",
    "es": "SDRBench no declara una licencia para redistribuir sus campos, así que esta versión publica solo las métricas "
          "medidas, nunca un campo ni una reconstrucción.",
}
BOUNDS = (("e1e-2", 1e-2), ("e1e-3", 1e-3), ("e1e-4", 1e-4))
