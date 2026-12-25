"""The engine pin. The hashes below were taken with teselado 0.1.3 (the tag of its release) on the fixture field, before the pin
moved: the rows that the release does not touch write the same streams and the same header apart from ``crc32`` and the engine
version, and the tessellation with ``residual_coding="plain"`` writes the bytes of 0.1.3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from teselado import __version__ as TESELADO_VERSION
from teselado import codecs
from teselado.description import Description
from teselado.domain import Domain

from pipeline import bounds as bounds_mod
from pipeline import roots
from pipeline.cases import fx_grid
from pipeline.model import learned
from pipeline.stages import infer

ROOT = Path(__file__).resolve().parents[2]
PIN = "0.1.6"
BEFORE = {
    "lorenzo": {
        "streams": {
            "residual": "3eed5af22df6833f99cd379014e5ff5bf1b7cfebdfaebdf8921cc013d9178ed8",
            "escapes": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        },
        "header": "09d2a579d41b770d8a6ca7bb874cd03a794168787adb242aee71205128ddf532"
    },
    "sz3": {
        "streams": {
            "external": "205ef5e42aeba6e1b9a4227b0a7ed17df850f054a0fc6556426f1cb75ca8a79a",
            "escapes": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        },
        "header": "fff700c4b7a7f5e024d31dad2eea83374bbe1f19e5b9dd73bd9d431944275f2f"
    },
    "lsq-projection": {
        "streams": {
            "base.residual": "3eed5af22df6833f99cd379014e5ff5bf1b7cfebdfaebdf8921cc013d9178ed8",
            "base.escapes": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "targets": "75a981d146156d9e4bc13e63b6f613ad9c914249b3aadeaa858c7753a2305b59"
        },
        "header": "954e3db7fc3768f75718c00e4b0b02679708e8acd953db04d55a86cfe6cb9813"
    },
    "tightened-bound": {
        "streams": {
            "base.residual": "2a2fe6ce72f7d9d4b5f94f1070e02cdb91423294d8e5e90476ae6d7142f62ec5",
            "base.escapes": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        },
        "header": "929351f108b282b3bf8dee3d72b1b51e88d5361a3167613dbd2d65ab6db1309e"
    }
}
TESSELLATION_BEFORE = {
    "streams": {
        "tree": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "levels": "dbecab43cb8facaa2f8537a707d982cbc168a7767f3b0d3b1f3cd4aa5ef272bf",
        "means": "42ab194b3f16e2c57262e8512fd27959390d2b4697205b074f5c9606b6528d54",
        "gains": "dbecab43cb8facaa2f8537a707d982cbc168a7767f3b0d3b1f3cd4aa5ef272bf",
        "bounds": "9aaf63b26ca390342dc79746af81fd97c67b3a55d87dc7c0083bb36b35d2f6a9",
        "residual": "9e373a1e1a6bf9ba2da86058ea9438f1e40414526ebd7e22fa3ebb8daa4a9151",
        "escapes": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "header": "8be742b3f1132352847775fd7dbf3dc1cea866d4cfd6bcb8f480e918909cd7aa"
}


def fixture_inputs():
    """The fixture field, its grid, the bound e1e-3 and the value range."""
    field = fx_grid.generate()
    span = float(field.max() - field.min())
    bound = bounds_mod.Bound.make("e1e-3", 1e-3, span=span, spacing=(1.0, 1.0))
    return field, Domain.grid(field.shape), bound, (float(field.min()), float(field.max()))


def digest(desc) -> dict:
    """The SHA-256 of every stream and of the header without ``crc32``, the engine version and the decoder precision (a header
    key a learned description has since 0.1.5)."""
    parsed = Description.from_bytes(desc.to_bytes())
    header = json.loads(json.dumps(parsed.header))
    header.pop("crc32", None)
    header["codec"].pop("engine_version", None)
    header["codec"].get("params", {}).pop("decoder_precision", None)
    return {"streams": {n: hashlib.sha256(x).hexdigest() for n, x in parsed.streams},
            "header": hashlib.sha256(json.dumps(header, sort_keys=True).encode()).hexdigest()}


def test_the_pipeline_pins_the_release() -> None:
    text = (ROOT / "data-pipeline" / "requirements.txt").read_text(encoding="utf-8")
    assert f"teselado[learned]=={PIN}" in text and TESELADO_VERSION == PIN


@pytest.mark.parametrize("mid", sorted(BEFORE))
def test_an_existing_row_writes_the_streams_it_wrote_before_the_pin_moved(mid) -> None:
    field, domain, bound, vrange = fixture_inputs()
    if mid in ("lorenzo", "sz3"):
        desc = codecs.get(mid).encode(field, domain, bound.eps, value_range=vrange)
    else:
        codec = codecs.get(mid, base="lorenzo", regions="blocks", block=bounds_mod.BLOCK)
        desc = codec.encode(field, domain, bound.eps, value_range=vrange, tau=bound.tau, delta=bound.delta)
    assert digest(desc) == BEFORE[mid]


def test_the_released_models_stay_current_with_the_release() -> None:

    manifests = sorted((ROOT / "models" / "tokenizer").glob("*/*.json"))
    assert manifests
    for path in manifests:
        doc = json.loads(path.read_text(encoding="utf-8"))
        key = doc["key"]
        codec_id = learned.KEYS[key]["codec"] if key in learned.KEYS else doc["method_id"]
        assert not learned.engine_mismatch(doc["engine"], codec_id), path.name


def test_the_tessellation_with_plain_coding_writes_the_earlier_bytes_and_adaptive_never_more() -> None:
    try:
        models = roots.models_root()
    except roots.RootError:
        pytest.skip("no models root is configured")
    codec, reason = infer.load_released("cavity", "tessellation", ROOT / "models" / "tokenizer", models)
    if codec is None:
        pytest.skip(reason)
    field, domain, bound, vrange = fixture_inputs()
    plain = codec.variant(residual_coding="plain").encode(field, domain, bound.eps, value_range=vrange)
    adaptive = codec.variant(residual_coding="adaptive").encode(field, domain, bound.eps, value_range=vrange)
    assert Description.from_bytes(plain.to_bytes()).header["codec"]["params"]["decoder_precision"] == "double"
    assert digest(plain) == TESSELLATION_BEFORE
    assert np.int64(adaptive.payload_bits) <= plain.payload_bits
