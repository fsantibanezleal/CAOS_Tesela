"""The learned models of the method ladder as data: which models a case trains and which engine codec each is.

A model key is the unit of training (one weights file and one checkpoint manifest each). The key names the engine codec
and, where the ladder trains one codec at several sizes, the size: ``set-field-p16`` is the ``set-field`` codec with
``patch=16``, ``set-field-l256`` the same codec with ``leaf=256`` (meshes). Every other architecture parameter is the
engine's default. Nothing else in the product decides this table. The engine is imported only when a codec is built, so
reading the table needs no torch.

Grid and latitude-longitude 2D cases train eight models, the AirfRANS meshes four, the 3D cases none (the learned codecs
are 2D: a non-goal of the SDD)."""
from __future__ import annotations

from importlib import metadata
from typing import Any

KEYS: dict[str, dict[str, Any]] = {
    "vqvae": {"codec": "vqvae", "params": {}},
    "fsq": {"codec": "fsq", "params": {}},
    "rfsq": {"codec": "rfsq", "params": {}},
    "ae-predictor": {"codec": "ae-predictor", "params": {}},
    "set-field-p8": {"codec": "set-field", "params": {"patch": 8}},
    "set-field-p16": {"codec": "set-field", "params": {"patch": 16}},
    "set-field-p32": {"codec": "set-field", "params": {"patch": 32}},
    "set-field-l64": {"codec": "set-field", "params": {"leaf": 64}},
    "set-field-l256": {"codec": "set-field", "params": {"leaf": 256}},
    "set-field-l1024": {"codec": "set-field", "params": {"leaf": 1024}},
    "tessellation": {"codec": "tessellation", "params": {}},
}
GRID_KEYS = ("vqvae", "fsq", "rfsq", "ae-predictor", "set-field-p8", "set-field-p16", "set-field-p32", "tessellation")
MESH_KEYS = ("set-field-l64", "set-field-l256", "set-field-l1024", "tessellation")
NO_3D_REASON = "the learned codecs are 2D tokenizers and do not apply to 3D cases (a non-goal of the SDD)"


class NoLearnedKeys(ValueError):
    """A case or a key the learned models do not cover; the message names the case and the reason."""


def keys_for(case) -> list[str]:
    """The model keys a case trains, in ladder order: a 2D grid or latitude-longitude case the grid keys, a mesh case the mesh
    keys, anything else (the 3D volumes) none."""
    kind, ndim = case.domain_kind, len(case.shape)
    if kind == "mesh2d":
        return list(MESH_KEYS)
    if kind in ("grid", "latlon") and ndim == 2:
        return list(GRID_KEYS)
    return []


def check_keys(case, keys: list[str] | None) -> list[str]:
    """``keys`` (all of the case's when None) if the case trains every one of them, else NoLearnedKeys naming why not."""
    have = keys_for(case)
    if not have:
        raise NoLearnedKeys(f"{case.id}: no learned model applies ({NO_3D_REASON})" if len(case.shape) == 3
                            else f"{case.id}: no learned model applies to a {case.domain_kind} of shape {tuple(case.shape)}")
    want = list(have if keys is None else keys)
    bad = [k for k in want if k not in have]
    if bad:
        raise NoLearnedKeys(f"{case.id}: {', '.join(bad)} is not a model of this case; it trains {', '.join(have)}")
    return want


def codec_for(key: str):
    """A new, untrained engine codec for a model key (KeyError for a key that is not a learned model)."""
    if key not in KEYS:
        raise KeyError(f"unknown model key {key!r}; known: {', '.join(KEYS)}")
    import teselado.learned  # noqa: F401  (registers the learned codecs)
    from teselado.codecs import get

    spec = KEYS[key]
    return get(spec["codec"], **spec["params"])


def installed_engine_version() -> str:
    """The installed teselado version, the one a checkpoint manifest records and a loader compares."""
    return metadata.version("teselado")
