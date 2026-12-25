"""The prefix measurement of the evaluate stage and the streams of the case bundles the export stage writes.

The prefix measurement decodes every prefix level of a description against the field: bits, the largest error over eps and, for a
description that certifies a bound per value, the largest bound, the values whose error exceeds their bound and the median over
leaves of certified over measured. A fixture codec with a freshly initialised network is enough here: the bound holds whatever the
predictor, because the residual carries the rest."""
from __future__ import annotations

import dataclasses
import json
import shutil

import numpy as np
import pytest
from teselado.description import Description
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
    return {"schema": "tesela.result/v1", "case_id": "c", "sample_id": "s", "run": "00-0000", "method_id": "vqvae", "bound": "e1e-3", "eps": 0.01, "tau": 0.5,
            "payload_bits": 100, "n_values": 10, "bpv": 10.0, "max_err_over_eps": 0.5, "rel_l2": 0.1, "psnr": 40.0,
            "integral_err_over_tau": 0.1, "encode_ms": 1.0, "decode_ms": 1.0, "decoders": {"cpu": 0.5, "cuda": None, "browser": None},
            "decoders_integral": {"cpu": 0.1, "cuda": None, "browser": None}, "model": None,
            "units": {"non_finite": False, "out_of_range": False, "constant": False}, "stream_bits": {"symbols": 100},
            "description_sha256": "0" * 64, "engine_version": "0.1.0", "seed": 0, "conservation": None,
            "rel_l2_weighted": 0.1, "spectrum_kept": 0.5}


# ---- the streams of a case bundle ---------------------------------------------------------------------------------------------
# One small case with the tiny CPU models of the evaluate tests: the three bounds of the ladder rows the bundle draws.

from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

from teselado.offsets import offset_of  # noqa: E402
from test_evaluate_rows import TRAINED, make_rig  # noqa: E402, F401

from pipeline import bounds as bounds_mod  # noqa: E402
from pipeline import methods  # noqa: E402
from pipeline.io import formats  # noqa: E402
from pipeline.stages import export  # noqa: E402

TAGS = ("e1e-2", "e1e-3", "e1e-4")
ROWS = ["zstd", "lorenzo", "sz3", "tightened-bound", "certified", "vqvae", "tessellation", "tesela"]


@pytest.fixture(scope="module")
def baked(tmp_path_factory):
    rig = make_rig(tmp_path_factory.mktemp("streams"))
    ev = rig.run(ROWS, tags=TAGS)
    case = rig.case
    resolver = export.Resolver(case, rig.toy.source, rig.toy.split, rig.tree, selection=rig.doc, manifests_dir=rig.manifests,
                               models_root=rig.models, splits_dir=rig.splits, seed=1)
    derived = tmp_path_factory.mktemp("derived")
    lines: list[str] = []
    docs = export.run(case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, derived, seed=1, models={"tokenizer": "baseline"},
                      log=lines.append, resolver=resolver)
    return rig, ev, derived, docs, resolver, lines


def arrays_of(derived: Path, case_id: str, tag: str):
    bundle = formats.read_json(derived / case_id / tag / "bundle.json")
    names = {a["name"]: a for a in bundle["arrays"]}
    raw = (derived / bundle["binary"]["path"]).read_bytes()

    def read(name: str) -> np.ndarray:
        a = names[name]
        return np.frombuffer(raw[a["offset"]: a["offset"] + a["bytes"]], dtype=np.dtype(a["dtype"]).newbyteorder("<")).reshape(a["shape"])

    return bundle, names, read


def test_the_records_of_the_rows_with_prefixes_carry_them_and_the_codebook_row_its_statistics(baked) -> None:
    rig, ev, *_ = baked
    for mid in ("tessellation", "tesela"):
        for r in ev.results[(mid, "e1e-3")]:
            assert contract.validate(r, "result-record") == [] and r["prefixes"], mid
            assert all(p["violations"] == 0 for p in r["prefixes"]), mid
            assert [p["bits"] for p in r["prefixes"]] == sorted(p["bits"] for p in r["prefixes"])
    assert all(r["prefixes"] == [] and r["learned_stats"] is None for r in ev.results[("lorenzo", "e1e-3")])
    for r in ev.results[("vqvae", "e1e-3")]:
        assert r["learned_stats"]["codebook_size"] >= r["learned_stats"]["n_used"] >= 1
    tess = {c["method_id"]: c for c in export.case_cells(rig.case, ev, 4)[0] if c["bound"] == "e1e-3"}
    assert tess["tessellation"]["prefixes"] and tess["vqvae"]["learned_stats"]["perplexity"]["median"] >= 1.0


def test_the_bundle_names_the_full_codec_its_prefixes_and_every_array_it_refers_to(baked) -> None:
    rig, ev, derived, docs, *_ = baked
    for tag in TAGS:
        bundle, names, read = arrays_of(derived, rig.case.id, tag)
        assert contract.validate(bundle, "case-bundle") == []
        assert bundle["description"]["codec_id"] == "tesela"
        assert [p["array"] for p in bundle["prefixes"]] == [f"prefix.{p['level']}" for p in bundle["prefixes"]] and bundle["prefixes"]
        refs = [m["error_array"] for m in bundle["methods"] if m["error_array"]] + [p["array"] for p in bundle["prefixes"]]
        refs.append(bundle["tessellation"]["leaves"])
        assert set(refs) <= set(names)
        n = bundle["domain"]["n_values"]
        for p in bundle["prefixes"]:
            a = names[p["array"]]
            assert a["dtype"] == "float32" and int(np.prod(a["shape"])) == n
            err = np.abs(read(p["array"]).astype(np.float64).reshape(-1) - read("truth").astype(np.float64).reshape(-1)).max()
            assert err <= p["bound"] * (1 + 1e-6) + 1e-6, "a prefix decode is within the bound its entry states"
        assert bundle["tessellation"]["kind"] == "quadtree"


def test_the_tessellation_arrays_have_the_shapes_and_dtypes_of_the_contract(baked) -> None:
    rig, _, derived, *_ = baked
    bundle, names, read = arrays_of(derived, rig.case.id, "e1e-3")
    n_leaves = bundle["tessellation"]["n_leaves"]
    n = bundle["domain"]["n_values"]
    want = {"tess.leaf": ("int32", [n]), "tess.levels": ("uint8", [n_leaves]), "tess.mean": ("float64", [n_leaves]),
            "tess.gain": ("float64", [n_leaves]), "tess.bits": ("float32", [n_leaves]), "tess.rect": ("int32", [n_leaves, 4]),
            "residual.codes": ("int32", [32, 32])}
    for name, (dtype, shape) in want.items():
        assert names[name]["dtype"] == dtype and names[name]["shape"] == shape, name
    assert names["tess.bounds"]["dtype"] == "float64" and names["tess.bounds"]["shape"][0] == n_leaves
    leaf = read("tess.leaf").reshape(-1)
    assert leaf.min() == 0 and leaf.max() == n_leaves - 1 and leaf.size == n
    rect = read("tess.rect")
    assert int((rect[:, 2] * rect[:, 3]).sum()) == n, "the leaves tile the field"
    assert (rect[:, 0] >= 0).all() and (rect[:, 0] + rect[:, 2] <= 32).all() and (rect[:, 1] + rect[:, 3] <= 32).all()


def test_the_pruning_record_is_one_entry_per_decision_node_and_agrees_with_the_description(baked) -> None:
    rig, _, derived, *_ = baked
    bundle, names, read = arrays_of(derived, rig.case.id, "e1e-3")
    prune = [k for k in names if k.startswith("prune.")]
    if not prune:  # a fixed tree was kept, or the record is not reproduced from the field: the arrays are absent
        pytest.skip("the guard kept a fixed tree or the base is not reproduced: no pruning record")
    assert {"prune.parent", "prune.depth", "prune.j_leaf", "prune.j_split", "prune.leaf", "prune.rect"} == set(prune)
    m = names["prune.parent"]["shape"][0]
    for k in prune:
        assert names[k]["shape"][0] == m, k
    assert names["prune.parent"]["dtype"] == "int32" and names["prune.depth"]["dtype"] == "uint8"
    assert names["prune.j_leaf"]["dtype"] == "float32" and names["prune.leaf"]["dtype"] == "uint8"
    parent = read("prune.parent")
    assert (parent < np.arange(m)).all() and (parent >= -1).all(), "a parent is an earlier decision node, -1 for a root"
    assert set(np.unique(read("prune.leaf"))) <= {0, 1}


def test_the_bundle_of_the_full_codec_records_the_tree_the_guard_kept(baked) -> None:
    rig, _, derived, *_ = baked
    for tag in TAGS:
        bundle, *_ = arrays_of(derived, rig.case.id, tag)
        guard = bundle["tessellation"]["guard"]
        header = Description.from_bytes((rig.tree.descriptions_dir(rig.case.id, "tesela", tag) / f"{bundle['sample_id']}.tsd").read_bytes()).header
        base = header["codec"]["params"]["base_params"]
        assert (guard["kept"], guard["patch"]) == (("pruned", None) if base["adapt_tree"] else ("fixed", base["fixed_patch"]))
        kept = [c["payload_bits"] for c in guard["candidates"] if (c["tree"], c["patch"]) == (guard["kept"], guard["patch"])]
        assert min(kept) == min(c["payload_bits"] for c in guard["candidates"])


def test_a_bundle_re_encodes_its_base_once(baked, tmp_path, monkeypatch) -> None:
    rig, ev, _, _, resolver, _ = baked
    calls = []
    real = TessellationCodec.encode_with_record
    monkeypatch.setattr(TessellationCodec, "encode_with_record", lambda self, *a, **k: calls.append(1) or real(self, *a, **k))
    export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={"tokenizer": "baseline"},
               resolver=resolver)
    assert len(calls) == len(TAGS)


def test_the_radial_spectra_cover_the_field_and_every_decoded_row(baked) -> None:
    rig, ev, derived, *_ = baked
    bundle, names, read = arrays_of(derived, rig.case.id, "e1e-3")
    k = read("spectrum.k")
    assert k[0] == 0.0 and k.size == 17 and np.all(np.diff(k) == 1.0)
    assert read("spectrum.truth").shape == k.shape and (read("spectrum.truth") >= 0).all()
    for m in bundle["methods"]:
        assert m["error_array"] == f"error.{m['method_id']}" and f"spectrum.{m['method_id']}" in names
        assert names[f"spectrum.{m['method_id']}"]["dtype"] == "float64"
    assert {m["method_id"] for m in bundle["methods"]} == set(ROWS)
    lossless = read("spectrum.zstd")
    assert np.allclose(lossless, read("spectrum.truth"), rtol=1e-5), "the lossless row has the field's own spectrum"


def test_the_spectrum_of_a_pure_wave_sits_in_its_bin() -> None:
    x = np.cos(2 * np.pi * 5 * np.arange(32) / 32)[None, :] * np.ones((32, 1))
    k, power = export.radial_spectrum(x)
    assert int(np.argmax(power)) == 5 and power[5] > 100 * np.delete(power, 5).max()


def test_the_main_recovery_of_the_bundle_keeps_the_bound_and_the_fixture_reproduces_it(baked) -> None:
    rig, _, derived, *_ = baked
    for tag in TAGS:
        bundle, names, read = arrays_of(derived, rig.case.id, tag)
        eps = bundle["bound"]["eps"]
        err = np.abs(read("recovered").astype(np.float64) - read("truth").astype(np.float64)).max()
        assert err <= eps * (1 + 1e-6)
        rec = formats.read_json(derived / rig.case.id / tag / "recovery.json")
        assert contract.validate(rec, "recovery-fixture") == [] and rec["binary"] == bundle["binary"]
        assert rec["mechanism"] == "offset" and rec["tolerance"] == 0.0
        codes = read("residual.codes").astype(np.int64).reshape(-1)
        j = read("offsets").astype(np.int64).reshape(-1)
        table = offset_of(rec["step"], rec["offset_count"], j)
        v = read("prediction").astype(np.float64).reshape(-1) + (rec["step"] * codes + table[read("labels").astype(np.int64).reshape(-1)])
        assert np.array_equal(v, read("expected_v").astype(np.float64).reshape(-1))


def test_exporting_again_from_the_records_gives_byte_identical_bundles_and_matrix(baked, tmp_path) -> None:
    from pipeline.stages import evaluate

    rig, _, derived, _, resolver, _ = baked
    again = tmp_path / "again"
    only = dataclasses.replace(rig.case, methods=[m for m in rig.case.methods if m in ROWS])
    export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, evaluate.load(only, rig.tree, bounds=list(TAGS)), again,
               seed=1, models={"tokenizer": "baseline"}, resolver=resolver)
    # the load reads the records the first run wrote; the rows the first run did not measure are absent from both
    for tag in TAGS:
        for name in ("bundle.bin", "bundle.json", "recovery.json"):
            assert (derived / rig.case.id / tag / name).read_bytes() == (again / rig.case.id / tag / name).read_bytes(), (tag, name)
    assert (derived / "matrix.json").read_bytes() == (again / "matrix.json").read_bytes()


def test_the_cases_of_a_matrix_another_engine_wrote_are_not_carried_under_the_new_label(baked, tmp_path) -> None:
    rig, *_ = baked
    ev = rig.run(["lorenzo", "certified"], tags=("e1e-3",))
    lines: list[str] = []

    def export_over(**versions) -> set[str]:
        doc = export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={}, log=lines.append)["matrix"]
        doc["cases"].append({**doc["cases"][0], "case_id": "zz-other"})
        doc["cells"] += [{**c, "case_id": "zz-other"} for c in doc["cells"]]
        formats.write_json(tmp_path / "matrix.json", {**doc, **versions})
        again = export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={}, log=lines.append)["matrix"]
        assert {c["case_id"] for c in again["cells"]} == {c["case_id"] for c in again["cases"]}
        return {c["case_id"] for c in again["cases"]}

    assert export_over() == {rig.case.id, "zz-other"} and not any("the prior one is not kept" in line for line in lines)
    (tmp_path / "matrix.json").unlink()
    assert export_over(teselado_version="0.0.1") == {rig.case.id} and "teselado 0.0.1" in lines[-2]
    assert export_over(engine_version="0.00.001") == {rig.case.id}


def test_a_bake_of_some_of_the_bounds_writes_the_matrix_and_skips_the_bundles(baked, tmp_path) -> None:
    rig, *_ = baked
    ev = rig.run(["lorenzo", "certified"], tags=("e1e-3",))
    lines: list[str] = []
    docs = export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={}, log=lines.append)
    assert lines.count("bundles skipped: they need every bound of the case") == 1
    assert (tmp_path / "matrix.json").is_file() and not (tmp_path / rig.case.id).exists()
    assert docs["manifest"] is None and contract.validate(formats.read_json(tmp_path / "matrix.json"), "method-matrix") == []


def test_a_row_the_resolver_cannot_build_has_no_error_array_and_the_bundle_says_so(baked, tmp_path) -> None:
    rig, ev, _, _, resolver, _ = baked
    broken = export.Resolver(rig.case, rig.toy.source, rig.toy.split, rig.tree, selection=rig.doc, manifests_dir=rig.manifests / "absent",
                             models_root=rig.models, splits_dir=rig.splits, seed=1)
    lines: list[str] = []
    export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={}, resolver=broken, log=lines.append)
    bundle = formats.read_json(tmp_path / rig.case.id / "e1e-3" / "bundle.json")
    assert bundle["description"]["codec_id"] == "certified" and bundle["prefixes"] == []
    errors = {m["method_id"]: m["error_array"] for m in bundle["methods"]}
    assert errors["lorenzo"] == "error.lorenzo" and errors["tessellation"] is None and errors["vqvae"] is None


def test_the_bundle_of_a_bound_stays_under_the_size_budget_of_a_bundle(baked) -> None:
    rig, _, derived, *_ = baked
    for tag in TAGS:
        size = (derived / rig.case.id / tag / "bundle.bin").stat().st_size
        assert size < export.BUNDLE_BYTES_LIMIT
    _ = bounds_mod, methods  # imported for the size tests of the next module


# ---- the size budget ----------------------------------------------------------------------------------------------------------

def _load_check_artifacts():
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_artifacts_budget", Path(__file__).resolve().parents[2] / "scripts" / "check_artifacts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_budget_figures_of_the_export_and_of_the_check_are_the_same_and_the_findings() -> None:
    check = _load_check_artifacts()
    assert check.BUNDLE_BYTES_LIMIT == export.BUNDLE_BYTES_LIMIT == 25_000_000
    assert check.TOTAL_BYTES_LIMIT == export.DERIVED_BYTES_LIMIT == 120_000_000


def test_a_tree_over_the_budget_is_refused_with_its_figures_and_a_tree_within_it_passes(tmp_path) -> None:
    check = _load_check_artifacts()
    big = tmp_path / "airfrans" / "e1e-3"
    big.mkdir(parents=True)
    (big / "bundle.json").write_text("{}", encoding="utf-8")
    (big / "bundle.bin").write_bytes(b"\0" * 1_000)
    assert check.size_violations(tmp_path) == []
    (big / "bundle.bin").write_bytes(b"\0" * (check.BUNDLE_BYTES_LIMIT + 1))
    found = check.size_violations(tmp_path)
    assert len(found) == 1 and "airfrans/e1e-3" in found[0] and "25000000" in found[0]
    (big / "bundle.bin").write_bytes(b"\0" * 1_000)
    (tmp_path / "filler.bin").write_bytes(b"\0" * (check.TOTAL_BYTES_LIMIT + 1))
    found = check.size_violations(tmp_path)
    assert len(found) == 1 and "120000000" in found[0] and "one file per case" in found[0]


def test_the_committed_tree_is_within_the_budget() -> None:
    check = _load_check_artifacts()
    assert check.size_violations(Path(__file__).resolve().parents[2] / "data" / "derived") == []


def test_the_export_refuses_a_bundle_over_the_budget(baked, monkeypatch, tmp_path) -> None:
    rig, ev, _, _, resolver, _ = baked
    monkeypatch.setattr(export, "BUNDLE_BYTES_LIMIT", 1_000)
    with pytest.raises(Exception, match="over the 1000 budget"):
        export.run(rig.case, rig.toy.source, rig.toy.split, rig.tree, rig.stats, ev, tmp_path, seed=1, models={}, resolver=resolver)


# ---- the browser decoder platform (last: it rewrites the result records of the module's rig) -------------------------------------------------

def test_the_browser_runner_defines_no_projection_of_its_own() -> None:
    text = (ROOT / "frontend" / "scripts" / "browser-decoder.mjs").read_text(encoding="utf-8")
    assert "src', 'engine', 'recovery.ts'" in text and "projectK1" in text and "checkRecovery" in text
    assert "src', 'engine', 'offsets.ts'" in text and "decodeOffsets" in text
    for own in ("function projectK1", "function solveRegion", "function checkRecovery", "function decodeOffsets", "bisect"):
        assert own not in text, own


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed: the browser decoder platform cannot run")
def test_the_browser_decode_matches_the_engine_within_delta_and_fills_the_records(baked, tmp_path) -> None:
    from pipeline import pipeline as pl

    rig, ev, *_ = baked
    rep = pl.run_platforms(rig.case, rig.toy.source, rig.toy.split, rig.tree, tmp_path, seed=1, selection=rig.doc,
                           manifests_dir=rig.manifests, models_root=rig.models, splits_dir=rig.splits, log=lambda m: None)
    assert rep["failures"] == [] and rep["fields"] > 0
    assert rep["max_diff_expected"] <= 1e-6
    for mid in ("certified", "tesela"):
        for tag in TAGS:
            rows = formats.read_jsonl(rig.tree.results_path(rig.case.id, mid, tag))
            assert rows
            for r in rows:
                assert contract.validate(r, "result-record") == []
                assert r["decoders"]["browser"] is not None and r["decoders"]["browser"] <= 1.0 + 1e-6, (mid, tag)
                assert r["decoders_integral"]["browser"] is not None and r["decoders_integral"]["browser"] <= 1.0 + 1e-6
                assert abs(r["decoders"]["browser"] - r["decoders"]["cpu"]) <= 1e-3
    assert not (tmp_path / "tesela" / "platforms" / rig.case.id).exists(), "the recovery inputs are removed after the run"


def test_a_field_the_runner_cannot_decode_is_a_failure_named_never_a_skip(tmp_path) -> None:
    from pipeline import pipeline as pl

    if shutil.which("node") is None:
        pytest.skip("node is not installed: the browser decoder platform cannot run")
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "f1.json").write_text(json.dumps({"binary": {"path": "missing.bin", "bytes": 1}, "arrays": []}), encoding="utf-8")
    out = pl.run_runner(tmp_path)
    assert out["results"] == [] and [f["key"] for f in out["failures"]] == ["bad/f1"]


def test_the_runner_refuses_what_the_web_cannot_decode_and_a_damaged_binary(tmp_path) -> None:
    """Three inputs that would otherwise be measured without an error: a binary of the right size with one bit changed, targets of
    several functionals per region (the web's projection solves one) and a field that decodes to a value that is not a number."""
    from pipeline import pipeline as pl

    if shutil.which("node") is None:
        pytest.skip("node is not installed: the browser decoder platform cannot run")
    u = np.arange(4, dtype=float)

    def errors(targets=((6.0,),), v0=u, damage=False) -> list[str]:
        binary = export.Binary([])
        for name, a in {"labels": np.zeros(4, np.uint16), "truth": u, "weights": np.ones(4), "box": np.ones(4), "v0": v0,
                        "targets": np.array(targets), "expected_v": u}.items():
            binary.add(name, a)
        meta = binary.write(tmp_path / "f.bin")
        if damage:
            raw = bytearray((tmp_path / "f.bin").read_bytes())
            raw[-1] ^= 1
            (tmp_path / "f.bin").write_bytes(raw)
        doc = {"mechanism": "projection", "n_regions": 1, "tolerance": 0.0, "bound": {"eps": 1.0, "tau": 1.0},
               "binary": {"path": "f.bin", **meta}, "arrays": binary.entries}
        (tmp_path / "f.json").write_text(json.dumps(doc), encoding="utf-8")
        out = pl.run_runner(tmp_path)
        assert len(out["results"]) + len(out["failures"]) == 1
        return [f["error"] for f in out["failures"]]

    assert errors() == []
    assert "SHA-256" in errors(damage=True)[0]
    assert "one functional per region" in errors(targets=((6.0, 0.0, 0.0),))[0]
    assert "not finite" in errors(v0=np.array([0.0, np.nan, 2.0, 3.0]))[0]
