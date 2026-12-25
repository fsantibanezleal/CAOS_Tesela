"""The results generator on the fixture matrix: every output of the technical report, the numbers against the matrix
paths they name, missing sources, and series told apart without colour.

The world is the fixture provider tree copied into a temporary folder and extended with the rows the report draws
(tessellation, set-field, the full codec, a learned tokenizer, a second bound), with result records, a field record, a
train log, a checkpoint manifest and the arrays the fixture bundle does not hold. Every document is checked against its
contract. No data root of the device and no graphics card is used."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

matplotlib = pytest.importorskip("matplotlib")

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "manuscripts"), str(ROOT / "data-pipeline")]

import build_results  # noqa: E402
from pipeline import methods as methods_mod  # noqa: E402
from pipeline.io import contract, formats  # noqa: E402
from pipeline.stats import bootstrap_ci  # noqa: E402
import causal_contexts  # noqa: E402
from pipeline.stages import export  # noqa: E402
from results import certified, contracts, numbers, report, tessellation, tables  # noqa: E402
from results.sources import Missing, Sources  # noqa: E402

FIXTURES = ROOT / "docs" / "contracts" / "fixtures"
EXAMPLES = ROOT / "docs" / "contracts" / "examples"
CASE, SAMPLE = "fx-grid", "test-0000"
RUNS = ("00-0000", "00-0001", "00-0002")
PROJECTION_ROWS = ("certified-beta-fixed", "certified-anchor-none", "certified-anchor-means", "certified-offsets-none")
EXTRA = ("sz3", "sperr", "zfp", "certified-sz3", "certified-sperr", "certified-set-field", "set-field", "set-field-p8",
         "set-field-classes", "tessellation", "tessellation-plain-residual", "tessellation-fixed-levels",
         "tessellation-no-symbols", "tessellation-no-guard", "tesela", "vqvae", "running-budget", "restore",
         "lorenzo-offsets", "certified-smallest-error") + PROJECTION_ROWS
ABSENT = ("ae-predictor", "fsq")
TABLES = ("tab-cases", "tab-ladder", "tab-selection", "tab-rate-e1e-3", "tab-rate-e1e-2", "tab-bound", "tab-integrals", "tab-integrals-lsq",
          "tab-accuracy-weighted-e1e-3", "tab-accuracy-spectrum-e1e-3", "tab-accuracy-weighted-e1e-2",
          "tab-accuracy-spectrum-e1e-2", "tab-accuracy-relative-e1e-3", "tab-accuracy-relative-e1e-2",
          "tab-accuracy-psnr-e1e-3", "tab-accuracy-psnr-e1e-2", "tab-criteria", "tab-platforms", "tab-timing-encode-e1e-3",
          "tab-timing-decode-e1e-3", "tab-learned", "tab-residual", "tab-precision", "tab-budget-settings", "tab-header")
LONG = ("tab-selection", "tab-rate-e1e-3", "tab-rate-e1e-2", "tab-bound", "tab-integrals", "tab-accuracy-weighted-e1e-3",
        "tab-accuracy-spectrum-e1e-3", "tab-accuracy-relative-e1e-2", "tab-accuracy-psnr-e1e-2", "tab-timing-encode-e1e-3",
        "tab-timing-decode-e1e-3")
FIGURES = ("fig-fields", "fig-rd-fx-grid", "fig-pareto", "fig-spectrum", "fig-cert-overhead", "fig-lsq-excess",
           "fig-tess-tree", "fig-prefix-tightness", "fig-tess-ratio", "fig-streams", "fig-classes", "fig-training")
LEAF_TIGHTNESS = (1.1, 1.2, 1.3)
FACTORS = {"lorenzo": 1.0, "lorenzo-classes": 0.93, "certified": 1.02, "set-field": 1.4, "tessellation": 1.1}


def interval(values):
    return bootstrap_ci(values, list(RUNS))


def record(method: str, bound: str, i: int, bits: int) -> dict:
    row = formats.read_json(EXAMPLES / "result-record.json")
    row.update(method_id=method, bound=bound, sample_id=f"test-000{i}", run=RUNS[i], payload_bits=bits, bpv=bits / 1024,
               max_err_over_eps=0.9 + 0.01 * i, stream_bits={"residual": bits - 32, "offsets": 32}, encode_ms=1500.0 + i,
               eps=row["eps"] * (10 if bound == "e1e-2" else 1),
               decode_ms=250.0 + i)
    if method.startswith("tessellation") or method == "tesela":
        row["prefixes"] = [{"level": q, "bits": 100 * q, "max_err_over_eps": 2.0 / q, "bound_over_eps": 2.4 / q,
                            "violations": 0, "tightness": 1.1 + 0.01 * i} for q in (1, 2)]
        row["stream_bits"] = {"tree": 16, "symbols.0": 40 if i else 8, "residual": bits - 64}
    if method in ("tessellation", "tesela"):
        kept = "fixed" if i == 0 else "pruned"
        candidates = [{"tree": "pruned", "patch": None, "payload_bits": bits + (100 if i == 0 else 0), "priced_on": "codes"},
                      {"tree": "fixed", "patch": 16, "payload_bits": bits + (0 if i == 0 else 50), "priced_on": "differences"}]
        row["guard"] = {"kept": kept, "patch": 16 if i == 0 else None,
                        "candidates": candidates if method == "tessellation" else None}
    if method == "lorenzo-classes":
        row["residual_classes"] = {"differences": False, "n_classes": 3, "n_leaves": 7, "map_bits": bits // 50,
                                   "symbol_bits": bits // 2}
    if method.startswith("certified") and method not in ("certified-projection",) + PROJECTION_ROWS:
        row["conservation"] = {"mechanism": "offset", "offset_count": 4, "offset_bits": 32 + i, "distinct_offsets": 3,
                               "conserving_share": 0.5 + 0.1 * i}
    if method == "vqvae":
        row["model"] = {"key": "vqvae", "weights_sha256": "a" * 64, "bytes": 4341760}
        row["learned_stats"] = {"codebook_size": 256, "n_symbols": 64, "n_used": 128, "perplexity": 90.0}
    return row


def add_array(bundle: dict, blob: bytearray, name: str, array: np.ndarray) -> None:
    blob.extend(b"\x00" * ((-len(blob)) % 8))
    bundle["arrays"].append({"name": name, "dtype": array.dtype.name, "shape": list(array.shape), "offset": len(blob),
                             "bytes": array.nbytes, "scale": None, "origin": None})
    blob.extend(array.tobytes())


def extend_bundle(derived: Path, bound: str) -> None:
    folder = derived / CASE / bound
    if not folder.is_dir():
        shutil.copytree(derived / CASE / "e1e-3", folder)
    bundle = formats.read_json(folder / "bundle.json")
    blob = bytearray((folder / "bundle.bin").read_bytes())
    truth = next(a for a in bundle["arrays"] if a["name"] == "spectrum.lorenzo")
    spectrum = np.frombuffer(bytes(blob), dtype="<f8", count=truth["shape"][0], offset=truth["offset"])
    for method in ("sz3", "sperr", "tessellation"):
        add_array(bundle, blob, f"spectrum.{method}", spectrum * 1.001)
    add_array(bundle, blob, "tess.rect", np.array([[0, 0, 16, 16], [0, 16, 16, 16], [16, 0, 16, 32]], dtype=np.int32))
    held = next(a for a in bundle["arrays"] if a["name"] == "truth")
    field = np.frombuffer(bytes(blob), dtype="<f4", count=1024, offset=held["offset"]).reshape(32, 32)
    leaf = np.full((32, 32), 2, dtype=np.int32)
    leaf[:16, :16], leaf[:16, 16:] = 0, 1
    add_array(bundle, blob, "tess.leaf", leaf)
    error = np.array([[0.01 * (k + 1) / q for q in (1, 2)] for k in range(3)])
    add_array(bundle, blob, "tess.bounds", error * np.array(LEAF_TIGHTNESS)[:, None])
    bundle["prefixes"] = []
    for q in (1, 2):
        add_array(bundle, blob, f"prefix.{q}", (field + error[:, q - 1][leaf]).astype(np.float32))
        bundle["prefixes"].append({"level": q, "bits": 100 * q, "bound": float(error[:, q - 1].max()), "array": f"prefix.{q}"})
    add_array(bundle, blob, "residual.class", (np.arange(1024) % 3).astype(np.uint8).reshape(32, 32))
    bundle["classes"] = {"n_classes": 3, "differences": False, "n_leaves": 4, "map_bits": 8, "symbol_bits": 100,
                         "bits": [1.0, 2.0, 3.0]}
    add_array(bundle, blob, "tess.levels", np.array([0, 1, 2], dtype=np.uint8))
    add_array(bundle, blob, "tess.mean", np.array([field[leaf == k].mean() for k in range(3)], dtype=np.float64))
    bundle["bound"]["tag"] = bound
    bundle["binary"] = {"path": f"{CASE}/{bound}/bundle.bin", "bytes": len(blob),
                        "sha256": hashlib.sha256(bytes(blob)).hexdigest()}
    contract.require(bundle, "case-bundle")
    (folder / "bundle.bin").write_bytes(bytes(blob))
    formats.write_json(folder / "bundle.json", bundle)


def make_world(base: Path) -> dict:
    tree, data, models = base / "tree", base / "data-root", base / "models-root"
    shutil.copytree(FIXTURES, tree)
    derived = tree / "data" / "derived"
    matrix = formats.read_json(derived / "matrix.json")
    present = [c["method_id"] for c in matrix["cells"]]
    for method in EXTRA + ABSENT:
        m = methods_mod.get(method)
        if method not in [x["method_id"] for x in matrix["methods"]]:
            matrix["methods"].append({"method_id": method, "name": m.name, "family": m.family, "domains": list(m.domains),
                                      "conservation": m.conservation, "model_bytes": 4341760 if m.learned else 0,
                                      "reference": m.reference})
    matrix["bounds"] = [{"tag": "e1e-2", "bound_rel": 0.01}, {"tag": "e1e-3", "bound_rel": 0.001}]
    records: dict[tuple[str, str], list[dict]] = {}
    cells = []
    for k, method in enumerate(dict.fromkeys(present + list(EXTRA))):
        for bound in ("e1e-2", "e1e-3"):
            middle = int(1024 * (2.0 if bound == "e1e-2" else 3.0) * FACTORS.get(method, 1.2 + 0.001 * k))
            rows = records[(method, bound)] = [record(method, bound, i, middle + 50 * (i - 1)) for i in range(3)]
            cells.append(export.build_cell(CASE, method, bound, rows, 3, None))
    cells.append(export.not_applicable_cell(CASE, "ae-predictor", "e1e-3", {"en": "No grid.", "es": "Sin malla."}))
    cells.append(export.not_measured_cell(CASE, "fsq", "e1e-3", {"en": "No model.", "es": "Sin modelo."}))
    matrix["cells"] = cells
    matrix["comparisons"] = [c for bound in ("e1e-2", "e1e-3") for c in export.build_comparisons(
        CASE, bound, {m: r for (m, t), r in records.items() if t == bound})]
    matrix["ablation"] = export.ablation_tables(CASE, "e1e-3", {m: r for (m, t), r in records.items() if t == "e1e-3"})
    matrix["criteria"] = export.criteria(matrix["cells"], matrix["comparisons"], ["e1e-2", "e1e-3"])
    contract.require(matrix, "method-matrix")
    formats.write_json(derived / "matrix.json", matrix)
    for bound in ("e1e-3", "e1e-2"):
        extend_bundle(derived, bound)
    for (method, bound), rows in records.items():
        for row in rows:
            contract.require(row, "result-record")
            formats.append_jsonl(data / "tesela" / "results" / CASE / method / f"{bound}.jsonl", row)
    shutil.copytree(FIXTURES / "fields", data / "tesela" / "fields")
    first = formats.read_json(data / "tesela" / "fields" / CASE / f"{SAMPLE}.json")
    for i in (1, 2):
        formats.write_json(data / "tesela" / "fields" / CASE / f"test-000{i}.json",
                           first | {"sample_id": f"test-000{i}", "run": RUNS[i]})
    formats.write_json(data / "tesela" / "stats" / f"{CASE}.json", {"min": first["stats"]["min"], "max": first["stats"]["max"]})
    (tree / "data-pipeline" / "config").mkdir(parents=True)
    formats.write_json(tree / "data-pipeline" / "config" / "selection.json",
                       {"cases": {CASE: {"rows": {
                           "set-field": {"e1e-2": {"chosen": {"key": "set-field-p16"}, "median_bpv": 1.25, "candidates": [{}]},
                                         "e1e-3": {"chosen": {"key": "set-field-p8"}, "median_bpv": 2.5, "candidates": [{}]}},
                           "zfp": {"e1e-2": {"chosen": {"value_order": "stored"}, "median_bpv": 3.0, "candidates": [{}]},
                                   "e1e-3": {"chosen": None, "reason": "every candidate failed", "candidates": [{}]}},
                           "tessellation-fixed-levels": {"e1e-3": {"chosen": {"levels": 2}, "median_bpv": 1.5, "candidates": [{}]}}}}}})
    checkpoint = formats.read_json(EXAMPLES / "checkpoint-manifest.json")
    checkpoint.update(case_id=CASE, key="vqvae", method_id="vqvae")
    contract.require(checkpoint, "checkpoint-manifest")
    formats.write_json(tree / "models" / "tokenizer" / CASE / "vqvae.json", checkpoint)
    for key in ("vqvae", "fsq"):
        formats.append_jsonl(models / "tesela" / "train-log.jsonl",
                             {"case": CASE, "key": key, "status": "trained", "curve": [[500, 0.1], [1000, 0.05]]})
    return {"matrix": derived / "matrix.json", "data": data, "models": models, "tree": tree}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return make_world(tmp_path_factory.mktemp("world"))


@pytest.fixture(scope="module")
def roots_env(world):
    patch = pytest.MonkeyPatch()
    patch.setenv("CAOS_DATA_ROOT", str(world["data"]))
    patch.setenv("CAOS_MODELS_ROOT", str(world["models"]))
    yield
    patch.undo()


@pytest.fixture(scope="module")
def built(world, roots_env, tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    code = build_results.main(["--doc", "tesela-technical-report", "--matrix", str(world["matrix"]), "--out-root", str(out)])
    return code, out / "tesela-technical-report" / "generated"


@pytest.fixture(scope="module")
def src(world, roots_env):
    return Sources(world["matrix"])


def test_every_output_of_the_report_is_written(built):
    code, folder = built
    assert code == 0
    assert (folder / "numbers.tex").is_file()
    for name in TABLES:
        assert (folder / "tables" / f"{name}.tex").is_file(), name
    for name in FIGURES:
        assert (folder / "figures" / f"{name}.pdf").is_file(), name


def check_table(text: str) -> None:
    assert r"\toprule" in text and r"\bottomrule" in text
    assert r"\begin{tabular}" in text or r"\begin{longtable}" in text
    assert r"\begin{table}" not in text and r"\caption" not in text
    assert "\u2014" not in text
    assert not re.search(r"state of the art|SOTA|BS-[0-9]|\bC-[0-7]\b|\bS-[1-7]\b", text, flags=re.I)


@pytest.mark.parametrize("name", TABLES)
def test_table_is_booktabs_without_a_float(built, name):
    check_table((built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", LONG)
def test_a_long_table_repeats_its_head_and_takes_the_caption_macro(built, name):
    text = (built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8")
    assert text.count(r"\begin{longtable}") >= 1 and text.count(r"\tslcaption") == 1
    assert text.count(r"\endfirsthead") == text.count(r"\endhead") == text.count(r"\begin{longtable}")
    assert text.count(r"\addtocounter{table}{-1}") == text.count(r"\begin{longtable}") - 1


@pytest.mark.parametrize("name", FIGURES)
def test_figure_is_a_one_page_vector_pdf(built, name):
    data = (built[1] / "figures" / f"{name}.pdf").read_bytes()
    assert data.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page(?![s\w])", data)) == 1
    assert b"/CreationDate" not in data


def names(src, method):
    return tables.esc(src.name(method))


def row_of(text: str, label: str) -> list[str]:
    line = next(ln for ln in text.splitlines() if ln.startswith(label + " & "))
    return [c.strip() for c in line.removesuffix(r" \\").split(" & ")]


def expected_rate(cell, key="bpv", scale=1.0):
    v = cell[key]
    return f"{tables.fmt(v['median'] * scale)} [{tables.fmt(v['ci_low'] * scale)}, {tables.fmt(v['ci_high'] * scale)}]"


@pytest.mark.parametrize("name,key,scale", [("tab-rate-e1e-3", "bpv", 1.0), ("tab-timing-encode-e1e-3", "encode_ms", 1e-3),
                                            ("tab-accuracy-weighted-e1e-3", "rel_l2_weighted", 1.0)])
def test_rate_cells_equal_the_matrix(built, src, name, key, scale):
    text = (built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8")
    for method in ("lorenzo", "certified"):
        assert row_of(text, names(src, method))[1] == expected_rate(src.cell(CASE, method, "e1e-3"), key, scale)


def test_bound_integral_platform_and_residual_cells_equal_the_matrix(built, src):
    folder = built[1] / "tables"
    cells = [src.cell(CASE, "certified", b) for b in ("e1e-2", "e1e-3")]
    bound = row_of((folder / "tab-bound.tex").read_text(encoding="utf-8"), names(src, "certified"))
    assert bound[1].startswith(tables.fmt(max(c["max_err_over_eps"] for c in cells)))
    integral = row_of((folder / "tab-integrals.tex").read_text(encoding="utf-8"), names(src, "certified"))
    assert integral[1] == tables.fmt(max(c["integral_err_over_tau"] for c in cells))
    platform = row_of((folder / "tab-platforms.tex").read_text(encoding="utf-8"), names(src, "certified"))
    assert platform[1] == "2"
    assert platform[2] == tables.fmt(max(c["decoders"]["cpu"] for c in cells))
    assert platform[4] == "not measured"
    residual = (folder / "tab-residual.tex").read_text(encoding="utf-8")
    ratio = src.comparison(CASE, "e1e-3", "lorenzo-classes", "lorenzo")["median_ratio"]
    line = next(ln for ln in residual.splitlines() if ln.startswith("fx-grid & e1e-3"))
    assert line.split(" & ")[3].startswith(tables.fmt(ratio) + " [")


def data_rows(text: str, src):
    """``(case, method id, cell)`` of every cell of a method-by-case table."""
    ids = {tables.esc(src.name(m)): m for m in src.methods}
    cases = []
    for line in text.splitlines():
        if " & " not in line:
            continue
        cells = [c.strip() for c in line.removesuffix(r" \\").split(" & ")]
        if cells[0] == "Method":
            cases = [c.split(" (")[0] for c in cells[1:]]
        elif cells[0] in ids:
            for case, value in zip(cases, cells[1:]):
                if case:
                    yield case, ids[cells[0]], value


def any_cell(src, case, method, bound, key, scale=1.0):
    cell = src.cell(case, method, bound)
    if cell is None:
        return "not run"
    if cell["status"] != "measured":
        return cell["status"].replace("-", " ")
    if cell[key] is None:
        return "not measured"
    if (cell["interval_reason"] or {}).get("en", "").startswith("One held-out field"):
        return f"{tables.fmt(cell[key]['median'] * scale)} (no interval)"
    return expected_rate(cell, key, scale)


BY_CASE = [(f"{stem}-{b}", b, key, scale) for b in ("e1e-2", "e1e-3") for stem, key, scale in (
    ("tab-rate", "bpv", 1.0), ("tab-accuracy-weighted", "rel_l2_weighted", 1.0),
    ("tab-accuracy-spectrum", "spectrum_kept", 1.0), ("tab-accuracy-relative", "rel_l2", 1.0),
    ("tab-accuracy-psnr", "psnr", 1.0))] + [("tab-timing-encode-e1e-3", "e1e-3", "encode_ms", 1e-3),
                                            ("tab-timing-decode-e1e-3", "e1e-3", "decode_ms", 1e-3)]


@pytest.mark.parametrize("name,bound,key,scale", BY_CASE)
def test_every_cell_of_a_method_by_case_table_equals_the_matrix(built, src, name, bound, key, scale):
    checked = 0
    for case, method, value in data_rows((built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8"), src):
        assert value == any_cell(src, case, method, bound, key, scale), (name, case, method)
        checked += 1
    assert checked >= len(src.methods)


def test_every_cell_of_the_worst_value_tables_equals_the_matrix(built, src):
    folder = built[1] / "tables"

    def worst(case, method, key):
        return tables.fmt(max(src.cell(case, method, b)[key] for b in src.bounds))

    bound_rows = list(data_rows((folder / "tab-bound.tex").read_text(encoding="utf-8"), src))
    assert len(bound_rows) == len(src.methods)
    for case, method, value in bound_rows:
        if src.measured(case, method, "e1e-3") and src.measured(case, method, "e1e-2"):
            assert value == f"{worst(case, method, 'max_err_over_eps')} (0/0)", method
    integrals_rows = list(data_rows((folder / "tab-integrals.tex").read_text(encoding="utf-8"), src))
    assert len(integrals_rows) == len(src.methods)
    for case, method, value in integrals_rows:
        if src.measured(case, method, "e1e-3") and src.measured(case, method, "e1e-2"):
            assert value == worst(case, method, "integral_err_over_tau"), method
    integrals = (folder / "tab-integrals-lsq.tex").read_text(encoding="utf-8")
    assert f"{CASE} & {worst(CASE, 'lsq-projection', 'max_err_over_eps')}" in integrals
    platforms = (folder / "tab-platforms.tex").read_text(encoding="utf-8")
    for method in report.CERTIFIED_ROWS:
        if method not in src.methods:
            continue
        cells = [src.cell(CASE, method, b) for b in src.bounds]
        expected = [str(len(cells))]
        for platform in ("cpu", "cuda", "browser"):
            for key in ("decoders", "decoders_integral"):
                have = [c[key][platform] for c in cells if c[key][platform] is not None]
                expected.append(tables.fmt(max(have)) if have else "not measured")
        assert row_of(platforms, names(src, method))[1:] == expected, method
    residual = [ln.removesuffix(r" \\").split(" & ") for ln in
                (folder / "tab-residual.tex").read_text(encoding="utf-8").splitlines() if ln.startswith(f"{CASE} & ")]
    assert len(residual) == len(src.bounds)
    for row in residual:
        found = src.comparison(CASE, row[1], "lorenzo-classes", "lorenzo")
        ratios = {m: {r["sample_id"]: r for r in src.records(CASE, m, row[1])} for m in ("lorenzo", "lorenzo-classes")}
        pairs = [ratios["lorenzo-classes"][s]["payload_bits"] / ratios["lorenzo"][s]["payload_bits"] for s in ratios["lorenzo"]]
        assert row[2] == f"{found['n']} ({found['n_runs']})"
        assert row[3] == f"{tables.fmt(found['median_ratio'])} {tables.interval(interval(pairs))}"
        block = src.cell(CASE, "lorenzo-classes", row[1])["residual_classes"]
        assert row[4:] == [tables.fmt(block[k]) for k in ("share_with_classes", "n_leaves", "map_share")]


def test_the_contract_table_left_the_generator(built, src):
    assert not (built[1] / "tables" / "tab-contracts.tex").exists()
    assert "tab-contracts" not in [name for name, _, _ in report.outputs(src)]


def test_the_report_writes_one_table_per_contract_from_the_schemas(built, src):
    made = {name: make for name, kind, make in report.outputs(src) if name.startswith("tab-contract-") and kind == "table"}
    assert set(made) == {f"tab-contract-{cid}" for cid in contracts.TITLES}
    assert (built[1] / "tables" / "tab-contract-result-record.tex").read_text(encoding="utf-8") == contracts.table("result-record")


def test_the_residual_table_of_one_volume_keeps_the_dagger_and_its_note(src, monkeypatch):
    from pipeline.stats import ONE_RUN
    cell = src.cell(CASE, "lorenzo-classes", "e1e-3")
    monkeypatch.setitem(cell, "interval_reason", ONE_RUN)
    text = report.tab_residual(src)
    assert tables.ONE_RUN_MARK in text and tables.ONE_RUN_NOTE in text


def test_the_rate_figures_draw_one_panel_a_family_with_the_reference_in_grey(src):
    for fig in (report.fig_rd(src, CASE), report.fig_pareto(src)):
        panels = [ax for ax in fig.axes if ax.lines]
        cases = 1 if fig.axes[0].get_xlabel().find("bound") >= 0 else len(src.focus(("trl2d", "darcy")))
        families = {m["family"] for k, m in src.methods.items() if src.measured(CASE, k, "e1e-3")}
        assert len(panels) == len(families) * cases
        for ax in panels:
            grey = [ln for ln in ax.lines if matplotlib.colors.to_hex(ln.get_color()) == "#999999"]
            assert len(grey) == 1
            own = {str(ln.get_label()) for ln in ax.lines if not str(ln.get_label()).startswith("_")}
            assert {t.get_text() for t in ax.get_legend().get_texts()} == own
        matplotlib.pyplot.close(fig)


def test_the_precision_table_equals_the_engine_data(built):
    text = (built[1] / "tables" / "tab-precision.tex").read_text(encoding="utf-8")
    # the figures docs/architecture.md of the engine states for the same file
    assert row_of(text, "set-field")[1:5] == ["78", "33", "0", "0"]
    assert row_of(text, "vqvae")[1:5] == ["24", "10", "0", "0"]
    assert row_of(text, "tesela")[1:3] == ["26", "0"]
    assert row_of(text, "set-field")[5] == r"$1.23\times10^{-5}$"  # 1.2e-05 in that page
    numbers_text = (built[1] / "numbers.tex").read_text(encoding="utf-8")
    assert r"\precisionDescriptionsSetField}{78}" in numbers_text
    assert r"\precisionBeyondSingleProcessorFsq}{9}" in numbers_text


def test_the_budget_settings_table_equals_the_engine_data(built):
    text = (built[1] / "tables" / "tab-budget-settings.tex").read_text(encoding="utf-8")
    paper = row_of(text, "2")
    fewer, equal, more = int(paper[1]), int(paper[2]), int(paper[3])
    assert fewer + equal + more == 72 and more == 0
    assert paper[4] == "61"  # docs/codecs.md of the engine
    # the radiative layer at 1e-2, four fields: median 111860 bits for the ratio 2 against 103260 for the ratio 2^0.5
    assert paper[5] == tables.fmt(100 * (111860 / 103260 - 1)) + r"\,\%"


def test_the_case_ladder_learned_and_criteria_tables(built, src):
    folder = built[1] / "tables"
    case = row_of((folder / "tab-cases.tex").read_text(encoding="utf-8"), "fx-grid")
    assert case[2] == "MIT" and case[5] == r"32$\times$32" and case[7] == "1"
    ladder = row_of((folder / "tab-ladder.tex").read_text(encoding="utf-8"), names(src, "set-field"))
    assert ladder[2] == "trained size" and ladder[3] == "teselado.learned.setfield"
    chosen = (folder / "tab-selection.tex").read_text(encoding="utf-8")
    assert row_of(chosen, names(src, "set-field"))[1:] == ["fx-grid", "patch 16 (1.25)", "patch 8 (2.50)"]
    assert row_of(chosen, names(src, "zfp"))[1:] == ["fx-grid", "file order (3.00)", "none"]
    assert row_of(chosen, names(src, "tessellation-fixed-levels"))[1:] == ["fx-grid", "not run", "stages 2 (1.50)"]
    assert "every candidate failed on a validation field" in chosen and names(src, "certified-set-field") not in chosen
    learned = row_of((folder / "tab-learned.tex").read_text(encoding="utf-8"), "fx-grid")
    assert learned[2] == "4341760" and learned[3] == "8000" and learned[5].startswith("0.500 [")
    criteria = (folder / "tab-criteria.tex").read_text(encoding="utf-8")
    for k in src.matrix["criteria"]:
        assert tables.esc(k["measured"]["en"]) in criteria


def test_every_registry_method_has_an_engine_module():
    modules = report.engine_modules()
    for method in methods_mod.all_ids():
        assert report.codec_of(method, modules) in modules


# ---- the numbers ------------------------------------------------------------------------------------------------------

MACRO = re.compile(r"^% (?P<path>.+) \| (?P<form>\w+)\n\\newcommand\{\\(?P<name>[A-Za-z]+)\}\{(?P<value>.*)\}$", re.M)


def resolve(matrix: dict, path: str):
    """The value a macro's comment names, read from the matrix without the generator's code."""
    step = re.match(r"(\w+)\[([^\]]+)\](.*)$", path)
    section, keys, rest = step.group(1), dict(k.split("=") for k in step.group(2).split(",")), step.group(3)
    fields = {"case": "case_id", "method": "method_id", "a": "method_a", "b": "method_b", "id": "id", "bound": "bound",
              "group": "group"}
    (item,) = [x for x in matrix[section] if all(x[fields[k]] == v for k, v in keys.items())]
    if rest.startswith(".rows[method="):
        method, rest = rest[len(".rows[method="):].split("]", 1)
        (item,) = [r for r in item["rows"] if r["method_id"] == method]
    for part in filter(None, rest.split(".")):
        item = item[part]
    return item


def printed(value, form: str) -> str:
    if form == "value":
        return tables.fmt(value)
    if form == "percent":
        return tables.fmt(100 * (value - 1)) + r"\,\%"
    if form == "interval":
        return f"[{tables.fmt(value['ci_low'])}, {tables.fmt(value['ci_high'])}]"
    if form == "pvalue":
        counts = rf"$n={value['n']}$, $n_{{\mathrm{{runs}}}}={value['n_runs']}$"
        p = value["wilcoxon_p"]
        return f"no Wilcoxon test ({counts})" if p is None else f"{tables.p_value(p)} ({counts})"
    if form == "text":
        return tables.esc(value)
    return "met" if value else "not met"


def check_numbers(text: str, matrix: dict) -> int:
    found = list(MACRO.finditer(text))
    assert len(found) == text.count(r"\newcommand")
    for m in found:
        if not m["path"].startswith(("cells[", "comparisons[", "criteria[", "ablation[")):
            continue
        expected = printed(resolve(matrix, m["path"]), m["form"])
        cell = resolve(matrix, m["path"].split("]")[0] + "]") if m["form"] == "interval" else None
        if cell and (cell["interval_reason"] or {}).get("en", "").startswith("One held-out field"):
            expected = "no interval"  # the spec: a cell without interval says so, as the matrix does
        assert m["value"] == expected, m["name"]
    return len(found)


def test_every_macro_equals_its_matrix_path(built, src):
    text = (built[1] / "numbers.tex").read_text(encoding="utf-8")
    count = check_numbers(text, src.matrix)
    measured = sum(c["status"] == "measured" for c in src.matrix["cells"])
    assert count > 2 * measured
    for k in src.matrix["criteria"]:
        assert rf"\tslCriterion{numbers.camel(k['id'])}" in text
    assert r"\tslRatioCertifiedOverLorenzoFxGridEOneEThree" in text
    assert r"\tslOverheadCertifiedOverLorenzoFxGridEOneEThree" in text


def test_a_changed_matrix_value_changes_the_output(world, src, tmp_path):
    matrix = copy.deepcopy(src.matrix)
    cell = next(c for c in matrix["cells"] if c["method_id"] == "certified" and c["bound"] == "e1e-3")
    cell["bpv"] = {"median": 9.87, "ci_low": 9.5, "ci_high": 9.99}
    edited = tmp_path / "data" / "derived" / "matrix.json"
    formats.write_json(edited, matrix)
    other = Sources(edited)
    assert "9.87 [9.50, 9.99]" in report.tab_rate(other, "e1e-3")
    assert "9.87 [9.50, 9.99]" not in report.tab_rate(src, "e1e-3")
    assert "9.87 [9.50, 9.99]" in certified.tab_main(other)
    assert r"\tslBpvCertifiedFxGridEOneEThree}{9.87}" in numbers.write(other)


def test_the_same_inputs_give_the_same_bytes(built, world, roots_env, tmp_path):
    build_results.main(["--doc", "tesela-technical-report", "--matrix", str(world["matrix"]), "--out-root", str(tmp_path)])
    again = tmp_path / "tesela-technical-report" / "generated"
    for path in sorted(built[1].rglob("*")):
        if path.is_file():
            assert path.read_bytes() == (again / path.relative_to(built[1])).read_bytes(), path.name


# ---- what is absent -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("status,text", [("not-applicable", "not applicable"), ("not-measured", "not measured"),
                                         ("failed", "failed")])
def test_a_cell_that_is_not_measured_prints_its_status(src, status, text):
    cell = copy.deepcopy(src.cell(CASE, "certified", "e1e-3")) | {"status": status, "bpv": None}
    assert tables.rate_cell(cell) == text


def test_one_field_says_no_interval_and_one_run_is_marked(src):
    from pipeline.stats import ONE_FIELD, ONE_RUN
    cell = copy.deepcopy(src.cell(CASE, "certified", "e1e-3"))
    assert tables.rate_cell(cell | {"interval_reason": ONE_FIELD}).endswith("(no interval)")
    assert tables.rate_cell(cell | {"interval_reason": ONE_RUN}).endswith(tables.ONE_RUN_MARK)


def test_without_records_and_logs_the_outputs_are_skipped_by_name(world, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CAOS_DATA_ROOT", str(tmp_path / "empty"))
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    out = tmp_path / "out"
    stale = out / "tesela-technical-report" / "generated" / "figures" / "fig-streams.pdf"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")
    code = build_results.main(["--doc", "tesela-technical-report", "--matrix", str(world["matrix"]), "--out-root", str(out)])
    log = capsys.readouterr().out
    assert code == 3
    needs = ("tab-residual", "fig-fields", "fig-cert-overhead", "fig-lsq-excess", "fig-prefix-tightness",
             "fig-tess-ratio", "fig-streams", "fig-training")
    for name in needs:
        assert re.search(rf"skipped tesela-technical-report/{name}: missing \S", log), name
        assert not list(out.rglob(f"{name}.*")), name
    assert "(removed the earlier file)" in log
    assert (stale.parent.parent / "tables" / "tab-rate-e1e-3.tex").is_file()
    assert (stale.parent.parent / "numbers.tex").is_file()


def test_records_of_another_bake_are_refused(src):
    with pytest.raises(Missing, match="not those of the matrix"):
        cell = src.cells[(CASE, "certified", "e1e-3")]
        saved = cell["bpv"]
        cell["bpv"] = saved | {"median": saved["median"] + 1}
        try:
            src.records(CASE, "certified", "e1e-3")
        finally:
            cell["bpv"] = saved


def test_the_plain_fixture_matrix_writes_the_matrix_outputs(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CAOS_DATA_ROOT", raising=False)
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    matrix = FIXTURES / "data" / "derived" / "matrix.json"
    assert build_results.main(["--doc", "tesela-technical-report", "--matrix", str(matrix), "--out-root", str(tmp_path)]) == 3
    folder = tmp_path / "tesela-technical-report" / "generated"
    assert (folder / "numbers.tex").is_file() and (folder / "tables" / "tab-criteria.tex").is_file()
    check_numbers((folder / "numbers.tex").read_text(encoding="utf-8"), json.loads(matrix.read_text(encoding="utf-8")))
    assert "data root: CAOS_DATA_ROOT is not set" in capsys.readouterr().out


def test_prefix_tightness_is_drawn_for_every_leaf_and_prefix(src):
    fig = report.fig_prefix_tightness(src)
    (ax,) = [a for a in fig.axes if "one point a leaf" in a.get_xlabel()]
    drawn = sorted(y for line in ax.lines if not str(line.get_label()).startswith("_") for y in line.get_ydata())
    assert drawn == pytest.approx(sorted(LEAF_TIGHTNESS * 2), rel=1e-3)
    assert sum("one point a field" in a.get_xlabel() for a in fig.axes) == 2  # the records' panels stay
    matplotlib.pyplot.close(fig)


def test_a_bundle_without_the_leaf_arrays_is_named_as_missing(src, monkeypatch):
    plain = Sources(FIXTURES / "data" / "derived" / "matrix.json").bundle(CASE, "e1e-3")
    monkeypatch.setattr(src, "bundle", lambda case, bound: plain)
    with pytest.raises(Missing, match="tess.leaf"):
        report.fig_prefix_tightness(src)


# ---- series without colour ------------------------------------------------------------------------------------------------

def series_styles(fig):
    for ax in fig.axes:
        seen = [(ln.get_linestyle(), ln.get_marker(), ln.get_fillstyle()) for ln in ax.lines
                if not str(ln.get_label()).startswith("_")]
        yield seen


SERIES_FIGURES = ("fig_rd", "fig_pareto", "fig_spectrum", "fig_cert_overhead", "fig_lsq_excess",
                  "fig_prefix_tightness", "fig_tess_ratio", "fig_streams", "fig_training")


@pytest.mark.parametrize("name", SERIES_FIGURES)
def test_series_differ_without_colour(src, name):
    make = getattr(report, name)
    fig = make(src, CASE) if name == "fig_rd" else make(src)
    groups = list(series_styles(fig))
    assert any(groups)
    for seen in groups:
        assert len(set(seen)) == len(seen)
        assert all(marker not in ("None", "", None) for _, marker, _ in seen)
    matplotlib.pyplot.close(fig)


def test_the_first_forty_eight_series_differ():
    from results import figures
    seen = [tuple(figures.style(i, line=False)[k] for k in ("marker", "fillstyle")) for i in range(48)]
    assert len(set(seen)) == 48


def test_era5_is_labelled_as_not_counted():
    from results import figures
    assert figures.case_label("era5") == "era5 (measured, not counted)"


# ---- the two manuscripts ---------------------------------------------------------------------------------------------------

M1, M2 = "certified-conservative-recovery", "bound-targeted-tessellation"
M1_TABLES = ("tab-main", "tab-bases", "tab-platforms", "tab-ablation", "tab-tolerance", "tab-hypotheses", "tab-price",
             "tab-checks")
M1_FIGURES = ("fig-overhead", "fig-ratio-tightened", "fig-lsq-excess", "fig-integral-errors", "fig-offset-sweep",
              "fig-tolerance", "fig-conserving-share")
M2_TABLES = ("tab-main", "tab-criteria", "tab-ablation", "tab-guard", "tab-prefix", "tab-attribution", "tab-kept",
             "tab-contexts", "tab-hypotheses", "tab-published")
M2_FIGURES = ("fig-ratio", "fig-tree", "fig-levels", "fig-prefix", "fig-era5", "fig-rd", "fig-classes")
BOUNDS = ("e1e-2", "e1e-3")


@pytest.fixture(scope="module")
def manuscripts(world, roots_env, tmp_path_factory):
    out = tmp_path_factory.mktemp("manuscripts")
    args = ["--matrix", str(world["matrix"]), "--out-root", str(out)]
    assert causal_contexts.main(args) == 0
    codes = {doc: build_results.main(["--doc", doc, *args]) for doc in (M1, M2)}
    return codes, {doc: out / doc / "generated" for doc in (M1, M2)}


def read(manuscripts, doc, name):
    return (manuscripts[1][doc] / "tables" / f"{name}.tex").read_text(encoding="utf-8")


def lines_of(text, *starts):
    prefix = " & ".join(starts) + " & "
    return [[c.strip() for c in ln.removesuffix(r" \\").split(" & ")] for ln in text.splitlines() if ln.startswith(prefix)]


def one(text, *starts):
    (found,) = lines_of(text, *starts)
    return found


def recs(src, method, bound):
    return {r["sample_id"]: r for r in src.records(CASE, method, bound)}


def median_ratio(src, a, b, bound):
    left, right = recs(src, a, bound), recs(src, b, bound)
    return float(np.median([left[s]["payload_bits"] / right[s]["payload_bits"] for s in left]))


def ratio_of(src, a, b, bound):
    return tables.fmt(src.comparison(CASE, bound, a, b)["median_ratio"])


def test_every_output_of_the_manuscripts_is_written(manuscripts):
    codes, folders = manuscripts
    assert codes == {M1: 0, M2: 0}
    for doc, names, figs in ((M1, M1_TABLES, M1_FIGURES), (M2, M2_TABLES, M2_FIGURES)):
        assert (folders[doc] / "numbers.tex").is_file()
        for name in names:
            check_table((folders[doc] / "tables" / f"{name}.tex").read_text(encoding="utf-8"))
        for name in figs:
            data = (folders[doc] / "figures" / f"{name}.pdf").read_bytes()
            assert data.startswith(b"%PDF") and b"/CreationDate" not in data, name
            assert len(re.findall(rb"/Type\s*/Page(?![s\w])", data)) == 1, name


def test_certified_main_table_equals_the_matrix(manuscripts, src):
    text = read(manuscripts, M1, "tab-main")
    for method in ("certified", "lsq-projection", "tightened-bound", "running-budget", "restore", "lorenzo"):
        cell = src.cell(CASE, method, "e1e-3")
        row = one(text, CASE, names(src, method))
        assert row[2:] == [f"{cell['n']} ({cell['n_runs']})", expected_rate(cell), tables.fmt(cell["max_err_over_eps"]),
                           tables.fmt(cell["integral_err_over_tau"])], method


def test_bases_table_equals_the_comparisons(manuscripts, src):
    text = read(manuscripts, M1, "tab-bases")
    for bound in BOUNDS:
        row = one(text, CASE, bound, names(src, "certified-classes"))
        assert row[3] == ratio_of(src, "certified-classes", "lorenzo-classes", bound)
        assert row[4] == tables.p_cell(src.comparison(CASE, bound, "certified-classes", "lorenzo-classes"))
        assert row[5] == ratio_of(src, "certified-classes", "lorenzo", bound)
        assert one(text, CASE, bound, names(src, "certified-sz3"))[5] == "not compared"


def test_platform_table_of_the_recovery_counts_the_fields_decoded(manuscripts, src):
    row = one(read(manuscripts, M1, "tab-platforms"), names(src, "certified"))
    cells = [src.cell(CASE, "certified", b) for b in BOUNDS]
    assert row[1] == "2"
    assert row[2] == tables.fmt(max(c["decoders"]["cpu"] for c in cells))
    assert row[-3:] == [str(sum(c["n"] for c in cells)), "0", "0"]


def test_certified_ablation_table(manuscripts, src):
    text = read(manuscripts, M1, "tab-ablation")
    block = next(a for a in src.matrix["ablation"] if a["group"] == "projection")
    for row in block["rows"]:
        line = one(text, CASE, names(src, row["method_id"]))
        assert line[2] == f"{row['n']} ({row['n_runs']})"
        assert line[3] == f"{tables.fmt(row['bits']['median'])} {tables.interval(row['bits'])}"
    assert one(text, CASE, names(src, "certified-beta-fixed"))[5] == ratio_of(src, "certified-beta-fixed",
                                                                            "certified-projection", "e1e-3")
    share = src.cell(CASE, "certified", "e1e-3")["conservation"]["offset_share"]
    (offsets,) = [ln for ln in text.splitlines() if ln.startswith(f"{CASE} & ") and ln.count("&") == 2]
    per_region = np.median([r["conservation"]["offset_bits"] / 4 for r in src.records(CASE, "certified", "e1e-3")])
    assert offsets.removesuffix(r" \\").split(" & ")[1:] == [tables.fmt(per_region), tables.fmt(share)]


def test_tolerance_table_equals_the_sweep(manuscripts, src):
    sweep = src.tolerance()
    text = read(manuscripts, M1, "tab-tolerance")
    for method in sweep["methods"]:
        row = one(text, CASE, tables.esc(src.label(method)))
        for share, value in zip(sorted(sweep["shares"], reverse=True), row[3:]):
            (point,) = [p for p in sweep["points"] if (p["method_id"], p["share"]) == (method, share)]
            assert value == ("not measured" if point["ratio_vs_lorenzo"] is None else tables.fmt(point["ratio_vs_lorenzo"]))


def test_certified_hypotheses_are_read_from_the_criteria(manuscripts, src):
    text = read(manuscripts, M1, "tab-hypotheses")
    criteria = {k["id"]: k for k in src.matrix["criteria"]}
    for label, cid in certified.HYPOTHESES:
        k = criteria[cid]
        row = next(r for r in lines_of(text, label) if r[1] == tables.esc(k["statement"]["en"]))
        assert row[2] == tables.esc(k["measured"]["en"]) and row[3] == ("met" if k["met"] else "not met")
    worst = max((c for c in src.matrix["comparisons"] if (c["method_a"], c["method_b"]) == ("certified", "lorenzo")),
                key=lambda c: c["median_ratio"])
    row = next(r for r in lines_of(text, "H3"))
    assert row[4] == f"{CASE} at {worst['bound']}: {tables.fmt(worst['median_ratio'])}"


def test_price_and_checks_tables(manuscripts, src):
    price = read(manuscripts, M1, "tab-price")
    for bound in BOUNDS:
        row = one(price, CASE, bound)
        assert row[3].startswith(ratio_of(src, "certified", "lorenzo-offsets", bound))
        assert row[4] == tables.fmt(median_ratio(src, "certified", "certified-smallest-error", bound))
    assert "reported, no limit" in one(price, CASE, "e1e-2")[3]
    checks = read(manuscripts, M1, "tab-checks")
    row = one(checks, "Cheapest conserving offset", names(src, "certified-smallest-error"))
    violations = sum(x["payload_bits"] > recs(src, "certified-smallest-error", b)[s]["payload_bits"]
                     for b in BOUNDS for s, x in recs(src, "certified", b).items())
    assert row[2:] == ["6", str(violations)]
    assert len(lines_of(checks, "Automatic choice in the projection")) == 4


def test_certified_numbers(manuscripts, src):
    text = (manuscripts[1][M1] / "numbers.tex").read_text(encoding="utf-8")
    check_numbers(text, src.matrix)
    for name in (r"\tslCriterionCertifiedOverhead", r"\tslRatioCertifiedOverLorenzoFxGridEOneEThree",
                 r"\precisionDescriptionsSetField", r"\precisionBeyondSingleProcessorTesela",
                 r"\tslCheckViolationsCertifiedSmallestError", r"\tslRatioCertifiedOverSmallestErrorFxGridEOneEThree"):
        assert name + "}" in text, name
    assert r"\precisionDescriptionsVqvae" not in text


def test_tessellation_main_table(manuscripts, src):
    text = read(manuscripts, M2, "tab-main")
    for bound in BOUNDS:
        row = one(text, CASE, bound, names(src, "set-field"))
        found = src.comparison(CASE, bound, "tessellation", "set-field")
        assert row[3] == f"{found['n']} ({found['n_runs']})"
        for column, method in ((4, "set-field"), (5, "tessellation")):
            own = src.records(CASE, method, bound)
            value = bootstrap_ci([float(r["payload_bits"]) for r in own], [r["run"] for r in own])
            assert row[column] == f"{tables.fmt(value['median'])} {tables.interval(value)}"
        assert row[6] == tables.fmt(found["median_ratio"])
        assert row[7] == tables.p_cell(found).split(" (")[0]
    assert one(text, CASE, "e1e-3", names(src, "set-field-p8"))[6] == tables.fmt(
        median_ratio(src, "tessellation", "set-field-p8", "e1e-3"))


def test_tessellation_criteria_ablation_guard_prefix(manuscripts, src):
    criteria = read(manuscripts, M2, "tab-criteria")
    ids = ("tessellation-rate", "tessellation-prefix-bounds", "tessellation-bound-tightness")
    for k in src.matrix["criteria"]:
        assert (tables.esc(k["measured"]["en"]) in criteria) == (k["id"] in ids)
    ablation = read(manuscripts, M2, "tab-ablation")
    row = one(ablation, CASE, names(src, "tessellation-no-symbols"))
    assert row[5] == ratio_of(src, "tessellation-no-symbols", "tessellation", "e1e-3")
    guard = one(read(manuscripts, M2, "tab-guard"), CASE, "e1e-3", names(src, "tessellation"))
    assert guard[4] == tables.fmt(1 / 3) and guard[5] == "16: 1"
    own = src.records(CASE, "tessellation", "e1e-3")
    over = [min(c["payload_bits"] for c in r["guard"]["candidates"] if c["tree"] == "pruned") / r["payload_bits"]
            for r in own]
    assert guard[6] == tables.fmt(float(np.median(over)))
    assert one(read(manuscripts, M2, "tab-guard"), CASE, "e1e-3", names(src, "tesela"))[6] == "not recorded"
    prefix = one(read(manuscripts, M2, "tab-prefix"), CASE, "e1e-3", names(src, "tessellation"))
    assert prefix[4:] == ["0", tables.fmt(1.11), tables.fmt(src.cell(CASE, "tessellation", "e1e-3")["symbols_share"])]


def test_attribution_kept_and_contexts_tables(manuscripts, src):
    text = read(manuscripts, M2, "tab-attribution")
    row = one(text, CASE)
    for value, method in zip(row[2:], tessellation.ATTRIBUTION):
        assert value.startswith(ratio_of(src, method, "lorenzo", "e1e-3") + " [")
    kept = one(read(manuscripts, M2, "tab-kept"), CASE, "e1e-3")
    assert kept[3] == tables.fmt(src.cell(CASE, "tessellation", "e1e-3")["symbols_share"])
    assert kept[4:6] == [tables.fmt(2 / 3), tables.fmt(1 / 3)]  # the kept candidate is priced on integers in two fields
    assert kept[6] == ratio_of(src, "tessellation", "lorenzo-classes", "e1e-3")
    doc = json.loads((manuscripts[1][M2] / "contexts.json").read_text(encoding="utf-8"))
    (entry,) = [e for e in doc["cases"] if e["bound"] == "e1e-3"]
    row = one(read(manuscripts, M2, "tab-contexts"), CASE, "e1e-3")
    assert row[2] == "3 (3)"
    for value, key in zip(row[3:], ("contexts_over_plain", "tree_over_plain", "contexts_over_tree")):
        assert value == f"{tables.fmt(entry[key]['median'])} {tables.interval(entry[key])}"


def test_tessellation_hypotheses_and_published_tables(manuscripts, src):
    text = read(manuscripts, M2, "tab-hypotheses")
    criteria = {k["id"]: k for k in src.matrix["criteria"]}
    for label, cid in tessellation.HYPOTHESES:
        row = one(text, label, tables.esc(criteria[cid]["statement"]["en"]))
        assert row[2] == tables.esc(criteria[cid]["measured"]["en"])
        assert row[3] == ("met" if criteria[cid]["met"] else "not met")
    rho_r, rho_t = (src.comparison(CASE, "e1e-3", m, "lorenzo")["median_ratio"] for m in ("lorenzo-classes", "tessellation"))
    share = "no gain" if rho_t >= 1 else tables.fmt((1 - rho_r) / (1 - rho_t))
    assert one(text, CASE, "e1e-3")[2:] == [tables.fmt(rho_r), tables.fmt(rho_t), share]
    published = read(manuscripts, M2, "tab-published")
    for bound, method, value in published_rows(published, src):
        assert value == any_cell(src, CASE, method, bound, "bpv"), (bound, method)
    assert "not applicable" in published and "not measured" in published


def published_rows(text, src):
    ids = {names(src, m): m for m in src.methods}
    bound = None
    for line in text.splitlines():
        found = re.search(r"at (e1e-[0-9])", line)
        if found:
            bound = found.group(1)
        cells = [c.strip() for c in line.removesuffix(r" \\").split(" & ")]
        if len(cells) > 1 and cells[0] in ids:
            yield bound, ids[cells[0]], cells[1]


def test_tessellation_numbers(manuscripts, src):
    rho_r, rho_t = (src.comparison(CASE, "e1e-3", m, "lorenzo")["median_ratio"] for m in ("lorenzo-classes", "tessellation"))
    share = "no gain" if rho_t >= 1 else tables.fmt((1 - rho_r) / (1 - rho_t))
    assert rf"\tslGainShareFxGridEOneEThree}}{{{share}}}" in (manuscripts[1][M2] / "numbers.tex").read_text(encoding="utf-8")
    text = (manuscripts[1][M2] / "numbers.tex").read_text(encoding="utf-8")
    check_numbers(text, src.matrix)
    for name in (r"\tslCriterionResidualCodingShare", r"\tslGainShareFxGridEOneEThree",
                 r"\precisionDescriptionsTessellation", r"\precisionDescriptionsTesela",
                 r"\tslContextsOverTreeFxGridEOneEThree", r"\tslGuardFixedShareTessellationFxGridEOneEThree"):
        assert name + "}" in text, name


def test_causal_contexts_counts_the_tables_and_the_engine_coder(manuscripts, src):
    from teselado import codecs
    doc = json.loads((manuscripts[1][M2] / "contexts.json").read_text(encoding="utf-8"))
    (entry,) = [e for e in doc["cases"] if e["bound"] == "e1e-3"]
    record_, values = src.field(CASE, SAMPLE)
    eps = 0.001 * (record_["stats"]["max"] - record_["stats"]["min"])
    from teselado.domain import Domain
    plain = codecs.get("lorenzo", residual_coding="plain").encode(values, Domain.grid((32, 32)), eps)
    first = entry["fields"][0]
    assert first["plain_bytes"] == len(plain.stream("residual"))
    assert first["contexts_bytes"] <= first["plain_bytes"]  # one bin is the plain table
    assert entry["contexts_over_plain"]["median"] == pytest.approx(first["contexts_bytes"] / first["plain_bytes"])


def test_the_contexts_of_a_value_use_only_values_before_it():
    rng = np.random.default_rng(0)
    symbols = rng.integers(-5, 6, size=(12, 14))
    base = causal_contexts.activity(symbols).reshape(-1)
    for at in (0, 37, 100):
        changed = symbols.copy().reshape(-1)
        changed[at:] += 9
        assert np.array_equal(causal_contexts.activity(changed.reshape(symbols.shape)).reshape(-1)[:at + 1], base[:at + 1])


def test_the_regions_of_a_domain_match_the_engine():
    from teselado import certify
    from teselado.domain import Domain
    points = np.random.default_rng(1).random((5000, 2))
    assert certified.n_regions("mesh2d", None, 5000) == certify.regions_for(Domain.pointcloud(points), "blocks", 16)[1]
    assert certified.n_regions("grid", [32, 40], 1280) == certify.regions_for(Domain.grid((32, 40)), "blocks", 16)[1]


def test_the_region_errors_of_the_recovery_hold_the_tolerance(src):
    at_zero, taken = certified.region_errors_of(src.bundle(CASE, "e1e-3"))
    assert np.all(taken <= 1.0) and len(at_zero) == len(taken) == 4


def test_a_mesh_tree_is_drawn_by_its_leaf_boundaries():
    class Mesh:
        doc = {"domain": {"kind": "mesh2d"}, "case_id": "m", "variable": {"name": "p", "unit": "u"}}
        arrays = {"points": np.array([[0, 0], [1, 0], [0, 1], [1, 1]], float), "cells": np.array([[0, 1, 2], [1, 3, 2]]),
                  "tess.leaf": np.array([0, 0, 1, 1]), "truth": np.arange(4.0)}

        def array(self, name):
            return self.arrays[name]

        def __contains__(self, name):
            return name in self.arrays

    segments = tessellation.leaf_boundaries(Mesh())
    assert len(segments) == 3  # edges 0-2, 1-2 and 1-3 join two leaves


M_SERIES = [("certified", n) for n in ("fig_overhead", "fig_ratio_tightened", "fig_lsq_excess", "fig_integral_errors",
                                       "fig_offset_sweep", "fig_tolerance", "fig_conserving_share")] + [
    ("tessellation", n) for n in ("fig_ratio", "fig_prefix", "fig_rd", "fig_era5", "fig_levels")]


@pytest.mark.parametrize("module,name", M_SERIES)
def test_manuscript_series_differ_without_colour(src, module, name):
    fig = getattr({"certified": certified, "tessellation": tessellation}[module], name)(src)
    groups = list(series_styles(fig))
    assert any(groups)
    for seen in groups:
        assert len(set(seen)) == len(seen)
        assert all(marker not in ("None", "", None) for _, marker, _ in seen)
    matplotlib.pyplot.close(fig)


def test_without_records_the_manuscripts_skip_by_name_and_keep_the_matrix_outputs(world, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CAOS_DATA_ROOT", str(tmp_path / "empty"))
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    args = ["--matrix", str(world["matrix"]), "--out-root", str(tmp_path / "out")]
    assert build_results.main(["--doc", M1, *args]) == 3
    assert build_results.main(["--doc", M2, *args]) == 3
    log = capsys.readouterr().out
    for name in ("tab-checks", "tab-price", "fig-overhead", "fig-conserving-share"):
        assert re.search(rf"skipped {M1}/{name}: missing \S", log), name
    for name in ("tab-main", "tab-guard", "fig-ratio"):
        assert re.search(rf"skipped {M2}/{name}: missing \S", log), name
    assert re.search(rf"skipped {M2}/tab-contexts: missing .*causal_contexts", log)
    assert (tmp_path / "out" / M1 / "generated" / "tables" / "tab-hypotheses.tex").is_file()
    assert (tmp_path / "out" / M2 / "generated" / "tables" / "tab-published.tex").is_file()


def test_the_plain_fixture_writes_what_it_can_for_every_document(tmp_path, monkeypatch, capsys):
    """The command of the run on the committed fixture matrix, for every document."""
    monkeypatch.delenv("CAOS_DATA_ROOT", raising=False)
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    matrix = FIXTURES / "data" / "derived" / "matrix.json"
    code = build_results.main(["--doc", "all", "--matrix", str(matrix), "--out-root", str(tmp_path)])
    print(f"exit {code}")
    print(capsys.readouterr().out)
    assert code == 3
    for doc in (M1, M2, "tesela-technical-report"):
        assert (tmp_path / doc / "generated" / "numbers.tex").is_file()


def test_the_header_table_gives_the_median_size_in_bytes_and_in_bits_per_value(built, src):
    text = (built[1] / "tables" / "tab-header.tex").read_text(encoding="utf-8")
    cell = src.cell(CASE, "lorenzo", "e1e-3")
    bits = 8 * cell["header_bytes"] / src.manifest(CASE)["domain"]["n_values"]
    assert row_of(text, src.name("lorenzo"))[1] == f"{tables.fmt(cell['header_bytes'])} ({tables.fmt(bits)})"


def test_the_ratio_with_the_header_counts_both_parts_of_every_description(built, src):
    text = (built[1] / "numbers.tex").read_text(encoding="utf-8")
    sizes = {}
    for method in ("certified", "lorenzo"):
        rows = src.records(CASE, method, "e1e-3")
        sizes[method] = [r["payload_bits"] + 8 * r["header_bytes"] for r in rows]
        assert rf"\tslHeader{numbers.camel(method)}FxGridEOneEThree}}{{" in text
    expected = float(np.median([a / b for a, b in zip(sizes["certified"], sizes["lorenzo"])]))
    assert rf"\tslWholeRatioCertifiedOverLorenzoFxGridEOneEThree}}{{{tables.fmt(expected)}}}" in text


def test_records_without_their_header_give_no_ratio(src, monkeypatch):
    rows = [{k: v for k, v in r.items() if k != "header_bytes"} for r in src.records(CASE, "lorenzo", "e1e-3")]
    monkeypatch.setattr(src, "records", lambda *a: rows)
    assert numbers.whole_sizes(src, CASE, "lorenzo", "e1e-3") is None
    assert "tslWholeRatio" not in numbers.write(src)


def test_a_header_size_the_matrix_lacks_prints_a_dash(src, monkeypatch):
    cell = dict(src.cell(CASE, "lorenzo", "e1e-3"))
    cell.pop("header_bytes")
    monkeypatch.setitem(src.cells, (CASE, "lorenzo", "e1e-3"), cell)
    assert row_of(report.tab_header(src), src.name("lorenzo"))[1] == "-"


@pytest.mark.parametrize("value,text", [(1.0004, "1.0004"), (1.004, "1.004"), (1.0000000001, "1.0000000001"), (1.0, "1.00"),
                                        (0.99998, "1.00"), (1.2, "1.20"), (7.68, "7.68"), (0.5, "0.500")])
def test_a_ratio_above_the_limit_never_prints_as_one(value, text):
    assert tables.limit_ratio(value) == text


def test_the_tables_of_ratios_to_a_limit_print_a_violation(src, monkeypatch):
    over = {"max_err_over_eps": 1.0004, "integral_err_over_tau": 1.0002, "decoders": {"cpu": 1.0004, "cuda": None, "browser": None},
            "decoders_integral": {"cpu": 1.0002, "cuda": None, "browser": None}}
    for bound in src.bounds:
        cell = src.cell(CASE, "lorenzo", bound)
        if cell is not None:
            monkeypatch.setitem(src.cells, (CASE, "lorenzo", bound), {**cell, **over})
    monkeypatch.setattr(src, "matrix", {**src.matrix, "cells": list(src.cells.values())})
    assert "1.0004" in report.tab_bound(src) and "1.0002" in report.tab_integrals(src)
    platforms = tables.platform_table(src, ["lorenzo"])
    assert "1.0004" in platforms and "1.0002" in platforms
    assert certified._value(src.cell(CASE, "lorenzo", "e1e-3"), "max_err_over_eps") == "1.0004"
