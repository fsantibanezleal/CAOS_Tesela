"""Roots, the deterministic JSON writer, raw arrays and the schema validator of the pipeline's io layer."""
from __future__ import annotations

import json

import numpy as np
import pytest

from pipeline import roots
from pipeline.io import contract, formats


def test_a_missing_data_root_names_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CAOS_DATA_ROOT", raising=False)
    with pytest.raises(roots.RootError, match="CAOS_DATA_ROOT"):
        roots.data_root()
    with pytest.raises(roots.RootError, match="CAOS_DATA_ROOT"):
        roots.tesela_root()


def test_a_missing_models_root_names_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CAOS_MODELS_ROOT", raising=False)
    with pytest.raises(roots.RootError, match="CAOS_MODELS_ROOT"):
        roots.models_root()


def test_the_tree_of_the_data_root(data_roots: dict) -> None:
    base = data_roots["data"] / "tesela"
    assert roots.tesela_root() == base
    assert roots.raw_dir("the-well-trl2d") == base / "raw" / "the-well-trl2d"
    assert roots.fields_dir("trl2d") == base / "fields" / "trl2d"
    assert roots.stats_path("trl2d") == base / "stats" / "trl2d.json"
    assert roots.descriptions_dir("trl2d", "lorenzo", "e1e-3") == base / "descriptions" / "trl2d" / "lorenzo" / "e1e-3"
    assert roots.results_path("trl2d", "lorenzo", "e1e-3") == base / "results" / "trl2d" / "lorenzo" / "e1e-3.jsonl"
    assert roots.baseline_dir() == data_roots["models"] / "tesela" / "baseline"


def test_an_explicit_tree_gives_the_same_paths_without_the_environment(tmp_path) -> None:
    tree = roots.Tesela(tmp_path / "t")
    assert tree.raw_dir("d") == tmp_path / "t" / "raw" / "d"
    assert tree.results_path("c", "m", "e1e-2") == tmp_path / "t" / "results" / "c" / "m" / "e1e-2.jsonl"
    assert tree.descriptions_dir("c", "m", "e1e-2") == tmp_path / "t" / "descriptions" / "c" / "m" / "e1e-2"


def test_json_is_sorted_indented_lf_with_a_trailing_newline(tmp_path) -> None:
    path = tmp_path / "a" / "doc.json"
    n = formats.write_json(path, {"b": [1, 2], "a": {"y": "á", "x": 1.5}})
    raw = path.read_bytes()
    assert n == len(raw) and raw.endswith(b"}\n") and b"\r" not in raw
    assert raw.decode("utf-8") == '{\n  "a": {\n    "x": 1.5,\n    "y": "á"\n  },\n  "b": [\n    1,\n    2\n  ]\n}\n'
    assert formats.read_json(path) == {"a": {"x": 1.5, "y": "á"}, "b": [1, 2]}


def test_json_refuses_non_finite_numbers(tmp_path) -> None:
    with pytest.raises(ValueError):
        formats.write_json(tmp_path / "x.json", {"v": float("nan")})
    with pytest.raises(ValueError):
        formats.write_json(tmp_path / "x.json", {"v": float("inf")})


def test_jsonl_appends_and_reads_in_order(tmp_path) -> None:
    path = tmp_path / "r" / "x.jsonl"
    formats.append_jsonl(path, {"i": 1})
    formats.append_jsonl(path, {"i": 2, "k": "v"})
    assert formats.read_jsonl(path) == [{"i": 1}, {"i": 2, "k": "v"}]
    assert path.read_bytes().count(b"\n") == 2
    assert formats.read_jsonl(tmp_path / "absent.jsonl") == []


@pytest.mark.parametrize("dtype", ["float32", "float64", "uint16"])
def test_raw_arrays_round_trip_little_endian_and_memory_map(tmp_path, dtype) -> None:
    a = (np.arange(24).reshape(4, 6) * 3).astype(dtype)
    path = tmp_path / "a.bin"
    meta = formats.write_raw(path, a)
    assert meta["bytes"] == a.size * a.itemsize == path.stat().st_size
    assert meta["sha256"] == formats.sha256_file(path)
    assert path.read_bytes() == a.astype(a.dtype.newbyteorder("<")).tobytes()
    back = formats.read_raw(path, dtype, (4, 6))
    assert isinstance(back, np.memmap) and np.array_equal(back, a)
    with pytest.raises(ValueError, match="size"):
        formats.read_raw(path, dtype, (5, 6))


def test_validate_returns_the_error_list_and_require_names_the_path() -> None:
    good = json.loads(open_example("source-manifest"))
    assert contract.validate(good, "source-manifest") == []
    bad = dict(good, retrieved="yesterday")
    errs = contract.validate(bad, "source-manifest")
    assert errs and errs[0].startswith("retrieved:")
    with pytest.raises(contract.ContractError, match="retrieved"):
        contract.require(bad, "source-manifest", "the dataset")
    contract.require(good, "source-manifest")


def open_example(name: str) -> str:
    from pathlib import Path

    return (Path(__file__).resolve().parents[2] / "docs" / "contracts" / "examples" / f"{name}.json").read_text(encoding="utf-8")
