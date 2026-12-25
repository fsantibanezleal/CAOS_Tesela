"""Catalog row readiness 2.0.0 (producer side): data-pipeline/pipeline/core/readiness.py computes every row's declared
state from docs/contracts/catalog.md and the repository. One test per state, each reached through the real ``compute`` on a
temporary copy of the repository inputs; each document is checked against the schema and each reason against the catalog's
own Missing-data table (parsed here, never copied)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pipeline import fixtures, pipeline
from pipeline.core import readiness
from pipeline.io.formats import read_json, write_json

from contract_schemas import ROOT, errors, run_readiness_guard

CATALOG = ROOT / "docs" / "contracts" / "catalog.md"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
OLDER = VERSION.rsplit(".", 1)[0] + ".999"  # an engine version that is not VERSION
ROWS = ["source-manifest", "split-manifest", "field-record", "description-container", "tokenizer", "result-record", "method-matrix",
        "case-index", "case-manifest", "case-bundle", "recovery-fixture", "tolerance-sweep", "api"]


def _table(section: str) -> list[list[str]]:
    text = CATALOG.read_text(encoding="utf-8").replace("\r\n", "\n")
    body = text.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in body.splitlines() if ln.startswith("|")]
    return rows[2:]  # the header and the separator


def template(condition: str) -> tuple[str, str]:
    """The English and Spanish reason of the Missing-data row whose condition contains ``condition``."""
    for cells in _table("Missing-data states"):
        if len(cells) == 6 and condition in cells[1]:
            return cells[4], cells[5]
    raise AssertionError(f"no Missing-data row mentions {condition!r}")


def fill(tpl: tuple[str, str], **vals: object) -> dict:
    out = {}
    for lang, text in zip(("en", "es"), tpl):
        for k, v in vals.items():
            text = text.replace("{" + k + "}", str(v))
        out[lang] = text
    return out


@pytest.fixture(scope="module")
def baked(tmp_path_factory) -> fixtures.World:
    return fixtures.sandbox(tmp_path_factory.mktemp("readiness-world"))


@pytest.fixture()
def repo(tmp_path: Path, baked: fixtures.World) -> Path:
    """A temporary repository: the catalog, VERSION, the authored sources and splits, a sandbox bake and no checkpoints."""
    r = tmp_path / "repo"
    (r / "docs" / "contracts").mkdir(parents=True)
    shutil.copy(CATALOG, r / "docs" / "contracts" / "catalog.md")
    shutil.copy(ROOT / "VERSION", r / "VERSION")
    write_json(r / "data" / "sources" / "fx-grid.json", baked.source)
    write_json(r / "data" / "splits" / "fx-grid.json", baked.split)
    shutil.copytree(baked.derived, r / "data" / "derived")
    (r / "models").mkdir()
    return r


def run(r: Path) -> dict:
    doc = readiness.compute(repo_root=r, derived_root=r / "data" / "derived", models_dir=r / "models")
    assert errors("readiness", doc) == []
    return doc


def entry(doc: dict, row: str) -> dict:
    return next(e for e in doc["contracts"] if e["id"] == row)


def set_status(r: Path, row_id: str, status: str) -> None:
    """Rewrite the status cell of catalog row ``row_id`` in the repository copy ``r``."""
    cat = r / "docs" / "contracts" / "catalog.md"
    text = cat.read_text(encoding="utf-8")
    row = next(ln for ln in text.splitlines() if ln.startswith(f"| {row_id} |"))
    cells = row.split("|")
    cells[-2] = f" {status} "
    cat.write_text(text.replace(row, "|".join(cells)), encoding="utf-8")


def set_index(r: Path, **changes) -> None:
    idx = r / "data" / "derived" / "manifests" / "index.json"
    doc = read_json(idx)
    doc.update(changes)
    write_json(idx, doc)


def test_committed_readiness_is_current(tmp_path):
    doc = readiness.compute(repo_root=ROOT, derived_root=ROOT / "data" / "derived", models_dir=ROOT / "models")
    out = tmp_path / "derived"
    readiness.write(out, doc)
    assert (out / "readiness.json").read_bytes() == (ROOT / "data" / "derived" / "readiness.json").read_bytes()


def test_catalog_rows_in_order_without_readiness():
    rows = readiness.parse_catalog(CATALOG.read_text(encoding="utf-8"))
    assert [r["id"] for r in rows if r["id"] != "readiness"] == ROWS
    assert {"id", "version", "status", "provider"} <= set(rows[0])
    doc = readiness.compute(repo_root=ROOT, derived_root=ROOT / "data" / "derived", models_dir=ROOT / "models")
    assert [e["id"] for e in doc["contracts"]] == ROWS
    assert doc["product_version"] == VERSION and doc["schema"] == "tesela.readiness/v1"


def test_state_available(repo):
    doc = run(repo)
    for e in doc["contracts"]:
        if e["id"] in ("api", "tokenizer"):
            continue
        assert (e["state"], e["provenance"], e["reason"], e["missing"]) == ("available", "real", None, []), e["id"]
    api = entry(doc, "api")
    assert (api["state"], api["provenance"], api["reason"]) == ("missing", None, fill(template("always, in the static document")))


def test_the_tokenizer_row_is_in_training_while_no_checkpoint_is_released(repo):
    e = entry(run(repo), "tokenizer")
    assert (e["state"], e["status"], e["provenance"]) == ("training", "real", "baseline")
    assert e["reason"] == fill(template("holds no valid checkpoint manifest"))


def test_the_tokenizer_row_is_served_by_its_baseline_while_it_is_active(repo):
    set_status(repo, "tokenizer", "active")
    e = entry(run(repo), "tokenizer")
    provider = next(r["provider"] for r in readiness.parse_catalog(CATALOG.read_text(encoding="utf-8")) if r["id"] == "tokenizer")
    assert (e["state"], e["status"], e["provenance"]) == ("provider", "active", "baseline")
    assert e["reason"] == fill(template("the catalog `status` is `active`"), provider=provider)


def test_adversarial_state_partial_manifests(repo):
    (repo / "data" / "derived" / "manifests" / "fx-grid.json").unlink()
    doc = run(repo)
    e = entry(doc, "case-manifest")
    assert (e["state"], e["provenance"]) == ("partial", "real")
    assert e["reason"] == fill(template("a manifest the index lists is absent"), n=1, total=1)
    assert e["missing"] == ["manifests/fx-grid.json"]
    assert entry(doc, "case-bundle")["state"] == "available"  # the absent manifest names no artifact to count


def test_state_partial_bundles_counts_the_json_and_the_binary(repo):
    (repo / "data" / "derived" / "fx-grid" / "e1e-3" / "bundle.json").unlink()
    (repo / "data" / "derived" / "fx-grid" / "e1e-3" / "bundle.bin").unlink()
    doc = run(repo)
    e = entry(doc, "case-bundle")
    assert (e["state"], e["provenance"]) == ("partial", "real")
    assert e["reason"] == fill(template("a bundle or binary artifact a present manifest names is absent"), n=2, total=2)
    assert e["missing"] == ["fx-grid/e1e-3/bundle.bin", "fx-grid/e1e-3/bundle.json"]
    assert entry(doc, "recovery-fixture")["state"] == "available" and entry(doc, "case-manifest")["state"] == "available"


def test_state_partial_recovery_fixtures(repo):
    (repo / "data" / "derived" / "fx-grid" / "e1e-3" / "recovery.json").unlink()
    e = entry(run(repo), "recovery-fixture")
    assert (e["state"], e["provenance"]) == ("partial", "real")
    assert e["reason"] == fill(template("a recovery artifact a present manifest names is absent"), n=1, total=1)
    assert e["missing"] == ["fx-grid/e1e-3/recovery.json"]


def test_state_missing_without_a_matrix(repo):
    (repo / "data" / "derived" / "matrix.json").unlink()
    doc = run(repo)
    e = entry(doc, "method-matrix")
    assert (e["state"], e["provenance"]) == ("missing", None)
    assert e["reason"] == fill(template("`data/derived/matrix.json` is absent"))
    assert entry(doc, "case-index")["state"] == "available"


def test_adversarial_state_stale(repo):
    set_index(repo, engine_version=OLDER)
    out = run(repo)
    for row in ("case-index", "case-manifest", "case-bundle", "recovery-fixture", "method-matrix"):
        e = entry(out, row)
        assert (e["state"], e["provenance"]) == ("stale", "real"), row
        assert e["reason"] == fill(template("differs from `VERSION`"), engine_version=OLDER, version=VERSION)
        assert e["missing"] == []


def test_first_matching_rule_wins(repo):
    """A bake that is both partial and stale reports partial (the order of the catalog's table)."""
    set_index(repo, engine_version=OLDER)
    (repo / "data" / "derived" / "manifests" / "fx-grid.json").unlink()
    out = run(repo)
    assert entry(out, "case-manifest")["state"] == "partial"
    assert entry(out, "case-index")["state"] == "stale"


def test_state_missing_without_sources(repo):
    shutil.rmtree(repo / "data" / "sources")
    e = entry(run(repo), "source-manifest")
    assert (e["state"], e["provenance"]) == ("missing", None)
    assert e["reason"] == fill(template("holds no source manifest"))


def test_state_partial_without_a_split(repo):
    (repo / "data" / "splits" / "fx-grid.json").unlink()
    e = entry(run(repo), "split-manifest")
    assert (e["state"], e["provenance"]) == ("partial", "real")
    assert e["reason"] == fill(template("a baked case has no split manifest"), n=1, total=1)
    assert e["missing"] == ["data/splits/fx-grid.json"]


def test_adversarial_state_provider_through_a_catalog_copy(repo):
    set_status(repo, "case-index", "active")
    doc = run(repo)
    e = entry(doc, "case-index")
    provider = "fixture:docs/contracts/fixtures/data/derived/manifests/index.json"
    assert (e["state"], e["status"], e["provenance"]) == ("provider", "active", "fixture")
    assert e["reason"] == fill(template("the catalog `status` is `active`"), provider=provider)
    assert entry(doc, "case-manifest")["state"] == "available"
    ref = readiness.compute(repo_root=ROOT, derived_root=ROOT / "data" / "derived", models_dir=ROOT / "models")
    assert doc["catalog_sha256"] != ref["catalog_sha256"]


def test_providers_only_is_the_provider_trees_own_document(repo):
    doc = readiness.compute(repo_root=repo, derived_root=repo / "data" / "derived", models_dir=repo / "models", providers_only=True)
    assert errors("readiness", doc) == []
    states = {e["id"]: e["state"] for e in doc["contracts"]}
    assert states.pop("api") == "missing" and set(states.values()) == {"provider"}
    assert [e["id"] for e in doc["contracts"]] == ROWS


def test_state_training_without_a_checkpoint(repo):
    set_status(repo, "tokenizer", "real")
    e = entry(run(repo), "tokenizer")
    assert (e["state"], e["provenance"]) == ("training", "baseline")
    assert e["reason"] == fill(template("holds no valid checkpoint manifest"))


def test_adversarial_state_training_with_an_invalid_checkpoint(repo):
    set_status(repo, "tokenizer", "real")
    (repo / "models" / "tokenizer" / "trl2d").mkdir(parents=True)
    (repo / "models" / "tokenizer" / "trl2d" / "fsq.json").write_text("not json", encoding="utf-8")
    assert entry(run(repo), "tokenizer")["provenance"] == "baseline"
    (repo / "models" / "tokenizer" / "trl2d" / "fsq.json").write_text('{"schema":"tesela.checkpoint/v1"}', encoding="utf-8")
    assert entry(run(repo), "tokenizer")["provenance"] == "baseline"


def released_checkpoint(r: Path) -> None:
    (r / "models" / "tokenizer" / "trl2d").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "docs" / "contracts" / "examples" / "checkpoint-manifest.json", r / "models" / "tokenizer" / "trl2d" / "fsq.json")


def test_a_real_bake_with_a_checkpoint_is_available(repo):
    set_status(repo, "tokenizer", "real")
    released_checkpoint(repo)
    for p in (repo / "data" / "derived" / "manifests").glob("fx-grid.json"):
        m = read_json(p)
        m["models"] = {"tokenizer": "real"}
        write_json(p, m)
    assert entry(run(repo), "tokenizer")["state"] == "available"


def test_adversarial_a_baseline_bake_stays_baseline_after_a_checkpoint_appears(repo):
    set_status(repo, "tokenizer", "real")
    released_checkpoint(repo)
    assert read_json(repo / "data" / "derived" / "manifests" / "fx-grid.json")["models"] == {"tokenizer": "baseline"}
    e = entry(run(repo), "tokenizer")
    assert (e["state"], e["provenance"]) == ("training", "baseline")
    assert e["reason"] == fill(template("records that the baseline produced"))


def test_the_baseline_rule_comes_before_the_marker(repo):
    set_status(repo, "tokenizer", "real")
    released_checkpoint(repo)
    (repo / "models" / "training").mkdir()
    (repo / "models" / "training" / "tokenizer").write_text("started", encoding="utf-8")
    assert entry(run(repo), "tokenizer")["provenance"] == "baseline"


def test_adversarial_state_training_with_the_marker(repo):
    set_status(repo, "tokenizer", "real")
    released_checkpoint(repo)
    p = repo / "data" / "derived" / "manifests" / "fx-grid.json"
    m = read_json(p)
    m["models"] = {"tokenizer": "real"}
    write_json(p, m)
    (repo / "models" / "training").mkdir()
    (repo / "models" / "training" / "tokenizer").write_text("started", encoding="utf-8")
    e = entry(run(repo), "tokenizer")
    assert (e["state"], e["provenance"]) == ("training", "real")
    assert e["reason"] == fill(template("the marker file"))


def test_adversarial_state_missing_without_an_index(repo):
    (repo / "data" / "derived" / "manifests" / "index.json").unlink()
    doc = run(repo)
    for row in ("case-index", "case-manifest", "case-bundle", "recovery-fixture", "method-matrix"):
        e = entry(doc, row)
        assert (e["state"], e["provenance"], e["missing"]) == ("missing", None, []), row
        assert e["reason"] == fill(template("`data/derived/manifests/index.json` is absent")), row


@pytest.mark.parametrize("bad", ["stub", "live", "Active", "REAL", "real extra", "baseline", ""])
def test_a_status_other_than_real_or_active_fails(repo, bad):
    set_status(repo, "case-index", bad)
    with pytest.raises(ValueError) as exc:
        readiness.compute(repo_root=repo, derived_root=repo / "data" / "derived", models_dir=repo / "models")
    assert "case-index" in str(exc.value) and "real" in str(exc.value) and "active" in str(exc.value)


def test_table_padding_is_formatting_not_a_status(repo):
    set_status(repo, "case-index", "   real   ")
    assert entry(run(repo), "case-index")["state"] == "available"


def test_adversarial_check_readiness_reports_an_unknown_status(repo):
    set_status(repo, "case-index", "stub")
    p = run_readiness_guard(repo)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "case-index" in p.stdout and "real" in p.stdout and "active" in p.stdout
    assert "Traceback" not in p.stdout + p.stderr


def test_unknown_row_gets_only_the_generic_rules(repo):
    cat = repo / "docs" / "contracts" / "catalog.md"
    text = cat.read_text(encoding="utf-8")
    row = next(ln for ln in text.splitlines() if ln.startswith("| field-record |"))
    own = row.replace("| field-record |", "| my-own-row |", 1)
    cat.write_text(text.replace(row, row + "\n" + own), encoding="utf-8")
    assert entry(run(repo), "my-own-row")["state"] == "available"
    own_active = own.split("|")
    own_active[-2] = " active "
    cat.write_text(text.replace(row, row + "\n" + "|".join(own_active)), encoding="utf-8")
    assert entry(run(repo), "my-own-row")["state"] == "provider"


def test_determinism_and_normalised_hash(repo):
    a, b = run(repo), run(repo)
    assert a == b
    cat = repo / "docs" / "contracts" / "catalog.md"
    cat.write_bytes(cat.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert run(repo)["catalog_sha256"] == a["catalog_sha256"]


def test_the_document_is_compact_json_without_a_trailing_newline(tmp_path):
    doc = readiness.compute(repo_root=ROOT, derived_root=ROOT / "data" / "derived", models_dir=ROOT / "models")
    readiness.write(tmp_path, doc)
    raw = (tmp_path / "readiness.json").read_bytes()
    assert raw == json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8") and not raw.endswith(b"\n")


def test_the_pipeline_writes_a_valid_readiness_for_its_outputs(tmp_path, baked):
    paths = pipeline.PipelinePaths.from_output(tmp_path / "out")
    shutil.copytree(baked.derived, paths.root)
    doc = pipeline.write_readiness(paths)
    assert errors("readiness", json.loads((paths.root / "readiness.json").read_text(encoding="utf-8"))) == []
    assert entry(doc, "case-index")["state"] in ("available", "partial", "stale", "missing")


def test_check_readiness_passes_on_the_repository():
    p = run_readiness_guard()
    assert p.returncode == 0, p.stdout + p.stderr
    assert "readiness: current" in p.stdout


def test_adversarial_check_readiness_runs_without_numpy():
    p = run_readiness_guard(no_numpy=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "readiness: current" in p.stdout


def test_adversarial_check_readiness_fails_on_a_changed_catalog(tmp_path):
    r = tmp_path / "repo"
    shutil.copytree(ROOT / "data", r / "data")
    shutil.copytree(ROOT / "models", r / "models")
    (r / "docs" / "contracts").mkdir(parents=True)
    shutil.copy(ROOT / "VERSION", r / "VERSION")
    cat = CATALOG.read_text(encoding="utf-8")
    (r / "docs" / "contracts" / "catalog.md").write_text(cat.replace("One row per", "One Row per", 1), encoding="utf-8")
    p = run_readiness_guard(r)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "catalog_sha256" in p.stdout
    assert "python data-pipeline/run.py readiness" in p.stdout


def test_the_tolerance_sweep_is_stale_by_its_own_engine_version(repo):
    path = repo / "data" / "derived" / "tolerance.json"
    doc = read_json(path)
    set_index(repo, engine_version=OLDER)  # an older bake beside a sweep of this version
    assert entry(run(repo), "tolerance-sweep")["state"] == "available"
    set_index(repo, engine_version=VERSION)
    write_json(path, {**doc, "engine_version": OLDER})
    computed = run(repo)
    e = entry(computed, "tolerance-sweep")
    assert (e["state"], e["provenance"]) == ("stale", "real")
    assert e["reason"] == fill(template("the sweep's own `engine_version`"), engine_version=OLDER, version=VERSION)
    assert entry(computed, "method-matrix")["state"] == "available"
