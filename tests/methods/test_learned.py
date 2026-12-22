"""Gates of the learned rows: the convolutional tokenizers, the autoencoder predictor and the set-field tokenizer (SDD S-1 to S-5).
The live parts use the engine's untrained networks: the error-bounded residual carries the bound whatever the network predicts."""
from __future__ import annotations

import numpy as np
import pytest
from conftest import EPS, SLACK, err_over_eps, run_live, within_bound
from teselado.description import Description
from teselado.learned.aepredictor import AePredictorCodec
from teselado.learned.setfield import SetFieldCodec
from teselado.learned.tokenizer import FsqCodec, ResidualFsqCodec, VqVaeCodec

from pipeline.stages import evaluate


def _round_trip(codec, truth, domain):
    desc = Description.from_bytes(codec.encode(truth, domain, EPS).to_bytes())
    return desc, np.asarray(codec.decode(desc, domain))


def live_vqvae_tokenizer_bound_holds(domain, truth) -> None:
    codec = VqVaeCodec(codebook_size=16, latent_dim=8, width=16).init_untrained(-2.0, 2.0)
    desc, decoded = _round_trip(codec, truth, domain)
    assert err_over_eps(truth, decoded) <= 1.0 + SLACK
    stats = evaluate.vq_stats(desc)
    assert stats["codebook_size"] == 16 and 1 <= stats["n_used"] <= 16 and 1.0 <= stats["perplexity"] <= stats["n_used"] + 1e-9


def test_vqvae_tokenizer_bound_holds(gate, domain, truth) -> None:
    live_vqvae_tokenizer_bound_holds(domain, truth)
    gate("vqvae", lambda c: within_bound(c) or (None if c.get("learned_stats") else "no codebook usage and perplexity"),
         ("vqvae-bound-holds", "vqvae-usage-perplexity"))


def live_fsq_tokenizer_bound_holds(domain, truth) -> None:
    codec = FsqCodec(levels=[5, 5, 5], width=16).init_untrained(-2.0, 2.0)
    assert err_over_eps(truth, _round_trip(codec, truth, domain)[1]) <= 1.0 + SLACK


def test_fsq_tokenizer_bound_holds(gate, domain, truth) -> None:
    live_fsq_tokenizer_bound_holds(domain, truth)
    gate("fsq", within_bound, ("fsq-bound-holds",))


def live_residual_fsq_prefixes_decode(domain, truth) -> None:
    codec = ResidualFsqCodec(num_quantizers=3, levels=[5, 5, 5], width=16).init_untrained(-2.0, 2.0)
    desc, decoded = _round_trip(codec, truth, domain)
    assert err_over_eps(truth, decoded) <= 1.0 + SLACK
    header = desc.header["prefixes"]
    assert len(header) == codec.n_quantizers
    got = evaluate.measure_prefixes(codec, desc, truth, domain, EPS)
    assert [p["level"] for p in got] == [h["level"] for h in header]
    for p in got:
        prefix = np.asarray(codec.decode_prefix(desc, domain, p["level"]))
        assert prefix.shape == truth.shape and np.isfinite(prefix).all(), "every prefix of levels decodes"
    assert [p["bits"] for p in got] == sorted(p["bits"] for p in got), "a longer prefix has more bits"


def test_residual_fsq_prefixes_decode(gate, domain, truth) -> None:
    live_residual_fsq_prefixes_decode(domain, truth)
    gate("rfsq", lambda c: within_bound(c) or (None if c["prefixes"] else "no prefix measured"),
         ("rfsq-bound-holds", "rfsq-prefixes-decode"))


def live_learned_predictor_bound_holds(domain, truth) -> None:
    codec = AePredictorCodec(width=8, latent_dim=4).init_untrained(-2.0, 2.0)
    assert err_over_eps(truth, _round_trip(codec, truth, domain)[1]) <= 1.0 + SLACK


def test_learned_predictor_bound_holds(gate, domain, truth) -> None:
    live_learned_predictor_bound_holds(domain, truth)
    gate("ae-predictor", within_bound, ("ae-predictor-bound-holds",))


def live_set_field_tokenizer_bound_holds(domain, truth) -> None:
    for patch in (8, 16):
        codec = SetFieldCodec(patch=patch, width=16, siren_width=16).init_untrained(-2.0, 2.0)
        assert err_over_eps(truth, _round_trip(codec, truth, domain)[1]) <= 1.0 + SLACK, patch


def test_set_field_tokenizer_bound_holds(gate, domain, truth) -> None:
    live_set_field_tokenizer_bound_holds(domain, truth)
    gate("set-field", within_bound, ("set-field-bound-holds",))


LIVE = [live_vqvae_tokenizer_bound_holds, live_fsq_tokenizer_bound_holds, live_residual_fsq_prefixes_decode,
        live_learned_predictor_bound_holds, live_set_field_tokenizer_bound_holds]


@pytest.mark.parametrize("live", LIVE, ids=lambda f: f.__name__)
def test_the_engine_check_of_the_gate_passes_on_its_own(live, request) -> None:
    run_live(live, request)
