"""The case index follows the method matrix: an export drops the entries of the cases the matrix does not hold and removes
their manifest and folder, and nothing else under the derived root or outside it."""
from __future__ import annotations

from pipeline import pipeline as pl
from pipeline.io import formats

STALE = ["airfrans", "cavity", "darcy", "diffreact", "era5", "isabel", "miranda", "nyx", "swe", "trl2d"]
TITLE = {"en": "A case of an earlier bake", "es": "Un caso de un horneado anterior"}


def entry(case_id: str) -> dict:
    return {"case_id": case_id, "title": TITLE, "category": TITLE, "manifest_path": f"manifests/{case_id}.json",
            "domain_kind": "grid", "n_bounds": 1}


def put(path, text: str = "{}") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def stale_root(tmp_path, ids: list[str]):
    """A derived root made by hand: an index of ``ids``, each with a manifest and (but the metrics cases) a folder."""
    root = tmp_path / "data" / "derived"
    for cid in ids:
        put(root / "manifests" / f"{cid}.json")
        if cid not in ("isabel", "miranda", "nyx"):
            put(root / cid / "e1e-3" / "bundle.json")
    index = {"schema": "tesela.index/v1", "engine_version": "0", "teselado_version": "0", "n_cases": len(ids),
             "default_case": "darcy", "cases": [entry(c) for c in ids], "files": ["matrix.json"]}
    formats.write_json(root / "manifests" / "index.json", index)
    put(root / "notes" / "kept.txt", "not a case of the index")
    put(tmp_path / "data" / "outside" / "kept.txt", "outside the root")
    return root


def files(root) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def export(world, root):
    return pl.rebuild_case(world.case, world.source, world.split, world.tree, root, seed=0, baseline_dir=None, log=lambda m: None)


def test_an_export_drops_the_cases_the_matrix_does_not_hold(world, tmp_path) -> None:
    root = stale_root(tmp_path, STALE)
    docs = export(world, root)
    assert [e["case_id"] for e in docs["index"]["cases"]] == ["fx-grid"] == [c["case_id"] for c in docs["matrix"]["cases"]]
    assert docs["index"]["default_case"] == "fx-grid" and docs["index"]["n_cases"] == 1
    left = files(root)
    assert {p.split("/")[0] for p in left} == {"fx-grid", "manifests", "matrix.json", "notes"}
    assert {p for p in left if p.startswith("manifests/")} == {"manifests/fx-grid.json", "manifests/index.json"}
    assert (tmp_path / "data" / "outside" / "kept.txt").is_file()


def test_an_entry_that_is_not_a_case_id_removes_nothing(world, tmp_path) -> None:
    root = stale_root(tmp_path, ["..", "index", "manifests", "../outside"])
    docs = export(world, root)
    assert [e["case_id"] for e in docs["index"]["cases"]] == ["fx-grid"]
    assert (tmp_path / "data" / "outside" / "kept.txt").is_file() and (root / "notes" / "kept.txt").is_file()
    assert (root / "manifests" / "index.json").is_file() and (root / "manifests" / "fx-grid.json").is_file()
