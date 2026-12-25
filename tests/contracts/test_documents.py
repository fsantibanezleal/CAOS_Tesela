"""Producer-side tests of the document contracts (catalog rows method-matrix, case-index, case-manifest, case-bundle,
recovery-fixture, and the provider tree): every document of the committed bake, of a fresh sandbox bake and of the provider
tree validates against its schema file (docs/contracts/schemas/) and obeys the rules a schema cannot state. The consumer and
swap side is frontend/src/lib/contract.test.ts, which runs the same assertions on the same roots."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import contract_schemas as cs
import numpy as np
import pytest
from openapi_spec_validator import validate
from pipeline import fixtures

BAKE = cs.DERIVED_ROOTS["bake"]
FIXTURE = cs.DERIVED_ROOTS["fixture"]


def read_array(root: Path, doc: dict, name: str) -> np.ndarray:
    a = next(x for x in doc["arrays"] if x["name"] == name)
    raw = (root / doc["binary"]["path"]).read_bytes()[a["offset"]: a["offset"] + a["bytes"]]
    return np.frombuffer(raw, dtype=np.dtype(a["dtype"]).newbyteorder("<")).reshape(a["shape"])


def binary_errors(root: Path, doc: dict, who: str) -> list[str]:
    """The size, the hash, the alignment and the layout of the arrays of a bundle or a recovery fixture."""
    out: list[str] = []
    path = root / doc["binary"]["path"]
    if not path.is_file():
        return [f"{who}: missing {path}"]
    data = path.read_bytes()
    if len(data) != doc["binary"]["bytes"]:
        out.append(f"{who}: binary.bytes {doc['binary']['bytes']} differs from the file size {len(data)}")
    if hashlib.sha256(data).hexdigest() != doc["binary"]["sha256"]:
        out.append(f"{who}: binary.sha256 differs from the file")
    spans = sorted((a["offset"], a["offset"] + a["bytes"], a["name"]) for a in doc["arrays"])
    for a in doc["arrays"]:
        n = int(np.prod(a["shape"])) * np.dtype(a["dtype"]).itemsize
        if a["offset"] % 8:
            out.append(f"{who}: array {a['name']} offset {a['offset']} is not a multiple of 8")
        if a["bytes"] != n:
            out.append(f"{who}: array {a['name']} has {a['bytes']} bytes, its shape and dtype make {n}")
    for (s0, e0, n0), (s1, _e1, n1) in zip(spans, spans[1:]):
        if e0 > s1:
            out.append(f"{who}: arrays {n0} and {n1} overlap")
    if spans and spans[-1][1] > len(data):
        out.append(f"{who}: array {spans[-1][2]} ends beyond the file")
    return out


def cross_field_errors(root: Path) -> list[str]:
    """Every departure from the schemas and from the rules they cannot state, for the documents under ``root`` (a
    data/derived layout): index, manifests, bundles, recovery fixtures, matrix. A missing document is an error naming its path."""
    out: list[str] = []
    index_path = root / "manifests" / "index.json"
    if not index_path.is_file():
        return [f"missing {index_path}"]
    index = cs.load_json(index_path)
    out += [f"index {e}" for e in cs.errors("case-index", index)]
    ids = [c.get("case_id") for c in index.get("cases", [])]
    if index.get("n_cases") != len(ids):
        out.append(f"index: n_cases={index.get('n_cases')} but {len(ids)} entries")
    if index.get("default_case") not in ids:
        out.append(f"index: default_case {index.get('default_case')!r} is not an entry")
    if ids != sorted(ids):
        out.append("index: entries are not sorted by case_id")
    for rel in index.get("files", []):
        if not (root / rel).is_file():
            out.append(f"index: files names {rel}, which is absent")
    matrix_path = root / "matrix.json"
    matrix = cs.load_json(matrix_path) if matrix_path.is_file() else None
    if matrix is not None:
        out += [f"matrix {e}" for e in cs.errors("method-matrix", matrix)]
        known_m, known_c = {m["method_id"] for m in matrix["methods"]}, {c["case_id"] for c in matrix["cases"]}
        seen = set()
        for c in matrix["cells"]:
            key = (c["case_id"], c["method_id"], c["bound"])
            if key in seen:
                out.append(f"matrix: two cells for {key}")
            seen.add(key)
            if c["method_id"] not in known_m or c["case_id"] not in known_c:
                out.append(f"matrix: cell {key} names an unlisted method or case")
            if c["status"] == "measured" and (c["bpv"] is None or c["max_err_over_eps"] is None):
                out.append(f"matrix: measured cell {key} lacks bpv or max_err_over_eps")
            if c["status"] != "measured" and not c["reason"]:
                out.append(f"matrix: {c['status']} cell {key} has no reason")
    for entry in index.get("cases", []):
        cid = entry["case_id"]
        mpath = root / entry["manifest_path"]
        if not mpath.is_file():
            out.append(f"missing manifest {mpath}")
            continue
        m = cs.load_json(mpath)
        out += [f"{cid} manifest {e}" for e in cs.errors("case-manifest", m)]
        if m.get("case_id") != cid:
            out.append(f"{cid}: manifest case_id is {m.get('case_id')!r}")
        tags = [b["tag"] for b in m.get("bounds", [])]
        if m.get("default_bound") not in tags:
            out.append(f"{cid}: default_bound {m.get('default_bound')!r} is not one of the bounds {tags}")
        if matrix is not None and cid not in {c["case_id"] for c in matrix["cases"]}:
            out.append(f"{cid}: the matrix does not list the case")
        for art in m.get("artifacts", []):
            apath = root / art["path"]
            if not apath.is_file():
                out.append(f"missing artifact {apath}")
                continue
            if apath.stat().st_size != art["bytes"]:
                out.append(f"{cid}: artifact.bytes {art['bytes']} of {art['path']} differs from the file size {apath.stat().st_size}")
            if art["lane"] != art["gate"]["lane"]:
                out.append(f"{cid}: lane {art['lane']!r} of {art['path']} differs from gate.lane")
            if art["bound"] not in tags:
                out.append(f"{cid}: artifact {art['path']} names the bound {art['bound']}, which is not one of {tags}")
            if art["schema"] == "tesela.bundle/v1":
                b = cs.load_json(apath)
                out += [f"{art['path']} {e}" for e in cs.errors("case-bundle", b)]
                out += binary_errors(root, b, art["path"])
                names = {a["name"] for a in b["arrays"]}
                for want in ("truth", "recovered", "labels", b["tessellation"]["leaves"],
                             *(x["error_array"] for x in b["methods"] if x["error_array"])):
                    if want not in names:
                        out.append(f"{art['path']}: array {want} is not listed")
                n = b["domain"]["n_values"]
                for a in b["arrays"]:
                    if a["name"] in ("truth", "recovered", "labels") and int(np.prod(a["shape"])) != n:
                        out.append(f"{art['path']}: array {a['name']} does not have domain.n_values entries")
            elif art["schema"] == "tesela.recovery/v1":
                r = cs.load_json(apath)
                out += [f"{art['path']} {e}" for e in cs.errors("recovery-fixture", r)]
                out += binary_errors(root, r, art["path"])
                names = {a["name"] for a in r["arrays"]}
                offset = r.get("mechanism") == "offset"
                for want in (("prediction", "residual.codes", "offsets", "weights", "labels", "expected_v") if offset else
                             ("v0", "box", "weights", "labels", "targets", "expected_v", "expected_lambda")):
                    if want not in names:
                        out.append(f"{art['path']}: array {want} is not listed")
                if not out:
                    labels = read_array(root, r, "labels")
                    if labels.min() != 0 or labels.max() != r["n_regions"] - 1:
                        out.append(f"{art['path']}: labels do not take the values 0..{r['n_regions'] - 1}")
                    if offset:
                        index = read_array(root, r, "offsets")
                        if index.size != r["n_regions"] or index.max() >= r["offset_count"]:
                            out.append(f"{art['path']}: offsets does not hold n_regions indices in 0..{r['offset_count'] - 1}")
                    else:
                        for a in ("targets", "expected_lambda"):
                            if read_array(root, r, a).size != r["n_regions"] * r["functionals"]:
                                out.append(f"{art['path']}: {a} does not have n_regions x functionals entries")
    return out


def catalog_ids() -> list[str]:
    """The row ids of the ## Contracts table of the catalog, in order."""
    ids: list[str] = []
    in_table = False
    for line in (cs.CONTRACTS / "catalog.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            in_table = line.strip() == "## Contracts"
            continue
        if in_table and line.startswith("|"):
            cell = line.split("|")[1].strip()
            if cell != "id" and not set(cell) <= {"-"}:
                ids.append(cell)
    return ids


@pytest.fixture(scope="module")
def fresh_bake(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return fixtures.sandbox(tmp_path_factory.mktemp("fresh-bake")).derived


def _roots(fresh_bake: Path) -> dict[str, Path]:
    return {"committed bake": BAKE, "fresh bake": fresh_bake, "fixture tree": FIXTURE}


def test_matrix_validates(fresh_bake: Path) -> None:
    for label, root in _roots(fresh_bake).items():
        path = root / "matrix.json"
        assert path.is_file(), f"{label}: missing {path}"
        matrix = cs.load_json(path)
        assert cs.errors("method-matrix", matrix) == [], label
        assert matrix["cells"] and matrix["criteria"], label
        for c in matrix["criteria"]:
            assert c["measured"]["en"] and c["measured"]["es"], (label, c["id"])


def test_index_validates(fresh_bake: Path) -> None:
    for label, root in _roots(fresh_bake).items():
        path = root / "manifests" / "index.json"
        assert path.is_file(), f"{label}: missing {path}"
        index = cs.load_json(path)
        assert cs.errors("case-index", index) == [], label
        ids = [c["case_id"] for c in index["cases"]]
        assert index["n_cases"] == len(ids) and index["default_case"] in ids and ids == sorted(ids), label
        # The sweep joins the files of a root that has one; a bake made by this code always does.
        sweep = ["tolerance.json"] if label != "committed bake" or (root / "tolerance.json").is_file() else []
        assert index["files"] == ["matrix.json", *sweep], label


def test_manifests_validate(fresh_bake: Path) -> None:
    for label, root in _roots(fresh_bake).items():
        index = cs.load_json(root / "manifests" / "index.json")
        assert index["cases"], label
        for entry in index["cases"]:
            path = root / entry["manifest_path"]
            assert path.is_file(), f"{label}: missing {path}"
            m = cs.load_json(path)
            assert cs.errors("case-manifest", m) == [], f"{label} {entry['case_id']}"
            assert m["case_id"] == entry["case_id"], f"{label} {entry['case_id']}"
            for art in m["artifacts"]:
                assert (root / art["path"]).stat().st_size == art["bytes"], f"{label} {art['path']}"
                assert art["lane"] == art["gate"]["lane"], f"{label} {art['path']}"


def test_bundles_validate(fresh_bake: Path) -> None:
    for label, root in _roots(fresh_bake).items():
        found = 0
        for path in sorted(root.glob("*/*/bundle.json")):
            b = cs.load_json(path)
            assert cs.errors("case-bundle", b) == [], f"{label} {path.name}"
            assert binary_errors(root, b, str(path)) == [], f"{label} {path}"
            found += 1
        assert found >= 1, label


def test_recovery_fixtures_validate_and_reproduce(fresh_bake: Path) -> None:
    """The arrays of a fixture reproduce its expected output: the offsets bit for bit, the projection with the engine's own."""
    from teselado.certify import project
    from teselado.offsets import offset_of

    for label, root in _roots(fresh_bake).items():
        found = 0
        for path in sorted(root.glob("*/*/recovery.json")):
            r = cs.load_json(path)
            assert cs.errors("recovery-fixture", r) == [], f"{label} {path}"
            assert binary_errors(root, r, str(path)) == [], f"{label} {path}"
            names = {a["name"]: a for a in r["arrays"]}
            w = (names["weights"]["scale"] or 1.0) * read_array(root, r, "weights").astype(np.float64).reshape(-1)
            labels = read_array(root, r, "labels").astype(np.int64).reshape(-1)
            expected = read_array(root, r, "expected_v").astype(np.float64).reshape(-1)
            if r["mechanism"] == "offset":
                p = read_array(root, r, "prediction").astype(np.float64).reshape(-1)
                q = read_array(root, r, "residual.codes").astype(np.int64).reshape(-1)
                o = offset_of(r["step"], r["offset_count"], read_array(root, r, "offsets").astype(np.int64))
                assert np.array_equal(p + (r["step"] * q + o[labels]), expected), f"{label} {path}"
            else:
                v0 = read_array(root, r, "v0").astype(np.float64).reshape(-1)
                box = names["box"]["scale"] * read_array(root, r, "box").astype(np.float64).reshape(-1)
                targets = read_array(root, r, "targets").astype(np.float64).reshape(r["n_regions"], r["functionals"])
                v, _lam, _it = project(v0, w, labels, r["n_regions"], targets, box, r["functionals"])
                assert np.abs(v - expected).max() <= r["tolerance"], f"{label} {path}: the projection does not reproduce expected_v"
            # the recovered field keeps the bound and every integral
            assert r["expected"]["max_err_over_eps"] <= 1.0 and r["expected"]["integral_err_over_tau"] <= 1.0, f"{label} {path}"
            found += 1
        assert found >= 1, label


def test_every_root_passes_the_cross_field_rules(fresh_bake: Path) -> None:
    for label, root in _roots(fresh_bake).items():
        assert cross_field_errors(root) == [], label


def test_fresh_bake_is_not_the_committed_bake(fresh_bake: Path) -> None:
    assert fresh_bake.resolve() != BAKE.resolve() and not str(fresh_bake.resolve()).startswith(str(cs.ROOT / "data"))
    assert (fresh_bake / "manifests" / "index.json").is_file()


def test_fixture_tree_validates() -> None:
    assert cross_field_errors(FIXTURE) == []
    readiness_path = FIXTURE / "readiness.json"
    assert readiness_path.is_file(), f"missing {readiness_path}"
    readiness = cs.load_json(readiness_path)
    assert cs.errors("readiness", readiness) == []
    assert [e["id"] for e in readiness["contracts"]] == [r for r in catalog_ids() if r != "readiness"]
    states = {e["id"]: e["state"] for e in readiness["contracts"]}
    assert states.pop("api") == "missing" and set(states.values()) == {"provider"}
    # the provider tree is a stand-in for data/derived: the artifact checker accepts it as a repository root
    run = subprocess.run([sys.executable, str(cs.ROOT / "scripts" / "check_artifacts.py"), str(cs.FIXTURE_ROOT)],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stdout + run.stderr


def test_openapi_document_is_valid() -> None:
    validate(cs.load_json(cs.OPENAPI), base_uri=cs.OPENAPI.as_uri())


def test_adversarial_drifted_documents_are_rejected() -> None:
    index = cs.load_json(FIXTURE / "manifests" / "index.json")
    manifest = cs.load_json(FIXTURE / index["cases"][0]["manifest_path"])
    bundle = cs.load_json(FIXTURE / "fx-grid" / "e1e-3" / "bundle.json")
    docs = {
        "case-index": index, "case-manifest": manifest, "case-bundle": bundle,
        "recovery-fixture": cs.load_json(FIXTURE / "fx-grid" / "e1e-3" / "recovery.json"),
        "method-matrix": cs.load_json(FIXTURE / "matrix.json"),
        "readiness": cs.load_json(FIXTURE / "readiness.json"),
    }
    for name, doc in docs.items():
        assert cs.errors(name, doc) == [], f"{name}: the base document must conform first"
        extra = copy.deepcopy(doc)
        extra["unexpected_key"] = 1
        assert cs.errors(name, extra), f"{name}: an extra key is accepted"
        missing = copy.deepcopy(doc)
        del missing["schema"]  # required by every one of these documents; the first key may be an optional one
        assert cs.errors(name, missing), f"{name}: a missing key is accepted"
    wrong = copy.deepcopy(bundle)
    wrong["bound"]["eps"] = True  # a boolean is not a number
    assert cs.errors("case-bundle", wrong)
    wrong = copy.deepcopy(manifest)
    wrong["seed"] = True
    assert cs.errors("case-manifest", wrong)
    wrong = copy.deepcopy(docs["readiness"])
    wrong["contracts"][0].update(state="available", reason={"en": "x", "es": "x"})
    assert cs.errors("readiness", wrong)


def test_adversarial_cross_field_rules_catch_what_the_schema_cannot(tmp_path: Path) -> None:
    root = tmp_path / "derived"
    for p in FIXTURE.rglob("*"):
        if p.is_file():
            dest = root / p.relative_to(FIXTURE)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
    assert cross_field_errors(root) == []
    binary = root / "fx-grid" / "e1e-3" / "bundle.bin"
    data = bytearray(binary.read_bytes())
    data[100] ^= 0xFF
    binary.write_bytes(bytes(data))
    problems = cross_field_errors(root)
    assert any("sha256" in p for p in problems)
    binary.write_bytes(bytes(data[:-8]))
    problems = cross_field_errors(root)
    assert any("artifact.bytes" in p for p in problems) and any("binary.bytes" in p for p in problems)


def test_a_not_measured_cell_and_the_version_1_1_0_cell_fields_validate_and_drift_is_rejected() -> None:
    matrix = cs.load_json(FIXTURE / "matrix.json")
    cell = copy.deepcopy(matrix["cells"][0])
    assert {"units_violations", "decoders"} <= set(cell) or cs.errors("method-matrix", matrix) == []
    reason = {"en": "The released weights are not available.", "es": "Los pesos liberados no estan disponibles."}
    absent = {k: v for k, v in cell.items() if k in ("case_id", "method_id", "bound")}
    absent.update(status="not-measured", reason=reason)
    probe = copy.deepcopy(matrix)
    probe["cells"].append(absent)
    problems = cs.errors("method-matrix", probe)
    assert not any("status" in p and "not-measured" in p for p in problems), problems
    bad = copy.deepcopy(matrix)
    bad["cells"][0]["status"] = "unknown-status"
    assert cs.errors("method-matrix", bad)
    bad = copy.deepcopy(matrix)
    bad["cells"][0]["units_violations"] = {"out_of_range": -1, "constant": 0}
    assert cs.errors("method-matrix", bad)


def test_version_1_2_0_matrix_fields_validate_and_drift_is_rejected() -> None:
    matrix = cs.load_json(FIXTURE / "matrix.json")
    assert cs.errors("method-matrix", matrix) == [], "a 1.1.0 matrix stays valid"
    probe = copy.deepcopy(matrix)
    c = probe["cells"][0]
    c["decoders_integral"] = {"cpu": 0.5, "cuda": None, "browser": None}
    c["prefixes"] = [{"level": 0, "bits": 12.0, "max_err_over_eps": 1.5, "bound_over_eps": 2.0, "violations": 0, "tightness": 1.2}]
    interval = {"median": 1.0, "ci_low": 0.9, "ci_high": 1.1}
    c["learned_stats"] = {"codebook_size": 512, "codebook_usage": interval, "perplexity": interval}
    c["interval_reason"] = {"en": "One held-out field.", "es": "Un campo reservado."}
    probe["comparisons"][0]["wilcoxon_p"] = None
    probe["comparisons"][0]["reason"] = {"en": "One paired field.", "es": "Un campo pareado."}
    probe["ablation"] = [{"case_id": c["case_id"], "bound": c["bound"], "group": "certified",
                          "rows": [{"method_id": "certified", "n": 4, "n_runs": 2, "bits": interval, "refine_share": 0.2},
                                   {"method_id": "certified-anchor-none", "n": 4, "n_runs": 2, "bits": None, "refine_share": None},
                                   {"method_id": "certified-offsets-none", "n": 0, "n_runs": 0, "bits": None, "refine_share": None}]}]
    assert cs.errors("method-matrix", probe) == []
    for mutate, field in ((lambda d: d["cells"][0]["prefixes"][0].pop("level"), "level"),
                          (lambda d: d["cells"][0]["decoders_integral"].pop("browser"), "browser"),
                          (lambda d: d["cells"][0]["learned_stats"].pop("perplexity"), "learned_stats"),
                          (lambda d: d["ablation"][0].update(group="other"), "group"),
                          (lambda d: d["ablation"][0]["rows"][0].update(refine_share=1.5), "refine_share"),
                          (lambda d: d["comparisons"][0].update(wilcoxon_p=1.5), "wilcoxon_p"),
                          (lambda d: d["comparisons"][0].update(reason="text"), "reason")):
        bad = copy.deepcopy(probe)
        mutate(bad)
        assert any(field in e for e in cs.errors("method-matrix", bad)), field


def test_the_catalog_and_the_schemas_name_the_contract_versions() -> None:
    catalog = (cs.CONTRACTS / "catalog.md").read_text(encoding="utf-8")
    for cid, schema, version, date in (("method-matrix", "method-matrix", "3.0.0", "2026-12-24"),
                                       ("result-record", "result-record", "3.0.0", "2026-12-24"),
                                       ("recovery-fixture", "recovery-fixture", "2.0.0", "2026-12-24"),
                                       ("case-bundle", "case-bundle", "2.0.0", "2026-12-24"),
                                       ("tolerance-sweep", "tolerance-sweep", "1.0.0", "2026-12-24"),
                                       ("tokenizer", "checkpoint-manifest", "1.2.0", "2026-12-24")):
        assert f"| {cid} | {version} | {date} |" in catalog, "the step is in the history"
        current = cs.load_json(cs.CONTRACTS / "versions.lock.json")[cid]["version"]
        assert f"| {cid} | {current} |" in catalog and tuple(map(int, current.split("."))) >= tuple(map(int, version.split(".")))
        assert f"Contract {schema} {current}" in cs.load_json(cs.SCHEMAS / f"{schema}.schema.json")["description"]
