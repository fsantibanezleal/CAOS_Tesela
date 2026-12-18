"""The tokenizer baseline (model/baseline.py): patch principal components with uniform scalar quantization."""
from __future__ import annotations

import numpy as np
import pytest

from pipeline.io import formats
from pipeline.model import baseline


def smooth_patches(n: int = 600, p: int = 16, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:p, 0:p] / p
    out = np.empty((n, p, p), dtype=np.float32)
    for i in range(n):
        a, b, c = rng.normal(size=3)
        out[i] = a * xx + b * yy + c * np.sin(3 * xx * yy) + 5.0
    return out


def test_the_fit_is_deterministic_for_a_seed_and_differs_for_another() -> None:
    patches = smooth_patches()
    a = baseline.fit(patches, value_range=(0.0, 10.0), seed=1)
    b = baseline.fit(patches, value_range=(0.0, 10.0), seed=1)
    assert baseline.state_bytes(a) == baseline.state_bytes(b)
    c = baseline.fit(patches, value_range=(0.0, 10.0), seed=2, max_patches=100)
    assert baseline.state_bytes(a) != baseline.state_bytes(c)


def test_encode_returns_l_indices_of_k_codes_and_decode_returns_the_patch() -> None:
    patches = smooth_patches()
    tok = baseline.fit(patches, value_range=(0.0, 10.0), seed=0)
    assert (tok.patch, tok.levels, tok.codes) == (16, 8, 256)
    t = tok.encode(patches[0])
    assert t.shape == (8,) and t.dtype == np.int64 and t.min() >= 0 and t.max() < 256
    back = tok.decode(t)
    assert back.shape == (16, 16) and back.dtype == np.float32
    assert np.array_equal(tok.encode(patches[0]), t)  # deterministic
    assert np.array_equal(tok.decode(t), back)


def test_the_error_falls_as_levels_arrive_and_is_small_for_a_low_rank_set() -> None:
    patches = smooth_patches()
    tok = baseline.fit(patches, value_range=(0.0, 10.0), seed=0)
    errs = []
    for levels in (1, 2, 4, 8):
        rec = np.stack([tok.decode(tok.encode(p), levels=levels) for p in patches[:100]])
        errs.append(float(np.sqrt(np.mean((rec - patches[:100]) ** 2))) / 10.0)
    assert errs[0] > errs[1] > errs[-1] and errs[-1] < 0.01, errs
    with pytest.raises(ValueError, match="levels"):
        tok.decode(tok.encode(patches[0]), levels=9)


def test_the_input_is_scaled_to_minus_one_one_by_the_training_range() -> None:
    patches = smooth_patches()
    tok = baseline.fit(patches, value_range=(0.0, 10.0), seed=0)
    assert tok.scale(np.full((16, 16), 0.0, dtype=np.float32)).max() == -1.0
    assert tok.scale(np.full((16, 16), 10.0, dtype=np.float32)).min() == 1.0
    with pytest.raises(ValueError, match="16"):
        tok.encode(np.zeros((8, 8), dtype=np.float32))


def test_the_state_is_saved_with_its_sha256_and_reloaded_equal(tmp_path) -> None:
    tok = baseline.fit(smooth_patches(), value_range=(0.0, 10.0), seed=0)
    meta = baseline.save(tok, tmp_path / "trl2d.npz")
    assert meta["sha256"] == formats.sha256_file(tmp_path / "trl2d.npz") and meta["bytes"] == (tmp_path / "trl2d.npz").stat().st_size
    again = baseline.load(tmp_path / "trl2d.npz")
    p = smooth_patches(3, seed=9)[0]
    assert np.array_equal(again.encode(p), tok.encode(p))
    assert baseline.save(tok, tmp_path / "again.npz")["sha256"] == meta["sha256"]  # the file bytes are reproducible


def test_too_few_patches_are_refused() -> None:
    with pytest.raises(ValueError, match="patches"):
        baseline.fit(smooth_patches(4), value_range=(0.0, 10.0), seed=0)


def test_patches_are_cut_from_a_field_without_overlap() -> None:
    field = np.arange(32 * 48, dtype=np.float32).reshape(32, 48)
    cut = baseline.cut_patches(field, 16)
    assert cut.shape == (6, 16, 16) and np.array_equal(cut[1], field[0:16, 16:32])
    assert baseline.cut_patches(np.zeros((20, 20), dtype=np.float32), 16).shape == (1, 16, 16)
