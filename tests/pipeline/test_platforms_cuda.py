"""``run.py platforms --decoder cuda``: the decode on a graphics card as a pass of its own over the stored descriptions, with a
fake device function. It calls the evaluation's own ``_cuda_pass``; the records keep their CPU and browser values, a derived row
takes the values of the row it recounts, a decode outside the bound leaves every record as it was, and without a device the
command exits 2 and writes nothing."""
from __future__ import annotations

import numpy as np
import pytest
from test_evaluate_rows import TAG, make_rig

from pipeline import methods
from pipeline import pipeline as pl
from pipeline.io import contract, formats
from pipeline.stages import evaluate

GIB = 2 ** 30
ROWS = ["lorenzo", "certified", "certified-classes", "tessellation", "tessellation-no-bounds", "vqvae"]
CARD_ROWS = ("certified", "certified-classes", "tessellation", "tessellation-no-bounds", "vqvae")


@pytest.fixture(scope="module")
def rig(tmp_path_factory):
    out = make_rig(tmp_path_factory.mktemp("card"))
    out.run(ROWS)
    for mid in ROWS:  # a browser pass was here first: its values must survive
        path = out.tree.results_path(out.case.id, mid, TAG)
        rows = formats.read_jsonl(path)
        for r in rows:
            r["decoders"]["browser"] = 0.125
        path.write_text("".join(pl.record_line(r) for r in rows), encoding="utf-8")
    return out


def card(monkeypatch, decode=None, free=4 * GIB) -> list[str]:
    calls: list[str] = []

    def fake(codec, parsed, domain):
        calls.append(parsed.header["codec"]["id"])
        return np.asarray(codec.decode(parsed, domain) if decode is None else decode(codec, parsed, domain))

    monkeypatch.setattr(evaluate, "_cuda_free_bytes", lambda: free)
    monkeypatch.setattr(evaluate, "_decode_cuda", fake)
    return calls


def run_pass(rig) -> dict:
    return pl.run_cuda_platforms(rig.case, rig.toy.source, rig.toy.split, rig.tree, seed=1, selection=rig.doc,
                                 manifests_dir=rig.manifests, models_root=rig.models, splits_dir=rig.splits, log=lambda m: None)


def files(rig) -> dict[str, bytes]:
    return {mid: rig.tree.results_path(rig.case.id, mid, TAG).read_bytes() for mid in ROWS}


def test_a_decode_outside_the_bound_names_the_row_and_the_field_and_leaves_the_records(rig, monkeypatch) -> None:
    before = files(rig)

    def shifted(codec, parsed, domain):
        out = np.asarray(codec.decode(parsed, domain))
        return out + np.float32(2.0 * parsed.header["bound"]["eps"]) if parsed.header["codec"]["id"] == "vqvae" else out

    card(monkeypatch, shifted)
    with pytest.raises(evaluate.EvaluationError, match=r"toy-darcy vqvae e1e-3 test-\d+: the CUDA decode leaves the bound"):
        run_pass(rig)
    assert files(rig) == before


def test_without_a_device_the_pass_writes_nothing(rig, monkeypatch) -> None:
    before = files(rig)
    for free in (None, int(1.4 * GIB)):
        card(monkeypatch, free=free)
        with pytest.raises(pl.PlatformError, match="CUDA"):
            run_pass(rig)
    assert files(rig) == before


def test_the_values_land_in_the_records_of_the_rows_that_decode_on_a_card(rig, monkeypatch) -> None:
    calls = card(monkeypatch)
    report = run_pass(rig)
    assert sorted(report["rows"]) == sorted(f"{m}/{TAG}" for m in CARD_ROWS)
    assert all(v["fields"] == 4 and v["max_err_over_eps"] <= 1.0 and v["max_integral_err_over_tau"] is not None
               for v in report["rows"].values())
    assert len(calls) == 4 * 4, "the recount of a row is not decoded again"
    for mid in CARD_ROWS:
        assert methods.get(mid).cuda
        for r in formats.read_jsonl(rig.tree.results_path(rig.case.id, mid, TAG)):
            assert contract.validate(r, "result-record") == []
            assert r["decoders"]["cuda"] == pytest.approx(r["decoders"]["cpu"]), mid
            assert r["decoders_integral"]["cuda"] == pytest.approx(r["decoders_integral"]["cpu"]), mid
            assert r["decoders"]["browser"] == 0.125, mid
    full = {r["sample_id"]: r for r in formats.read_jsonl(rig.tree.results_path(rig.case.id, "tessellation", TAG))}
    for r in formats.read_jsonl(rig.tree.results_path(rig.case.id, "tessellation-no-bounds", TAG)):
        assert r["decoders"] == full[r["sample_id"]]["decoders"] and r["decoders_integral"] == full[r["sample_id"]]["decoders_integral"]
    assert all(r["decoders"]["cuda"] is None for r in formats.read_jsonl(rig.tree.results_path(rig.case.id, "lorenzo", TAG)))
    first = files(rig)
    run_pass(rig)
    assert files(rig) == first, "two runs give equal bytes"


def test_the_command_exits_2_without_a_device_and_writes_nothing(tmp_path, monkeypatch) -> None:
    card(monkeypatch, free=None)

    def never(*a, **k):
        raise AssertionError("nothing is read or written without a device")

    monkeypatch.setattr(pl, "run_cuda_platforms", never)
    monkeypatch.setattr(pl, "rebuild_case", never)
    monkeypatch.setattr(pl, "write_readiness", never)
    out = tmp_path / "out"
    assert pl.main(["platforms", "swe", "--decoder", "cuda", "--output", str(out)]) == 2
    assert not out.exists()


def test_the_command_rebuilds_the_documents_once_per_case_and_prints_each_row(tmp_path, monkeypatch, capsys) -> None:
    card(monkeypatch)
    rebuilt: list[str] = []
    report = {"fields": 4, "rows": {"certified/e1e-3": {"fields": 4, "max_err_over_eps": 0.5, "max_integral_err_over_tau": 0.25}}}
    monkeypatch.setattr(pl, "run_cuda_platforms", lambda *a, **k: report)
    monkeypatch.setattr(pl, "rebuild_case", lambda case, *a, **k: rebuilt.append(case.id))
    monkeypatch.setattr(pl, "write_readiness", lambda paths: None)
    monkeypatch.setattr(pl.roots, "tesela_root", lambda: tmp_path / "root")
    monkeypatch.setattr(pl.roots, "models_root", lambda: tmp_path / "models")
    monkeypatch.setattr(pl.split, "load_source", lambda i: {})
    monkeypatch.setattr(pl.split, "load", lambda i: {})
    assert pl.main(["platforms", "swe", "--decoder", "cuda", "--output", str(tmp_path / "out")]) == 0
    assert rebuilt == ["swe"]
    out = capsys.readouterr().out
    assert "certified/e1e-3: 4 fields" in out and "0.5 eps" in out and "0.25 tau" in out


def test_the_browser_platform_decodes_every_certified_row() -> None:
    certified = {m for m in methods.LADDER if methods.get(m).family == "certified"} | {"tesela"}
    assert set(pl.PLATFORM_ROWS) == certified
