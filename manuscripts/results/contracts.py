"""The contract tables of the technical report's appendix, written from the schema files: one ``longtable`` per row of the
contract catalog with every field, its type, its unit, the values the schema accepts and whether a document must carry it.

    python manuscripts/results/contracts.py [--out-root PATH]

The schemas hold no units, so they are declared here by field name. A number without a unit, a pattern without words or a schema
keyword this module does not know stops it: a table never leaves a field out in silence."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "docs" / "contracts" / "catalog.md"
DOC = "tesela-technical-report"

TITLES = {
    "source-manifest": "source manifest", "split-manifest": "split manifest", "field-record": "field record",
    "description-container": "header of the description container", "tokenizer": "checkpoint manifest", "result-record": "result record",
    "method-matrix": "method matrix", "case-index": "case index", "case-manifest": "case manifest", "case-bundle": "case bundle",
    "recovery-fixture": "recovery fixture", "tolerance-sweep": "tolerance sweep", "readiness": "readiness document",
    "api": "read-only interface"}

VALUE, INTEGRAL, OF_EPS, OF_TAU, OF_RANGE = "$[u]$", "$[u][w]$", r"of $\varepsilon$", r"of $\tau$", "of the range"
NONE = "--"  # an index, a seed, a level or a checksum
UNITS = {
    VALUE: "eps eps_q delta min max mean std tolerance range",
    INTEGRAL: "tau",
    OF_RANGE: "bound_rel eps_rel",
    r"of $\varepsilon W$": "share shares",
    OF_EPS: "max_err_over_eps bound_over_eps cuda_difference",
    OF_TAU: "integral_err_over_tau",
    "bit": "bits payload_bits offset_bits map_bits symbol_bits stream_bits",
    "bit per value": "bpv",
    "byte": "bytes header_bytes offset model_bytes trace_bytes trace_bytes_budget",
    "ms": "encode_ms decode_ms run_ms_budget",
    "dB": "psnr",
    "share": "codebook_usage conserving_share offset_share differences_share map_share share_with_classes refine_share spectrum_kept symbols_share",
    "pure number": "rel_l2 rel_l2_weighted val_rel_l2 perplexity tightness median_ratio max_ratio ratio_vs_lorenzo lr tol",
    "probability": "wilcoxon_p",
    "of the array": "scale origin",
    "as the measure": "metrics expect",
    "values": "n_values violations",
    "values per axis": "shape",
    "fields": "n n_evaluate bound_violations constant out_of_range",
    "runs": "n_runs",
    "cases": "n_cases",
    "bounds": "n_bounds",
    "regions": "n_regions",
    "leaves": "n_leaves",
    "classes": "n_classes",
    "offsets": "offset_count distinct_offsets",
    "symbols": "n_symbols count",
    "codes": "n_used codebook_size",
    "samples": "train val test evaluate start stop step",
    "items": "batch",
    "steps": "steps",
    "iterations": "iterations max_iter",
    "epochs": "epochs",
    "fits": "restarts",
    "parameters": "n_parameters",
    "streams": "streams",
    "functionals": "functionals",
    "leaf size": "patch",
    NONE: "seed level crc32 training_abi index",
}
BY_NAME = {name: unit for unit, names in UNITS.items() for name in names.split()}
BY_PATH = {
    ("recovery-fixture", "step"): VALUE,
    ("case-bundle", "prefixes[].bound"): VALUE, ("description-container", "prefixes[].bound"): VALUE,
    ("method-matrix", "cells[].conservation.offset_count.min"): "offsets", ("method-matrix", "cells[].conservation.offset_count.max"): "offsets",
    ("method-matrix", "cells[].residual_classes.n_classes.min"): "classes", ("method-matrix", "cells[].residual_classes.n_classes.max"): "classes",
    ("tolerance-sweep", "points[].offset_count.min"): "offsets", ("tolerance-sweep", "points[].offset_count.max"): "offsets",
}
PATTERNS = {
    r"^[0-9a-f]{64}$": "64 hexadecimal digits", r"^[0-9a-f]{32}$": "32 hexadecimal digits",
    r"^[a-z0-9][a-z0-9-]*$": "lower-case identifier", r"^[a-z0-9][a-z0-9_.-]*$": "lower-case name",
    r"^[A-Za-z0-9][A-Za-z0-9_.-]*$": "letters, digits, dot, dash, underscore",
    r"^(?!/)(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9_./-]*$": r"relative path without \path{..}",
    r"^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9_.=/-]*$": r"relative path without \path{..}",
    r"^manifests/[^/\\]+\.json$": r"path of a file in \path{manifests/}",
    r"^e[0-9]+e-[0-9]+$": r"bound tag such as \path{e1e-3}",
    r"^\d+\.\d{2}\.\d{3}$": "version of the form 0.01.000", r"^\d+\.\d+\.\d+$": "three numbers, dotted",
    r"^10\.[0-9]{4,9}/\S+$": "DOI", r"^https://[^\s]+$": "HTTPS URL",
    r"^[0-9]{2,}-[0-9]{4,}$": "run, $k$-$g$", r"^\d{4}-\d{2}-\d{2}$": "year, month, day",
}
ANNOTATIONS = {"description", "$ref", "$defs", "$schema", "$id", "title"}
SHAPE = {"type", "properties", "required", "additionalProperties", "propertyNames", "items", "prefixItems", "minItems", "maxItems",
         "minimum", "maximum", "exclusiveMinimum", "pattern", "minLength", "enum", "const", "oneOf"}
RULES = {"if", "then", "else", "not", "contains", "allOf", "anyOf"}  # rules between fields: the text of the report states them
INTERVAL = ("median", "ci_low", "ci_high")
RULE = "a rule ties its members"


class Undeclared(ValueError):
    """A field, a pattern or a keyword the tables have no words for."""


@dataclass(frozen=True)
class Field:
    path: str
    kind: str
    unit: str
    values: str
    required: bool
    numeric: bool = False
    members: tuple[str, ...] = field(default=())


def catalog() -> list[tuple[str, str, str]]:
    """``(id, version, schema path)`` of every row of the catalog, in its order."""
    lines = CATALOG.read_text(encoding="utf-8").split("## Contracts", 1)[1].split("\n## ", 1)[0].splitlines()
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in lines if line.startswith("|")]
    head = rows[0]
    at = [head.index(name) for name in ("id", "version", "schema file")]
    return [(r[at[0]], r[at[1]], r[at[2]]) for r in rows[2:]]


def unit_of(cid: str, path: str) -> str | None:
    parts = path.replace("[]", "").split(".")
    if len(parts) > 1 and parts[-2] in ("decoders", "decoders_integral"):
        return OF_EPS if parts[-2] == "decoders" else OF_TAU
    return BY_PATH.get((cid, path)) or BY_NAME.get(parts[-1])


def _resolved(schema: dict, root: dict) -> dict:
    while "$ref" in schema:
        target = root["$defs"][schema["$ref"].split("/")[-1]]
        schema = {**target, **{k: v for k, v in schema.items() if k != "$ref"}}
    return schema


def _merged(cid: str, path: str, schema: dict, root: dict) -> tuple[dict, bool]:
    """The schema with its references followed and its null alternative folded into ``type``; True when it may be null."""
    schema = _resolved(schema, root)
    unknown = set(schema) - ANNOTATIONS - SHAPE - RULES
    if unknown:
        raise Undeclared(f"{cid}: {path or 'the document'} uses the keyword {', '.join(sorted(unknown))}")
    kinds = schema.get("type")
    null = isinstance(kinds, list) and "null" in kinds
    if isinstance(kinds, list):
        schema = {**schema, "type": [k for k in kinds if k != "null"]}
    if None in schema.get("enum", []):
        schema, null = {**schema, "enum": [v for v in schema["enum"] if v is not None]}, True
    options = [_resolved(o, root) for o in schema.get("oneOf", [])]
    if options and all("type" in o or "enum" in o or "const" in o for o in options):
        rest = [o for o in options if o.get("type") != "null"]
        if len(rest) != 1:
            raise Undeclared(f"{cid}: {path} has {len(rest)} alternatives that are not null")
        inner, inner_null = _merged(cid, path, rest[0], root)
        return {**{k: v for k, v in schema.items() if k != "oneOf"}, **inner}, null or inner_null or len(rest) < len(options)
    return schema, null


def _names(names) -> str:
    return ", ".join(rf"\path{{{n}}}" for n in names)


def _plain(cid: str, path: str, s: dict) -> str:
    """The accepted values of a value that is not an object with named members."""
    if "const" in s:
        c = s["const"]
        return f"constant {json.dumps(c)}" if isinstance(c, (bool, int, float)) else rf"constant \path{{{c}}}"
    if "enum" in s:
        return _names(s["enum"])
    if "pattern" in s:
        if s["pattern"] not in PATTERNS:
            raise Undeclared(f"{cid}: {path} has a pattern without words: {s['pattern']}")
        return PATTERNS[s["pattern"]]
    parts = []
    if "minimum" in s:
        parts.append(f"at least {s['minimum']}")
    if "exclusiveMinimum" in s:
        parts.append(f"above {s['exclusiveMinimum']}")
    if "maximum" in s:
        parts.append(f"at most {s['maximum']}")
    if s.get("minLength"):
        parts.append("non-empty" if s["minLength"] == 1 else f"at least {s['minLength']} characters")
    if parts:
        return ", ".join(parts)
    kind = _kind(s)
    return {"boolean": "true or false", "string": "any text", "integer": "any integer", "number": "finite number"}.get(kind, "")


def _kind(s: dict) -> str:
    kinds = s.get("type")
    if isinstance(kinds, list):
        return " or ".join(kinds)
    if kinds is None:
        value = s.get("const", (s.get("enum") or [""])[0])
        return "boolean" if isinstance(value, bool) else "integer" if isinstance(value, int) else "string"
    return kinds


def _is_number(s: dict) -> bool:
    return bool({"integer", "number"} & set(_kind(s).split(" or ")))


def _count(s: dict) -> str:
    low, high = s.get("minItems", 0), s.get("maxItems")
    if high is not None:
        return f"{low} items; " if low == high else f"{low} to {high} items; "
    return f"at least {low}; " if low else ""


def walk(cid: str, schema: dict, root: dict | None = None, path: str = "", required: bool = True) -> list[Field]:
    """The rows of a schema, depth first in its own order; the root of a document has no row of its own."""
    root = schema if root is None else root
    s, null = _merged(cid, path, schema, root)
    kind = _kind(s) + (" or null" if null else "")
    unit = unit_of(cid, path)
    ruled = f"; {RULE}" if RULES & set(s) or "oneOf" in s else ""

    def row(values: str, *, numeric: bool = False, members: tuple[str, ...] = (), with_unit: bool = True) -> Field:
        if numeric and not unit:
            raise Undeclared(f"{cid}: {path} is a number without a declared unit")
        return Field(path, kind, unit if numeric and with_unit else NONE, (values + ruled).lstrip("; "), required, numeric, members)

    if "properties" in s or s.get("type") == "object":
        members = s.get("properties", {})
        extra = s.get("additionalProperties")
        if tuple(members) == INTERVAL:
            return [row(rf"{_names(INTERVAL)}: the median and its 95\,\% interval", numeric=True, members=INTERVAL)]
        if set(members) == {"en", "es"}:
            return [row("text in English and Spanish", members=("en", "es"))]
        out: list[Field] = []
        if path:
            words, numeric = _names(members), False
            if not members or isinstance(extra, dict):
                entry = _merged(cid, path, extra, root)[0] if isinstance(extra, dict) else None
                numeric = entry is not None and (_is_number(entry) or any(_is_number(p) for p in entry.get("prefixItems", [])))
                what = "of any type" if entry is None else (_count(entry) + "numbers") if "prefixItems" in entry else _plain(cid, path, entry)
                words = (words + "; " if words else "") + ("other " if members else "") + f"named entries: {what}"
            out.append(row(words, numeric=numeric and bool(unit), members=tuple(members)))
            if numeric and not unit:
                raise Undeclared(f"{cid}: {path} holds numbers without a declared unit")
        for name, sub in members.items():
            out += walk(cid, sub, root, f"{path}.{name}" if path else name, name in s.get("required", []))
        return out
    if s.get("type") in ("array", ["array"]):
        if "prefixItems" in s:
            return [row(_count(s) + "numbers, the lower first", numeric=True)]
        item, item_null = _merged(cid, path + "[]", s.get("items", {}), root)
        if "properties" in item and set(item["properties"]) != {"en", "es"}:
            inner = walk(cid, item, root, path + "[]", True)
            named = tuple(item["properties"])
            tied = f"; {RULE}" if RULES & set(item) else ""
            head = row(_count(s) + f"items with {_names(named)}{tied}", members=named)
            return [head, *inner[1:]]
        words = f"{_kind(item)}{' or null' if item_null else ''}, {_plain(cid, path, item)}" if item else "of any type"
        return [row(_count(s) + f"items: {words}", numeric=bool(item) and _is_number(item))]
    return [row(_plain(cid, path, s), numeric=_is_number(s) and "const" not in s)]


def _shared(rows: list[Field]) -> list[Field]:
    """Blocks of three members or more that repeat an earlier block of the document, unit by unit, are named and not listed again."""
    blocks: dict[tuple, str] = {}
    out: list[Field] = []
    skip: str | None = None
    for i, r in enumerate(rows):
        if skip and r.path.startswith(skip):
            continue
        skip = None
        prefix = r.path + ("[]." if r.kind.startswith("array") else ".")
        inner = [q for q in rows[i + 1:] if q.path.startswith(prefix)]
        key = tuple((q.path[len(prefix):], q.kind, q.unit, q.values, q.required) for q in inner)
        if len(key) >= 3 and key in blocks:
            out.append(replace(r, values=rf"{r.values}, as in \path{{{blocks[key]}}}"))
            skip = prefix
            continue
        if len(key) >= 3:
            blocks[key] = r.path
        out.append(r)
    return out


def _bodies(document: dict) -> list[Field]:
    """The interface: its routes, then the bodies that document defines itself."""
    out = []
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            codes = ", ".join(operation["responses"])
            content = operation["responses"]["200"]["content"]["application/json"]["schema"]
            refs = [o["$ref"].split("/")[-1] for o in content.get("oneOf", [content])]
            out.append(Field(path, f"{method.upper()} route", NONE, f"answers {codes}; body {_names(refs)}", True))
    for name, schema in document["components"]["schemas"].items():
        if "$ref" not in schema:
            for r in walk("api", schema):
                out.append(replace(r, path=f"{name}.{r.path}"))
    return out


def fields(cid: str) -> list[Field]:
    path = next(p for i, _, p in catalog() if i == cid)
    document = json.loads((ROOT / path).read_text(encoding="utf-8"))
    return _bodies(document) if "paths" in document else _shared(walk(cid, document))


def table(cid: str) -> str:
    version = next(v for i, v, _ in catalog() if i == cid)
    ragged = r">{\raggedright\arraybackslash}"
    caption = (rf"Every field of the {TITLES[cid]}, schema {version}: its type, its unit, the values the schema accepts and whether a "
               r"document must carry it. A dot enters a block and brackets enter the items of an array.")
    if cid == "api":
        caption = (rf"The routes of the {TITLES[cid]}, schema {version}, with the status codes and the body of each, and the fields of the "
                   r"bodies that its document defines itself.")
    head = r"Field & Type & Unit & Accepted values & Required \\"
    lines = [
        r"{\footnotesize", r"\setlength{\tabcolsep}{4pt}",
        rf"\begin{{longtable}}{{{ragged}p{{0.29\textwidth}}{ragged}p{{0.11\textwidth}}{ragged}p{{0.11\textwidth}}{ragged}p{{0.31\textwidth}}l}}",
        rf"\caption{{{caption}}}\label{{tab:contract-{cid}}}\\",
        r"\toprule", head, r"\midrule", r"\endfirsthead", r"\toprule", head, r"\midrule", r"\endhead", r"\bottomrule", r"\endlastfoot"]
    lines += [rf"\path{{{r.path}}} & {r.kind} & {r.unit} & {r.values} & {'yes' if r.required else 'no'} \\" for r in fields(cid)]
    return "\n".join([*lines, r"\end{longtable}", "}"]) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-root", default=str(ROOT / "manuscripts"))
    args = parser.parse_args(argv)
    folder = Path(args.out_root) / DOC / "generated" / "tables"
    folder.mkdir(parents=True, exist_ok=True)
    for cid in TITLES:
        path = folder / f"tab-contract-{cid}.tex"
        path.write_text(table(cid), encoding="utf-8", newline="\n")
        print(f"wrote {path.name} ({len(fields(cid))} fields)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
