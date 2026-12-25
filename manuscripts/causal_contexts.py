"""The alternative to the class map that needs no map: the table of each value of the Lorenzo predictor's residual chosen
by the magnitudes of its already decoded neighbours, in quantile bins with one table a bin, the tables and thresholds
counted, measured on the held-out fields with the engine's coder and set beside the engine's class tree. It is a
comparison of a manuscript, not a row of the matrix: no decoder is offered.

    python manuscripts/causal_contexts.py [--matrix PATH] [--out-root PATH] [--cases ID ...]

It reads the field records and training statistics under ``CAOS_DATA_ROOT`` and writes
``<out-root>/bound-targeted-tessellation/generated/contexts.json``, which ``build_results.py`` turns into tab-contexts.
Exit code: 0 every case measured; 3 at least one skipped (named with what it lacks); 1 the inputs disagree."""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "data-pipeline")]

from pipeline.io import contract, formats  # noqa: E402
from pipeline.stages import export  # noqa: E402
from pipeline.stats import bootstrap_ci  # noqa: E402
from results.sources import Missing, Sources  # noqa: E402
from teselado import codecs  # noqa: E402
from teselado.domain import Domain  # noqa: E402
from teselado.entropy import decode_ints, encode_ints  # noqa: E402

DOC = "bound-targeted-tessellation"
BINS = (4, 8, 16)  # the numbers of bins tried beside one table
# (offset, weight) of the neighbours a value's context reads, all of them before it in scan order
NEIGHBOURS = {1: (((-1,), 2), ((-2,), 1), ((-3,), 1)),
              2: (((0, -1), 2), ((-1, 0), 2), ((-1, -1), 1), ((-1, 1), 1), ((0, -2), 1), ((-2, 0), 1))}
NEIGHBOURS[3] = tuple(((0, *offset), w) for offset, w in NEIGHBOURS[2]) + (((-1, 0, 0), 2), ((-1, 0, 1), 1),
                                                                         ((-1, 1, 0), 1))


def activity(symbols: np.ndarray) -> np.ndarray:
    """Per value, the weighted sum of the magnitudes of its decoded neighbours (zero outside the array)."""
    magnitude = np.minimum(np.abs(symbols), 4096).astype(np.int64)
    padded = np.pad(magnitude, [(3, 3)] * magnitude.ndim)
    out = np.zeros(magnitude.shape, dtype=np.int64)
    for offset, weight in NEIGHBOURS[magnitude.ndim]:
        out += weight * padded[tuple(slice(3 + o, 3 + o + n) for o, n in zip(offset, magnitude.shape))]
    return out


def context_bytes(symbols: np.ndarray) -> tuple[int, int]:
    """``(bytes, bins)`` of the cheapest of one table and the causal contexts: every bin's table and symbols, a byte for
    the number of thresholds and two bytes a threshold."""
    flat = symbols.reshape(-1)
    act = np.minimum(activity(symbols).reshape(-1), 65535)
    best = (len(encode_ints(flat)), 1)
    for k in BINS:
        thresholds = np.unique(np.quantile(act, np.linspace(0, 1, k + 1)[1:-1], method="lower"))
        label = np.searchsorted(thresholds, act, side="right")
        size = 1 + 2 * len(thresholds) + sum(len(encode_ints(flat[label == j])) for j in np.unique(label))
        if size < best[0]:
            best = (size, len(np.unique(label)))
    return best


def _domain(src: Sources, case: str, record: dict):
    """The domain of a field as far as the scan of its residual needs it."""
    kind, shape = record["domain"]["kind"], record["domain"].get("shape")
    if kind in ("grid", "latlon"):
        return Domain.grid(tuple(shape))
    product = importlib.import_module(f"pipeline.cases.{case}").CASE
    origin = record["source"]
    raw = src.tree().raw_dir(origin["dataset_id"]) / origin["file"]
    if not raw.is_file():
        raise Missing(f"the raw file {origin['file']} of {case}, for the points of its mesh")
    return product.domain_at(raw, origin["index"][0])


def measure(src: Sources, case: str, bound: str) -> dict:
    """The entry of one case at one bound over every held-out field record."""
    tree = src.tree()
    samples = sorted(p.stem for p in tree.fields_dir(case).glob("*.json"))
    if not samples:
        raise Missing(f"field records of {case}")
    cell = src.cell(case, "lorenzo", bound)
    if cell and cell["status"] == "measured" and cell["n"] != len(samples):
        raise ValueError(f"{case}: {len(samples)} field records for {cell['n']} held-out fields of the matrix")
    if not tree.stats_path(case).is_file():
        raise Missing(f"training statistics of {case}")
    stats = formats.read_json(tree.stats_path(case))
    value_range = (float(stats["min"]), float(stats["max"]))
    eps = src.bound_rel[bound] * (value_range[1] - value_range[0])
    known = {}
    if cell and cell["status"] == "measured":
        try:
            known = {r["sample_id"]: r["eps"] for r in src.records(case, "lorenzo", bound)}
        except Missing:
            known = {}
    fields = []
    for sample in samples:
        record, values = src.field(case, sample)
        if sample in known and not np.isclose(known[sample], eps, rtol=1e-9):
            raise ValueError(f"{case} {sample} at {bound}: the bound differs from the one of its result record")
        domain = _domain(src, case, record)
        coded = {mode: codecs.get("lorenzo", residual_coding=mode).encode(values, domain, eps, value_range=value_range)
                 .stream("residual") for mode in ("plain", "adaptive")}
        symbols = decode_ints(coded["plain"], values.size)
        size, bins = context_bytes(symbols.reshape(domain.shape if domain.shape is not None else (-1,)))
        fields.append({"sample_id": sample, "run": record["run"], "plain_bytes": len(coded["plain"]),
                       "tree_bytes": len(coded["adaptive"]), "contexts_bytes": size, "bins": bins})
    runs = [f["run"] for f in fields]
    entry = {"case_id": case, "bound": bound, "n": len(fields), "n_runs": len(set(runs)), "fields": fields}
    for key, a, b in (("contexts_over_plain", "contexts_bytes", "plain_bytes"), ("tree_over_plain", "tree_bytes", "plain_bytes"),
                      ("contexts_over_tree", "contexts_bytes", "tree_bytes")):
        entry[key] = bootstrap_ci([f[a] / f[b] for f in fields], runs)
    return entry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--matrix", default=str(HERE.parent / "data" / "derived" / "matrix.json"))
    parser.add_argument("--out-root", default=str(HERE))
    parser.add_argument("--cases", nargs="+", help="cases to measure; default: the counted cases of the matrix")
    args = parser.parse_args(argv)
    try:
        src = Sources(args.matrix)
        cases = args.cases or src.focus(export.COUNTED)
        entries, skipped = [], 0
        for case in cases:
            for bound in src.bounds:
                try:
                    entries.append(measure(src, case, bound))
                    print(f"measured {case} at {bound}", flush=True)
                except Missing as error:
                    print(f"skipped {case} at {bound}: missing {error}", flush=True)
                    skipped += 1
    except (OSError, ValueError, contract.ContractError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    path = Path(args.out_root) / DOC / "generated" / "contexts.json"
    if entries:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"bins": list(BINS), "cases": entries}, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
        print(f"wrote {path.name} ({len(entries)} entries)")
    else:
        path.unlink(missing_ok=True)
    return 3 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
