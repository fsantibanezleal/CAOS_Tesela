# data-pipeline/, the offline engine

The scripts of the product's science, invoked by path (`python data-pipeline/run.py`); the product declares no package of its
own. They run in `.venv-pipeline` (`scripts/setup.sh` or `scripts/setup.ps1`), on a workstation, never in CI. The codecs come
from the `teselado` package; this folder decides what is measured, with what, and what is written.

## Commands

| Command | What it does |
|---|---|
| `run.py ingest <case> [--plan-only] [--verify] [--dataset <id>]` | plan and download the files of the case's split (or every file of a source manifest with `--dataset`) into `<CAOS_DATA_ROOT>/tesela/raw/`, checking size and the host's hash; the first download records the SHA-256 into the committed source manifest; refuses under 20 GB free |
| `run.py splits <case>` | build `data/splits/<case>.json` from the case's `split_spec`, scanning every sample and leaving non-finite ones out |
| `run.py preprocess <case>` | stream the training statistics and write one field record per held-out field |
| `run.py <case>` or `run.py all` | the bake: check the split, preprocess if needed, fit the baseline tokenizer, evaluate every method at every bound, export the matrix, bundles, recovery fixtures, manifest and index, write the readiness document |
| `run.py platforms <case\|all> [--decoder browser\|cuda]` | decode the stored descriptions again and record the decoder platform in the result records, then rebuild the exports: `browser` (the default) runs the site's decoder, `cuda` decodes on the graphics card, writes nothing unless every row decodes and exits 2 without a free device |
| `run.py readiness` | recompute `data/derived/readiness.json` from the catalog and the repository |
| `run.py fixtures` | regenerate the provider tree `docs/contracts/fixtures/` from the synthetic case `fx-grid` |
| `run.py pack-models --output <path.zip> [--manifests-dir <dir>]` | write one zip of every weights file the checkpoint manifests name, read from the models root, with their listing and the dataset licences; a missing or different file stops it and no archive is written; the same weights give the same bytes with the same Python and zlib |
| `run.py fetch-models [--from <URL or path>] [--manifests-dir <dir>] [--force]` | install the weights of such an archive into the models root, each only after its size and SHA-256 match its manifest; a file already right is kept unless `--force`; exit 1 when a model is absent from the archive or refused; without `--from` it reads the archive published with the release |

Options: `--output <dir>` writes the derived documents to a sandbox (the canonical `data/derived` is written only without it),
`--seed N`, `--no-train` (skip the baseline tokenizer), `--bounds e1e-3,e1e-4`.

```
python data-pipeline/run.py pack-models --output build/tesela-models.zip   # the archive of the trained weights
python data-pipeline/run.py fetch-models --from build/tesela-models.zip    # install them into the models root
```

A URL is downloaded into the temp root (`--temp-root` or `CAOS_TEMP_ROOT`) and deleted after the install.

## Layout

- `pipeline/pipeline.py`: the orchestrator and the CLI
- `pipeline/roots.py`: the data root and the models root, from `CAOS_DATA_ROOT` and `CAOS_MODELS_ROOT`
- `pipeline/registry.py`, `pipeline/cases/`: the cases and their declarations (ten cases are registered: `trl2d`, `darcy`, `swe`, `diffreact`, `cavity`, `era5`, `airfrans`, `nyx`, `miranda`, `isabel`; `fx_grid` is the fixture)
- `pipeline/methods.py`, `pipeline/bounds.py`: the 45 method rows (26 that every case lists and 19 ablation rows) in eight
  families (lossless, predictive, transform, patch, learned, certified recovery, other integral constraints, tessellation) and the
  bounds `eps`, `tau`, `delta`
- `pipeline/datasets/`: readers of the dataset formats (`the_well.py`, `pdebench.py`, `cfdbench.py`, `weatherbench2.py`, `airfrans.py`, `sdrbench.py`); each answers `n_samples`, `group_sizes`, `read`, `domain` (and `domain_at` for per-sample meshes)
- `pipeline/stages/`: `ingest`, `split`, `preprocess`, `train`, `infer`, `evaluate`, `export`
- `pipeline/model/baseline.py`: the baseline tokenizer
- `pipeline/core/`: `manifest.py` (case manifest and index), `gate.py` (the lane of each artifact, measured), `readiness.py`
  (the catalog's rules, stdlib only), `expect.py` (the expected ranges of a case), `rng.py`
- `pipeline/io/`: `formats.py` (deterministic JSON, JSON lines, raw arrays), `contract.py` (validation against the schema files)
- `pipeline/oracles.py`: two analytic checks (a constant field, an affine ramp)
- `pipeline/fixtures.py`: the synthetic case and the provider tree

## The cases

| Case | Dataset | Domain | Methods | Split |
|---|---|---|---|---|
| `trl2d` | The Well, turbulent radiative layer | grid 128 x 384 | every row that applies | official |
| `darcy` | PDEBench Darcy flow (beta 1.0) | grid 128 x 128 | every row that applies | contiguous 8000, 1000, 1000 |
| `swe` | PDEBench shallow water | grid 128 x 128 | every row that applies | interleaved: whole flows, the trajectories of one dam radius |
| `diffreact` | PDEBench diffusion-reaction | grid 128 x 128 | every row that applies | contiguous |
| `cavity` | CFDBench lid-driven cavity | grid 64 x 64, variable time steps | every row that applies | interleaved: whole flows of the three kinds |
| `era5` | WeatherBench 2 ERA5, 2 m temperature | latitude-longitude 32 x 64, cosine-latitude weights | every row that applies | temporal: 1979-2016, 2016-2018, 2018-2023 |
| `airfrans` | AirfRANS | per-sample triangle mesh, lumped-area weights | every row that applies | official, validation 10 % of train |
| `nyx` | SDRBench Nyx baryon density | 3D blocks of 128^3 | metrics only | spatial, by blocks |
| `miranda` | SDRBench Miranda density | 3D blocks of 128 x 128 x 128 (float64) | metrics only | spatial, by blocks |
| `isabel` | SDRBench Hurricane Isabel pressure | 3D blocks of 100 x 125 x 125 | metrics only | spatial, by blocks |

A case with `metrics-only` export writes its method matrix and manifest but no bundle, binary or recovery fixture: a 3D block is
not drawn by the viewer. Which rows run on which domain is stated in [../docs/cases/README.md](../docs/cases/README.md): the
Lorenzo predictor, SZ3 and ZFP run on every case (on a mesh they code the values as a one-dimensional array in Morton order),
and SPERR runs on every 2-D or 3-D array, latitude-longitude included, but not on a mesh. A
case with `per_sample` set (AirfRANS) builds its domain, labels and weights for every held-out field.

## What a bake guarantees

Every description is serialised, parsed back and decoded from the parsed bytes. The bake stops, naming case, method, bound and
sample, when a method that guarantees its pointwise bound decodes outside it, when a decoded value is not finite, when a
description does not parse, or when a measured value is outside the range the case declares. A codec that raises on a field
makes that cell of the matrix `failed`, with the reason and the count. The least-squares projection holds no pointwise bound by
construction, so its violations are counted in the matrix, not fatal.

See [../docs/architecture/05_precompute-pipeline.md](../docs/architecture/05_precompute-pipeline.md).
