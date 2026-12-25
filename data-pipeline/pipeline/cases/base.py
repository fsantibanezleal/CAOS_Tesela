"""A case: one field of one dataset measured by every method at every bound. Declarative: what the data is, how to read
it, which bounds and methods it is measured with and what a reader should see (the expectations the bake checks)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence

import numpy as np
from teselado.domain import Domain

from .. import bounds as bounds_mod
from .. import methods as methods_mod

ALL_METHODS = methods_mod.LEGACY  # the rows of the first build and the projection: the synthetic and the test cases measure these
NO_PREDICTOR = ("certified", "lsq-projection", "tightened-bound")  # the toy latitude-longitude and mesh cases list no predictor row


def declared(kind: str, *, criterion: bool = False) -> tuple[str, ...]:
    """The rows a case of domain ``kind`` lists, in the order of the ladder: every row that runs on the domain (a row that runs on
    the domain but not on the case's dimension is listed, and its cell says so). The two ablations of the region offsets
    are listed by every case and measured at every bound, since what the integrals cost changes with both. The six criterion cases
    add the other ablation rows, each measured at one bound: the variants of the set-field of their domain (patches on grids, leaves
    on meshes), the tessellation ablations and the ablations of the recovery by projection."""
    skip = methods_mod.GRID_ONLY if kind == "mesh2d" else methods_mod.MESH_ONLY
    rows = methods_mod.LADDER + (tuple(m for m in methods_mod.ABLATIONS if m not in skip) if criterion else methods_mod.EVERY_CASE)
    return tuple(m for m in rows if kind in methods_mod.get(m).domains)



class Reader(Protocol):
    def read(self, path: str | Path, indices: Sequence[int]) -> np.ndarray: ...

    def domain(self, path: str | Path) -> Domain: ...

    def group_sizes(self, path: str | Path) -> list[int]:
        """The number of consecutive samples of each independent run of the file, in sample order."""
        ...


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

    @property
    def ndim(self) -> int:
        """The dimension of the field: the grid's, 2 for a mesh (its domain is the plane), the point cloud's coordinates."""
        return len(self.shape) if self.domain_kind in ("grid", "latlon") else 2


def make_expect(methods: tuple[str, ...], max_bpv: float = 32.0) -> dict[str, tuple[float, float]]:
    """The expectations of a case: the methods that hold the pointwise bound stay within 1 eps, those that hold the integrals
    within 1 tau, every method's rate is above 0 and below the width of the stored dtype in bits."""
    e: dict[str, tuple[float, float]] = {}
    for m in methods:
        row = methods_mod.get(m)
        if row.bound_guaranteed:
            e[f"max_err_over_eps.{m}"] = (0.0, 1.0)
        if row.integral_guaranteed:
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
