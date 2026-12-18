"""CONTRACT 2, artifact (pipeline -> web). The case manifest is the authoritative, versioned record of a baked case: its
source and licence, domain, split counts, bounds, engine versions, the artifacts it names with their measured lane and
gate, the headline metrics, the model slot's provenance and the checked expectations. The index inventories every baked
case and names the further documents the site serves (the method matrix). Both are pure functions of the bake: no
wall-clock time."""
from __future__ import annotations

from typing import Any

from teselado import __version__ as TESELADO_VERSION

from .. import __version__
from ..cases.base import Case

INDEX_REL = "manifests/index.json"
MANIFEST_SCHEMA = "tesela.manifest/v1"
INDEX_SCHEMA = "tesela.index/v1"


def build_case_manifest(*, case: Case, source: dict, split: dict, domain_header: dict, variable_range: list[float],
                        bounds: list[dict], seed: int, artifacts: list[dict], metrics: dict[str, float],
                        models: dict[str, str], expect: dict[str, list[float]]) -> dict:
    licence = source["licence"]
    return {
        "schema": MANIFEST_SCHEMA,
        "case_id": case.id,
        "title": case.title,
        "category": case.category,
        "real_or_synthetic": case.real_or_synthetic,
        "source": {
            "dataset_id": source["dataset_id"], "title": source["title"], "licence_id": licence["id"],
            "licence_url": licence.get("url"), "attribution": licence["attribution"],
            "share_alike": licence["share_alike"], "citation": source["citation"]["text"],
            "doi": source["citation"].get("doi"), "url": source["url"],
        },
        "domain": {"kind": domain_header["kind"], "shape": domain_header.get("shape"), "n_values": domain_header["n_values"],
                   "sha256": domain_header["sha256"], "weights": case.weights, "per_sample": case.per_sample},
        "variable": {"name": case.variable, "unit": case.unit, "range": variable_range},
        "split": {"policy": split["policy"], **{k: split["counts"][k] for k in ("train", "val", "test", "evaluate")}},
        "bounds": bounds,
        "default_bound": case.default_bound,
        "engine": {"package": "teselado", "version": TESELADO_VERSION, "pipeline": __version__},
        "seed": seed,
        "publish": ({"mode": "metrics", "reason": case.publish_reason} if case.publish == "metrics-only"
                    else {"mode": "bundle"}),
        "artifacts": artifacts,
        "metrics": metrics,
        "models": models,
        "expect": expect,
    }


def index_entry(manifest: dict, manifest_path: str) -> dict[str, Any]:
    return {"case_id": manifest["case_id"], "title": manifest["title"], "category": manifest["category"],
            "manifest_path": manifest_path, "domain_kind": manifest["domain"]["kind"], "n_bounds": len(manifest["bounds"])}


def build_index(entries: list[dict], default_case: str, files: list[str]) -> dict:
    """entries: index entries -> the flat authoritative inventory, with the case the App opens on."""
    if default_case not in {e["case_id"] for e in entries}:
        raise ValueError(f"default case {default_case!r} is not among the baked cases")
    return {
        "schema": INDEX_SCHEMA,
        "engine_version": __version__,
        "teselado_version": TESELADO_VERSION,
        "n_cases": len(entries),
        "default_case": default_case,
        "cases": sorted(entries, key=lambda e: e["case_id"]),
        "files": sorted(files),
    }
