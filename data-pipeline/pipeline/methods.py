"""The methods this build measures, in the order of the ladder: each has a name, a reference and a factory that builds
the engine codec and the keyword arguments of its ``encode`` for a bound. A method is a row of the method matrix and of
the Benchmark page; it is named by what it does.

A row is built from one of four sources, stated by its fields:

* nothing: the engine builds it from the bound alone (the established codecs, the certified recovery on a stateless base);
* the selection (``tuned``): a value ``select`` chose on the validation fields (a patch size, a number of levels);
* a fit (``fits``): a state fitted on the train selection (the patch components, the shape codebook);
* a released model (``release``): the codec of a checkpoint the train stage wrote, loaded with its hashes checked.

The factory takes the bound and a :class:`Build` holding what the source gave; the evaluate stage resolves the source, the
factory only assembles the codec."""
from __future__ import annotations

import dataclasses
import inspect
from dataclasses import dataclass, field
from typing import Any, Callable

from teselado import codecs

from .bounds import BLOCK, Bound

TECHNICAL_REPORT = "https://github.com/fsantibanezleal/CAOS_Tesela"
ENGINE = "https://pypi.org/project/teselado/"
SET_FIELD = "set-field"  # the release of a row that follows the set-field variant the selection chose
ABLATION_BOUND = "e1e-3"
EVERY_BOUND = ("e1e-2", "e1e-3", "e1e-4")  # the offset ablations: the price of conservation changes with the bound
RESIDUAL_CODING = "adaptive"               # stated on every row that builds or loads the tessellation
DIMS_2D = (2,)

LEARNED_3D = {"en": "learned descriptions are measured on two-dimensional cases only",
              "es": "las descripciones aprendidas se miden solo en casos bidimensionales"}


@dataclass(frozen=True)
class Build:
    """What a factory needs besides the bound: the values the selection chose for the row and the codec its source gave
    (the released model, or the codec holding the fitted state)."""

    params: dict[str, Any] = field(default_factory=dict)
    codec: Any = None


@dataclass(frozen=True)
class Method:
    id: str
    name: dict[str, str]
    family: str
    reference: dict[str, str | None]
    conservation: bool
    bound_guaranteed: bool
    domains: tuple[str, ...]
    _factory: Callable[..., tuple[Any, dict]] = field(repr=False, default=None)  # type: ignore[assignment]
    dims: tuple[int, ...] | None = None        # the dimensions the row runs on (None: any)
    learned: bool = False                      # a row of a learned model: never on the three-dimensional cases
    tuned: str | None = None                   # the selection entry whose chosen values the row reads
    tuned_on: tuple[str, ...] | None = None    # the domain kinds on which it reads them (None: every one it runs on)
    fits: bool = False                         # the state is fitted on the train selection
    release: str | None = None                 # the model key the row loads; ``SET_FIELD``: the key the selection chose
    derived_from: str | None = None            # the row whose descriptions this row recounts
    cuda: bool = False                         # the row is decoded again on CUDA
    integral_guaranteed: bool = False          # every region integral is certified within tau
    only_bounds: tuple[str, ...] | None = None  # an ablation row is measured at these bounds only

    def replace(self, **changes: Any) -> "Method":
        """A copy with fields changed; ``build=`` replaces the factory (the tests plant a faulty codec this way)."""
        if "build" in changes:
            changes["_factory"] = changes.pop("build")
        return dataclasses.replace(self, **changes)

    def build(self, bound: Bound, ctx: Build | None = None) -> tuple[Any, dict]:
        """The codec and the keyword arguments of its ``encode`` (tau and delta for the conserving methods). A factory of one
        parameter takes the bound only."""
        if len(inspect.signature(self._factory).parameters) == 1:
            return self._factory(bound)
        return self._factory(bound, ctx or Build())

    def tunes(self, domain_kind: str) -> bool:
        """The row reads chosen values on this kind of domain."""
        return self.tuned is not None and (self.tuned_on is None or domain_kind in self.tuned_on)

    @property
    def needs_source(self) -> bool:
        """The row cannot be built from the bound alone. A row tuned on some domains only has a value without the selection."""
        return bool((self.tuned and self.tuned_on is None) or self.fits or self.release or self.derived_from)


def _lorenzo(coding: str) -> Callable[[Bound], tuple[Any, dict]]:
    """The Lorenzo codec with its residual coding stated, so a change of the engine's default cannot move the row."""

    def build(bound: Bound) -> tuple[Any, dict]:
        return codecs.get("lorenzo", residual_coding=coding), {}

    return build


def _plain(codec_id: str) -> Callable[[Bound], tuple[Any, dict]]:
    def build(bound: Bound) -> tuple[Any, dict]:
        return codecs.get(codec_id), {}

    return build


def _one_dimensional(codec_id: str) -> Callable[[Bound, Build], tuple[Any, dict]]:
    """A library that takes the values of a mesh as one dimension, in the order the selection chose (``value_order``)."""

    def build(bound: Bound, ctx: Build) -> tuple[Any, dict]:
        return codecs.get(codec_id, **ctx.params), {}

    return build


def _conserving(codec_id: str, **extra: Any) -> Callable[[Bound], tuple[Any, dict]]:
    def build(bound: Bound) -> tuple[Any, dict]:
        codec = codecs.get(codec_id, base="lorenzo", regions="blocks", block=BLOCK, **extra)
        return codec, {"tau": bound.tau, "delta": bound.delta}

    return build


def _certified_over(base: str, mechanism: str, **extra: Any) -> Callable[[Bound], tuple[Any, dict]]:
    """The certified recovery on ``base`` by ``mechanism``, always named: a change of the engine's default cannot move a row."""

    def build(bound: Bound) -> tuple[Any, dict]:
        codec = codecs.get("certified", base=base, regions="blocks", block=BLOCK, functionals=1, mechanism=mechanism, **extra)
        return codec, {"tau": bound.tau, "delta": bound.delta}

    return build


def _legendre(bound: Bound, ctx: Build) -> tuple[Any, dict]:
    return codecs.get("legendre", patch=int(ctx.params["patch"])), {}


def _given(bound: Bound, ctx: Build) -> tuple[Any, dict]:
    """The codec the source gave: a fitted state or a released model."""
    if ctx.codec is None:
        raise ValueError("this row needs its fitted or released codec")
    return ctx.codec, {}


def _over_released(wrapper: str) -> Callable[[Bound, Build], tuple[Any, dict]]:
    """The certified recovery over a released model: ``certified`` on the set-field, ``tesela`` on the tessellation."""

    def build(bound: Bound, ctx: Build) -> tuple[Any, dict]:
        if ctx.codec is None:
            raise ValueError("this row needs its released model")
        base = ctx.codec
        if wrapper == "tesela":
            from teselado.learned.tessellation import TeselaCodec as cls

            base = base.variant(residual_coding=RESIDUAL_CODING)
        else:
            from teselado.certify import CertifiedCodec as cls
        codec = cls.with_base(base, regions="blocks", block=BLOCK, functionals=1, mechanism="offset")
        return codec, {"tau": bound.tau, "delta": bound.delta}

    return build


def _set_field_classes(bound: Bound, ctx: Build) -> tuple[Any, dict]:
    """The released set-field tokenizer with its residual coded by classes where that is shorter."""
    if ctx.codec is None:
        raise ValueError("this row needs its released model")
    return ctx.codec.variant(residual_coding=RESIDUAL_CODING), {}


def _variant(**changes: Any) -> Callable[[Bound, Build], tuple[Any, dict]]:
    """The released tessellation with the residual coding stated (``adaptive`` unless ``changes`` says ``plain``) and
    encode-time switches changed; ``$patch`` and ``$levels`` take the selection's values."""

    def build(bound: Bound, ctx: Build) -> tuple[Any, dict]:
        if ctx.codec is None:
            raise ValueError("this row needs the released tessellation")
        use = {k: (ctx.params[v[1:]] if isinstance(v, str) and v.startswith("$") else v) for k, v in changes.items()}
        return ctx.codec.variant(**{"residual_coding": RESIDUAL_CODING, **use}), {}

    return build


def _ref(text: str, doi: str | None = None, url: str | None = None) -> dict[str, str | None]:
    return {"text": text, "doi": doi, "url": url}


def _own(text: str) -> dict[str, str | None]:
    return _ref(f"This product's technical report: {text}", None, TECHNICAL_REPORT)


def _engine(text: str) -> dict[str, str | None]:
    return _ref(f"{text} Implemented by the teselado engine.", None, ENGINE)


_GRIDS = ("grid", "latlon", "mesh2d", "pointcloud")
_FIELD2D = ("grid", "latlon", "mesh2d")
_PATCHES = ("grid", "latlon")
_UNORDERED = ("mesh2d", "pointcloud")  # the values have no order of their own: a library of one dimension is given one


def _name(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


def _ablation_name(en: str, es: str) -> dict[str, str]:
    return _name(en, es)


def _learned(mid: str, en: str, es: str, ref: dict, **more: Any) -> Method:
    return Method(mid, _name(en, es), "learned", ref, False, True, _PATCHES, _given, dims=DIMS_2D, learned=True, release=mid, **more)


def _set_field_variant(mid: str, en: str, es: str, domains: tuple[str, ...]) -> Method:
    return Method(mid, _name(en, es), "learned", _SET_FIELD_REF, False, True, domains, _given, dims=DIMS_2D, learned=True,
                  release=mid, only_bounds=(ABLATION_BOUND,))


_SET_FIELD_REF = _ref(
    "Set encoder with Fourier features, finite scalar quantization levels and a feature-wise modulated sine decoder on a fixed "
    "tessellation, with an error-bounded residual. Fourier features: Tancik et al. (2020), arXiv:2006.10739; sine activations: "
    "Sitzmann et al. (2020), arXiv:2006.09661; feature-wise modulation: Perez et al. (2018), arXiv:1709.07871.",
    None, "https://arxiv.org/abs/2006.10739")
_TESSELLATION_REF = _ref(
    "This product's technical report: the tree and the symbol levels of every leaf chosen by bottom-up pruning of the total "
    "coded bits under the pointwise bound, with a certified bound per leaf and prefix. The Lagrangian J = D + lambda R is "
    "Sullivan and Wiegand (1998), Rate-distortion optimization for video compression, IEEE Signal Processing Magazine 15(6).",
    "10.1109/79.733497", TECHNICAL_REPORT)
_CERT_ABLATION = ("the certified recovery by projection on the Lorenzo base with one parameter fixed, to measure what the "
                  "automatic choice of that parameter contributes.")

_ROWS = (
    Method("zstd", _name("Lossless reference", "Referencia sin pérdida"), "lossless",
           _ref("Zstandard lossless coding of the raw values through the python-zstandard package, the reference for the rate "
                "scale (level 19).", None, "https://pypi.org/project/zstandard/"),
           False, True, _GRIDS, _plain("zstd")),
    Method("lorenzo", _name("Lorenzo predictor", "Predictor de Lorenzo"), "predictive",
           _ref("The predictor: Ibarria, Lindstrom, Rossignac and Szymczak (2003). Out-of-core compression and decompression "
                "of large n-dimensional scalar fields. Computer Graphics Forum 22(3), 343-348, doi:10.1111/1467-8659.00681. "
                "Its use with an error-bounded quantizer: Tao, Di, Chen and Cappello (2017). Significantly improving lossy "
                "compression for scientific data sets based on multidimensional prediction and error-controlled quantization. "
                "IEEE IPDPS. arXiv:1706.03791. Quantizing before predicting (dual quantization): Tian et al. (2020). cuSZ. "
                "PACT 2020, doi:10.1145/3410463.3414624.", None, "https://arxiv.org/abs/1706.03791"),
           False, True, _GRIDS, _lorenzo("plain")),
    Method("lorenzo-classes", _name("Lorenzo coded by regions", "Lorenzo codificado por regiones"), "predictive",
           _ref("The Lorenzo predictor with its residual's integers or their differences coded with up to eight entropy "
                "tables, one table named by every leaf of a tree over the array, whichever form takes the fewest bytes. "
                "Choosing the class of each quadtree leaf on coded bits, with alternating re-fitting, is in Matsuda's minimum "
                "rate predictors for lossless images (https://www.rs.tus.ac.jp/matsuda-lab/matsuda/mrp/index.html); pruning a "
                "tree and clustering under a rate cost are due to Chou, Lookabaugh and Gray (doi:10.1109/18.32124, "
                "doi:10.1109/29.17498). Here both are applied to an error-bounded residual. Implemented by the teselado engine.",
                "10.1109/18.32124", "https://www.rs.tus.ac.jp/matsuda-lab/matsuda/mrp/index.html"),
           False, True, _GRIDS, _lorenzo("adaptive")),
    Method("sz3", _name("Interpolation and Lorenzo prediction (SZ3)", "Predicción por interpolación y Lorenzo (SZ3)"),
           "predictive",
           _ref("Liang et al. (2022). SZ3: a modular framework for composing prediction-based error-bounded lossy compressors. "
                "IEEE Transactions on Big Data. arXiv:2111.02925. Run through its official Python binding; a mesh or a point "
                "cloud is given as a one-dimensional array, in Morton order, or in the order its values are stored when that takes at "
                "least 0.5 percent fewer bits on the validation fields.", None,
                "https://arxiv.org/abs/2111.02925"),
           False, True, _GRIDS, _one_dimensional("sz3"), tuned="sz3", tuned_on=_UNORDERED),
    Method("zfp", _name("Block transform coding with fixed accuracy (ZFP)", "Transformada por bloques con exactitud fija (ZFP)"),
           "transform",
           _ref("Lindstrom (2014). Fixed-rate compressed floating-point arrays. IEEE Transactions on Visualization and "
                "Computer Graphics 20(12):2674-2683. Fixed-accuracy mode; its error is measured, not nominal. A mesh or a point "
                "cloud is given as a one-dimensional array, in Morton order, or in the order its values are stored when that takes at "
                "least 0.5 percent fewer bits on the validation fields.",
                "10.1109/TVCG.2014.2346458", "https://doi.org/10.1109/TVCG.2014.2346458"),
           False, True, _GRIDS, _one_dimensional("zfp"), tuned="zfp", tuned_on=_UNORDERED),
    Method("sperr", _name("Wavelet coding with outlier correction (SPERR)", "Codificación wavelet con corrección de atípicos (SPERR)"),
           "transform",
           _ref("Li, Lindstrom and Clyne (2023). Lossy scientific data compression with SPERR. IEEE IPDPS, pp. 1007-1017.",
                "10.1109/IPDPS54959.2023.00104", "https://doi.org/10.1109/IPDPS54959.2023.00104"),
           False, True, ("grid", "latlon"), _plain("sperr"), dims=(2, 3)),
    Method("patch-pca", _name("Patch principal components", "Componentes principales de parches"), "patch",
           _engine("Principal directions of mean-removed patches (truncated singular value decomposition) fitted on the train "
                   "fields, the number of components and the coefficient step chosen per field, with an error-bounded residual."),
           False, True, _PATCHES, _given, dims=DIMS_2D, tuned="patch-pca", fits=True),
    Method("shape-gain-vq", _name("Shape-gain vector quantization of patches", "Cuantización vectorial forma-ganancia de parches"),
           "patch",
           _ref("Gray (1984). Vector quantization. IEEE ASSP Magazine 1(2):4-29. A codebook of patch shapes trained by "
                "generalized Lloyd with splitting on the train fields, a quantized gain per patch, and an error-bounded residual. "
                "Implemented by the teselado engine.", None, "https://www.ee.columbia.edu/~dpwe/papers/Gray84-vq.pdf"),
           False, True, _PATCHES, _given, dims=DIMS_2D, tuned="shape-gain-vq", fits=True),
    Method("legendre", _name("Legendre polynomial patch fits", "Ajustes polinomiales de Legendre por parche"), "transform",
           _engine("Tensor Legendre polynomials on every patch (grids and sphere grids) or k-d leaf (meshes), the degree chosen per "
                   "patch, in three passes over the field, with an error-bounded residual."),
           False, True, _FIELD2D, _legendre, dims=DIMS_2D, tuned="legendre"),
    _learned("vqvae", "Convolutional VQ-VAE tokenizer", "Tokenizador VQ-VAE convolucional",
             _ref("van den Oord, Vinyals and Kavukcuoglu (2017). Neural discrete representation learning. NeurIPS. "
                  "arXiv:1711.00937. Exponential-moving-average codebook; error-bounded residual.", None,
                  "https://arxiv.org/abs/1711.00937")),
    _learned("fsq", "Convolutional finite scalar quantization tokenizer", "Tokenizador convolucional por cuantización escalar finita",
             _ref("Mentzer, Minnen, Agustsson and Tschannen (2023). Finite scalar quantization: VQ-VAE made simple. "
                  "arXiv:2309.15505. Error-bounded residual.", None, "https://arxiv.org/abs/2309.15505")),
    _learned("rfsq", "Residual finite scalar quantization tokenizer", "Tokenizador por cuantización escalar finita residual",
             _ref("Residual levels make every prefix of the symbols decodable: Zeghidour et al. (2021). SoundStream: an end-to-end "
                  "neural audio codec. arXiv:2107.03312; finite scalar quantization per level: Mentzer et al. (2023), "
                  "arXiv:2309.15505. Error-bounded residual.", None, "https://arxiv.org/abs/2107.03312")),
    _learned("ae-predictor", "Autoencoder prediction with an error-bounded quantizer",
             "Predicción por autocodificador con cuantizador de error acotado",
             _ref("Liu et al. (2021). Exploring autoencoder-based error-bounded compression for scientific data (AE-SZ). "
                  "arXiv:2105.11730. An autoencoder prediction inside the linear-scale error-bounded quantizer.", None,
                  "https://arxiv.org/abs/2105.11730")),
    Method(SET_FIELD, _name("Set-field tokenizer", "Tokenizador de campos por conjuntos"), "learned", _SET_FIELD_REF, False, True,
           _FIELD2D, _given, dims=DIMS_2D, learned=True, tuned=SET_FIELD, release=SET_FIELD),
    Method("certified", _name("Certified conservative recovery", "Recuperación conservativa certificada"), "certified",
           _own("the Lorenzo description at the pointwise bound, with one of K offsets of its quantizer chosen for every region so "
                "that the region integral stays within its tolerance. With step s, region weight W and tolerance T, at least one "
                "of the K offsets does it whenever K is at least s W / (2 T), so no projection, transmitted integral or tighter "
                "bound is needed; the encoder takes the offset that codes cheapest."),
           True, True, _GRIDS, _certified_over("lorenzo", "offset"), cuda=True, integral_guaranteed=True),
    Method("certified-classes", _name("Certified recovery over Lorenzo coded by regions",
                                      "Recuperación certificada sobre Lorenzo codificado por regiones"), "certified",
           _own("the certified recovery by offsets on the Lorenzo description whose residual is coded with up to eight entropy "
                "tables named by the leaves of a tree over the array, a coding applied to error-bounded residuals; the choice of a "
                "table per quadtree leaf on coded bits is in Matsuda's minimum rate predictors and the pruning is due to Chou, "
                "Lookabaugh and Gray (doi:10.1109/18.32124)."),
           True, True, _GRIDS, _certified_over("lorenzo", "offset", base_params={"residual_coding": "adaptive"}), cuda=True,
           integral_guaranteed=True),
    Method("certified-projection", _name("Certified recovery by projection", "Recuperación certificada por proyección"), "certified",
           _own("the Lorenzo description at a tightened pointwise bound, quantized region integrals, and a closed-form projection "
                "that restores every integral within its tolerance without leaving the pointwise bound."),
           True, True, _GRIDS, _certified_over("lorenzo", "projection"), cuda=True, integral_guaranteed=True),
    Method("lsq-projection", _name("Least-squares integral projection", "Proyección de integrales por mínimos cuadrados"),
           "constraint",
           _ref("Hansen, Maddix, Alizadeh, Gupta and Mahoney (2023). Learning physical models that can respect "
                "conservation laws (ProbConserv). ICML. arXiv:2302.11002. Equality-constrained least-squares "
                "correction in closed form.", None, "https://arxiv.org/abs/2302.11002"),
           True, False, _GRIDS, _conserving("lsq-projection"), integral_guaranteed=True),
    Method("tightened-bound", _name("Tightened pointwise bound", "Cota puntual más estricta"), "constraint",
           _own("the base codec at the pointwise bound that makes every region integral fall within its tolerance, with no "
                "side stream."),
           True, True, _GRIDS, _conserving("tightened-bound"), integral_guaranteed=True),
    Method("running-budget", _name("Running budget of the region error", "Presupuesto acumulado del error por región"),
           "constraint",
           _ref("Jiao, Di, Guo, Zhao, Tian, Tao, Liang and Cappello (2022). Toward quantity-of-interest preserving lossy "
                "compression for scientific data. PVLDB 16(4):697-710, Section 5.2 and Algorithm 1. Each value takes its bound "
                "from the error budget its region has left, over the Lorenzo prediction, with the accumulated error taken by its "
                "absolute value (the printed formula is signed). Run at the setting that codes the fewest bits measured: the bound doubled while more "
                "than half of the region weight remains (the rule of the authors' plain-average class, never dearer here and "
                "cheaper in 205 of 231 pairs of field and bound measured on validation fields), and the paper's own search of the "
                "global bound (Section 5.1), halved on the whole field at least eight times and, for a small tolerance, until no "
                "value needs a bound of its own. Implemented by the teselado engine.", "10.14778/3574245.3574255",
                "https://doi.org/10.14778/3574245.3574255"),
           True, True, _GRIDS, _conserving("running-budget", early_share=2.0, tighten="auto"), integral_guaranteed=True),
    Method("restore", _name("Exact restore of values in regions out of tolerance",
                            "Restitución exacta de valores en regiones fuera de tolerancia"), "constraint",
           _ref("Liu, Jiao, Zhao, Liang, Di and Cappello (2025). QPET: a versatile and portable "
                "quantity-of-interest-preservation framework for error-bounded lossy compression. PVLDB 18(8):2440-2453, "
                "Section 5.4. The Lorenzo description at a bound, then source values stored exactly in every region out of "
                "tolerance; the bound is searched in half steps over the same range as the running budget, keeping the smallest "
                "description. Implemented by the teselado engine.", "10.14778/3742728.3742739",
                "https://doi.org/10.14778/3742728.3742739"),
           True, True, _GRIDS, _conserving("restore", tighten="auto"), integral_guaranteed=True),
    Method("certified-sz3", _name("Certified recovery over SZ3", "Recuperación certificada sobre SZ3"), "certified",
           _own("the certified recovery over the interpolation and Lorenzo codec SZ3 (Liang et al. 2022, arXiv:2111.02925), the "
                "same recovery on another error-bounded base."),
           True, True, ("grid",), _certified_over("sz3", "projection"), cuda=True, integral_guaranteed=True),
    Method("certified-sperr", _name("Certified recovery over SPERR", "Recuperación certificada sobre SPERR"), "certified",
           _own("the certified recovery by projection over the wavelet codec SPERR (Li, Lindstrom and Clyne 2023, "
                "doi:10.1109/IPDPS54959.2023.00104), the same recovery on another error-bounded base."),
           True, True, ("grid", "latlon"), _certified_over("sperr", "projection"), dims=(2, 3), cuda=True,
           integral_guaranteed=True),
    Method("certified-set-field", _name("Certified recovery over the set-field tokenizer",
                                        "Recuperación certificada sobre el tokenizador de campos por conjuntos"), "certified",
           _own("the certified recovery over the released set-field tokenizer, the same recovery on a learned base."),
           True, True, _FIELD2D, _over_released("certified"), dims=DIMS_2D, learned=True, tuned=SET_FIELD, release=SET_FIELD,
           cuda=True, integral_guaranteed=True),
    Method("tessellation", _name("Bound-targeted tessellation", "Teselación dirigida por la cota"), "tessellation",
           _TESSELLATION_REF, False, True, _FIELD2D, _variant(), dims=DIMS_2D, learned=True, release="tessellation"),
    Method("tesela", _name("Certified recovery over the tessellation", "Recuperación certificada sobre la teselación"),
           "tessellation",
           _own("the certified recovery over the released tessellation, holding every region integral by the offsets of its "
                "quantizer, as the certified recovery on the Lorenzo base does."),
           True, True, _FIELD2D, _over_released("tesela"), dims=DIMS_2D, learned=True, release="tessellation", cuda=True,
           integral_guaranteed=True),
    Method("tessellation-fixed-tree", _ablation_name("Tessellation with a fixed tree", "Teselación con árbol fijo"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(adapt_tree=False, fixed_patch="$patch"),
           dims=DIMS_2D, learned=True, tuned="tessellation-fixed-tree", release="tessellation", only_bounds=(ABLATION_BOUND,)),
    Method("tessellation-fixed-levels", _ablation_name("Tessellation with fixed symbol levels", "Teselación con niveles de símbolos fijos"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(adapt_levels=False, fixed_levels="$levels"),
           dims=DIMS_2D, learned=True, tuned="tessellation-fixed-levels", release="tessellation", only_bounds=(ABLATION_BOUND,)),
    Method("tessellation-no-bounds", _ablation_name("Tessellation without the prefix-bound stream", "Teselación sin el flujo de cotas de prefijo"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(), dims=DIMS_2D, learned=True,
           release="tessellation", derived_from="tessellation", only_bounds=(ABLATION_BOUND,)),
    Method("tessellation-no-guard", _ablation_name("Tessellation without the tree guard", "Teselación sin la guarda del árbol"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(tree_guard=False), dims=DIMS_2D, learned=True,
           release="tessellation", only_bounds=(ABLATION_BOUND,)),
    Method("tessellation-plain-residual", _ablation_name("Tessellation with one entropy table for the residual",
                                                         "Teselación con una sola tabla de entropía para el residuo"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(residual_coding="plain"), dims=DIMS_2D, learned=True,
           release="tessellation", only_bounds=(ABLATION_BOUND,)),
    Method("tessellation-no-symbols", _ablation_name("Tessellation without learned symbols", "Teselación sin símbolos aprendidos"),
           "tessellation", _TESSELLATION_REF, False, True, _FIELD2D, _variant(adapt_levels=False, fixed_levels=0), dims=DIMS_2D,
           learned=True, release="tessellation", only_bounds=(ABLATION_BOUND,)),
    _set_field_variant("set-field-p8", "Set-field tokenizer, patches of 8", "Tokenizador de campos por conjuntos, parches de 8", _PATCHES),
    _set_field_variant("set-field-p16", "Set-field tokenizer, patches of 16", "Tokenizador de campos por conjuntos, parches de 16", _PATCHES),
    _set_field_variant("set-field-p32", "Set-field tokenizer, patches of 32", "Tokenizador de campos por conjuntos, parches de 32", _PATCHES),
    _set_field_variant("set-field-l64", "Set-field tokenizer, leaves of 64", "Tokenizador de campos por conjuntos, hojas de 64", ("mesh2d",)),
    _set_field_variant("set-field-l256", "Set-field tokenizer, leaves of 256", "Tokenizador de campos por conjuntos, hojas de 256", ("mesh2d",)),
    _set_field_variant("set-field-l1024", "Set-field tokenizer, leaves of 1024", "Tokenizador de campos por conjuntos, hojas de 1024", ("mesh2d",)),
    Method("set-field-classes", _ablation_name("Set-field tokenizer coded by regions",
                                               "Tokenizador de campos por conjuntos codificado por regiones"), "learned",
           _SET_FIELD_REF, False, True, _FIELD2D, _set_field_classes, dims=DIMS_2D, learned=True, tuned=SET_FIELD,
           release=SET_FIELD, only_bounds=(ABLATION_BOUND,)),
    Method("certified-beta-fixed", _ablation_name("Certified recovery by projection with a fixed share", "Recuperación certificada por proyección con fracción fija"),
           "certified", _own(f"{_CERT_ABLATION[:-1]}: the share of the bound left to the projection fixed at 0.05, one of the six the "
                             "automatic choice tries (0.02 to 0.16)."),
           True, True, _GRIDS, _certified_over("lorenzo", "projection", beta=0.05), integral_guaranteed=True, only_bounds=(ABLATION_BOUND,)),
    Method("certified-anchor-none", _ablation_name("Certified recovery by projection without an anchor", "Recuperación certificada por proyección sin ancla"),
           "certified", _own(f"{_CERT_ABLATION[:-1]}: no region-mean anchor."),
           True, True, _GRIDS, _certified_over("lorenzo", "projection", anchor="none"), integral_guaranteed=True, only_bounds=(ABLATION_BOUND,)),
    Method("certified-anchor-means", _ablation_name("Certified recovery by projection with a region-mean anchor", "Recuperación certificada por proyección con ancla de medias por región"),
           "certified", _own(f"{_CERT_ABLATION[:-1]}: the region means always transmitted as an anchor."),
           True, True, _GRIDS, _certified_over("lorenzo", "projection", anchor="means"), integral_guaranteed=True, only_bounds=(ABLATION_BOUND,)),
    Method("certified-offsets-none", _ablation_name("Certified recovery by projection without grid offsets",
                                                    "Recuperación certificada por proyección sin desplazamientos de grilla"),
           "certified", _own(f"{_CERT_ABLATION[:-1]}: the ablation of the per-region grid offsets, one value grid for the whole "
                             "field (offsets fixed at 1)."),
           True, True, _GRIDS, _certified_over("lorenzo", "projection", offsets=1), integral_guaranteed=True, only_bounds=(ABLATION_BOUND,)),
    Method("certified-smallest-error", _ablation_name("Certified recovery with the offset of the smallest region error",
                                                      "Recuperación certificada con el desplazamiento de menor error por región"),
           "certified", _own("the certified recovery by offsets with each region on the offset of the smallest region error, "
                             "whatever it costs, to measure what choosing for rate contributes."),
           True, True, _GRIDS, _certified_over("lorenzo", "offset", offset_choice="smallest-error"), integral_guaranteed=True,
           only_bounds=EVERY_BOUND),
    Method("lorenzo-offsets", _ablation_name("Lorenzo predictor with offsets chosen for rate, no integral held",
                                             "Predictor de Lorenzo con desplazamientos elegidos por tasa, sin garantía de integrales"),
           "predictive", _own("the Lorenzo description with one offset of its quantizer chosen per region for rate alone, the "
                              "reference that isolates the price of conservation. It holds the pointwise bound and no region "
                              "integral."),
           False, True, _GRIDS, _conserving("offset-grid"), only_bounds=EVERY_BOUND),
)
# a learned row is decoded on a graphics card too, where the whole network runs
METHODS: dict[str, Method] = {m.id: (m.replace(cuda=True) if m.learned else m) for m in _ROWS}

# the rows of the ladder every case lists (a case where one does not apply shows it as not applicable) and the ablation rows
LADDER = tuple(m for m, row in METHODS.items() if row.only_bounds is None)
ABLATIONS = tuple(m for m, row in METHODS.items() if row.only_bounds is not None)
EVERY_CASE = tuple(m for m, row in METHODS.items() if row.only_bounds == EVERY_BOUND)  # the ablations every case lists
MESH_ONLY = ("set-field-l64", "set-field-l256", "set-field-l1024")
GRID_ONLY = ("set-field-p8", "set-field-p16", "set-field-p32")
LEGACY = ("lorenzo", "lorenzo-classes", "certified", "certified-classes", "certified-projection", "lsq-projection",
          "tightened-bound")


def all_ids() -> list[str]:
    """Every row, in the order of the ladder (the order of the matrix)."""
    return list(METHODS)


def ids() -> list[str]:
    """The rows the engine builds from a bound alone: no fit, no released model, no validated parameter."""
    return [m for m, row in METHODS.items() if not row.needs_source]


def get(method_id: str) -> Method:
    if method_id not in METHODS:
        raise KeyError(f"unknown method: {method_id!r}. known: {ids()}")
    return METHODS[method_id]
