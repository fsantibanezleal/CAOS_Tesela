# Guide 01: run the precompute pipeline

This guide runs Tesela's offline pipeline: from the fixtures that need no data, through one case, to the whole set of cases.
What each stage does is described in [chapter 05](../architecture/05_precompute-pipeline.md).

## Prerequisites

You need Python 3.12 or newer and, for the web application, Node 22.22 or newer in the 22 line, 24, or 26 or newer. The
setup scripts declare their virtual environments outside the checkout, under the folder named by `CAOS_VENVS_ROOT`, and
create nothing when that variable is missing or points inside the repository.

The pipeline reads its storage locations from the environment (or from `.env`, copied from `.env.example`):

| Variable | Holds |
|---|---|
| `CAOS_DATA_ROOT` | raw downloads, derived field records, descriptions and result records |
| `CAOS_MODELS_ROOT` | fitted weights and the training log |
| `CAOS_TEMP_ROOT` | scratch for the platform checks and staged generation |
| `CAOS_VENVS_ROOT` | the virtual environments |

Use absolute folders outside the repository, on a drive with room. A command that needs a variable that is not set stops and
names it.

```bash
export CAOS_DATA_ROOT=<data root>
export CAOS_MODELS_ROOT=<models root>
export CAOS_TEMP_ROOT=<temporary root>
export CAOS_VENVS_ROOT=<venvs root>
./scripts/setup.sh                    # setup.ps1 on Windows; --notebooks also builds the notebook environment
```

Then run the commands with the interpreter of the pipeline environment, which holds `requirements-precompute.txt` and the
development requirements.

## First check: the fixtures

The fixtures need no dataset and no network. They write the provider tree that the contract tests use.

```bash
python data-pipeline/run.py fixtures
python -m pytest tests/contracts
```

A clean working tree after `fixtures` confirms that the output is deterministic.

## One case

The default case is `trl2d`. A case goes through these steps, and each writes what the next reads.

```bash
python data-pipeline/run.py ingest trl2d --plan-only   # list what would be downloaded
python data-pipeline/run.py ingest trl2d               # download and check sizes and hashes
python data-pipeline/run.py splits trl2d               # write the split manifest (cases with a split specification)
python data-pipeline/run.py preprocess trl2d           # statistics and field records
python data-pipeline/run.py trl2d --output <sandbox>   # bake into a sandbox tree
```

The committed `data/derived/` is written only when `--output` is absent. Use `--output` for every experiment. To limit a
run, `--bounds e1e-3` selects bounds, and `--no-train` skips the baseline tokenizer. Without a released model the learned
rows of the ladder are recorded as not measured, with the reason.

To fit the learned models, measure the step counts once and then train. Both need an accelerator for practical use; see
[guide 03](03_gpu-lane.md).

```bash
python data-pipeline/run.py calibrate trl2d --device cuda
python data-pipeline/run.py train trl2d --device cuda
```

## The whole set

The order matters: the selection fixes the parameters that the bake reads, the bake must precede the decoder checks, and the
tolerance sweep writes its own document.

```bash
for c in trl2d darcy swe diffreact cavity era5 airfrans nyx miranda isabel; do
  python data-pipeline/run.py ingest "$c"          # ingest takes one case at a time
done
python data-pipeline/run.py train all --device cuda
python data-pipeline/run.py select all --workers 8      # parameters chosen on validation fields, per bound
python data-pipeline/run.py all --workers 8             # evaluate, export and readiness
python data-pipeline/run.py platforms all               # decode the certified rows in the site's decoder
python data-pipeline/run.py platforms all --decoder cuda   # and the certified and learned rows on the graphics card
python data-pipeline/run.py tolerance all               # sweep the integral tolerance
```

`ingest`, `splits`, `preprocess` and `export` take one case (or the default, `trl2d`), while `train`, `select`, `platforms`,
`tolerance` and the bake also take `all`. `select` writes its document after each case, so a stopped run keeps its progress;
after a stopped bake, the remaining cases can be baked one by one with `python data-pipeline/run.py <case>`. Choose `--workers` from the memory one worker needs on your machine, since each worker holds fields and
codec states. To rebuild the documents from the records of an earlier bake without encoding anything again, run
`python data-pipeline/run.py export <case>` for each case and then `python data-pipeline/run.py readiness`.

After a bake, check the artifacts and the method gates:

```bash
./scripts/smoke.sh                                   # smoke.ps1 on Windows: index, manifests and artifacts agree
python scripts/check_documents.py
python -m pytest tests/methods tests/contracts tests/pipeline
```

## The local scripts

The entry points under `scripts/` forward to one helper, `scripts/local/workflow.py`, configured by
`scripts/local/workflow.json`.

| Script (each `.sh` has its `.ps1` twin for PowerShell) | What it does |
|---|---|
| `scripts/setup.sh` | copies `.env.example` to `.env` when absent, creates the declared environments outside the checkout and installs the locked frontend packages |
| `scripts/precompute.sh` | bakes every case into a fresh stage under the temporary root; with `--release` it validates the stage and replaces `data/derived/` and `models/` with it |
| `scripts/dev.sh` | checks the dependencies and committed artifacts, copies the data into the frontend and starts Vite on port 5173 (and the API on 8000 when it is active) |
| `scripts/smoke.sh` | runs `scripts/check_artifacts.py` |
| `scripts/local/00_install-prereqs.sh` | checks Python, Node and git; installs them only with `--install` |
| `scripts/local/01_init.sh` | the same as `setup` |
| `scripts/local/02_generate-data.sh` | the same as `precompute` |
| `scripts/local/03_dev.sh` | the same as `dev` |
| `scripts/ci_local.py` | runs the checks of the continuous integration locally |

`precompute` bakes from the data and models already present: it does not download datasets or train models, so run `ingest`
and `train` first. Promoting a stage replaces local files only; it creates no release, tag or deployment.

## Seeds and repeating a run

The seed is 42 unless `--seed` says otherwise. Two runs with the same inputs write the same records apart from the timings,
whatever the number of workers ([chapter 02](../architecture/02_determinism-and-trace.md)). Records name the engine version
and the hash of every description, so a change of engine shows in the matrix.

## Sources

`data-pipeline/run.py`, `data-pipeline/pipeline/pipeline.py`, `data-pipeline/pipeline/roots.py`, `scripts/local/workflow.py`,
`scripts/local/workflow.json`, `scripts/local/README.md` and `.env.example`.
