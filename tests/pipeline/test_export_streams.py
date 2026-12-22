"""The prefix measurement of the evaluate stage and the streams of the case bundles the export stage writes.

The prefix measurement decodes every prefix level of a description against the field: bits, the largest error over eps and, for a
description that certifies a bound per value, the largest bound, the values whose error exceeds their bound and the median over
leaves of certified over measured. A fixture codec with a freshly initialised network is enough here: the bound holds whatever the
predictor, because the residual carries the rest."""
from __future__ import annotations

import numpy as np
import pytest
from teselado.domain import Domain
from teselado.learned.tessellation import TeselaCodec, TessellationCodec
from teselado.learned.tokenizer import ResidualFsqCodec, VqVaeCodec

from pipeline.io import contract
from pipeline.stages import evaluate

EPS = 1e-2


def field(n: int = 32) -> np.ndarray:
    return np.sin(np.linspace(0, 6, n))[:, None] * np.cos(np.linspace(0, 5, n))[None, :]


@pytest.fixture(scope="module")
def domain() -> Domain:
    return Domain.grid((32, 32))


@pytest.fixture(scope="module")
def tessellation() -> TessellationCodec:
    return TessellationCodec(n_quantizers=3).init_untrained(-1.0, 1.0, seed=3)


# ---- the prefix measurement ---------------------------------------------------------------------------------------------------

def test_every_header_prefix_of_a_tessellation_is_measured_with_its_certified_bound(tessellation, domain) -> None:
    x = field()
    desc = tessellation.encode(x, domain, EPS)
    got = evaluate.measure_prefixes(tessellation, desc, x, domain, EPS)
    header = desc.header["prefixes"]
    assert [p["level"] for p in got] == [h["level"] for h in header] and got
    for p, h in zip(got, header):
        assert p["bits"] == h["bits"]
        assert p["violations"] == 0, "the certified bound of every value holds on its prefix decode"
        assert p["bound_over_eps"] >= p["max_err_over_eps"] - 1e-9
        assert p["tightness"] is not None and p["tightness"] >= 1.0 - 1e-9
    assert [p["bits"] for p in got] == sorted(p["bits"] for p in got), "a longer prefix has more bits"


def test_the_prefix_error_is_the_error_of_the_prefix_decode_against_the_field(tessellation, domain) -> None:
    x = field()
    desc = tessellation.encode(x, domain, EPS)
    got = evaluate.measure_prefixes(tessellation, desc, x, domain, EPS)
    for p in got:
        err = np.abs(x - tessellation.decode_prefix(desc, domain, p["level"])).max() / EPS
        assert p["max_err_over_eps"] == pytest.approx(err, rel=1e-12)
        assert p["bound_over_eps"] == pytest.approx(tessellation.prefix_bounds(desc, domain, p["level"]).max() / EPS, rel=1e-12)


def test_a_planted_prefix_bound_violation_is_counted(tessellation, domain, monkeypatch) -> None:
    x = field()
    desc = tessellation.encode(x, domain, EPS)
    honest = evaluate.measure_prefixes(tessellation, desc, x, domain, EPS)
    assert all(p["violations"] == 0 for p in honest)
    real = tessellation.prefix_bounds
    monkeypatch.setattr(tessellation, "prefix_bounds", lambda d, dom, level: real(d, dom, level) * 0.05)  # a bound that lies
    lying = evaluate.measure_prefixes(tessellation, desc, x, domain, EPS)
    assert all(p["violations"] > 0 for p in lying), "a violation cannot hide"
    assert all(p["tightness"] < 1.0 for p in lying if p["tightness"] is not None)


def test_the_full_codec_measures_its_prefixes_against_the_bound_of_its_base(tessellation, domain) -> None:
    x = field()
    codec = TeselaCodec.with_base(tessellation, regions="blocks", block=16, functionals=1, beta="auto")
    desc = codec.encode(x, domain, EPS, tau=0.5, delta=1e-5)
    got = evaluate.measure_prefixes(codec, desc, x, domain, EPS)
    assert [p["level"] for p in got] == [h["level"] for h in desc.header["prefixes"]] and got
    assert all(p["violations"] == 0 and p["tightness"] is not None for p in got)


def test_a_residual_quantizer_row_records_only_bits_and_the_measured_error(domain) -> None:
    x = field()
    codec = ResidualFsqCodec().init_untrained(-1.0, 1.0)
    desc = codec.encode(x, domain, EPS)
    got = evaluate.measure_prefixes(codec, desc, x, domain, EPS)
    assert len(got) == len(desc.header["prefixes"]) == codec.n_quantizers
    for p in got:
        assert p["bound_over_eps"] is None and p["violations"] is None and p["tightness"] is None
        assert p["max_err_over_eps"] == pytest.approx(np.abs(x - codec.decode_prefix(desc, domain, p["level"])).max() / EPS)


def test_a_row_without_prefixes_measures_none(domain) -> None:
    from teselado import codecs

    codec = codecs.get("lorenzo")
    x = field()
    assert evaluate.measure_prefixes(codec, codec.encode(x, domain, EPS), x, domain, EPS) == []


def test_a_prefix_level_is_never_interpolated(tessellation, domain) -> None:
    x = field()
    desc = tessellation.encode(x, domain, EPS)
    levels = [p["level"] for p in evaluate.measure_prefixes(tessellation, desc, x, domain, EPS)]
    assert levels == [h["level"] for h in desc.header["prefixes"]], "exactly the levels of the header, none added"


# ---- the learned statistics ---------------------------------------------------------------------------------------------------

def test_the_vector_quantized_row_records_its_codebook_usage_and_perplexity(domain) -> None:
    x = field()
    codec = VqVaeCodec(codebook_size=16, latent_dim=8, width=16).init_untrained(-1.0, 1.0)
    desc = codec.encode(x, domain, EPS)
    stats = evaluate.vq_stats(desc)
    assert stats["codebook_size"] == 16 and stats["n_symbols"] == 16  # 32 x 32 over a downsample of 8: 4 x 4 latent positions
    assert 1 <= stats["n_used"] <= 16 and 1.0 <= stats["perplexity"] <= stats["n_used"] + 1e-9
    row = {"learned_stats": stats}
    assert contract.validate({**_minimal_record(), **row}, "result-record") == []


def test_a_description_without_symbols_has_no_learned_statistics(tessellation, domain) -> None:
    assert evaluate.vq_stats(tessellation.encode(field(), domain, EPS)) is None


def _minimal_record() -> dict:
    return {"schema": "tesela.result/v1", "case_id": "c", "sample_id": "s", "method_id": "vqvae", "bound": "e1e-3", "eps": 0.01, "tau": 0.5,
            "payload_bits": 100, "n_values": 10, "bpv": 10.0, "max_err_over_eps": 0.5, "rel_l2": 0.1, "psnr": 40.0,
            "integral_err_over_tau": 0.1, "encode_ms": 1.0, "decode_ms": 1.0, "decoders": {"cpu": 0.5, "cuda": None, "browser": None},
            "decoders_integral": {"cpu": 0.1, "cuda": None, "browser": None}, "model": None,
            "units": {"non_finite": False, "out_of_range": False, "constant": False}, "stream_bits": {"symbols": 100},
            "description_sha256": "0" * 64, "engine_version": "0.1.0", "seed": 0}
