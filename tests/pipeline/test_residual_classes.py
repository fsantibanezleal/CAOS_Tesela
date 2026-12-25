"""The residual coded by regions of like statistics: the block a result record carries (``residual_classes``), the class of
every value (``residual.class``) on every kind of domain, the two measures of every record (``rel_l2_weighted``,
``spectrum_kept``) and the rows that never code more bits than the Lorenzo predictor."""
from __future__ import annotations

import numpy as np
import pytest
from teselado import codecs, metrics
from teselado.description import Description
from teselado.domain import Domain
from teselado.entropy import encode_ints, get_varint
from teselado.residual_coding import decode_codes, scan_layout

from pipeline.stages import evaluate, export

EPS = 0.01


def domains() -> dict[str, Domain]:
    rng = np.random.default_rng(3)
    xs, ys = np.meshgrid(np.linspace(0.0, 1.0, 64), np.linspace(0.0, 1.0, 48))
    points = np.stack([xs.ravel(), ys.ravel()], axis=1)[rng.permutation(64 * 48)]
    from scipy.spatial import Delaunay

    return {"grid": Domain.grid((64, 96)), "latlon": Domain.latlon(np.linspace(-84.0, 84.0, 48), np.arange(0.0, 360.0, 360 / 96)),
            "mesh2d": Domain.mesh2d(points, Delaunay(points).simplices), "block": Domain.grid((24, 32, 40))}


def field_of(domain: Domain) -> np.ndarray:
    """Smooth on one side, noisy on the other: the two halves want different entropy tables."""
    rng = np.random.default_rng(11)
    if domain.shape is None:
        x, y = domain.coords[:, 0], domain.coords[:, 1]
        smooth = np.sin(3 * x) + y
        return (smooth + np.where(x > 0.5, 0.5, 0.0005) * rng.standard_normal(x.size)).astype(np.float32)
    axes = np.meshgrid(*[np.linspace(0.0, 1.0, n) for n in domain.shape], indexing="ij")
    smooth = sum(np.sin(3 * a) for a in axes)
    return (smooth + np.where(axes[-1] > 0.5, 0.5, 0.0005) * rng.standard_normal(domain.shape)).astype(np.float32)


def encoded(domain: Domain, **params) -> Description:
    codec = codecs.get("lorenzo", **params)
    return Description.from_bytes(codec.encode(field_of(domain), domain, EPS).to_bytes())


def class_blocks(data: bytes, n_classes: int) -> list[bytes]:
    """The last ``n_classes`` length-prefixed blocks of a classed payload: the symbols of each class."""
    _, pos = get_varint(data, 2)
    sizes = []
    while pos < len(data):
        size, pos = get_varint(data, pos)
        sizes.append(data[pos:pos + size])
        pos += size
    return sizes[-n_classes:]


@pytest.mark.parametrize("name", ["grid", "latlon", "mesh2d", "block"])
def test_the_class_of_every_value_reproduces_the_symbols_of_every_class(name) -> None:
    domain = domains()[name]
    desc = encoded(domain, residual_coding="adaptive")
    block = evaluate.residual_classes_of(desc, domain)
    assert block["n_classes"] > 1, "the field has two statistics"
    classes = evaluate.class_values(desc, domain)
    assert classes is not None
    values, info = classes
    assert values.dtype == np.uint8 and values.shape == (domain.n_values,) and set(np.unique(values)) == set(range(block["n_classes"]))
    data = dict(desc.streams)["residual"]
    layout = scan_layout(domain)
    codes = decode_codes(data, layout, differences=True)
    shape, perm = layout
    scanned = codes if perm is None else codes[perm]
    symbols = scanned.reshape(shape)
    if info["differences"]:
        for axis in range(symbols.ndim):
            symbols = np.diff(symbols, axis=axis, prepend=0)
    of_scan = values if perm is None else values[perm]
    for k, expected in enumerate(class_blocks(data, block["n_classes"])):
        assert encode_ints(symbols.reshape(-1)[of_scan == k]) == expected, k
    assert info["bits"] == [8 * len(b) for b in class_blocks(data, block["n_classes"])]
    assert block["symbol_bits"] == sum(info["bits"]) and block["map_bits"] + block["symbol_bits"] == 8 * len(data)
    assert block["map_bits"] > 0 and block["n_leaves"] >= block["n_classes"] and block["differences"] == info["differences"]


def test_a_codec_asked_for_adaptive_that_kept_the_plain_form_has_one_class_and_no_map() -> None:
    domain = Domain.grid((16, 16))
    field = np.zeros((16, 16), dtype=np.float32)
    desc = Description.from_bytes(codecs.get("lorenzo", residual_coding="adaptive").encode(field, domain, EPS).to_bytes())
    stream = next(e for e in desc.header["streams"] if e["name"] == "residual")
    assert stream["coder"] == "ans-static"
    assert evaluate.residual_classes_of(desc, domain) == {"differences": True, "n_classes": 1, "n_leaves": 0, "map_bits": 0,
                                                          "symbol_bits": 8 * stream["bytes"]}
    assert evaluate.class_values(desc, domain) is None


def test_a_codec_that_never_asks_has_no_block() -> None:
    domain = domains()["grid"]
    assert evaluate.residual_classes_of(encoded(domain), domain) is None
    sz3 = codecs.get("sz3").encode(field_of(domain), domain, EPS)
    assert evaluate.residual_classes_of(sz3, domain) is None


def test_the_certified_recovery_with_classes_reads_its_base_residual() -> None:
    domain = domains()["grid"]
    codec = codecs.get("certified", base="lorenzo", base_params={"residual_coding": "adaptive"}, regions="blocks", block=16,
                       functionals=1, mechanism="offset")
    desc = Description.from_bytes(codec.encode(field_of(domain), domain, EPS, tau=1.0, delta=1e-9).to_bytes())
    block = evaluate.residual_classes_of(desc, domain)
    stream = next(e for e in desc.header["streams"] if e["name"] == "base.residual")
    assert block["n_classes"] > 1 and block["map_bits"] + block["symbol_bits"] == 8 * stream["bytes"]


@pytest.mark.parametrize("name", ["zeros-with-isolated-ones", "two-statistics", "fixture"])
def test_the_classes_never_code_more_bits_than_one_table(name) -> None:
    from pipeline.cases import fx_grid

    if name == "zeros-with-isolated-ones":
        field = np.zeros((64, 64), dtype=np.float32)
        field[5::17, 3::23] = 1.0
        eps = 0.5
    elif name == "fixture":
        field, eps = fx_grid.generate(), 1e-3
    else:
        field, eps = field_of(Domain.grid((64, 64))), EPS
    domain = Domain.grid(field.shape)
    plain = codecs.get("lorenzo").encode(field, domain, eps)
    classed = codecs.get("lorenzo", residual_coding="adaptive").encode(field, domain, eps)
    assert classed.payload_bits <= plain.payload_bits


# ---- the class map of a bundle ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["grid", "mesh2d"])
def test_a_bundle_takes_the_classes_and_their_array_together(name) -> None:
    domain = domains()[name]
    desc = encoded(domain, residual_coding="adaptive")
    binary = export.Binary([])
    shape = domain.shape or (domain.n_values,)
    block = export.add_class_arrays(binary, desc, domain, shape)
    measured = evaluate.residual_classes_of(desc, domain)
    assert block == {**{k: measured[k] for k in ("n_classes", "differences", "n_leaves", "map_bits", "symbol_bits")},
                     "bits": evaluate.class_values(desc, domain)[1]["bits"]}
    assert [e["name"] for e in binary.entries] == ["residual.class"]
    assert binary.entries[0]["dtype"] == "uint8" and binary.entries[0]["shape"] == list(shape)


def test_a_bundle_of_one_table_has_neither_the_block_nor_the_array() -> None:
    domain = domains()["grid"]
    binary = export.Binary([])
    assert export.add_class_arrays(binary, encoded(domain), domain, domain.shape) is None and binary.entries == []


# ---- the measures of every record ---------------------------------------------------------------------------------------

def test_the_weighted_error_is_the_plain_one_on_equal_cells_and_not_on_a_sphere_or_a_mesh() -> None:
    for name in ("grid", "latlon", "mesh2d"):
        domain = domains()[name]
        x = field_of(domain).astype(np.float64)
        y = x + np.where(np.arange(x.size).reshape(x.shape) < x.size // 3, 0.2, 0.0)
        weighted = metrics.rel_l2(x, y, domain.weights().reshape(x.shape))
        assert evaluate.rel_l2_weighted(x, y, domain.weights()) == weighted
        same = abs(weighted - metrics.rel_l2(x, y)) <= 1e-12
        assert same == (name == "grid"), name


def wave(k: int, amplitude: float, n: int = 32) -> np.ndarray:
    x = np.arange(n)
    return amplitude * np.cos(2 * np.pi * k * x / n)[None, :] * np.ones((n, 1))


def test_the_spectrum_kept_is_the_share_of_the_wavenumbers_within_one_percent() -> None:
    domain = Domain.grid((32, 32))
    source = sum(wave(k, 1.0) for k in range(1, 17))
    assert evaluate.spectrum_kept(source, source.copy(), domain) == 1.0
    # wavenumber 1 already departs
    assert evaluate.spectrum_kept(source, source + wave(1, 0.5), domain) == 0.0
    # wavenumbers 1 to 3 hold, the fourth departs: 3 of the 16 bins
    assert evaluate.spectrum_kept(source, source + wave(4, 0.5), domain) == pytest.approx(3 / 16)
    # within one percent in power is kept
    assert evaluate.spectrum_kept(source, source + wave(4, 0.004), domain) == 1.0


def test_a_bin_with_no_power_counts_as_kept_only_when_the_recovery_has_none_there() -> None:
    domain = Domain.grid((32, 32))
    source = wave(1, 1.0)
    assert evaluate.spectrum_kept(source, source.copy(), domain) == 1.0
    assert evaluate.spectrum_kept(source, source + wave(2, 1e-3), domain) == pytest.approx(1 / 16)


def test_the_spectrum_is_null_on_domains_without_an_index_grid() -> None:
    mesh = domains()["mesh2d"]
    x = field_of(mesh)
    assert evaluate.spectrum_kept(x, x, mesh) is None
    assert export.radial_spectrum is evaluate.radial_spectrum, "one definition"


# ---- the decode on a graphics card --------------------------------------------------------------------------------------

class Recorder:
    """A codec that records what ``decode`` was given."""

    def __init__(self) -> None:
        self.kwargs: dict = {}

    def decode(self, description, domain, **kwargs):
        self.kwargs = kwargs
        return np.zeros(1)


def test_a_wrapper_over_a_learned_base_decodes_wholly_on_the_card(monkeypatch) -> None:
    class Learned:
        pass

    Learned.__module__ = "teselado.learned.tokenizer"

    class Wrapper(Recorder):
        def __init__(self, base) -> None:
            super().__init__()
            self.base = base

    monkeypatch.setattr(evaluate, "_is_wrapper", lambda codec: hasattr(codec, "base"))
    learned_base = Wrapper(Learned())
    evaluate._decode_cuda(learned_base, None, None)
    assert learned_base.kwargs == {"backend": "torch", "device": "cuda", "base_device": "cuda"}
    stateless = Wrapper(object())
    evaluate._decode_cuda(stateless, None, None)
    assert stateless.kwargs == {"backend": "torch", "device": "cuda"}

    class Net(Recorder):
        pass

    Net.__module__ = "teselado.learned.setfield"
    net = Net()
    evaluate._decode_cuda(net, None, None)
    assert net.kwargs == {"device": "cuda"}


def test_the_docstring_says_that_the_whole_description_decodes_on_the_card() -> None:
    assert "base" in (evaluate._decode_cuda.__doc__ or "") and "network" in evaluate._decode_cuda.__doc__
