"""The methods this build measures, in the order of the ladder: each has a name, a reference and a factory that builds
the engine codec and the keyword arguments of its ``encode`` for a bound. A method is a row of the method matrix and of
the Benchmark page; it is named by what it does."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Callable

from teselado import codecs

from .bounds import BLOCK, Bound

TECHNICAL_REPORT = "https://github.com/fsantibanezleal/CAOS_Tesela"


@dataclass(frozen=True)
class Method:
    id: str
    name: dict[str, str]
    family: str
    reference: dict[str, str | None]
    conservation: bool
    bound_guaranteed: bool
    domains: tuple[str, ...]
    _factory: Callable[[Bound], tuple[Any, dict]] = field(repr=False, default=None)  # type: ignore[assignment]

    def replace(self, **changes: Any) -> "Method":
        """A copy with fields changed; ``build=`` replaces the factory (the tests plant a faulty codec this way)."""
        if "build" in changes:
            changes["_factory"] = changes.pop("build")
        return dataclasses.replace(self, **changes)

    def build(self, bound: Bound) -> tuple[Any, dict]:
        """The codec and the keyword arguments of its ``encode`` (tau and delta for the conserving methods)."""
        return self._factory(bound)


def _lorenzo(bound: Bound) -> tuple[Any, dict]:
    return codecs.get("lorenzo"), {}


def _conserving(codec_id: str, **extra: Any) -> Callable[[Bound], tuple[Any, dict]]:
    def build(bound: Bound) -> tuple[Any, dict]:
        codec = codecs.get(codec_id, base="lorenzo", regions="blocks", block=BLOCK, **extra)
        return codec, {"tau": bound.tau, "delta": bound.delta}

    return build


_GRIDS = ("grid", "latlon", "mesh2d", "pointcloud")

METHODS: dict[str, Method] = {
    "lorenzo": Method(
        "lorenzo", {"en": "Lorenzo predictor", "es": "Predictor de Lorenzo"}, "predictive",
        {"text": "Tao, Di, Chen and Cappello (2017). Significantly improving lossy compression for scientific data "
                 "sets based on multidimensional prediction and error-controlled quantization. IEEE IPDPS. "
                 "arXiv:1706.03791.", "doi": None, "url": "https://arxiv.org/abs/1706.03791"},
        False, True, ("grid",), _lorenzo),
    "certified": Method(
        "certified", {"en": "Certified conservative recovery", "es": "Recuperación conservativa certificada"},
        "certified",
        {"text": "This product's technical report: the Lorenzo description at a tightened pointwise bound, quantized "
                 "region integrals, and a closed-form projection that restores every integral within its tolerance "
                 "without leaving the pointwise bound.", "doi": None, "url": TECHNICAL_REPORT},
        True, True, ("grid", "latlon", "mesh2d", "pointcloud"), _conserving("certified", functionals=1, beta="auto")),
    "lsq-projection": Method(
        "lsq-projection", {"en": "Least-squares integral projection", "es": "Proyección de integrales por mínimos cuadrados"},
        "constraint",
        {"text": "Hansen, Maddix, Alizadeh, Gupta and Mahoney (2023). Learning physical models that can respect "
                 "conservation laws (ProbConserv). ICML. arXiv:2302.11002. Equality-constrained least-squares "
                 "correction in closed form.", "doi": None, "url": "https://arxiv.org/abs/2302.11002"},
        True, False, _GRIDS, _conserving("lsq-projection")),
    "tightened-bound": Method(
        "tightened-bound", {"en": "Tightened pointwise bound", "es": "Cota puntual ajustada"}, "constraint",
        {"text": "This product's technical report: the base codec at the pointwise bound that makes every region "
                 "integral fall within its tolerance, with no side stream.", "doi": None, "url": TECHNICAL_REPORT},
        True, True, _GRIDS, _conserving("tightened-bound")),
}


def ids() -> list[str]:
    return list(METHODS)


def get(method_id: str) -> Method:
    if method_id not in METHODS:
        raise KeyError(f"unknown method: {method_id!r}. known: {ids()}")
    return METHODS[method_id]
