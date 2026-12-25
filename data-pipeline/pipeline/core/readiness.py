"""The readiness document (catalog row readiness, ADR-0080 decisions 3 and 4): what is real in this build, computed
from docs/contracts/catalog.md and the repository state, never written by hand.

A pure function of its inputs: no clock, no randomness, rows in catalog order, ``missing`` sorted. The rules, their
order (first match wins) and their reasons are the catalog's ``## Missing-data states`` table; tests/contracts/
test_readiness.py parses that table and holds every reason here to it. Stdlib only, so scripts/check_readiness.py runs
in CI without installing the pipeline's dependencies.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA = "tesela.readiness/v1"
CATALOG_REL = "docs/contracts/catalog.md"
INDEX_REL = "manifests/index.json"
MATRIX_REL = "matrix.json"
SOURCES_REL = "data/sources"
SPLITS_REL = "data/splits"
CHECKPOINTS_REL = "tokenizer"
MARKER_REL = "training/tokenizer"
STATUSES = ("real", "active")  # the catalog's status vocabulary (its Contracts section), exactly, lower case
MODEL_SLOT = "tokenizer"
TOLERANCE_REL = "tolerance.json"
DERIVED_ROWS = ("case-index", "case-manifest", "case-bundle", "recovery-fixture", "method-matrix", "tolerance-sweep")
BUNDLE_SCHEMAS = ("tesela.bundle/v1", "binary")
RECOVERY_SCHEMA = "tesela.recovery/v1"

# the catalog's reasons as (en, es) templates, in the order of its Missing-data table
T_PROVIDER = ("Served by its provider ({provider}); the real producer is not built yet.",
              "Lo sirve su proveedor ({provider}); el productor real aún no está construido.")
T_NOT_BAKED = ("The pipeline has not baked this build.", "El pipeline no ha generado esta versión.")
T_MANIFESTS = ("{n} of {total} manifests are absent.", "Faltan {n} de {total} manifiestos.")
T_BUNDLES = ("{n} of {total} bundle files are absent.", "Faltan {n} de {total} archivos de paquete.")
T_RECOVERY = ("{n} of {total} recovery fixtures are absent.", "Faltan {n} de {total} fixtures de recuperación.")
T_NO_MATRIX = ("The method matrix has not been exported.", "La matriz de métodos no se ha exportado.")
T_NO_TOLERANCE = ("The tolerance sweep has not been measured.", "El barrido de tolerancias no se ha medido.")
T_STALE = ("Baked by {engine_version}; the product is {version}.",
           "Generado por {engine_version}; el producto es {version}.")
T_NO_SOURCES = ("No source manifest is committed.", "No hay un manifiesto de fuentes versionado.")
T_NO_SPLITS = ("{n} of {total} baked cases have no split manifest.",
               "{n} de {total} casos generados no tienen manifiesto de partición.")
T_NO_CHECKPOINT = ("No released tokenizer; the principal-components baseline answers.",
                   "No hay un tokenizador publicado; responde la línea base de componentes principales.")
T_BASELINE_BAKE = ("The bake's learned descriptions come from the baseline; bake again to use the released tokenizers.",
                   "Las descripciones aprendidas de la generación vienen de la línea base; genere de nuevo para usar los "
                   "tokenizadores publicados.")
T_TRAINING = ("The released tokenizers answer; newer ones are training.",
              "Responden los tokenizadores publicados; hay otros más nuevos en entrenamiento.")
T_API = ("The API lane is dormant; the site reads the committed documents.",
         "La API está inactiva; el sitio lee los documentos versionados.")


def parse_catalog(text: str) -> list[dict[str, str]]:
    """The rows of the ``## Contracts`` table, one dict per row keyed by the lower-cased header cells."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "## Contracts")
    table: list[list[str]] = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        if ln.startswith("|"):
            table.append([c.strip() for c in ln.strip().strip("|").split("|")])
    header = [c.lower() for c in table[0]]
    return [dict(zip(header, cells)) for cells in table[2:]]  # table[1] is the separator


def _fill(tpl: tuple[str, str], **vals: object) -> dict[str, str]:
    out = []
    for text in tpl:
        for k, v in vals.items():
            text = text.replace("{" + k + "}", str(v))
        out.append(text)
    return {"en": out[0], "es": out[1]}


def _json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _valid_checkpoint(doc: Any) -> bool:
    """A checkpoint manifest (models/tokenizer/<case_id>/<key>.json) in the form of its schema's required fields (the schema itself is validated by the tests)."""
    return (isinstance(doc, dict) and doc.get("schema") == "tesela.checkpoint/v1" and doc.get("slot") == MODEL_SLOT
            and all(k in doc for k in ("method_id", "case_id", "architecture", "training", "metrics", "weights", "engine")))


class _Facts:
    """What the repository says, read once: the index, the absent manifests and artifacts, the splits, the checkpoints."""

    def __init__(self, repo_root: Path, derived_root: Path, models_dir: Path, version: str) -> None:
        self.version = version
        index = _json(derived_root / INDEX_REL)
        self.index: dict | None = index if isinstance(index, dict) else None
        self.engine_version = str(self.index.get("engine_version")) if self.index else ""
        self.manifests_total = 0
        self.manifests_missing: list[str] = []
        self.bundles_total = 0
        self.bundles_missing: list[str] = []
        self.recovery_total = 0
        self.recovery_missing: list[str] = []
        self.baseline_bake = False  # a manifest records that the slot's baseline produced its learned descriptions
        self.cases: list[str] = []
        if self.index:
            for entry in self.index.get("cases", []):
                self.cases.append(entry["case_id"])
                rel = entry["manifest_path"]
                self.manifests_total += 1
                manifest = _json(derived_root / rel)
                if not isinstance(manifest, dict):
                    self.manifests_missing.append(rel)
                    continue
                models = manifest.get("models")
                if isinstance(models, dict) and models.get(MODEL_SLOT) == "baseline":
                    self.baseline_bake = True
                for art in manifest.get("artifacts", []):
                    if not isinstance(art, dict) or "path" not in art:
                        continue
                    present = (derived_root / art["path"]).is_file()
                    if art.get("schema") in BUNDLE_SCHEMAS:
                        self.bundles_total += 1
                        if not present:
                            self.bundles_missing.append(art["path"])
                    elif art.get("schema") == RECOVERY_SCHEMA:
                        self.recovery_total += 1
                        if not present:
                            self.recovery_missing.append(art["path"])
        self.matrix_present = (derived_root / MATRIX_REL).is_file()
        sweep = _json(derived_root / TOLERANCE_REL)  # a command of its own writes it: its version is its own
        self.tolerance_present = isinstance(sweep, dict)
        self.tolerance_version = str(sweep.get("engine_version")) if isinstance(sweep, dict) else ""
        self.sources_present = any((repo_root / SOURCES_REL).glob("*.json")) if (repo_root / SOURCES_REL).is_dir() else False
        self.splits_missing = [f"{SPLITS_REL}/{c}.json" for c in self.cases if not (repo_root / SPLITS_REL / f"{c}.json").is_file()]
        ckpt_dir = models_dir / CHECKPOINTS_REL
        self.checkpoint_ok = ckpt_dir.is_dir() and any(_valid_checkpoint(_json(p)) for p in sorted(ckpt_dir.glob("*/*.json")))
        self.marker = (models_dir / MARKER_REL).is_file()


def _entry(row: dict[str, str], state: str, provenance: str | None, reason: dict | None,
           missing: list[str] | None = None) -> dict:
    return {"id": row["id"], "version": row["version"], "status": row["status"], "provenance": provenance,
            "state": state, "reason": reason, "missing": sorted(missing or [])}


def _check_status(row: dict[str, str]) -> None:
    if row["status"] not in STATUSES:
        raise ValueError(f"catalog row {row['id']!r}: status {row['status']!r} is not one of "
                         f"{' or '.join(repr(s) for s in STATUSES)} (lower case, no other value)")


def _provider(row: dict[str, str]) -> dict:
    provider = row.get("provider", "").replace("`", "")
    return _entry(row, "provider", provider.split(":", 1)[0] or "stub", _fill(T_PROVIDER, provider=provider))


def _rule(row: dict[str, str], f: _Facts) -> dict:
    """The first rule of the catalog's Missing-data table that matches ``row``."""
    rid = row["id"]
    _check_status(row)
    if row["status"] == "active":
        return _provider(row)
    derived = rid in DERIVED_ROWS
    if derived and f.index is None:
        return _entry(row, "missing", None, _fill(T_NOT_BAKED))
    if rid == "case-manifest" and f.manifests_missing:
        return _entry(row, "partial", "real", _fill(T_MANIFESTS, n=len(f.manifests_missing), total=f.manifests_total),
                      f.manifests_missing)
    if rid == "case-bundle" and f.bundles_missing:
        return _entry(row, "partial", "real", _fill(T_BUNDLES, n=len(f.bundles_missing), total=f.bundles_total),
                      f.bundles_missing)
    if rid == "recovery-fixture" and f.recovery_missing:
        return _entry(row, "partial", "real", _fill(T_RECOVERY, n=len(f.recovery_missing), total=f.recovery_total),
                      f.recovery_missing)
    if rid == "method-matrix" and not f.matrix_present:
        return _entry(row, "missing", None, _fill(T_NO_MATRIX))
    if rid == "tolerance-sweep" and not f.tolerance_present:
        return _entry(row, "missing", None, _fill(T_NO_TOLERANCE))
    baked = f.tolerance_version if rid == "tolerance-sweep" else f.engine_version
    if derived and baked != f.version:
        return _entry(row, "stale", "real", _fill(T_STALE, engine_version=baked, version=f.version))
    if rid == "source-manifest" and not f.sources_present:
        return _entry(row, "missing", None, _fill(T_NO_SOURCES))
    if rid == "split-manifest" and f.splits_missing:
        return _entry(row, "partial", "real", _fill(T_NO_SPLITS, n=len(f.splits_missing), total=len(f.cases)),
                      f.splits_missing)
    if rid == MODEL_SLOT and not f.checkpoint_ok:
        return _entry(row, "training", "baseline", _fill(T_NO_CHECKPOINT))
    if rid == MODEL_SLOT and f.baseline_bake:
        return _entry(row, "training", "baseline", _fill(T_BASELINE_BAKE))
    if rid == MODEL_SLOT and f.marker:
        return _entry(row, "training", "real", _fill(T_TRAINING))
    if rid == "api":
        return _entry(row, "missing", None, _fill(T_API))
    return _entry(row, "available", "real", None)


def compute(*, repo_root: str | Path, derived_root: str | Path, models_dir: str | Path,
            catalog_path: str | Path | None = None, version: str | None = None, providers_only: bool = False) -> dict:
    """The readiness document of the repository at ``repo_root``, whose baked documents are under ``derived_root``
    and whose released checkpoints are in ``models_dir``. ``catalog_path`` and ``version`` default to the repository's.
    ``providers_only`` is the provider tree's own document: every row but the dormant API is served by its provider."""
    root = Path(repo_root)
    catalog = Path(catalog_path) if catalog_path else root / CATALOG_REL
    raw = catalog.read_bytes().replace(b"\r\n", b"\n")
    ver = version if version is not None else (root / "VERSION").read_text(encoding="utf-8").strip()
    facts = _Facts(root, Path(derived_root), Path(models_dir), ver)
    rows = [r for r in parse_catalog(raw.decode("utf-8")) if r["id"] != "readiness"]
    entries = []
    for r in rows:
        if providers_only and r["id"] != "api":
            _check_status(r)
            entries.append(_provider(r))
        else:
            entries.append(_rule(r, facts))
    return {"schema": SCHEMA, "product_version": ver, "catalog_sha256": hashlib.sha256(raw).hexdigest(),
            "contracts": entries}


def write(derived_root: str | Path, doc: dict) -> int:
    """Write ``<derived_root>/readiness.json`` as compact JSON, no trailing newline; return its byte size."""
    p = Path(derived_root) / "readiness.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    p.write_bytes(data)
    return len(data)
