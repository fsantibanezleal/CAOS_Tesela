"""The run id is required, with its pattern, in the three contracts that carry the independent run: field-record 2.0.0,
result-record and method-matrix (2.0.0 added the count ``n_runs``)."""
from __future__ import annotations

import copy

import pytest

from contract_schemas import CONTRACTS, ROOT, errors, load_json

FIXTURES = ROOT / "docs" / "contracts" / "fixtures" / "data" / "derived"
BAD_IDS = ("", "1-0000", "00-000", "00_0000", "00-0000x", "a0-0000")


@pytest.mark.parametrize("contract", ["field-record", "result-record"])
def test_the_run_is_required_and_has_its_pattern(contract: str) -> None:
    example = load_json(CONTRACTS / "examples" / f"{contract}.json")
    assert errors(contract, example) == [] and example["run"]
    for good in ("00-0000", "123-12345"):
        assert errors(contract, {**example, "run": good}) == [], good
    assert any("run" in e for e in errors(contract, {k: v for k, v in example.items() if k != "run"}))
    for bad in BAD_IDS:
        assert any("run" in e for e in errors(contract, {**example, "run": bad})), bad


def test_the_matrix_states_the_runs_of_every_cell_comparison_and_ablation_row() -> None:
    matrix = load_json(FIXTURES / "matrix.json")
    assert errors("method-matrix", matrix) == [] and matrix["comparisons"]
    interval = {"median": 1.0, "ci_low": 0.9, "ci_high": 1.1}
    matrix["ablation"] = [{"case_id": matrix["cells"][0]["case_id"], "bound": matrix["cells"][0]["bound"], "group": "certified",
                           "rows": [{"method_id": "certified", "n": 4, "n_runs": 2, "bits": interval, "refine_share": 0.2}]}]
    assert errors("method-matrix", matrix) == []
    for where in (lambda d: d["cells"][0], lambda d: d["comparisons"][0], lambda d: d["ablation"][0]["rows"][0]):
        bad = copy.deepcopy(matrix)
        del where(bad)["n_runs"]
        assert any("n_runs" in e for e in errors("method-matrix", bad))
        bad = copy.deepcopy(matrix)
        where(bad)["n_runs"] = -1
        assert any("n_runs" in e for e in errors("method-matrix", bad))


@pytest.mark.parametrize("contract,version", [("field-record", "2.0.0"), ("result-record", "3.0.0"), ("method-matrix", "3.0.0")])
def test_the_catalog_and_the_schema_name_the_version(contract: str, version: str) -> None:
    catalog = (CONTRACTS / "catalog.md").read_text(encoding="utf-8")
    assert f"| {contract} | {version} | 2026-12-24 |" in catalog, "the step that made the run required is in the history"
    current = load_json(CONTRACTS / "versions.lock.json")[contract]["version"]
    assert f"| {contract} | {current} |" in catalog and tuple(map(int, current.split("."))) >= tuple(map(int, version.split(".")))
    schema = load_json(CONTRACTS / "schemas" / f"{contract}.schema.json")
    assert f"Contract {contract} {current}" in schema["description"]
