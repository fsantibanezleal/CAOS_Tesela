# data-pipeline/, the offline engine

The scripts of the product's science, invoked by path (`python data-pipeline/run.py`); the product declares no package of its
own. They run in `.venv-pipeline` (`scripts/setup.sh` or `scripts/setup.ps1`), on a workstation, never in CI. The codecs come
from the `teselado` package; this folder decides what is measured, with what, and what is written.

## Commands

| Command | What it does |
|---|---|
| `run.py ingest <case> [--plan-only] [--verify]` | plan and download the files of the case's split into `<CAOS_DATA_ROOT>/tesela/raw/`, checking size and SHA-256 |
| `run.py preprocess <case>` | stream the training statistics and write one field record per held-out field |
| `run.py <case>` or `run.py all` | the bake: check the split, preprocess if needed, fit the baseline tokenizer, evaluate every method at every bound, export the matrix, bundles, recovery fixtures, manifest and index, write the readiness document |
| `run.py readiness` | recompute `data/derived/readiness.json` from the catalog and the repository |
| `run.py fixtures` | regenerate the provider tree `docs/contracts/fixtures/` from the synthetic case `fx-grid` |

Options: `--output <dir>` writes the derived documents to a sandbox (the canonical `data/derived` is written only without it),
`--seed N`, `--no-train` (skip the baseline tokenizer), `--bounds e1e-3,e1e-4`.

## Layout

- `pipeline/pipeline.py`: the orchestrator and the CLI
- `pipeline/roots.py`: the data root and the models root, from `CAOS_DATA_ROOT` and `CAOS_MODELS_ROOT`
- `pipeline/registry.py`, `pipeline/cases/`: the cases and their declarations (`trl2d` is registered; `fx_grid` is the fixture)
- `pipeline/methods.py`, `pipeline/bounds.py`: the four methods (Lorenzo predictor, certified conservative recovery, least-squares
  integral projection, tightened pointwise bound) and the bounds `eps`, `tau`, `delta`
- `pipeline/datasets/`: readers of the dataset formats (`the_well.py`)
- `pipeline/stages/`: `ingest`, `split`, `preprocess`, `train`, `infer`, `evaluate`, `export`
- `pipeline/model/baseline.py`: the baseline tokenizer
- `pipeline/core/`: `manifest.py` (case manifest and index), `gate.py` (the lane of each artifact, measured), `readiness.py`
  (the catalog's rules, stdlib only), `expect.py` (the expected ranges of a case), `rng.py`
- `pipeline/io/`: `formats.py` (deterministic JSON, JSON lines, raw arrays), `contract.py` (validation against the schema files)
- `pipeline/oracles.py`: two analytic checks (a constant field, an affine ramp)
- `pipeline/fixtures.py`: the synthetic case and the provider tree

## What a bake guarantees

Every description is serialised, parsed back and decoded from the parsed bytes. The bake stops, naming case, method, bound and
sample, when a method that guarantees its pointwise bound decodes outside it, when a decoded value is not finite, when a
description does not parse, or when a measured value is outside the range the case declares. A codec that raises on a field
makes that cell of the matrix `failed`, with the reason and the count. The least-squares projection holds no pointwise bound by
construction, so its violations are counted in the matrix, not fatal.

See [../docs/architecture/05_precompute-pipeline.md](../docs/architecture/05_precompute-pipeline.md).
