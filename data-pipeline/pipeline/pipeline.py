"""Offline pipeline orchestrator and CLI.

The canonical bake is an explicit release operation. Tests and CI smoke runs must pass ``--output`` (or bake the synthetic
case through ``pipeline.fixtures``) so they cannot mutate committed scientific evidence.

    python data-pipeline/run.py ingest trl2d            # download the raw files of the case (``--plan-only``, ``--verify``)
    python data-pipeline/run.py ingest --dataset airfrans   # every file of a source manifest; records first-download hashes
    python data-pipeline/run.py splits darcy            # derive data/splits/darcy.json from the raw file and the case's policy
    python data-pipeline/run.py preprocess trl2d        # training statistics and the held-out field records
    python data-pipeline/run.py trl2d                   # bake the case: split, preprocess, evaluate, export, readiness
    python data-pipeline/run.py all --output build/smoke
    python data-pipeline/run.py calibrate trl2d --device cuda [--keys k,...] [--cap-minutes 20]   # measure the step budgets
    python data-pipeline/run.py train trl2d|all --device cuda|cpu [--keys k,...] [--force] [--manifests-dir DIR]
    python data-pipeline/run.py select trl2d|all [--workers N] [--manifests-dir DIR] [--selection FILE]   # choose the tunable rows' values on validation
    python data-pipeline/run.py trl2d --workers 8 --manifests-dir DIR [--selection FILE]   # the bake reads the models in DIR and the values in FILE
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
from . import selection as selection_mod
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
              bounds: list[str] | None = None, baseline_dir: str | Path | None = None, log=_log, selection: dict | None = None,
              manifests_dir: str | Path | None = None, models_root: str | Path | None = None, splits_dir: str | Path | None = None,
              workers: int = 1, cuda: bool = False) -> dict:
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
    ev = evaluate.run(case, source, spl, tree, stats, seed=seed, bounds=bounds, method_ids=None, log=log, selection=selection,
                      manifests_dir=manifests_dir, models_root=models_root, splits_dir=splits_dir, workers=workers, cuda=cuda)
    resolver = export.Resolver(case, source, spl, tree, selection=selection, manifests_dir=manifests_dir, models_root=models_root,
                               splits_dir=splits_dir, seed=seed)
    return export.run(case, source, spl, tree, stats, ev, derived_root, seed=seed,
                      models=infer.models_used(), extra_metrics=extra, log=log, resolver=resolver)


def rebuild_case(case: Case, source: dict, spl: dict, tree: Tesela, derived_root: str | Path, *, seed: int = 42,
                 bounds: list[str] | None = None, baseline_dir: str | Path | None = None, log=_log, selection: dict | None = None,
                 manifests_dir: str | Path | None = None, models_root: str | Path | None = None,
                 splits_dir: str | Path | None = None) -> dict:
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
    resolver = export.Resolver(case, source, spl, tree, selection=selection, manifests_dir=manifests_dir, models_root=models_root,
                               splits_dir=splits_dir, seed=seed)
    return export.run(case, source, spl, tree, stats, ev, derived_root, seed=seed, models=infer.models_used(),
                      extra_metrics=extra, log=log, resolver=resolver)


def selection_file(output_root: str | Path | None, explicit: str | Path | None) -> Path:
    """The selection document a command reads or writes: the one named, else ``<output>/selection.json`` when a sandbox output is
    given and holds one (always, for ``select``), else the committed ``data-pipeline/config/selection.json``."""
    if explicit:
        return Path(explicit)
    if output_root is not None:
        return Path(output_root).resolve() / "selection.json"
    return selection_mod.CONFIG_PATH


def precompute(case_id: str, seed: int = 42, *, output_root: str | Path | None = None, train: bool = True,
               bounds: list[str] | None = None, workers: int = 1, manifests_dir: str | Path | None = None,
               selection_path: str | Path | None = None, cuda: bool = True) -> dict:
    """Bake one registered case from the data root. ``train=False`` skips the baseline tokenizer."""
    paths = PipelinePaths.from_output(output_root)
    case = registry.get_case(case_id)
    source = split.load_source(case.dataset_id)
    spl = split.load(case.id)
    tree = Tesela(roots.tesela_root())
    chosen = selection_file(output_root, selection_path)
    if output_root is not None and not selection_path and not chosen.is_file():
        chosen = selection_mod.CONFIG_PATH
    docs = bake_case(case, source, spl, tree, paths.root, seed=seed, bounds=bounds,
                     baseline_dir=roots.baseline_dir() if train else None, selection=selection_mod.load(chosen),
                     manifests_dir=manifests_dir or MODELS / "tokenizer", workers=workers, cuda=cuda)
    return docs["manifest"]


def write_readiness(paths: PipelinePaths) -> dict:
    """Compute the readiness document for the repository and the outputs under ``paths``, and write it."""
    doc = readiness.compute(repo_root=REPO, derived_root=paths.root, models_dir=paths.models)
    readiness.write(paths.root, doc)
    return doc


def run_all(seed: int = 42, *, output_root: str | Path | None = None, train: bool = True,
            bounds: list[str] | None = None, workers: int = 1, manifests_dir: str | Path | None = None,
            selection_path: str | Path | None = None, cuda: bool = True) -> list[dict]:
    """Bake every registered case, then compute the readiness document."""
    paths = PipelinePaths.from_output(output_root)
    entries = []
    for c in registry.list_cases():
        precompute(c.id, seed=seed, output_root=output_root, train=train, bounds=bounds, workers=workers,
                   manifests_dir=manifests_dir, selection_path=selection_path, cuda=cuda)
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


def _train_inputs(case: Case) -> tuple[dict, dict, str]:
    """The source manifest, the split manifest and the split file's SHA-256 of a case; a missing one raises the stage's message."""
    return split.load_source(case.dataset_id), split.load(case.id), train_stage.split_sha256(case.id)


def _cmd_train(case_arg: str, device: str, keys: list[str] | None, force: bool, manifests_dir: Path | None,
               training: Path | None) -> int:
    """Train the learned models of a case (``all``: of every case that has any); exit 0 when every model is trained or skipped."""
    from .model import learned

    config = train_stage.load_config(training)
    manifests = manifests_dir or MODELS / "tokenizer"
    models_root = roots.models_root()
    tree = Tesela(roots.tesela_root())
    cases = [c for c in registry.list_cases() if learned.keys_for(c)] if case_arg == "all" else [registry.get_case(case_arg)]
    entries: list[dict] = []
    stopped: list[str] = []
    for case in cases:
        try:
            source, spl, sha = _train_inputs(case)
            entries += train_stage.train_case(case, source, spl, sha, tree, models_root, manifests, config, keys=keys,
                                              device=device, force=force)
        except (split.SplitMissing, preprocess.RawMissing) as exc:
            stopped.append(f"{case.id}: {exc}")
            _log(f"train {case.id}: stopped: {exc}")
        except learned.NoLearnedKeys as exc:
            if case_arg != "all":
                raise
            stopped.append(f"{case.id}: {exc}")
    if stopped or entries and train_stage.exit_code(entries):
        print("\n".join(stopped + ([train_stage.failure_report(entries)] if train_stage.exit_code(entries) else [])), file=sys.stderr)
        return 1
    print(f"train: {len(entries)} models, " + ", ".join(f"{n} {s}" for s in train_stage.OK_STATUSES
                                                        if (n := sum(e['status'] == s for e in entries))))
    return 0


def _cmd_select(case_arg: str, output: Path | None, selection_path: Path | None, manifests_dir: Path | None, workers: int,
                seed: int) -> int:
    """Choose the values of the tunable rows on the validation selection and write them to the selection document (after each
    case, so a stopped run keeps its progress); ``all``: every case with a tunable row."""
    target = Path(selection_path) if selection_path else (output.resolve() / "selection.json" if output else selection_mod.CONFIG_PATH)
    doc = selection_mod.load(target) or selection_mod.new_document(seed)
    if doc["seed"] != seed:
        print(f"select: {target.name} was written with seed {doc['seed']}, this run uses {seed}", file=sys.stderr)
        return 1
    models_root = roots.models_root()
    tree = Tesela(roots.tesela_root())
    cases = registry.list_cases() if case_arg == "all" else [registry.get_case(case_arg)]
    stopped: list[str] = []
    for case in cases:
        try:
            source, spl = split.load_source(case.dataset_id), split.load(case.id)
            stats = preprocess.ensure_statistics(case, source, spl, tree)
            selection_mod.run_select(case, source, spl, tree, stats, doc, models_root=str(models_root),
                                     manifests_dir=str(manifests_dir or MODELS / "tokenizer"), workers=workers, log=_log)
        except (split.SplitMissing, preprocess.RawMissing) as exc:
            stopped.append(f"{case.id}: {exc}")
            _log(f"select {case.id}: stopped: {exc}")
            continue
        selection_mod.write(target, doc)
    if stopped:
        print("\n".join(stopped), file=sys.stderr)
        return 1
    print(f"select: {len(cases)} case(s) -> {target}")
    return 0


def _cmd_calibrate(case_id: str, device: str, keys: list[str] | None, cap_minutes: float, manifests_dir: Path | None,
                   training: Path | None) -> int:
    """Measure the step budget of each key on a case and write it into training.json (``--training`` names another file)."""
    case = registry.get_case(case_id)
    source, spl, sha = _train_inputs(case)
    entries = train_stage.calibrate_case(case, source, spl, sha, Tesela(roots.tesela_root()), roots.models_root(),
                                         manifests_dir or MODELS / "tokenizer", training or train_stage.CONFIG_PATH,
                                         keys=keys, device=device, cap_minutes=cap_minutes)
    bad = [e for e in entries if e["status"] != "trained"]
    for e in bad:
        print(f"{e['case']}/{e['key']}: {e['status']} ({e.get('message')})", file=sys.stderr)
    return 1 if bad else 0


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
    ap.add_argument("--device", choices=("cuda", "cpu"), default="cuda", help="train, calibrate: the device (never a fallback)")
    ap.add_argument("--keys", help="train, calibrate: comma-separated model keys (default: the case's)")
    ap.add_argument("--force", action="store_true", help="train: retrain models whose checkpoint is finished")
    ap.add_argument("--manifests-dir", type=Path, help="train, calibrate: where the checkpoint manifests are written; select and the bake: "
                    "where they are read (default models/tokenizer)")
    ap.add_argument("--workers", type=int, default=1, help="select and the bake: processes the fields of a row are spread over (the records do not depend on it)")
    ap.add_argument("--no-cuda", action="store_true", help="the bake: skip the CUDA decode of the certified rows (the values stay null)")
    ap.add_argument("--selection", type=Path, help="select: the selection document to write; the bake: the one to read "
                    "(default <output>/selection.json when --output is given and holds one, else data-pipeline/config/selection.json)")
    ap.add_argument("--cap-minutes", type=float, default=20.0, help="calibrate: the training time cap per model")
    ap.add_argument("--training", type=Path, help="train, calibrate: a training.json whose keys replace the committed ones "
                    f"(also ${train_stage.CONFIG_ENV}); calibrate writes its result there")
    args = ap.parse_args(argv)
    paths = PipelinePaths.from_output(args.output)
    bounds = args.bounds.split(",") if args.bounds else None
    key_list = args.keys.split(",") if args.keys else None
    if args.command == "train":
        return _cmd_train(args.case or registry.default_case(), args.device, key_list, args.force, args.manifests_dir, args.training)
    if args.command == "calibrate":
        return _cmd_calibrate(args.case or registry.default_case(), args.device, key_list, args.cap_minutes, args.manifests_dir,
                              args.training)
    if args.command == "select":
        return _cmd_select(args.case or registry.default_case(), args.output, args.selection, args.manifests_dir, args.workers, args.seed)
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
        chosen = selection_file(args.output, args.selection)
        if args.output is not None and not args.selection and not chosen.is_file():
            chosen = selection_mod.CONFIG_PATH
        rebuild_case(case, split.load_source(case.dataset_id), split.load(case.id), Tesela(roots.tesela_root()), paths.root,
                     seed=args.seed, bounds=bounds, baseline_dir=None if args.no_train else roots.baseline_dir(),
                     selection=selection_mod.load(chosen), manifests_dir=args.manifests_dir or MODELS / "tokenizer")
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
        entries = run_all(args.seed, output_root=args.output, train=not args.no_train, bounds=bounds, workers=args.workers,
                          manifests_dir=args.manifests_dir, selection_path=args.selection, cuda=not args.no_cuda)
        print(f"baked {len(entries)} cases -> {paths.root}")
        return 0
    precompute(args.command, args.seed, output_root=args.output, train=not args.no_train, bounds=bounds, workers=args.workers,
               manifests_dir=args.manifests_dir, selection_path=args.selection, cuda=not args.no_cuda)
    write_readiness(paths)
    print(f"baked {args.command} -> {paths.root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
