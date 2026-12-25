"""The tree guard's choice in the tessellation block of a case bundle (case-bundle 2.2.0): ``kept`` and ``patch`` from the description
header, the candidates from the record of the re-encode the pruning arrays already need, when it reproduces the description. An
untrained tessellation is enough: at seed 3 on a 32 x 32 grid and eps 1e-2 the guard keeps a fixed tree of patch 32 for the smooth
product of a sine and a cosine, and the pruned tree for uniform noise of seed 0."""
from __future__ import annotations

import numpy as np
import pytest
from teselado import certify
from teselado.domain import Domain
from teselado.learned.tessellation import TeselaCodec, TessellationCodec

from pipeline.stages import evaluate, export

EPS = 1e-2
PRUNE = {"prune.parent", "prune.depth", "prune.j_leaf", "prune.j_split", "prune.leaf", "prune.rect"}


def smooth() -> np.ndarray:
    return np.sin(np.linspace(0, 6, 32))[:, None] * np.cos(np.linspace(0, 5, 32))[None, :]


def noise() -> np.ndarray:
    return np.random.default_rng(0).uniform(-1.0, 1.0, (32, 32))


@pytest.fixture(scope="module")
def domain() -> Domain:
    return Domain.grid((32, 32))


@pytest.fixture(scope="module")
def base() -> TessellationCodec:
    return TessellationCodec(n_quantizers=3).init_untrained(-1.0, 1.0, seed=3)


def bundled(base, domain, x, **variant):
    """The full codec's description of ``x`` and what the export writes for its tessellation."""
    codec = TeselaCodec.with_base(base.variant(**variant) if variant else base, regions="blocks", block=16, functionals=1, beta="auto")
    desc = codec.encode(x, domain, EPS, tau=0.5, delta=1e-5)
    eps_q = float(certify.recovery_inputs(desc, domain, codec=codec)["eps_q"])
    return codec, desc, eps_q


def export_block(codec, desc, domain, x, eps_q):
    arrays, block = export.tessellation_arrays(codec, desc, domain, x, eps_q)
    return {name for name, _ in arrays}, block


def test_a_kept_pruned_tree_is_recorded_with_its_candidates_and_its_pruning_arrays(base, domain) -> None:
    codec, desc, eps_q = bundled(base, domain, noise())
    assert desc.header["codec"]["params"]["base_params"]["adapt_tree"] is True
    names, block = export_block(codec, desc, domain, noise(), eps_q)
    guard = block["guard"]
    assert set(block) == {"kind", "n_leaves", "leaves", "guard"} and block["kind"] == "quadtree"
    assert guard["kept"] == "pruned" and guard["patch"] is None and PRUNE <= names
    kept = [c["payload_bits"] for c in guard["candidates"] if c["tree"] == "pruned"]
    assert min(kept) == min(c["payload_bits"] for c in guard["candidates"])
    assert all(c["priced_on"] in ("codes", "differences") for c in guard["candidates"])


def test_a_kept_fixed_tree_has_no_pruning_arrays_and_names_its_patch(base, domain) -> None:
    codec, desc, eps_q = bundled(base, domain, smooth())
    header = desc.header["codec"]["params"]["base_params"]
    assert header["adapt_tree"] is False and header["fixed_patch"] == 32
    names, block = export_block(codec, desc, domain, smooth(), eps_q)
    guard = block["guard"]
    assert guard["kept"] == "fixed" and guard["patch"] == 32 and not (PRUNE & names)
    kept = [c["payload_bits"] for c in guard["candidates"] if c["tree"] == "fixed" and c["patch"] == 32]
    assert min(kept) == min(c["payload_bits"] for c in guard["candidates"])


def test_a_description_the_re_encode_does_not_reproduce_has_no_candidates(base, domain, monkeypatch) -> None:
    codec, desc, eps_q = bundled(base, domain, smooth())
    real = codec.base.encode_with_record
    monkeypatch.setattr(codec.base, "encode_with_record", lambda x, d, e: real(x * 0.5, d, e))  # another writer's description
    _, block = export_block(codec, desc, domain, smooth(), eps_q)
    assert block["guard"] == {"kept": "fixed", "patch": 32, "candidates": None}


def test_a_record_that_disagrees_with_the_header_is_an_error_and_is_not_written(base, domain, monkeypatch) -> None:
    codec, desc, eps_q = bundled(base, domain, smooth())
    real = codec.base.encode_with_record

    def lying(x, d, e):
        redone, rec = real(x, d, e)
        return redone, {**rec, "guard": {**rec["guard"], "kept": "pruned", "patch": None}}

    monkeypatch.setattr(codec.base, "encode_with_record", lying)
    with pytest.raises(evaluate.EvaluationError, match="guard"):
        export_block(codec, desc, domain, smooth(), eps_q)


def test_a_description_without_the_guard_has_no_guard_key(base, domain) -> None:
    codec, desc, eps_q = bundled(base, domain, smooth(), tree_guard=False)
    assert desc.header["codec"]["params"]["base_params"].get("tree_guard") is False  # the wrapper keeps the switch as False
    _, block = export_block(codec, desc, domain, smooth(), eps_q)
    assert set(block) == {"kind", "n_leaves", "leaves"}


def test_the_export_re_encodes_the_base_once(base, domain, monkeypatch) -> None:
    codec, desc, eps_q = bundled(base, domain, smooth())
    calls = []
    real = codec.base.encode_with_record  # the instance: a patch of the class is shadowed by an earlier patch of the instance
    monkeypatch.setattr(codec.base, "encode_with_record", lambda *a, **k: calls.append(1) or real(*a, **k))
    export_block(codec, desc, domain, smooth(), eps_q)
    assert len(calls) == 1


def test_the_header_rule_is_one_function_of_both_stages() -> None:
    from pipeline.stages import tree_guard

    class Parsed:
        def __init__(self, base_params):
            self.header = {"codec": {"params": {"base_params": base_params}}}

    assert tree_guard.header_tree(Parsed({"adapt_tree": False, "fixed_patch": 16})) == {"kept": "fixed", "patch": 16}
    assert tree_guard.header_tree(Parsed({"adapt_tree": True, "fixed_patch": None})) == {"kept": "pruned", "patch": None}
    assert evaluate.header_tree is tree_guard.header_tree and export.header_tree is tree_guard.header_tree
