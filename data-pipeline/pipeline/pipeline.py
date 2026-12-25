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
    python data-pipeline/run.py pack-models --output PATH.zip [--manifests-dir DIR]   # one archive of the trained weights
    python data-pipeline/run.py fetch-models [--from URL|PATH] [--manifests-dir DIR] [--force]   # install them, hashes checked
    python data-pipeline/run.py tolerance darcy|all     # the sweep of the integral tolerance (data/derived/tolerance.json)
    python data-pipeline/run.py readiness               # recompute data/derived/readiness.json from the catalog (no bake)
    python data-pipeline/run.py fixtures                # regenerate the provider tree docs/contracts/fixtures

The raw files, the field records, the descriptions and the result records live in the data root (``CAOS_DATA_ROOT``), the
baseline tokenizer in the models root (``CAOS_MODELS_ROOT``); what is committed is ``data/derived``.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from teselado import certify
from teselado.description import Description

from . import methods as methods_mod
from . import models_archive, registry, roots
from . import selection as selection_mod
from . import tolerance as tolerance_mod
from .cases.base import Case
from .core import readiness
from .io import contract, formats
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
    writes for the same results. Records of another engine version, or of a tuned row that ran with other values than ``selection``
    holds, are refused. The baseline tokenizer is read from ``baseline_dir``, never fitted."""
    split.check(spl, source)
    stats = preprocess.ensure_statistics(case, source, spl, tree)
    extra: dict[str, float] = {}
    if baseline_dir is not None and case.baseline_tokenizer:
        tok = infer.load_baseline(Path(baseline_dir) / f"{case.id}.npz")
        fields = [preprocess.load_record(tree, case.id, s.sample_id).values for s in split.sample_ids(spl, source)["evaluate"]]
        extra["tokenizer_baseline_rel_l2"] = infer.baseline_rel_l2(tok, fields)
    ev = evaluate.load(case, tree, bounds=bounds, selection=selection or {})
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
                seed: int, bounds: list[str] | None = None) -> int:
    """Choose the values of the tunable rows on the validation selection, at every bound of the case or at ``bounds``, and write
    them to the selection document (after each case, so a stopped run keeps its progress); ``all``: every case with a tunable row."""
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
                                     manifests_dir=str(manifests_dir or MODELS / "tokenizer"), workers=workers, bounds=bounds,
                                     log=_log)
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


# ---- the decoder platforms ------------------------------------------------------------------------------------------------------

PLATFORM_ROWS = ("certified", "certified-classes", "certified-projection", "certified-sz3", "certified-sperr",
                 "certified-set-field", "tesela")
BROWSER_RUNNER = REPO_ROOT / "frontend" / "scripts" / "browser-decoder.mjs"
TEMP_ENV = "CAOS_TEMP_ROOT"


class PlatformError(RuntimeError):
    """The browser platform could not decode what it was given; the message names every field."""


def run_runner(directory: Path) -> dict:
    """Run the node runner over ``directory``: its parsed document (``results`` and ``failures``). A runner that cannot start or
    that prints no document is an error; failures it names are returned, never dropped."""
    node = shutil.which("node")
    if node is None:
        raise PlatformError("node is not on the path: the browser decoder platform needs it")
    done = subprocess.run([node, str(BROWSER_RUNNER), str(directory)], capture_output=True, text=True, check=False)
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError as exc:
        raise PlatformError(f"the browser runner printed no document (exit {done.returncode}): {done.stderr.strip()[:400]}") from exc


def run_platforms(case: Case, source: dict, spl: dict, tree: Tesela, temp_root: str | Path, *, seed: int = 42,
                  bounds: list[str] | None = None, selection: dict | None = None, manifests_dir: str | Path | None = None,
                  models_root: str | Path | None = None, splits_dir: str | Path | None = None, log=_log) -> dict:
    """Decode the recovery inputs of every held-out field of the certified rows and ``tesela`` with the web's own projection
    (node, ``frontend/scripts/browser-decoder.mjs``) and write the worst errors into ``decoders.browser`` and
    ``decoders_integral.browser`` of the result records. A field the runner cannot decode, or whose decode leaves the delta of the
    engine's reference, is a failure named in the returned document; its record keeps null. Returns ``{"fields", "failures",
    "excluded", "max_diff_expected", "rows"}``."""
    stats = preprocess.ensure_statistics(case, source, spl, tree)
    span = preprocess.value_range(stats)
    samples = {s.sample_id: s for s in split.sample_ids(spl, source)["evaluate"]}
    resolver = export.Resolver(case, source, spl, tree, selection=selection, manifests_dir=manifests_dir, models_root=models_root,
                               splits_dir=splits_dir, seed=seed)
    base = str(tree.base)
    root = Path(temp_root) / "tesela" / "platforms" / case.id
    if root.exists():
        shutil.rmtree(root)
    report: dict = {"fields": 0, "failures": [], "excluded": [], "max_diff_expected": 0.0, "rows": {}}
    loaded: dict[Path, list[dict]] = {}
    for mid in PLATFORM_ROWS:
        if mid not in case.methods:
            continue
        for tag, _ in case.bounds:
            if bounds is not None and tag not in bounds:
                continue
            path = tree.results_path(case.id, mid, tag)
            rows = formats.read_jsonl(path)
            if not rows:
                continue
            evaluate.require_engine(rows, f"{case.id} {mid} {tag}")
            directory = root / mid / tag
            directory.mkdir(parents=True, exist_ok=True)
            by_sample = {r["sample_id"]: r for r in rows}
            for r in rows:
                ctx = evaluate._context(case, base, samples[r["sample_id"]])
                bound = evaluate._bound(case, tag, span, ctx)
                made = export._build_codec(resolver, mid, bound)
                if made is None:
                    report["failures"].append({"key": f"{mid}/{tag}/{r['sample_id']}", "error": "the row's codec does not resolve"})
                    continue
                desc = Description.from_bytes((tree.descriptions_dir(case.id, mid, tag) / f"{r['sample_id']}.tsd").read_bytes())
                truth = preprocess.load_record(tree, case.id, r["sample_id"]).values
                inputs = certify.recovery_inputs(desc, ctx.domain, codec=made[0])
                if inputs["mechanism"] == "projection" and inputs["targets"].shape[1] != 1:
                    report["excluded"].append({"key": f"{mid}/{tag}/{r['sample_id']}",
                                               "reason": f"{inputs['targets'].shape[1]} functionals per region: the web ships the K=1 projection"})
                    by_sample.pop(r["sample_id"], None)
                    continue
                export.write_platform_input(directory, bound, inputs, np.asarray(truth), r)
            if not any(directory.glob("*.json")):
                continue
            out = run_runner(directory)
            report["failures"] += [{"key": f"{mid}/{tag}/{f['key']}", "error": f["error"]} for f in out["failures"]]
            for res in out["results"]:
                sample = res["key"]
                report["fields"] += 1
                report["max_diff_expected"] = max(report["max_diff_expected"], res["max_diff_expected"])
                row = by_sample[sample]
                limit = res["tolerance"] if res.get("mechanism") == "offset" else max(res["tolerance"], 1e-12)
                if res["max_diff_expected"] > limit:
                    report["failures"].append({"key": f"{mid}/{tag}/{sample}",
                                               "error": f"the browser decode differs from the engine's by {res['max_diff_expected']:.3g} (delta {res['tolerance']:.3g})"})
                    continue
                row["decoders"]["browser"] = res["max_err_over_eps"]
                row["decoders_integral"]["browser"] = res["integral_err_over_tau"]
                contract.require(row, "result-record", f"{case.id} {mid} {tag} {sample}")
            loaded[path] = rows
            report["rows"][f"{mid}/{tag}"] = {"fields": len(out["results"]),
                                              "max_err_over_eps": max((x["max_err_over_eps"] for x in out["results"]), default=None),
                                              "max_integral_err_over_tau": max((x["integral_err_over_tau"] for x in out["results"]), default=None)}
    for path, rows in loaded.items():
        _write_records(path, rows)
    shutil.rmtree(root, ignore_errors=True)
    return report


def record_line(row: dict) -> str:
    """A result record as a platform pass writes it, so two passes give the same bytes."""
    return json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _write_records(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(record_line(r) for r in rows), encoding="utf-8")


def cuda_available() -> bool:
    """A graphics card with the free memory a decode needs."""
    free = evaluate._cuda_free_bytes()
    return free is not None and free >= selection_mod.MIN_GPU_BYTES


def run_cuda_platforms(case: Case, source: dict, spl: dict, tree: Tesela, *, seed: int = 42, bounds: list[str] | None = None,
                       selection: dict | None = None, manifests_dir: str | Path | None = None,
                       models_root: str | Path | None = None, splits_dir: str | Path | None = None, log=_log) -> dict:
    """Decode on CUDA the stored descriptions of every row that decodes there, with the evaluation's own pass
    (``evaluate._cuda_pass``: the same checks and errors), and write ``decoders.cuda`` and ``decoders_integral.cuda`` into the
    result records; a derived row takes the values of the row it recounts. Nothing is written unless every row decodes. Raises
    ``PlatformError`` without a device. Returns ``{"fields", "rows"}``."""
    if not cuda_available():
        raise PlatformError("CUDA: no device with the free memory a decode needs")
    stats = preprocess.ensure_statistics(case, source, spl, tree)
    span = preprocess.value_range(stats)
    samples = {s.sample_id: s for s in split.sample_ids(spl, source)["evaluate"]}
    resolver = export.Resolver(case, source, spl, tree, selection=selection, manifests_dir=manifests_dir, models_root=models_root,
                               splits_dir=splits_dir, seed=seed)
    base = str(tree.base)
    done: dict[tuple[str, str], list[dict]] = {}
    paths: dict[tuple[str, str], Path] = {}
    report: dict = {"fields": 0, "rows": {}}
    wanted = [methods_mod.get(m) for m in case.methods if methods_mod.get(m).cuda]
    for method in sorted(wanted, key=lambda m: bool(m.derived_from)):  # a recount after the row it recounts
        for tag, _ in case.bounds:
            if bounds is not None and tag not in bounds:
                continue
            path = tree.results_path(case.id, method.id, tag)
            rows = formats.read_jsonl(path) if path.is_file() else []
            if not rows:
                continue
            evaluate.require_engine(rows, f"{case.id} {method.id} {tag}")
            if method.derived_from:
                key = (method.derived_from, tag)
                src = done.get(key)
                if src is None:
                    other = tree.results_path(case.id, *key)
                    src = formats.read_jsonl(other) if other.is_file() else []
                of = {r["sample_id"]: r for r in src}
                for r in rows:
                    if r["sample_id"] in of:
                        r["decoders"] = dict(of[r["sample_id"]]["decoders"], browser=r["decoders"]["browser"])
                        r["decoders_integral"] = dict(of[r["sample_id"]]["decoders_integral"],
                                                      browser=r["decoders_integral"]["browser"])
                        contract.require(r, "result-record", f"{case.id} {method.id} {tag} {r['sample_id']}")
            else:
                plan = selection_mod.plan_row(case, method, resolver.sel_case, resolver.env, tag)
                if not evaluate._cuda_pass(case, method, plan, rows, samples, base, tag, span, log):
                    raise PlatformError(f"CUDA: the device lost the free memory a decode needs at {case.id} {method.id} {tag}")
            done[(method.id, tag)] = rows
            paths[(method.id, tag)] = path
            worst = [r["decoders"]["cuda"] for r in rows if r["decoders"]["cuda"] is not None]
            integral = [r["decoders_integral"]["cuda"] for r in rows if r["decoders_integral"]["cuda"] is not None]
            report["rows"][f"{method.id}/{tag}"] = {"fields": len(worst), "max_err_over_eps": max(worst, default=None),
                                                    "max_integral_err_over_tau": max(integral, default=None)}
            report["fields"] += len(worst)
    for key, rows in done.items():
        _write_records(paths[key], rows)
    return report


def _cmd_cuda_platforms(case_arg: str, output: Path | None, selection_path: Path | None, manifests_dir: Path | None,
                        bounds: list[str] | None, seed: int, no_train: bool) -> int:
    if not cuda_available():
        print("platforms: --decoder cuda needs a graphics card with the free memory a decode needs; there is none, so nothing was "
              "written", file=sys.stderr)
        return 2
    paths = PipelinePaths.from_output(output)
    ids = [c.id for c in registry.list_cases()] if case_arg == "all" else [case_arg]
    selection = _platform_selection(output, selection_path)
    for cid in ids:
        case = registry.get_case(cid)
        source, spl, tree = split.load_source(case.dataset_id), split.load(case.id), Tesela(roots.tesela_root())
        try:
            rep = run_cuda_platforms(case, source, spl, tree, seed=seed, bounds=bounds, selection=selection,
                                     manifests_dir=manifests_dir or MODELS / "tokenizer")
        except PlatformError as exc:
            print(f"platforms {cid}: {exc}", file=sys.stderr)
            return 2
        for key, v in sorted(rep["rows"].items()):
            print(f"platforms {cid} {key}: {v['fields']} fields, CUDA max error {v['max_err_over_eps']:.6g} eps, "
                  f"integral {v['max_integral_err_over_tau']:.6g} tau")
        print(f"platforms {cid}: {rep['fields']} fields decoded on CUDA")
        rebuild_case(case, source, spl, tree, paths.root, seed=seed, bounds=bounds,
                     baseline_dir=None if no_train else roots.baseline_dir(), selection=selection,
                     manifests_dir=manifests_dir or MODELS / "tokenizer")
        write_readiness(paths)
    return 0


def _platform_selection(output: Path | None, selection_path: Path | None) -> dict:
    chosen = selection_file(output, selection_path)
    if output is not None and not selection_path and not chosen.is_file():
        chosen = selection_mod.CONFIG_PATH
    return selection_mod.load(chosen)


def _cmd_platforms(case_arg: str, output: Path | None, selection_path: Path | None, manifests_dir: Path | None, temp_root: Path | None,
                   bounds: list[str] | None, seed: int, no_train: bool) -> int:
    temp = temp_root or (Path(os.environ[TEMP_ENV]) if os.environ.get(TEMP_ENV) else None)
    if temp is None:
        print(f"platforms: name the temp root with --temp-root or ${TEMP_ENV}; the recovery inputs are written there, never in the repository",
              file=sys.stderr)
        return 2
    paths = PipelinePaths.from_output(output)
    ids = [c.id for c in registry.list_cases()] if case_arg == "all" else [case_arg]
    selection = _platform_selection(output, selection_path)
    failed = 0
    for cid in ids:
        case = registry.get_case(cid)
        source, spl, tree = split.load_source(case.dataset_id), split.load(case.id), Tesela(roots.tesela_root())
        rep = run_platforms(case, source, spl, tree, temp, seed=seed, bounds=bounds, selection=selection,
                            manifests_dir=manifests_dir or MODELS / "tokenizer")
        for key, v in sorted(rep["rows"].items()):
            print(f"platforms {cid} {key}: {v['fields']} fields, browser max error {v['max_err_over_eps']:.6g} eps, "
                  f"integral {v['max_integral_err_over_tau']:.6g} tau")
        print(f"platforms {cid}: {rep['fields']} fields decoded, largest difference from the engine's decode {rep['max_diff_expected']:.3g}")
        for e in rep["excluded"]:
            print(f"platforms {cid} excluded {e['key']}: {e['reason']}")
        for f in rep["failures"]:
            print(f"platforms {cid} FAILED {f['key']}: {f['error']}", file=sys.stderr)
        failed += len(rep["failures"])
        rebuild_case(case, source, spl, tree, paths.root, seed=seed, bounds=bounds, baseline_dir=None if no_train else roots.baseline_dir(),
                     selection=selection, manifests_dir=manifests_dir or MODELS / "tokenizer")
        write_readiness(paths)
    return 1 if failed else 0


def _cmd_tolerance(case_arg: str, output: Path | None, workers: int, seed: int) -> int:
    """The tolerance sweep of a case (``all``: of every 2-D case), then the readiness document."""
    paths = PipelinePaths.from_output(output)
    cases = [c for c in registry.list_cases() if c.ndim == 2] if case_arg == "all" else [registry.get_case(case_arg)]
    for case in cases:
        source, spl = split.load_source(case.dataset_id), split.load(case.id)
        tolerance_mod.run_case(case, source, spl, Tesela(roots.tesela_root()), paths.root, seed=seed, workers=workers, log=_log)
    write_readiness(paths)
    print(f"tolerance: {len(cases)} cases -> {paths.root / tolerance_mod.FILE}")
    return 0


def _cmd_pack_models(output: Path | None, manifests_dir: Path | None) -> int:
    """Write the archive of the trained weights the manifests name (the models root holds them)."""
    if output is None:
        print("pack-models: name the archive with --output <path.zip>", file=sys.stderr)
        return 2
    try:
        info = models_archive.pack(manifests_dir or MODELS / "tokenizer", roots.models_root(), output)
    except models_archive.ArchiveError as exc:
        print(f"pack-models: {exc}", file=sys.stderr)
        return 1
    print(f"pack-models: {info['path']}, {info['bytes']} bytes, sha256 {info['sha256']}, {info['models']} models")
    return 0


def _cmd_fetch_models(source: str | None, manifests_dir: Path | None, temp_root: Path | None, force: bool) -> int:
    """Install the trained weights from an archive, each checked against its manifest; 0 when every manifest is installed or kept."""
    source = source or models_archive.RELEASE_ARCHIVE_URL
    if source is None:
        print("fetch-models: the weights archive is published with the release, so no download URL is set yet: name an archive "
              "with --from <URL or path>, or train the models with `python data-pipeline/run.py train all`", file=sys.stderr)
        return 2
    temp = temp_root or (Path(os.environ[TEMP_ENV]) if os.environ.get(TEMP_ENV) else None)
    if temp is None and models_archive.is_url(source):
        print(f"fetch-models: name the temp root with --temp-root or ${TEMP_ENV}; the download is written there, never in the repository",
              file=sys.stderr)
        return 2
    try:
        report = models_archive.fetch(source, manifests_dir or MODELS / "tokenizer", roots.models_root(), temp, force=force, log=_log)
    except models_archive.ArchiveError as exc:
        print(f"fetch-models: {exc}", file=sys.stderr)
        return 1
    for label, names in (("installed", report["installed"]), ("kept", report["kept"]),
                         ("absent from the archive", report["absent"])):
        for name in names:
            print(f"fetch-models: {label} {name}")
    for entry in report["refused"]:
        print(f"fetch-models: refused {entry['model']}: {entry['reason']}")
    for name in report["unsafe"]:
        print(f"fetch-models: refused the member {name!r}: its path leaves the models root")
    print(f"fetch-models: {len(report['installed'])} installed, {len(report['kept'])} kept, {len(report['absent'])} absent, "
          f"{len(report['refused'])} refused, {report['ignored']} members named by no manifest ignored")
    return 1 if report["absent"] or report["refused"] else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline.pipeline")
    ap.add_argument("command", nargs="?", default="all",
                    help="ingest, splits, preprocess, export (from the results of an earlier bake), pack-models, fetch-models, fixtures, "
                    "tolerance, readiness, a case id, or 'all'")
    ap.add_argument("case", nargs="?", help="the case of ingest and preprocess")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", type=Path, help="sandbox output root; omit only for an intentional canonical release bake (pack-models: the archive to write)")
    ap.add_argument("--no-train", action="store_true", help="do not fit the baseline tokenizer")
    ap.add_argument("--bounds", help="comma-separated bound tags to measure, or to choose values at (default: the case's)")
    ap.add_argument("--dataset", help="ingest: every file of this source manifest instead of a case's split")
    ap.add_argument("--plan-only", action="store_true", help="ingest: report what is needed, download nothing")
    ap.add_argument("--verify", action="store_true", help="ingest: hash the files already present")
    ap.add_argument("--device", choices=("cuda", "cpu"), default="cuda", help="train, calibrate: the device (never a fallback)")
    ap.add_argument("--keys", help="train, calibrate: comma-separated model keys (default: the case's)")
    ap.add_argument("--force", action="store_true", help="train: retrain models whose checkpoint is finished; fetch-models: rewrite files already installed")
    ap.add_argument("--manifests-dir", type=Path, help="train, calibrate: where the checkpoint manifests are written; select and the bake: "
                    "where they are read; pack-models, fetch-models: the manifests of the weights (default models/tokenizer)")
    ap.add_argument("--workers", type=int, default=1, help="select and the bake: processes the fields of a row are spread over (the records do not depend on it)")
    ap.add_argument("--decoder", choices=("browser", "cuda"), default="browser",
                    help="platforms: the decoder that reads the stored descriptions again (cuda: exit 2 without a free device)")
    ap.add_argument("--no-cuda", action="store_true", help="the bake: skip the CUDA decode of the certified and learned rows (the values stay null)")
    ap.add_argument("--selection", type=Path, help="select: the selection document to write; the bake: the one to read "
                    "(default <output>/selection.json when --output is given and holds one, else data-pipeline/config/selection.json)")
    ap.add_argument("--temp-root", type=Path, help=f"platforms: where the recovery inputs are written; fetch-models: where a download is kept (default ${TEMP_ENV})")
    ap.add_argument("--from", dest="source", help="fetch-models: the URL or path of the weights archive (default: the release's)")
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
    if args.command == "pack-models":
        return _cmd_pack_models(args.output, args.manifests_dir)
    if args.command == "fetch-models":
        return _cmd_fetch_models(args.source, args.manifests_dir, args.temp_root, args.force)
    if args.command == "select":
        return _cmd_select(args.case or registry.default_case(), args.output, args.selection, args.manifests_dir, args.workers, args.seed,
                           bounds)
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
    if args.command == "platforms":
        if args.decoder == "cuda":
            return _cmd_cuda_platforms(args.case or registry.default_case(), args.output, args.selection, args.manifests_dir,
                                       None if not args.bounds else args.bounds.split(","), args.seed, args.no_train)
        return _cmd_platforms(args.case or registry.default_case(), args.output, args.selection, args.manifests_dir, args.temp_root,
                              bounds, args.seed, args.no_train)
    if args.command == "tolerance":
        return _cmd_tolerance(args.case or registry.default_case(), args.output, args.workers, args.seed)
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
