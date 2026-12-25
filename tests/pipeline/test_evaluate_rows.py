"""The rows of the method ladder measured by the evaluate stage on a regular-grid case with tiny CPU models: the established
codecs, the fitted and validated rows, the rows over released models, the ablations, the stream breakdown, the units gate, the
CUDA decoder platform, the not-measured cells and the independence of the records from the number of workers.

The rig trains a few models for a handful of steps on the CPU: they decode and hold the bound, they do not compress well."""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
from teselado.description import Description
from toycases import Toy, grid_case, volume_case

from pipeline import methods, selection
from pipeline import pipeline as pl
from pipeline.cases.base import Case, declared, make_expect
from pipeline.io import contract, formats
from pipeline.stages import evaluate, export, infer, preprocess, train

ROOT = Path(__file__).resolve().parents[2]
TRAINED = ("set-field-p8", "set-field-p16", "tessellation", "vqvae")
TINY = {"steps": 4, "batch": 2, "warmup": 1, "eval_every": 2}
TAG = "e1e-3"
NOT_TRAINED = ("fsq", "rfsq", "ae-predictor", "set-field-p32")


@dataclass
class Rig:
    toy: Toy
    case: Case
    stats: dict
    models: Path
    manifests: Path
    splits: Path
    sha: str
    doc: dict

    @property
    def tree(self):
        return self.toy.tree

    def run(self, method_ids=None, *, tags=(TAG,), **over):
        kw = {"selection": self.doc, "manifests_dir": self.manifests, "models_root": self.models, "splits_dir": self.splits, **over}
        return evaluate.run(self.case, self.toy.source, self.toy.split, self.tree, self.stats, seed=1, bounds=list(tags),
                            method_ids=method_ids, **kw)


def make_rig(base: Path, *, max_fields: int = 3) -> Rig:
    toy = grid_case(base)
    models, manifests, splits = base / "models-root", base / "manifests", base / "splits"
    for d in (models, splits):
        d.mkdir()
    (splits / f"{toy.case.id}.json").write_text(json.dumps(toy.split, sort_keys=True), encoding="utf-8")
    sha = hashlib.sha256(json.dumps(toy.split, sort_keys=True).encode()).hexdigest()
    cfg = train.load_config()
    for key, entry in cfg["keys"].items():
        entry.update(TINY)
        if key == "vqvae":  # the codebook's k-means start needs at least codebook_size latent vectors per batch
            entry["batch"] = 40
    train.train_case(toy.case, toy.source, toy.split, sha, toy.tree, models, manifests, cfg, keys=list(TRAINED), log=lambda m: None,
                     rules=train.Rules(stuck_drop=-10.0))  # four steps do not leave the initial output
    stats = preprocess.ensure_statistics(toy.case, toy.source, toy.split, toy.tree)
    preprocess.ensure_records(toy.case, toy.source, toy.split, toy.tree)
    rows = declared("grid", criterion=True)
    case = dataclasses.replace(toy.case, methods=rows, expect=make_expect(rows))
    doc = selection.new_document(1, max_fields)
    selection.run_select(case, toy.source, toy.split, toy.tree, stats, doc, models_root=str(models), manifests_dir=str(manifests),
                         splits_dir=str(splits), bounds=[TAG])
    return Rig(toy, case, stats, models, manifests, splits, sha, doc)


@pytest.fixture(scope="module")
def rig(tmp_path_factory) -> Rig:
    return make_rig(tmp_path_factory.mktemp("rows"))


@pytest.fixture(scope="module")
def ev(rig) -> evaluate.Evaluation:
    return rig.run()


def desc_of(rig: Rig, mid: str, sample_id: str | None = None, tag: str = TAG) -> Description:
    folder = rig.tree.descriptions_dir(rig.case.id, mid, tag)
    path = folder / f"{sample_id}.tsd" if sample_id else sorted(folder.glob("*.tsd"))[0]
    return Description.from_bytes(path.read_bytes())


def strip(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k not in ("encode_ms", "decode_ms")} for r in rows]


# ---- every row, measured -----------------------------------------------------------------------------------------------------

def test_every_row_of_the_case_has_a_result_a_marker_or_a_reason(rig, ev) -> None:
    keys = {(m, TAG) for m in rig.case.methods if methods.get(m).only_bounds is None or TAG in methods.get(m).only_bounds}
    assert set(ev.results) == keys
    measured = {k[0] for k, rows in ev.results.items() if rows}
    assert {m for m, _ in ev.not_measured} == set(NOT_TRAINED)
    assert measured | {m for m, _ in ev.not_measured} == set(rig.case.methods)
    assert not ev.failures and not ev.not_applicable
    assert {"zstd", "lorenzo", "sz3", "zfp", "sperr", "patch-pca", "shape-gain-vq", "legendre", "vqvae", "set-field", "certified",
            "certified-sz3", "certified-set-field", "tessellation", "tesela", "tessellation-fixed-tree", "tessellation-fixed-levels",
            "tessellation-no-bounds", "tessellation-no-guard", "set-field-p8", "set-field-p16", "certified-beta-fixed",
            "certified-anchor-none", "certified-anchor-means", "certified-offsets-none", "certified-projection", "running-budget",
            "restore", "certified-smallest-error", "lorenzo-offsets", "lorenzo-classes", "certified-classes", "certified-sperr",
            "set-field-classes", "tessellation-plain-residual", "tessellation-no-symbols"} <= measured


def test_every_record_is_valid_and_holds_what_its_row_guarantees(rig, ev) -> None:
    for (mid, tag), rows in ev.results.items():
        m = methods.get(mid)
        assert len(rows) == (4 if (mid, tag) not in ev.not_measured else 0), mid
        for r in rows:
            assert contract.validate(r, "result-record") == [], mid
            assert r["method_id"] == mid and r["bound"] == tag and r["bpv"] == pytest.approx(r["payload_bits"] / r["n_values"])
            if m.bound_guaranteed:
                assert r["max_err_over_eps"] <= 1.0 + 1e-12, mid
            if m.integral_guaranteed:
                assert r["integral_err_over_tau"] <= 1.0, mid
            assert r["units"] == {"non_finite": False, "out_of_range": False, "constant": False}, mid
            assert r["decoders"] == {"cpu": pytest.approx(r["max_err_over_eps"]), "cuda": None, "browser": None}
            assert r["decoders_integral"] == {"cpu": pytest.approx(r["integral_err_over_tau"]), "cuda": None, "browser": None}


def test_the_lossless_row_decodes_bit_exactly(ev) -> None:
    assert all(r["max_err_over_eps"] == 0.0 and r["rel_l2"] == 0.0 for r in ev.results[("zstd", TAG)])


def test_the_stream_bits_are_the_description_s_streams(rig, ev) -> None:
    for mid in ("zstd", "lorenzo", "legendre", "tessellation", "tesela"):
        for r in ev.results[(mid, TAG)]:
            parsed = desc_of(rig, mid, r["sample_id"])
            assert r["stream_bits"] == {e["name"]: 8 * e["bytes"] for e in parsed.header["streams"]}, mid
            assert sum(r["stream_bits"].values()) == r["payload_bits"], mid
    assert {"tree", "levels", "means", "gains", "bounds"} <= set(ev.results[("tessellation", TAG)][0]["stream_bits"])
    assert any(k.startswith("refine") for k in ev.results[("certified-projection", TAG)][0]["stream_bits"])
    assert not any(k.startswith("refine") for k in ev.results[("certified", TAG)][0]["stream_bits"])


# ---- fitted rows and the values the selection chose ------------------------------------------------------------------------------

def test_the_selected_values_reach_the_codecs(rig, ev) -> None:
    rows = {name: by_bound[TAG] for name, by_bound in rig.doc["cases"][rig.case.id]["rows"].items()}
    assert desc_of(rig, "legendre").header["codec"]["params"]["patch"] == rows["legendre"]["chosen"]["patch"]
    pca = desc_of(rig, "patch-pca").header["codec"]["params"]
    assert pca["patch"] == rows["patch-pca"]["chosen"]["patch"]
    svq = desc_of(rig, "shape-gain-vq").header["codec"]["params"]
    assert {k: svq[k] for k in rows["shape-gain-vq"]["chosen"]} == rows["shape-gain-vq"]["chosen"]
    key = rows["set-field"]["chosen"]["key"]
    sf = ev.results[("set-field", TAG)][0]["model"]
    assert sf["key"] == key and ev.results[("certified-set-field", TAG)][0]["model"]["key"] == key
    assert desc_of(rig, "set-field").header["codec"]["params"]["patch"] == int(key.split("-p")[1])


def test_a_fitted_row_records_the_state_it_was_fitted_to(rig, ev) -> None:
    for mid in ("patch-pca", "shape-gain-vq"):
        r = ev.results[(mid, TAG)][0]
        want = desc_of(rig, mid).header["codec"]["params"]["state_sha256"]
        assert r["model"]["weights_sha256"] == want and r["model"]["bytes"] > 0 and r["model"]["key"].startswith(mid)
        assert len({json.dumps(x["model"], sort_keys=True) for x in ev.results[(mid, TAG)]}) == 1
    assert ev.results[("legendre", TAG)][0]["model"] is None and ev.results[("zstd", TAG)][0]["model"] is None


def test_a_released_row_records_the_weights_behind_it(rig, ev) -> None:
    for mid, key in (("vqvae", "vqvae"), ("tessellation", "tessellation"), ("tesela", "tessellation"), ("set-field-p16", "set-field-p16")):
        doc = json.loads(train.manifest_path(rig.manifests, rig.case.id, key).read_text(encoding="utf-8"))
        assert ev.results[(mid, TAG)][0]["model"] == {"key": key, "weights_sha256": doc["weights"]["sha256"],
                                                       "bytes": doc["weights"]["bytes"]}, mid


# ---- rows over released models and the ablations --------------------------------------------------------------------------------------

def test_the_certified_rows_over_the_released_models_decode_from_the_bytes_in_the_container(rig, ev) -> None:
    for mid, base in (("certified-set-field", "set-field"), ("tesela", "tessellation"), ("certified-sz3", "sz3")):
        parsed = desc_of(rig, mid)
        params = parsed.header["codec"]["params"]
        assert parsed.header["codec"]["id"] == ("tesela" if mid == "tesela" else "certified") and params["base"] == base, mid
        assert (params["regions"], params["block"], params["functionals"]) == ("blocks", 16, 1)
        assert all(r["integral_err_over_tau"] <= 1.0 and r["max_err_over_eps"] <= 1.0 for r in ev.results[(mid, TAG)])
    base_state = desc_of(rig, "tesela").header["codec"]["params"]["base_params"]["state_sha256"]
    model = ev.results[("tesela", TAG)][0]["model"]
    assert len(base_state) == 64 and model["key"] == "tessellation" and len(model["weights_sha256"]) == 64


def test_the_tessellation_ablations_run_the_same_model_with_one_switch_changed(rig, ev) -> None:
    rows = {name: by_bound[TAG] for name, by_bound in rig.doc["cases"][rig.case.id]["rows"].items()}
    fixed = desc_of(rig, "tessellation-fixed-tree").header["codec"]["params"]
    assert fixed["adapt_tree"] is False and fixed["fixed_patch"] == rows["tessellation-fixed-tree"]["chosen"]["patch"]
    assert fixed["adapt_levels"] is True
    lv = desc_of(rig, "tessellation-fixed-levels").header["codec"]["params"]
    assert lv["adapt_levels"] is False and lv["fixed_levels"] == rows["tessellation-fixed-levels"]["chosen"]["levels"]
    guard = ev.results[("tessellation-fixed-levels", TAG)][0]["guard"]
    assert lv["adapt_tree"] is (guard["kept"] == "pruned")  # the tree guard may keep a fixed tree
    base_sha = ev.results[("tessellation", TAG)][0]["model"]
    for mid in ("tessellation-fixed-tree", "tessellation-fixed-levels", "tessellation-no-bounds", "tessellation-no-guard",
                "tessellation-plain-residual", "tessellation-no-symbols"):
        assert ev.results[(mid, TAG)][0]["model"] == base_sha
    assert "residual_coding" not in desc_of(rig, "tessellation-plain-residual").header["codec"]["params"]
    bare = desc_of(rig, "tessellation-no-symbols").header["codec"]["params"]
    assert bare["residual_coding"] == "adaptive" and bare["adapt_levels"] is False and bare["fixed_levels"] == 0
    assert ev.results[("set-field-classes", TAG)][0]["model"] == ev.results[("set-field", TAG)][0]["model"]
    off = desc_of(rig, "tessellation-no-guard").header["codec"]["params"]
    assert off["adapt_tree"] is True and off["adapt_levels"] is True and off.get("tree_guard", False) is False


def test_no_bounds_counts_the_rate_without_the_prefix_bound_stream_and_keeps_the_errors(rig, ev) -> None:
    full = {r["sample_id"]: r for r in ev.results[("tessellation", TAG)]}
    for r in ev.results[("tessellation-no-bounds", TAG)]:
        t = full[r["sample_id"]]
        assert "bounds" in t["stream_bits"] and "bounds" not in r["stream_bits"]
        assert r["payload_bits"] == t["payload_bits"] - t["stream_bits"]["bounds"] < t["payload_bits"]
        assert r["bpv"] == pytest.approx(r["payload_bits"] / r["n_values"])
        for k in ("max_err_over_eps", "rel_l2", "psnr", "integral_err_over_tau", "description_sha256", "decoders", "units"):
            assert r[k] == t[k], k
        assert sum(r["stream_bits"].values()) == r["payload_bits"]
        assert contract.validate(r, "result-record") == []
    assert not rig.tree.descriptions_dir(rig.case.id, "tessellation-no-bounds", TAG).exists()  # no second encode, no second file


def test_the_rows_that_ask_for_the_adaptive_residual_say_how_it_was_coded(rig, ev) -> None:
    asked = ("lorenzo-classes", "certified-classes", "tessellation", "tesela", "set-field-classes", "tessellation-no-symbols")
    for mid in asked:
        for r in ev.results[(mid, TAG)]:
            block = r["residual_classes"]
            stream = "base.residual" if "base.residual" in r["stream_bits"] else "residual"
            assert block["map_bits"] + block["symbol_bits"] == r["stream_bits"][stream], mid
            assert block["n_classes"] >= 1
    for mid in ("lorenzo", "certified", "certified-sperr", "set-field", "tessellation-plain-residual", "sz3"):
        assert all("residual_classes" not in r for r in ev.results[(mid, TAG)]), mid


def test_every_record_carries_the_two_measures(rig, ev) -> None:
    for (mid, tag), rows in ev.results.items():
        for r in rows:
            assert r["rel_l2_weighted"] == pytest.approx(r["rel_l2"], abs=1e-12), mid  # equal cells on this grid
            assert 0.0 <= r["spectrum_kept"] <= 1.0, mid
    assert all(r["spectrum_kept"] == 1.0 for r in ev.results[("zstd", TAG)])


def test_the_certified_ablations_hold_the_bound_and_the_integrals_and_record_their_fixed_parameter(rig, ev) -> None:
    for mid, name, value in (("certified-beta-fixed", "beta", 0.05), ("certified-anchor-none", "anchor", "none"),
                             ("certified-anchor-means", "anchor", "means"), ("certified-offsets-none", "offsets", 1)):
        assert desc_of(rig, mid).header["codec"]["params"][name] == value, mid
        for r in ev.results[(mid, TAG)]:
            assert r["max_err_over_eps"] <= 1.0 and r["integral_err_over_tau"] <= 1.0, mid
    chosen = desc_of(rig, "certified-projection").header["codec"]["params"]
    assert chosen["beta"] != "auto" and chosen["anchor"] in ("none", "means")  # the automatic choice is resolved in the description


def test_the_record_says_which_tree_the_guard_kept(rig, ev) -> None:
    for r in ev.results[("tessellation", TAG)]:
        guard = r["guard"]
        cands = guard["candidates"]
        assert guard["kept"] in ("pruned", "fixed") and cands[0]["tree"] == "pruned" and len(cands) > 1
        # under the adaptive residual coding every tree is coded twice (node costs priced on codes and on differences)
        same = [c for c in cands if c["tree"] == guard["kept"] and c["patch"] == guard["patch"]]
        assert {c["priced_on"] for c in same} == {"codes", "differences"}
        kept = min(same, key=lambda c: c["payload_bits"])
        assert r["payload_bits"] == kept["payload_bits"] == min(c["payload_bits"] for c in cands)
        parsed = desc_of(rig, "tessellation", r["sample_id"])
        assert parsed.header["codec"]["params"]["adapt_tree"] is (guard["kept"] == "pruned")
    for r in ev.results[("tesela", TAG)]:
        base = desc_of(rig, "tesela", r["sample_id"]).header["codec"]["params"]["base_params"]
        fixed = base.get("adapt_tree", True) is False
        assert r["guard"] == {"kept": "fixed" if fixed else "pruned", "patch": base["fixed_patch"] if fixed else None,
                              "candidates": None}
    for mid in ("lorenzo", "certified", "set-field", "tessellation-no-guard", "tessellation-fixed-tree"):
        assert all(r["guard"] is None for r in ev.results[(mid, TAG)]), mid


def test_the_bytes_are_the_same_with_or_without_the_record(rig, ev) -> None:
    """The stage encodes a guarded tessellation with ``encode_with_record``, which writes what ``encode`` writes."""
    codec, reason = infer.load_released(rig.case.id, "tessellation", rig.manifests, rig.models, splits_dir=rig.splits)
    assert reason is None
    for r in ev.results[("tessellation", TAG)]:
        field = preprocess.load_record(rig.tree, rig.case.id, r["sample_id"]).values
        domain = rig.case.domain(rig.toy.raw_file)
        kw = {"value_range": (float(rig.stats["min"]), float(rig.stats["max"]))}
        blob = codec.encode(field, domain, r["eps"], **kw).to_bytes()
        assert hashlib.sha256(blob).hexdigest() == r["description_sha256"]


def test_the_ablation_rows_are_measured_at_the_default_bound_only(rig) -> None:
    out = rig.run(["certified-beta-fixed", "tessellation-no-bounds", "set-field-p8", "zstd"], tags=("e1e-2", TAG, "e1e-4"))
    assert {k for k in out.results if k[0] != "zstd"} == {("certified-beta-fixed", TAG), ("tessellation-no-bounds", TAG),
                                                           ("set-field-p8", TAG)}
    assert {k[1] for k in out.results if k[0] == "zstd"} == {"e1e-2", TAG, "e1e-4"}


# ---- a model or its values missing --------------------------------------------------------------------------------------------------

def test_a_missing_checkpoint_is_a_not_measured_cell_with_the_loaders_reason_and_the_other_rows_still_run(rig, ev, tmp_path) -> None:
    out = rig.run(["zstd", "vqvae", "set-field", "certified-set-field", "tessellation", "tesela", "tessellation-no-bounds",
                   "tessellation-fixed-levels", "legendre"], manifests_dir=tmp_path / "no-manifests")
    assert {m for m, _ in out.not_measured} == {"vqvae", "set-field", "certified-set-field", "tessellation", "tesela",
                                                 "tessellation-no-bounds", "tessellation-fixed-levels"}
    assert out.results[("zstd", TAG)] and out.results[("legendre", TAG)] and not out.failures
    for key in out.not_measured:
        assert out.results[key] == []
    r = out.not_measured[("vqvae", TAG)]
    assert "vqvae.json is absent" in r["en"] and "no released vqvae model exists" in r["en"] and r["es"].startswith("El manifiesto")
    assert "tessellation, is not measured" in out.not_measured[("tessellation-no-bounds", TAG)]["en"]
    assert rig.tree.results_path(rig.case.id, "vqvae", TAG).with_suffix(".not-measured.json").is_file()
    assert not rig.tree.results_path(rig.case.id, "vqvae", TAG).is_file()
    back = evaluate.load(dataclasses.replace(rig.case, methods=("zstd", "vqvae", "legendre")), rig.tree, bounds=[TAG])
    assert back.not_measured[("vqvae", TAG)] == r and back.results[("zstd", TAG)]
    cells, _ = export.case_cells(dataclasses.replace(rig.case, methods=("zstd", "vqvae")), out, 4)
    cell = next(c for c in cells if c["method_id"] == "vqvae" and c["bound"] == TAG)
    assert cell["status"] == "not-measured" and cell["reason"] == r and cell["n"] == 0 and cell["model"] is None


def test_a_stale_checkpoint_is_not_measured_and_no_other_model_fills_it(rig, tmp_path) -> None:
    stale = tmp_path / "stale"
    for src in rig.manifests.rglob("*.json"):
        dst = stale / src.relative_to(rig.manifests)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    path = stale / rig.case.id / "tessellation.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["training"]["split_sha256"] = "0" * 64
    path.write_text(json.dumps(doc), encoding="utf-8")
    out = rig.run(["tessellation", "tesela", "set-field-p8"], manifests_dir=stale)
    assert ("tessellation", TAG) in out.not_measured and ("tesela", TAG) in out.not_measured and ("set-field-p8", TAG) not in out.not_measured
    assert "trained on another split" in out.not_measured[("tessellation", TAG)]["en"]
    assert "otra partición" in out.not_measured[("tessellation", TAG)]["es"]
    assert out.results[("tessellation", TAG)] == [] and out.results[("tesela", TAG)] == []


def test_a_row_without_validated_parameters_is_not_measured(rig) -> None:
    out = rig.run(["patch-pca", "shape-gain-vq", "legendre", "set-field", "zstd"], selection=None)
    assert {m for m, _ in out.not_measured} == {"patch-pca", "shape-gain-vq", "legendre", "set-field"}
    assert all(r["en"] == "no validated parameters; run `select`" and r["es"] for r in out.not_measured.values())
    assert out.results[("zstd", TAG)]
    entry = rig.doc["cases"][rig.case.id]
    partial = {"cases": {rig.case.id: {"split_sha256": entry["split_sha256"], "rows": {"legendre": entry["rows"]["legendre"]}}}}
    out = rig.run(["patch-pca", "legendre"], selection=partial)
    assert [m for m, _ in out.not_measured] == ["patch-pca"] and out.results[("legendre", TAG)]


TUNED = ("patch-pca", "shape-gain-vq", "legendre", "set-field", "tessellation-fixed-tree", "tessellation-fixed-levels")


def test_records_of_a_row_that_ran_with_other_values_than_the_selection_holds_are_refused(rig) -> None:
    out = rig.run(list(TUNED))
    assert not out.not_measured and not out.failures
    case = dataclasses.replace(rig.case, methods=TUNED)
    back = evaluate.load(case, rig.tree, bounds=[TAG], selection=rig.doc)
    assert all(back.results[(m, TAG)] for m in TUNED)
    for mid in TUNED:
        doc = copy.deepcopy(rig.doc)
        entry = doc["cases"][case.id]["rows"][mid][TAG]
        entry["chosen"] = {k: "another" if k == "key" else v + 1 for k, v in entry["chosen"].items()}
        with pytest.raises(evaluate.EvaluationError, match=f"{mid} {TAG}: the row ran with"):
            evaluate.load(dataclasses.replace(case, methods=(mid,)), rig.tree, bounds=[TAG], selection=doc)
    with pytest.raises(evaluate.EvaluationError, match="the selection holds None"):
        evaluate.load(case, rig.tree, bounds=[TAG], selection={"cases": {}})


def test_records_of_another_engine_and_a_description_that_is_not_the_measured_one_are_refused(rig) -> None:
    rig.run(["legendre"])
    case = dataclasses.replace(rig.case, methods=("legendre",))
    path = rig.tree.results_path(case.id, "legendre", TAG)
    kept = path.read_bytes()
    rows = formats.read_jsonl(path)
    rows[-1]["engine_version"] = "0.0.1"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(evaluate.EvaluationError, match="are of teselado 0.0.1 and the installed one is"):
        evaluate.load(case, rig.tree, bounds=[TAG])
    path.write_bytes(kept)
    stored = rig.tree.descriptions_dir(case.id, "legendre", TAG) / f"{rows[0]['sample_id']}.tsd"
    blob = stored.read_bytes()
    stored.unlink()
    with pytest.raises(evaluate.EvaluationError, match="is not the description the record measured"):
        evaluate.load(case, rig.tree, bounds=[TAG], selection=rig.doc)
    stored.write_bytes(blob)
    assert evaluate.load(case, rig.tree, bounds=[TAG], selection=rig.doc).results[("legendre", TAG)]


def test_the_manifests_dir_names_where_the_checkpoints_are_read(rig, tmp_path) -> None:
    assert rig.run(["tessellation"]).results[("tessellation", TAG)]
    assert not rig.run(["tessellation"], manifests_dir=tmp_path).results[("tessellation", TAG)]


def test_the_command_line_passes_workers_manifests_dir_and_selection_to_select_and_the_bake(monkeypatch, tmp_path) -> None:
    seen: dict = {}

    def select(case, output, selection_path, manifests_dir, workers, seed, bounds):
        seen["select"] = (case, output, selection_path, manifests_dir, workers, seed, bounds)
        return 0

    def bake(case_id, seed=42, **kw):
        seen["bake"] = (case_id, kw)
        return {}

    monkeypatch.setattr(pl, "_cmd_select", select)
    monkeypatch.setattr(pl, "precompute", bake)
    monkeypatch.setattr(pl, "write_readiness", lambda paths: {})
    assert pl.main(["select", "trl2d", "--output", str(tmp_path / "o"), "--workers", "8", "--manifests-dir", str(tmp_path / "m")]) == 0
    assert seen["select"] == ("trl2d", tmp_path / "o", None, tmp_path / "m", 8, 42, None)
    assert pl.main(["select", "trl2d", "--bounds", "e1e-2,e1e-4"]) == 0 and seen["select"][-1] == ["e1e-2", "e1e-4"]
    assert pl.main(["trl2d", "--output", str(tmp_path / "o"), "--workers", "4", "--manifests-dir", str(tmp_path / "m"),
                    "--selection", str(tmp_path / "s.json"), "--no-cuda"]) == 0
    case_id, kw = seen["bake"]
    assert case_id == "trl2d" and kw["workers"] == 4 and kw["manifests_dir"] == tmp_path / "m" and kw["selection_path"] == tmp_path / "s.json"
    assert kw["cuda"] is False


# ---- the matrix cells ---------------------------------------------------------------------------------------------------------------------

def test_the_matrix_validates_with_every_kind_of_cell_and_fills_model_bytes(rig, ev, tmp_path) -> None:
    cells, comparisons = export.case_cells(rig.case, ev, 4)
    doc = export.write_matrix(tmp_path, rig.case, cells, comparisons, 4)
    assert contract.validate(doc, "method-matrix") == []
    status = {c["method_id"]: c["status"] for c in doc["cells"] if c["bound"] == TAG}
    assert {m for m, s in status.items() if s == "not-measured"} == set(NOT_TRAINED)
    assert {s for m, s in status.items() if m not in NOT_TRAINED} == {"measured"}
    by = {m["method_id"]: m for m in doc["methods"]}
    for mid in ("vqvae", "tessellation", "set-field-p16", "tesela"):
        cell = next(c for c in doc["cells"] if c["method_id"] == mid and c["bound"] == TAG)
        assert by[mid]["model_bytes"] == cell["model"]["bytes"] > 0
    assert by["patch-pca"]["model_bytes"] > 0 and by["shape-gain-vq"]["model_bytes"] > 0
    assert by["zstd"]["model_bytes"] == 0 and by["certified"]["model_bytes"] == 0
    assert by["fsq"]["model_bytes"] is None and by["rfsq"]["model_bytes"] is None
    for c in doc["cells"]:
        if c["status"] == "measured":
            assert c["units_violations"] == {"out_of_range": 0, "constant": 0} and c["decoders"]["browser"] is None
            assert c["decoders"]["cpu"] == c["max_err_over_eps"] and c["decoders"]["cuda"] is None
        else:
            assert c["reason"]["en"] and c["reason"]["es"] and c["model"] is None and c["decoders"] == {"cpu": None, "cuda": None, "browser": None}
    assert contract.validate({**doc, "cells": [dict(doc["cells"][0], status="bogus")]}, "method-matrix")


def test_the_shipped_matrix_is_refused_when_a_cell_counts_a_units_violation(tmp_path) -> None:
    derived = tmp_path / "data" / "derived"
    (derived / "manifests").mkdir(parents=True)
    (derived / "manifests" / "index.json").write_text(json.dumps({"files": [], "cases": []}), encoding="utf-8")

    def run(matrix: dict) -> subprocess.CompletedProcess:
        (derived / "matrix.json").write_text(json.dumps(matrix), encoding="utf-8")
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_artifacts.py"), str(tmp_path)], capture_output=True, text=True)

    clean = {"cells": [{"case_id": "c", "method_id": "m", "bound": TAG, "units_violations": {"out_of_range": 0, "constant": 0}}]}
    assert run(clean).returncode == 0
    bad = {"cells": [{"case_id": "c", "method_id": "m", "bound": TAG, "units_violations": {"out_of_range": 1, "constant": 0}}]}
    out = run(bad)
    assert out.returncode == 1 and "units gate: c m e1e-3 counts 1 out_of_range" in out.stdout
    assert run({"cells": [{"case_id": "c", "method_id": "m", "bound": TAG, "units_violations": {"out_of_range": 0, "constant": 2}}]}).returncode == 1


# ---- the units gate ----------------------------------------------------------------------------------------------------------------------------

class Planted:
    """A decoder planted over the lorenzo row: ``mode`` shifts every value by ``shift`` eps, or returns a constant."""

    id = "lorenzo"

    def __init__(self, inner, mode: str, shift: float = 0.0) -> None:
        self.inner, self.mode, self.shift, self.params = inner, mode, shift, inner.params

    def encode(self, values, domain, eps, **kw):
        return self.inner.encode(values, domain, eps, **kw)

    def decode(self, description, domain, **kw):
        out = self.inner.decode(description, domain)
        if self.mode == "constant":
            return np.full_like(out, out.mean())
        return out + np.float32(self.shift * description.header["bound"]["eps"])


ORIGINAL = {mid: methods.get(mid) for mid in ("lorenzo",)}


def plant(monkeypatch, method_id: str, wrap) -> None:
    real = ORIGINAL[method_id]

    def build(bound):
        codec, kwargs = real.build(bound)
        return wrap(codec), kwargs

    monkeypatch.setitem(methods.METHODS, method_id, real.replace(build=build, bound_guaranteed=False))


def test_the_units_gate_counts_an_out_of_range_and_a_constant_decode_and_does_not_fail_the_bake(rig, monkeypatch) -> None:
    plant(monkeypatch, "lorenzo", lambda c: Planted(c, "shift", 5.0e5))  # 5e5 eps = 500 ranges away
    out = rig.run(["lorenzo"])
    rows = out.results[("lorenzo", TAG)]
    assert len(rows) == 4 and all(r["units"] == {"non_finite": False, "out_of_range": True, "constant": False} for r in rows)
    cells, _ = export.case_cells(dataclasses.replace(rig.case, methods=("lorenzo",)), out, 4)
    cell = next(c for c in cells if c["bound"] == TAG)
    assert cell["status"] == "measured" and cell["units_violations"] == {"out_of_range": 4, "constant": 0}
    plant(monkeypatch, "lorenzo", lambda c: Planted(c, "constant"))
    rows = rig.run(["lorenzo"]).results[("lorenzo", TAG)]
    assert all(r["units"] == {"non_finite": False, "out_of_range": False, "constant": True} for r in rows)
    plant(monkeypatch, "lorenzo", lambda c: Planted(c, "shift", 0.5))  # an inaccurate but honest decode passes
    assert all(not any(r["units"].values()) for r in rig.run(["lorenzo"]).results[("lorenzo", TAG)])


def test_the_units_gate_on_its_own() -> None:
    truth = np.linspace(0.0, 1.0, 16)
    assert evaluate.units_gate(truth, truth) == {"non_finite": False, "out_of_range": False, "constant": False}
    assert evaluate.units_gate(truth, truth + 0.99)["out_of_range"] is False and evaluate.units_gate(truth, truth + 1.01)["out_of_range"]
    assert evaluate.units_gate(truth, truth - 1.01)["out_of_range"]
    assert evaluate.units_gate(truth, np.full(16, 0.3))["constant"] is True
    assert evaluate.units_gate(np.full(16, 2.0), np.full(16, 2.0))["constant"] is False  # a constant field may decode constant
    assert evaluate.units_gate(truth, np.where(truth > 0.5, np.nan, truth)) == {"non_finite": True, "out_of_range": False, "constant": False}


def test_a_non_finite_decode_is_still_a_failure_of_the_bake(rig, monkeypatch) -> None:
    plant(monkeypatch, "lorenzo", lambda c: Planted(c, "shift", float("nan")))
    with pytest.raises(evaluate.EvaluationError, match="non-finite"):
        rig.run(["lorenzo"])


# ---- the CUDA decoder platform ------------------------------------------------------------------------------------------------------------------

GIB = 2 ** 30


def test_the_cuda_decode_is_recorded_for_the_certified_and_learned_rows_and_for_no_other(rig, monkeypatch) -> None:
    calls: list[str] = []

    def free() -> int:
        return 4 * GIB

    def decode(codec, parsed, domain):
        calls.append(parsed.header["codec"]["id"])
        return np.asarray(codec.decode(parsed, domain))

    monkeypatch.setattr(evaluate, "_cuda_free_bytes", free)
    monkeypatch.setattr(evaluate, "_decode_cuda", decode)
    out = rig.run(["certified", "certified-sz3", "certified-set-field", "tesela", "tightened-bound", "zstd", "tessellation",
                   "set-field"], cuda=True)
    for mid in ("certified", "certified-sz3", "certified-set-field", "tesela"):
        for r in out.results[(mid, TAG)]:
            assert r["decoders"]["cuda"] == pytest.approx(r["decoders"]["cpu"]) and r["decoders_integral"]["cuda"] == pytest.approx(
                r["integral_err_over_tau"]), mid
            assert contract.validate(r, "result-record") == []
    for mid in ("tessellation", "set-field"):  # learned rows: the bound is checked, the integral is measured and not held
        for r in out.results[(mid, TAG)]:
            assert r["decoders"]["cuda"] == pytest.approx(r["decoders"]["cpu"]) and r["decoders"]["cuda"] <= 1.0, mid
            assert r["decoders_integral"]["cuda"] == pytest.approx(r["decoders_integral"]["cpu"]), mid
    for mid in ("tightened-bound", "zstd"):
        assert all(r["decoders"]["cuda"] is None and r["decoders_integral"]["cuda"] is None for r in out.results[(mid, TAG)]), mid
    assert len(calls) == 24 and set(calls) == {"certified", "tesela", "tessellation", "set-field"}
    cells, _ = export.case_cells(dataclasses.replace(rig.case, methods=("certified",)), out, 4)
    cell = next(c for c in cells if c["bound"] == TAG)
    assert cell["decoders"]["cuda"] == pytest.approx(cell["decoders"]["cpu"]) and cell["decoders"]["browser"] is None


def test_without_a_device_or_with_too_little_free_memory_the_cuda_value_is_null_not_met(rig, monkeypatch) -> None:
    def never(*a):
        raise AssertionError("decoded on CUDA without room for it")

    monkeypatch.setattr(evaluate, "_decode_cuda", never)
    for free in (None, int(1.4 * GIB), 0):
        monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda free=free: free)
        rows = rig.run(["certified"], cuda=True).results[("certified", TAG)]
        assert rows and all(r["decoders"]["cuda"] is None and r["decoders_integral"]["cuda"] is None for r in rows)
    assert selection.MIN_GPU_BYTES == int(1.5 * GIB)
    monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda: selection.MIN_GPU_BYTES)
    monkeypatch.setattr(evaluate, "_decode_cuda", lambda codec, parsed, domain: np.asarray(codec.decode(parsed, domain)))
    assert rig.run(["certified"], cuda=True).results[("certified", TAG)][0]["decoders"]["cuda"] is not None


def test_a_cuda_decode_outside_the_bound_or_an_integral_outside_tau_fails_the_bake(rig, monkeypatch) -> None:
    monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda: 4 * GIB)

    def shifted(codec, parsed, domain):
        return np.asarray(codec.decode(parsed, domain)) + np.float32(2.0 * parsed.header["bound"]["eps"])

    monkeypatch.setattr(evaluate, "_decode_cuda", shifted)
    with pytest.raises(evaluate.EvaluationError, match=r"toy-darcy certified e1e-3 test-\d+: the CUDA decode leaves the bound"):
        rig.run(["certified"], cuda=True)

    def tilted(codec, parsed, domain):  # inside the pointwise bound, away from the region integrals
        out = np.asarray(codec.decode(parsed, domain)).astype(np.float64)
        eps = parsed.header["bound"]["eps"]
        out[:16, :16] += 0.9 * eps if out[:16, :16].mean() < out.max() else -0.9 * eps
        return out.astype(np.float32)

    monkeypatch.setattr(evaluate, "_decode_cuda", tilted)
    with pytest.raises((evaluate.EvaluationError,)):
        rig.run(["certified"], cuda=True)


def test_a_learned_row_outside_its_bound_on_cuda_stops_the_evaluation(rig, monkeypatch) -> None:
    monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda: 4 * GIB)

    def shifted(codec, parsed, domain):
        return np.asarray(codec.decode(parsed, domain)) + np.float32(2.0 * parsed.header["bound"]["eps"])

    monkeypatch.setattr(evaluate, "_decode_cuda", shifted)
    with pytest.raises(evaluate.EvaluationError, match=r"toy-darcy set-field e1e-3 test-\d+: the CUDA decode leaves the bound"):
        rig.run(["set-field"], cuda=True)


def test_a_cuda_nonfinite_decode_fails_the_bake(rig, monkeypatch) -> None:
    monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda: 4 * GIB)
    monkeypatch.setattr(evaluate, "_decode_cuda", lambda codec, parsed, domain: np.full((32, 32), np.nan, dtype=np.float32))
    with pytest.raises(evaluate.EvaluationError, match="CUDA decode is non-finite"):
        rig.run(["certified"], cuda=True)


@pytest.mark.skipif(evaluate._cuda_free_bytes() is None or (evaluate._cuda_free_bytes() or 0) < selection.MIN_GPU_BYTES,
                    reason="no CUDA device with 1.5 GiB free")
def test_the_real_cuda_decode_holds_the_bound_and_the_integrals(rig) -> None:
    out = rig.run(["certified", "tesela"], cuda=True)
    for mid in ("certified", "tesela"):
        for r in out.results[(mid, TAG)]:
            assert r["decoders"]["cuda"] is not None and r["decoders"]["cuda"] <= 1.0
            assert r["decoders_integral"]["cuda"] <= 1.0


# ---- workers ---------------------------------------------------------------------------------------------------------------------------------------

def test_the_records_do_not_depend_on_the_number_of_workers(rig, ev) -> None:
    rows = ["zstd", "lorenzo", "legendre", "patch-pca", "set-field", "tessellation", "tesela", "certified-sz3",
            "tessellation-no-bounds", "vqvae"]
    one = rig.run(rows)
    four = rig.run(rows, workers=4)
    assert set(one.results) == set(four.results)
    for key in one.results:
        assert strip(one.results[key]) == strip(four.results[key]), key
        assert one.results[key] == [r for r in ev.results[key]] or strip(one.results[key]) == strip(ev.results[key]), key
    assert [r["description_sha256"] for r in four.results[("tesela", TAG)]] == [r["description_sha256"] for r in one.results[("tesela", TAG)]]


# ---- the three-dimensional cases ---------------------------------------------------------------------------------------------------------------------

def test_a_three_dimensional_case_runs_no_learned_row_and_records_no_model(tmp_path, data_roots) -> None:
    toy = volume_case(tmp_path)
    stats = preprocess.ensure_statistics(toy.case, toy.source, toy.split, toy.tree)
    preprocess.ensure_records(toy.case, toy.source, toy.split, toy.tree)
    rows = ("zstd", "sperr", "legendre", "vqvae", "set-field", "tessellation", "tesela", "certified-sz3", "patch-pca")
    case = dataclasses.replace(toy.case, methods=rows)
    out = evaluate.run(case, toy.source, toy.split, toy.tree, stats, seed=1, bounds=[TAG], selection=None,
                       manifests_dir=tmp_path / "none", models_root=tmp_path / "models")
    assert {m for m, _ in out.not_applicable} == {"legendre", "vqvae", "set-field", "tessellation", "tesela", "patch-pca"}
    for mid in ("vqvae", "set-field", "tessellation", "tesela"):
        assert out.not_applicable[(mid, TAG)] == {"en": "learned descriptions are measured on two-dimensional cases only",
                                                   "es": "las descripciones aprendidas se miden solo en casos bidimensionales"}
        assert out.results[(mid, TAG)] == []
    assert not out.not_measured and out.results[("zstd", TAG)] and out.results[("sperr", TAG)] and out.results[("certified-sz3", TAG)]
    assert all(r["model"] is None for rows_ in out.results.values() for r in rows_)
