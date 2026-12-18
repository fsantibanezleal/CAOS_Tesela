"""Offline pipeline orchestrator and CLI.

The canonical bake is an explicit release operation. Tests and CI smoke runs must pass ``--output`` (or bake the synthetic
case through ``pipeline.fixtures``) so they cannot mutate committed scientific evidence.

    python data-pipeline/run.py ingest trl2d            # download the raw files of the case (``--plan-only``, ``--verify``)
    python data-pipeline/run.py ingest --dataset airfrans   # every file of a source manifest; records first-download hashes
    python data-pipeline/run.py splits darcy            # derive data/splits/darcy.json from the raw file and the case's policy
    python data-pipeline/run.py preprocess trl2d        # training statistics and the held-out field records
    python data-pipeline/run.py trl2d                   # bake the case: split, preprocess, evaluate, export, readiness
    python data-pipeline/run.py all --output build/smoke
    python data-pipeline/run.py readiness               # recompute data/derived/readiness.json from the catalog (no bake)
    python data-pipeline/run.py fixtures                # regenerate the provider tree docs/contracts/fixtures

The raw files, the field records, the descriptions and the result records live in the data root (``CAOS_DATA_ROOT``), the
baseline tokenizer in the models root (``CAOS_MODELS_ROOT``); what is committed is ``data/derived``.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from . import registry, roots
from .cases.base import Case
from .core import readiness
from .roots import Tesela
from .stages import evaluate, export, infer, ingest, preprocess, split
from .stages import train as train_stage

# data-pipeline/pipeline/pipeline.py -> parents[2] = repo root (works under `pip install -e .` too)
REPO_ROOT = Path(__file__).resolve().parents[2]
DERIVED = REPO_ROOT / "data" / "derived"
MANIFESTS = DERIVED / "manifests"
MODELS = REPO_ROOT / "models"

REPO = REPO_ROOT  # the repository the readiness document describes (catalog, VERSION, sources, splits)

STAGES = ("ingest", "preprocess", "split", "train", "infer", "evaluate", "export")


@dataclass(frozen=True)
class PipelinePaths:
    root: Path
    manifests: Path
    models: Path

    @classmethod
    def from_output(cls, output: str | Path | None = None) -> "PipelinePaths":
        if output is None:
            return cls(root=DERIVED, manifests=MANIFESTS, models=MODELS)
        root = Path(output).resolve()
        return cls(root=root, manifests=root / "manifests", models=root / "models")


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def bake_case(case: Case, source: dict, spl: dict, tree: Tesela, derived_root: str | Path, *, seed: int = 42,
              bounds: list[str] | None = None, baseline_dir: str | Path | None = None, log=_log) -> dict:
    """Preprocess if needed, evaluate and export one case under ``derived_root``; train the baseline tokenizer when
    ``baseline_dir`` is given. Returns the exported documents."""
    split.check(spl, source)
    stats = preprocess.ensure_statistics(case, source, spl, tree)
    preprocess.ensure_records(case, source, spl, tree, log=log)
    extra: dict[str, float] = {}
    if baseline_dir is not None and case.baseline_tokenizer:
        info = train_stage.run(case, source, spl, tree, stats, baseline_dir, seed)
        tok = infer.load_baseline(info["path"])
        fields = [preprocess.load_record(tree, case.id, s.sample_id).values for s in split.sample_ids(spl, source)["evaluate"]]
        extra["tokenizer_baseline_rel_l2"] = infer.baseline_rel_l2(tok, fields)
        log(f"train {case.id}: baseline tokenizer sha256 {info['sha256'][:12]}, rel L2 {extra['tokenizer_baseline_rel_l2']:.4g}")
    ev = evaluate.run(case, source, spl, tree, stats, seed=seed, bounds=bounds, method_ids=None, log=log)
    return export.run(case, source, spl, tree, stats, ev, derived_root, seed=seed, models=infer.models_used(),
                      extra_metrics=extra, log=log)


def rebuild_case(case: Case, source: dict, spl: dict, tree: Tesela, derived_root: str | Path, *, seed: int = 42,
                 bounds: list[str] | None = None, baseline_dir: str | Path | None = None, log=_log) -> dict:
    """Export one case from the result records of an earlier bake, with no field encoded again: the documents are what ``bake_case``
    writes for the same results. The baseline tokenizer is read from ``baseline_dir``, never fitted."""
    split.check(spl, source)
    stats = preprocess.ensure_statistics(case, source, spl, tree)
    extra: dict[str, float] = {}
    if baseline_dir is not None and case.baseline_tokenizer:
        tok = infer.load_baseline(Path(baseline_dir) / f"{case.id}.npz")
        fields = [preprocess.load_record(tree, case.id, s.sample_id).values for s in split.sample_ids(spl, source)["evaluate"]]
        extra["tokenizer_baseline_rel_l2"] = infer.baseline_rel_l2(tok, fields)
    ev = evaluate.load(case, tree, bounds=bounds)
    return export.run(case, source, spl, tree, stats, ev, derived_root, seed=seed, models=infer.models_used(),
                      extra_metrics=extra, log=log)


def precompute(case_id: str, seed: int = 42, *, output_root: str | Path | None = None, train: bool = True,
               bounds: list[str] | None = None) -> dict:
    """Bake one registered case from the data root. ``train=False`` skips the baseline tokenizer."""
    paths = PipelinePaths.from_output(output_root)
    case = registry.get_case(case_id)
    source = split.load_source(case.dataset_id)
    spl = split.load(case.id)
    tree = Tesela(roots.tesela_root())
    docs = bake_case(case, source, spl, tree, paths.root, seed=seed, bounds=bounds,
                     baseline_dir=roots.baseline_dir() if train else None)
    return docs["manifest"]


def write_readiness(paths: PipelinePaths) -> dict:
    """Compute the readiness document for the repository and the outputs under ``paths``, and write it."""
    doc = readiness.compute(repo_root=REPO, derived_root=paths.root, models_dir=paths.models)
    readiness.write(paths.root, doc)
    return doc


def run_all(seed: int = 42, *, output_root: str | Path | None = None, train: bool = True,
            bounds: list[str] | None = None) -> list[dict]:
    """Bake every registered case, then compute the readiness document."""
    paths = PipelinePaths.from_output(output_root)
    entries = []
    for c in registry.list_cases():
        precompute(c.id, seed=seed, output_root=output_root, train=train, bounds=bounds)
        entries.append({"case_id": c.id, "title": c.title, "category": c.category, "manifest_path": f"manifests/{c.id}.json"})
    write_readiness(paths)
    return entries


MIN_FREE_GB = 20.0  # stop below this on the data root's drive (the disks rule)


def _free_gb(path: Path) -> float:
    import shutil

    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free / 1e9


def _cmd_ingest(case_id: str | None, dataset_id: str | None, plan_only: bool, verify: bool) -> int:
    """Fetch the raw files of a case's split, or every file of a dataset's source manifest (``--dataset``); the SHA-256 of a
    first download is written back into the source manifest."""
    if dataset_id:
        source, spl = split.load_source(dataset_id), None
    else:
        case = registry.get_case(case_id or registry.default_case())
        source, spl = split.load_source(case.dataset_id), split.load(case.id)
    raw = roots.raw_dir(source["dataset_id"])
    todo = ingest.plan(source, spl, raw).total_bytes / 1e9
    if not plan_only and _free_gb(raw) - todo < MIN_FREE_GB:
        print(f"ingest {source['dataset_id']}: {_free_gb(raw):.1f} GB free for {todo:.1f} GB, under the {MIN_FREE_GB:.0f} GB floor; nothing downloaded",
              file=sys.stderr)
        return 1
    plan = ingest.run(source, spl, raw, download=not plan_only, verify=verify)
    if not plan_only:
        ingest.write_manifest(split.SOURCES_DIR / f"{source['dataset_id']}.json", source)
    print(plan.report())
    return 0 if plan.complete or plan_only else 1


def _cmd_splits(case_id: str) -> int:
    """Write the split manifest of a case from its raw file and the policy it declares; the samples with a non-finite value are
    found by reading the file once and are left out of every selection."""
    case = registry.get_case(case_id)
    source = split.load_source(case.dataset_id)
    spec = case.split_spec
    if not spec:
        print(f"{case.id}: the case declares no split policy (its split manifest is committed by hand)", file=sys.stderr)
        return 1
    raw = roots.raw_dir(case.dataset_id) / spec["file"]
    if not raw.is_file():
        print(f"{case.id}: {spec['file']} is absent from the raw directory of {case.dataset_id}: run ingest first", file=sys.stderr)
        return 1
    bad = split.scan_non_finite(case.reader, raw)
    doc = split.build_split(case.id, source, case.reader, raw, spec, bad=bad)
    split.check(doc, source)
    split.write_split(split.SPLITS_DIR / f"{case.id}.json", doc)
    print(f"splits {case.id}: policy {doc['policy']}, counts {doc['counts']}, {len(bad)} samples with a non-finite value left out" +
          (f" ({bad[:10]})" if bad else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline.pipeline")
    ap.add_argument("command", nargs="?", default="all",
                    help="ingest, splits, preprocess, export (from the results of an earlier bake), fixtures, readiness, a case id, or 'all'")
    ap.add_argument("case", nargs="?", help="the case of ingest and preprocess")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", type=Path, help="sandbox output root; omit only for an intentional canonical release bake")
    ap.add_argument("--no-train", action="store_true", help="do not fit the baseline tokenizer")
    ap.add_argument("--bounds", help="comma-separated bound tags to measure (default: the case's)")
    ap.add_argument("--dataset", help="ingest: every file of this source manifest instead of a case's split")
    ap.add_argument("--plan-only", action="store_true", help="ingest: report what is needed, download nothing")
    ap.add_argument("--verify", action="store_true", help="ingest: hash the files already present")
    args = ap.parse_args(argv)
    paths = PipelinePaths.from_output(args.output)
    bounds = args.bounds.split(",") if args.bounds else None
    if args.command == "ingest":
        return _cmd_ingest(args.case, args.dataset, args.plan_only, args.verify)
    if args.command == "splits":
        return _cmd_splits(args.case or registry.default_case())
    if args.command == "preprocess":
        case = registry.get_case(args.case or registry.default_case())
        source, spl = split.load_source(case.dataset_id), split.load(case.id)
        tree = Tesela(roots.tesela_root())
        stats = preprocess.training_statistics(case, source, spl, tree)
        records = preprocess.ensure_records(case, source, spl, tree, log=_log)
        print(f"preprocess {case.id}: range [{stats['min']:.6g}, {stats['max']:.6g}] from {stats['n_fields']} {stats['range_from']} "
              f"fields; {len(records)} held-out field records")
        return 0
    if args.command == "export":
        case = registry.get_case(args.case or registry.default_case())
        rebuild_case(case, split.load_source(case.dataset_id), split.load(case.id), Tesela(roots.tesela_root()), paths.root,
                     seed=args.seed, bounds=bounds, baseline_dir=None if args.no_train else roots.baseline_dir())
        write_readiness(paths)
        print(f"exported {case.id} from its result records -> {paths.root}")
        return 0
    if args.command == "readiness":
        doc = write_readiness(paths)
        print(f"readiness -> {paths.root / 'readiness.json'} " + ", ".join(f"{e['id']}={e['state']}" for e in doc["contracts"]))
        return 0
    if args.command == "fixtures":
        from . import fixtures

        out = fixtures.write_provider_tree(REPO_ROOT / "docs" / "contracts" / "fixtures")
        print(f"provider tree -> {out}")
        return 0
    if args.command == "all":
        entries = run_all(args.seed, output_root=args.output, train=not args.no_train, bounds=bounds)
        print(f"baked {len(entries)} cases -> {paths.root}")
        return 0
    precompute(args.command, args.seed, output_root=args.output, train=not args.no_train, bounds=bounds)
    write_readiness(paths)
    print(f"baked {args.command} -> {paths.root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
