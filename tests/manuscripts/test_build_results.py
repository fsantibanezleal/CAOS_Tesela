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
from pipeline.stats import bootstrap_ci, compare  # noqa: E402
from results import numbers, report, tables  # noqa: E402
from results.sources import Missing, Sources  # noqa: E402

FIXTURES = ROOT / "docs" / "contracts" / "fixtures"
EXAMPLES = ROOT / "docs" / "contracts" / "examples"
CASE, SAMPLE = "fx-grid", "test-0000"
RUNS = ("00-0000", "00-0001", "00-0002")
EXTRA = ("sz3", "sperr", "certified-sz3", "set-field", "tessellation", "tesela", "vqvae")
TABLES = ("tab-cases", "tab-contracts", "tab-ladder", "tab-rate-e1e-3", "tab-rate-all", "tab-bound", "tab-integrals",
          "tab-accuracy", "tab-accuracy-all", "tab-criteria", "tab-platforms", "tab-timing", "tab-learned",
          "tab-residual")
FIGURES = ("fig-fields", "fig-rd-fx-grid", "fig-pareto", "fig-spectrum", "fig-cert-overhead", "fig-lsq-excess",
           "fig-tess-tree", "fig-prefix-tightness", "fig-tess-ratio", "fig-streams", "fig-classes", "fig-training")
LEAF_TIGHTNESS = (1.1, 1.2, 1.3)
FACTORS = {"lorenzo": 1.0, "lorenzo-classes": 0.93, "certified": 1.02, "set-field": 1.4, "tessellation": 1.1}


def interval(values):
    return bootstrap_ci(values, list(RUNS))


def record(method: str, bound: str, i: int, bits: int) -> dict:
    row = formats.read_json(EXAMPLES / "result-record.json")
    row.update(method_id=method, bound=bound, sample_id=f"test-000{i}", run=RUNS[i], payload_bits=bits, bpv=bits / 1024,
               max_err_over_eps=0.9 + 0.01 * i, stream_bits={"residual": bits - 32, "offsets": 32})
    if method in ("tessellation", "tesela"):
        row["prefixes"] = [{"level": q, "bits": 100 * q, "max_err_over_eps": 2.0 / q, "bound_over_eps": 2.4 / q,
                            "violations": 0, "tightness": 1.1 + 0.01 * i} for q in (1, 2)]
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
    template = next(c for c in matrix["cells"] if c["method_id"] == "lorenzo")
    present = {c["method_id"] for c in matrix["cells"]}
    for method in EXTRA:
        if method not in present:
            matrix["cells"].append(copy.deepcopy(template) | {"method_id": method, "conservation": None})
            m = methods_mod.get(method)
            matrix["methods"].append({"method_id": method, "name": m.name, "family": m.family, "domains": list(m.domains),
                                      "conservation": m.conservation, "model_bytes": 4341760 if m.learned else 0,
                                      "reference": m.reference})
    matrix["bounds"] = [{"tag": "e1e-2", "bound_rel": 0.01}, {"tag": "e1e-3", "bound_rel": 0.001}]
    records: dict[tuple[str, str], list[dict]] = {}
    for cell in list(matrix["cells"]):
        matrix["cells"].append(copy.deepcopy(cell) | {"bound": "e1e-2"})
    for k, cell in enumerate(matrix["cells"]):
        if cell["status"] != "measured":
            continue
        method, bound = cell["method_id"], cell["bound"]
        middle = int(1024 * (2.0 if bound == "e1e-2" else 3.0) * FACTORS.get(method, 1.0 + 0.001 * (k % 40)))
        rows = records[(method, bound)] = [record(method, bound, i, middle + 50 * (i - 1)) for i in range(3)]
        cell.update(n=3, n_runs=3, bpv=interval([r["bpv"] for r in rows]), interval_reason=None,
                    encode_ms={"median": 1500.0, "ci_low": 1400.0, "ci_high": 1600.0},
                    decode_ms={"median": 250.0, "ci_low": 240.0, "ci_high": 260.0})
        if method == "vqvae":
            cell["model"] = {"key": "vqvae", "weights_sha256": "a" * 64, "bytes": 4341760}
            cell["learned_stats"] = {"codebook_size": 256, "codebook_usage": {"median": 0.5, "ci_low": 0.4, "ci_high": 0.6},
                                     "perplexity": {"median": 90.0, "ci_low": 80.0, "ci_high": 100.0}}
        if method == "lorenzo-classes":
            cell["residual_classes"] = {"share_with_classes": 1.0, "differences_share": 0.0,
                                        "n_classes": {"min": 3, "max": 3}, "n_leaves": 7.0, "map_share": 0.02}
    matrix["comparisons"] = []
    for a, b in (("lorenzo-classes", "lorenzo"), ("certified", "lorenzo"), ("certified-sz3", "sz3"),
                 ("tessellation", "set-field")):
        for bound in ("e1e-2", "e1e-3"):
            found = compare(CASE, bound, a, records[(a, bound)], b, records[(b, bound)])
            found["max_ratio"] = 1.2
            matrix["comparisons"].append(found)
    matrix["ablation"] = []
    contract.require(matrix, "method-matrix")
    formats.write_json(derived / "matrix.json", matrix)
    for bound in ("e1e-3", "e1e-2"):
        extend_bundle(derived, bound)
    for (method, bound), rows in records.items():
        for row in rows:
            contract.require(row, "result-record")
            formats.append_jsonl(data / "tesela" / "results" / CASE / method / f"{bound}.jsonl", row)
    shutil.copytree(FIXTURES / "fields", data / "tesela" / "fields")
    (tree / "data-pipeline" / "config").mkdir(parents=True)
    formats.write_json(tree / "data-pipeline" / "config" / "selection.json",
                       {"cases": {CASE: {"rows": {"set-field": {"chosen": {"key": "set-field-p16"}}}}}})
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


@pytest.mark.parametrize("name", TABLES)
def test_table_is_a_booktabs_tabular_without_a_float(built, name):
    text = (built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8")
    assert r"\begin{tabular}" in text and r"\toprule" in text and r"\bottomrule" in text
    assert r"\begin{table}" not in text and r"\caption" not in text
    assert "\u2014" not in text
    assert not re.search(r"state of the art|SOTA|BS-[0-9]|\bC-[0-7]\b|\bS-[1-7]\b", text, flags=re.I)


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


@pytest.mark.parametrize("name,key,scale", [("tab-rate-e1e-3", "bpv", 1.0), ("tab-timing", "encode_ms", 1e-3),
                                            ("tab-accuracy", "rel_l2_weighted", 1.0)])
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
    """``(block title, case or None, method id, cell)`` of every cell of the method-by-case blocks of a table."""
    ids = {tables.esc(src.name(m)): m for m in src.methods}
    title, cases = "", []
    for line in text.splitlines():
        if line.startswith(r"\textbf{"):
            title = line
        if " & " not in line:
            continue
        cells = [c.strip() for c in line.removesuffix(r" \\").split(" & ")]
        if cells[0] == "Method":
            cases = [c.split(" (")[0] for c in cells[1:]]
        elif cells[0] in ids:
            for case, value in zip(cases, cells[1:]):
                if case:
                    yield title, case, ids[cells[0]], value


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


KEY_OF_TITLE = (("Bits per value", "bpv", 1.0), ("Weighted relative", "rel_l2_weighted", 1.0),
                ("Share of the wavenumbers", "spectrum_kept", 1.0), ("Relative $L_2$", "rel_l2", 1.0),
                ("PSNR", "psnr", 1.0), ("Encode time", "encode_ms", 1e-3), ("Decode time", "decode_ms", 1e-3))


@pytest.mark.parametrize("name", ["tab-rate-e1e-3", "tab-rate-all", "tab-accuracy", "tab-accuracy-all", "tab-timing"])
def test_every_cell_of_a_method_by_case_table_equals_the_matrix(built, src, name):
    checked = 0
    for title, case, method, value in data_rows((built[1] / "tables" / f"{name}.tex").read_text(encoding="utf-8"), src):
        key, scale = ("bpv", 1.0) if not title else next((k, f) for t, k, f in KEY_OF_TITLE if t in title)
        found = re.search(r"e1e-[0-9]", title)
        bound = found.group(0) if found else "e1e-3"
        assert value == any_cell(src, case, method, bound, key, scale), (name, case, method, bound, key)
        checked += 1
    assert checked >= len(src.methods)


def test_every_cell_of_the_worst_value_tables_equals_the_matrix(built, src):
    folder = built[1] / "tables"

    def worst(case, method, key):
        return tables.fmt(max(src.cell(case, method, b)[key] for b in src.bounds))

    bound_rows = list(data_rows((folder / "tab-bound.tex").read_text(encoding="utf-8"), src))
    assert len(bound_rows) == len(src.methods)
    for _, case, method, value in bound_rows:
        assert value == f"{worst(case, method, 'max_err_over_eps')} (0/0)", method
    integrals_rows = list(data_rows((folder / "tab-integrals.tex").read_text(encoding="utf-8"), src))
    assert len(integrals_rows) == len(src.methods)
    for _, case, method, value in integrals_rows:
        assert value == worst(case, method, "integral_err_over_tau"), method
    integrals = (folder / "tab-integrals.tex").read_text(encoding="utf-8")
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


def test_the_contract_table_holds_every_contract_of_the_catalog(built, src):
    text = (built[1] / "tables" / "tab-contracts.tex").read_text(encoding="utf-8")
    rows = src.catalog_rows()
    assert len(rows) == 14
    for r in rows:
        assert row_of(text, tables.esc(r["id"]))[1] == r["version"]


def test_the_case_ladder_learned_and_criteria_tables(built, src):
    folder = built[1] / "tables"
    case = row_of((folder / "tab-cases.tex").read_text(encoding="utf-8"), "fx-grid")
    assert case[2] == "MIT" and case[5] == r"32$\times$32" and case[7] == "1"
    ladder = row_of((folder / "tab-ladder.tex").read_text(encoding="utf-8"), names(src, "set-field"))
    assert "key=set-field-p16" in ladder[2] and ladder[3] == "teselado.learned.setfield"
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
    assert "9.87 [9.50, 9.99]" in report.tab_rate_main(other)
    assert "9.87 [9.50, 9.99]" not in report.tab_rate_main(src)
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


def test_the_two_manuscripts_are_named_as_absent(world, roots_env, tmp_path, capsys):
    for doc in ("certified-conservative-recovery", "bound-targeted-tessellation"):
        assert build_results.main(["--doc", doc, "--matrix", str(world["matrix"]), "--out-root", str(tmp_path)]) == 3
        assert f"skipped {doc}" in capsys.readouterr().out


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
