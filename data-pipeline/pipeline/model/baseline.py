"""The baseline of the tokenizer slot (catalog row tokenizer): patch principal components with uniform scalar quantization.

A patch of P x P values is scaled by the case's training range to [-1, 1], centred on the mean patch and projected on the
first L principal components of the training patches; level j keeps the j-th coefficient quantized uniformly into K
codes over its training range. ``encode`` returns the L code indices of a patch, ``decode`` the patch rebuilt from the
first ``levels`` of them (the same scaling back). It needs no GPU, answers whenever no released tokenizer exists, and is
deterministic: the fit is seeded, the eigenvector signs are fixed, and the saved state is a reproducible byte string
whose SHA-256 the models root records."""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PATCH = 16
LEVELS = 8
CODES = 256
MAX_PATCHES = 20000
MIN_PATCHES = 2 * LEVELS
STATE_KEYS = ("mean", "components", "lo", "hi", "value_range", "meta")


@dataclass(frozen=True)
class Tokenizer:
    patch: int
    levels: int
    codes: int
    value_range: tuple[float, float]
    mean: np.ndarray        # (P*P,)
    components: np.ndarray  # (L, P*P)
    lo: np.ndarray          # (L,) lowest training coefficient per level
    hi: np.ndarray          # (L,) highest training coefficient per level

    def scale(self, patch: np.ndarray) -> np.ndarray:
        """The patch scaled to [-1, 1] by the training range (float64)."""
        a, b = self.value_range
        return 2.0 * (np.asarray(patch, dtype=np.float64) - a) / (b - a) - 1.0

    def _check(self, patch: np.ndarray) -> np.ndarray:
        arr = np.asarray(patch)
        if arr.shape != (self.patch, self.patch):
            raise ValueError(f"a patch is {self.patch} x {self.patch} values, got {arr.shape}")
        return arr

    def encode(self, patch: np.ndarray) -> np.ndarray:
        x = self.scale(self._check(patch)).reshape(-1) - self.mean
        coeff = self.components @ x
        span = np.where(self.hi > self.lo, self.hi - self.lo, 1.0)
        q = np.rint((coeff - self.lo) / span * (self.codes - 1))
        return np.clip(q, 0, self.codes - 1).astype(np.int64)

    def decode(self, tokens: np.ndarray, levels: int | None = None) -> np.ndarray:
        n = self.levels if levels is None else int(levels)
        if not 1 <= n <= self.levels:
            raise ValueError(f"levels must be between 1 and {self.levels}, got {n}")
        t = np.asarray(tokens, dtype=np.int64)[:n]
        span = np.where(self.hi > self.lo, self.hi - self.lo, 1.0)[:n]
        coeff = self.lo[:n] + t / (self.codes - 1) * span
        x = self.mean + coeff @ self.components[:n]
        a, b = self.value_range
        return ((x + 1.0) / 2.0 * (b - a) + a).reshape(self.patch, self.patch).astype(np.float32)


def cut_patches(field: np.ndarray, patch: int = PATCH) -> np.ndarray:
    """The non-overlapping ``patch`` x ``patch`` blocks of a 2D field, row-major; a ragged border is left out."""
    f = np.asarray(field)
    ny, nx = f.shape[0] // patch, f.shape[1] // patch
    if ny == 0 or nx == 0:
        raise ValueError(f"a field of {f.shape} has no {patch} x {patch} patch")
    return np.ascontiguousarray(
        f[: ny * patch, : nx * patch].reshape(ny, patch, nx, patch).transpose(0, 2, 1, 3).reshape(ny * nx, patch, patch))


def fit(patches: np.ndarray, *, value_range: tuple[float, float], seed: int, max_patches: int = MAX_PATCHES,
        levels: int = LEVELS, codes: int = CODES) -> Tokenizer:
    """Fit on at most ``max_patches`` seeded patches (scaled by ``value_range``)."""
    arr = np.asarray(patches)
    if arr.ndim != 3 or arr.shape[1] != arr.shape[2]:
        raise ValueError(f"patches must be (n, P, P), got {arr.shape}")
    if arr.shape[0] < 2 * levels:
        raise ValueError(f"at least {2 * levels} patches are needed to fit {levels} levels, got {arr.shape[0]}")
    p = arr.shape[1]
    if arr.shape[0] > max_patches:
        pick = np.sort(np.random.default_rng(seed).choice(arr.shape[0], size=max_patches, replace=False))
        arr = arr[pick]
    a, b = float(value_range[0]), float(value_range[1])
    x = (2.0 * (arr.reshape(arr.shape[0], -1).astype(np.float64) - a) / (b - a) - 1.0)
    mean = x.mean(axis=0)
    xc = x - mean
    vals, vecs = np.linalg.eigh(xc.T @ xc / max(1, xc.shape[0] - 1))
    comps = vecs[:, np.argsort(vals)[::-1][:levels]].T
    for j in range(comps.shape[0]):  # a fixed sign: the entry of largest magnitude is positive
        if comps[j][np.argmax(np.abs(comps[j]))] < 0:
            comps[j] = -comps[j]
    coeff = xc @ comps.T
    return Tokenizer(p, levels, codes, (a, b), mean, comps, coeff.min(axis=0), coeff.max(axis=0))


def state_bytes(tok: Tokenizer) -> bytes:
    """A reproducible archive of the state: members in a fixed order with a fixed timestamp."""
    arrays = {"mean": tok.mean, "components": tok.components, "lo": tok.lo, "hi": tok.hi,
              "value_range": np.asarray(tok.value_range, dtype=np.float64),
              "meta": np.asarray([tok.patch, tok.levels, tok.codes], dtype=np.int64)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name in STATE_KEYS:
            member = io.BytesIO()
            np.lib.format.write_array(member, np.ascontiguousarray(arrays[name]), allow_pickle=False)
            info = zipfile.ZipInfo(f"{name}.npy", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            z.writestr(info, member.getvalue())
    return buf.getvalue()


def save(tok: Tokenizer, path: str | Path) -> dict:
    import hashlib

    data = state_bytes(tok)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load(path: str | Path) -> Tokenizer:
    with np.load(path, allow_pickle=False) as z:
        patch, levels, codes = (int(v) for v in z["meta"])
        a, b = (float(v) for v in z["value_range"])
        return Tokenizer(patch, levels, codes, (a, b), z["mean"], z["components"], z["lo"], z["hi"])
