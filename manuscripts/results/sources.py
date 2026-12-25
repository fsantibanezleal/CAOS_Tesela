"""What the outputs read. Paths come from the matrix's own location (the layout of ``data/derived/`` and of the fixture
provider tree is the same), from the two root variables and from the repository; no machine path is written here."""
from __future__ import annotations

import csv
import importlib.util
import re
from functools import cached_property
from pathlib import Path
from typing import Any

import numpy as np
from pipeline import methods as methods_mod
from pipeline import roots
from pipeline.io import contract, formats

REPO = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parents[1] / "data"  # copies of the engine's measurements (data/README.md)
ABLATION_BOUND = "e1e-3"
ERA5 = "era5"


class Missing(Exception):
    """A source an output needs is absent or does not fit the matrix; the message names it."""


class Sources:
    def __init__(self, matrix_path: str | Path) -> None:
        self.matrix_path = Path(matrix_path).resolve()
        self.derived = self.matrix_path.parent
        self.base = self.derived.parent.parent  # the repository, or the fixture provider tree
        self.generated: Path | None = None  # the folder of the document being written
        self.matrix: dict = formats.read_json(self.matrix_path)
        contract.require(self.matrix, "method-matrix", self.matrix_path.name)
        self.cases = [c["case_id"] for c in self.matrix["cases"]]
        self.methods = {m["method_id"]: m for m in self.matrix["methods"]}
        self.bounds = [b["tag"] for b in self.matrix["bounds"]]
        self.bound_rel = {b["tag"]: b["bound_rel"] for b in self.matrix["bounds"]}
        self.cells = {(c["case_id"], c["method_id"], c["bound"]): c for c in self.matrix["cells"]}

    # ---- the matrix ------------------------------------------------------------------------------------------------------

    def cell(self, case: str, method: str, bound: str) -> dict | None:
        return self.cells.get((case, method, bound))

    def measured(self, case: str, method: str, bound: str) -> bool:
        c = self.cell(case, method, bound)
        return c is not None and c["status"] == "measured"

    def name(self, method: str) -> str:
        return self.methods[method]["name"]["en"]

    def label(self, method: str) -> str:
        """The name of a row, also of one the matrix does not list (the tolerance sweep has some)."""
        return self.name(method) if method in self.methods else methods_mod.get(method).name["en"]

    @property
    def main_bound(self) -> str:
        return ABLATION_BOUND if ABLATION_BOUND in self.bounds else self.bounds[0]

    def comparison(self, case: str, bound: str, a: str, b: str) -> dict | None:
        for c in self.matrix["comparisons"]:
            if (c["case_id"], c["bound"], c["method_a"], c["method_b"]) == (case, bound, a, b):
                return c
        return None

    def focus(self, preferred: tuple[str, ...]) -> list[str]:
        """The named cases the matrix holds; a matrix with none of them (the fixture) gives all of its cases."""
        found = [c for c in preferred if c in self.cases]
        return found or list(self.cases)

    # ---- the committed documents beside the matrix ----------------------------------------------------------------------

    def _json(self, path: Path, what: str, schema: str | None = None) -> Any:
        if not path.is_file():
            raise Missing(f"{what} ({path.name} is absent)")
        doc = formats.read_json(path)
        if schema:
            contract.require(doc, schema, path.name)
        return doc

    def manifest(self, case: str) -> dict:
        return self._json(self.derived / "manifests" / f"{case}.json", f"case manifest of {case}", "case-manifest")

    def split(self, case: str) -> dict:
        return self._json(self.derived.parent / "splits" / f"{case}.json", f"split manifest of {case}", "split-manifest")

    def source(self, dataset: str) -> dict:
        return self._json(self.derived.parent / "sources" / f"{dataset}.json", f"source manifest of {dataset}",
                          "source-manifest")

    def is_2d(self, case: str) -> bool:
        domain = self.manifest(case)["domain"]
        return domain["kind"] in ("mesh2d", "latlon") or (domain["shape"] is not None and len(domain["shape"]) == 2)

    @cached_property
    def selection(self) -> dict:
        path = self.base / "data-pipeline" / "config" / "selection.json"
        return self._json(path, "selection of the tunable rows")

    def checkpoints(self) -> list[dict]:
        folder = self.base / "models" / "tokenizer"
        found = [self._json(p, "checkpoint manifest", "checkpoint-manifest") for p in sorted(folder.glob("*/*.json"))]
        if not found:
            raise Missing("checkpoint manifests (models/tokenizer holds none)")
        return found

    def bundle(self, case: str, bound: str) -> "Bundle":
        path = self.derived / case / bound / "bundle.json"
        doc = self._json(path, f"case bundle of {case} at {bound}", "case-bundle")
        binary = self.derived / doc["binary"]["path"]
        if not binary.is_file():
            raise Missing(f"case bundle binary of {case} at {bound}")
        return Bundle(doc, binary.read_bytes())

    # ---- the data and models roots ---------------------------------------------------------------------------------------

    def tree(self) -> roots.Tesela:
        try:
            return roots.Tesela(roots.tesela_root())
        except roots.RootError as error:
            raise Missing(f"data root: {error}") from None

    def records(self, case: str, method: str, bound: str) -> list[dict]:
        """The result records behind a measured cell, checked against it so that records of another bake are never
        drawn beside this matrix."""
        path = self.tree().results_path(case, method, bound)
        rows = formats.read_jsonl(path)
        what = f"result records of {case}, {method}, {bound}"
        if not rows:
            raise Missing(what)
        for row in rows:
            contract.require(row, "result-record", what)
        cell = self.cell(case, method, bound)
        if cell is None or cell["status"] != "measured":
            raise Missing(f"{what}: the matrix has no measured cell")
        median = float(np.median([r["bpv"] for r in rows]))
        if len(rows) != cell["n"] or not np.isclose(median, cell["bpv"]["median"], rtol=1e-9):
            raise Missing(f"{what}: the records on disk are not those of the matrix")
        return rows

    def field(self, case: str, sample: str) -> tuple[dict, np.ndarray]:
        tree = self.tree()
        folder = tree.fields_dir(case)
        what = f"field record of {case} {sample}"
        record = self._json(folder / f"{sample}.json", what, "field-record")
        array = tree.base / record["array"]["path"]
        if not array.is_file() or formats.sha256_file(array) != record["array"]["sha256"]:
            raise Missing(f"{what}: the array is absent or fails its hash")
        shape = record["domain"].get("shape") or [record["domain"]["n_values"]]
        return record, np.asarray(formats.read_raw(array, record["dtype"], tuple(shape)))

    def train_log(self) -> list[dict]:
        try:
            path = roots.models_root() / "tesela" / "train-log.jsonl"
        except roots.RootError as error:
            raise Missing(f"models root: {error}") from None
        rows = formats.read_jsonl(path)
        if not rows:
            raise Missing("train log (tesela/train-log.jsonl under the models root)")
        return rows

    # ---- the other documents ----------------------------------------------------------------------------------------------

    def tolerance(self) -> dict:
        return self._json(self.derived / "tolerance.json", "tolerance sweep", "tolerance-sweep")

    def recovery(self, case: str, bound: str) -> dict:
        return self._json(self.derived / case / bound / "recovery.json", f"recovery fixture of {case} at {bound}",
                          "recovery-fixture")

    def engine_data(self, name: str) -> list[dict]:
        """The rows of a CSV file copied from the engine's repository."""
        path = DATA / name
        if not path.is_file():
            raise Missing(f"engine measurements ({name} is absent from manuscripts/data)")
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def contexts(self) -> dict:
        path = (self.generated or Path()) / "contexts.json"
        if not path.is_file():
            raise Missing("contexts.json (write it with manuscripts/causal_contexts.py)")
        return formats.read_json(path)


class Bundle:
    def __init__(self, doc: dict, data: bytes) -> None:
        self.doc = doc
        self._data = data
        self._entries = {a["name"]: a for a in doc["arrays"]}

    def __contains__(self, name: str) -> bool:
        return name in self._entries

    def array(self, name: str) -> np.ndarray:
        if name not in self._entries:
            raise Missing(f"array {name} of the case bundle of {self.doc['case_id']} at {self.doc['bound']['tag']}")
        e = self._entries[name]
        dtype = np.dtype(e["dtype"]).newbyteorder("<")
        out = np.frombuffer(self._data, dtype=dtype, count=int(np.prod(e["shape"])), offset=e["offset"]).reshape(e["shape"])
        if e.get("scale") is not None:
            return out.astype(np.float64) * e["scale"] + (e.get("origin") or 0.0)
        return out


def engine_modules() -> dict[str, str]:
    """Codec id to the module of the installed engine that declares it, read from the package's source (nothing is
    imported, so the learned modules do not load their framework)."""
    spec = importlib.util.find_spec("teselado")
    root = Path(spec.origin).parent
    out: dict[str, str] = {}
    for path in sorted(root.rglob("*.py")):
        for codec in re.findall(r'^    id = "([a-z0-9-]+)"', path.read_text(encoding="utf-8"), flags=re.M):
            out[codec] = "teselado." + ".".join(path.relative_to(root).with_suffix("").parts)
    return out
