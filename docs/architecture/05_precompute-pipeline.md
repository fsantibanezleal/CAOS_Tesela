# 05. Precompute pipeline

The pipeline is the offline half of Tesela. It turns public datasets into measured records and into the artifacts that the
web application and the API read. It runs from the source tree (`data-pipeline/run.py`, which calls
`data-pipeline/pipeline/pipeline.py`); it is build tooling of this repository and is not published as a package. The
coding methods it runs come from the engine `teselado` and from `data-pipeline/pipeline/methods.py`.

![The stages of the pipeline, what each reads and what each writes](../svg/pipeline-stages.svg)

## Where things live

Three places hold data, and each command names them in the same way. The data root (`CAOS_DATA_ROOT`) holds the raw
downloads, the derived field records, the descriptions and the result records, under a `tesela/` tree. The models root
(`CAOS_MODELS_ROOT`) holds the fitted weights. The repository holds the small documents that are reviewed and committed:
source manifests in `data/sources/`, split manifests in `data/splits/`, checkpoint manifests in `models/tokenizer/`, the
selection and training settings in `data-pipeline/config/`, and the exported artifacts in `data/derived/`. When a root
variable is not set, the command stops with an error that names it
(`data-pipeline/pipeline/roots.py`).

## The stages

The code names seven stages: `ingest`, `preprocess`, `split`, `train`, `infer`, `evaluate` and `export`. Each is a module
under `data-pipeline/pipeline/stages/`.

### Ingest

`ingest` plans the files a split needs against the raw directory of the data root and downloads them from the host of the
dataset. A download goes to `<name>.part` and is renamed only when its size and hash match the source manifest; a mismatch
stops that dataset with the reason and leaves no partial file. The hash is the one the host publishes (SHA-256 or MD5); a
host that publishes none gets the SHA-256 of the first download whose size matches the announced length, and every later
download is checked against it. A failing request is tried twice. A dataset read in place over Zarr has nothing to
download, and archives are unpacked. The command refuses to start when the download would leave less than 20 GB free on the
drive of the data root.

### Split

A split manifest lists, per case, selectors over the sample indices of each source file for four selections: `train`,
`val`, `test` and `evaluate`. The stage checks the manifest against its source manifest and its own declared counts,
requires that the three training-time selections share no sample, requires the evaluate selection to be a subset of the
test selection, and expands the selectors into sample identifiers. The policy of a split (official, contiguous,
interleaved, temporal or spatial) is recorded in the manifest, and each evaluate field belongs to an independent run
that the statistics later use as their unit.

### Preprocess

`preprocess` computes the statistics of the training selection (minimum, maximum, mean, standard deviation) in a streamed
pass, so that thousands of fields are never held in memory together, and writes one field record per held-out field: a
JSON header and a raw little-endian array. A case without a training selection takes its range from the evaluate fields and
records that it did. A record whose array fails the size, hash or finiteness check is rejected with the reason and derived
again from the raw file. A non-finite value in a source field raises an error; nothing is filled in.

### Train and infer

`train` has two parts. The baseline tokenizer is a set of patch principal components fitted on training patches; it needs
no accelerator. The learned models of the method ladder are fitted per case with the engine's `learned.fit`, with settings
from `data-pipeline/config/training.json`: the step count of each model is measured once by the `calibrate` command and
written into that file. A fit whose validation error stays above the configured fraction of its first value is fitted again
from a new seed, a limited number of times, and is logged as `stuck` with nothing written if none recovers.

`infer` decides which tokenizer answers a case. A released checkpoint is loaded only when its committed manifest is valid,
its weights exist in the models root, their hash matches and the engine still trains as it did when they were made.
Otherwise the baseline answers, and the loader records why.

### Evaluate

`evaluate` runs every row of the method ladder at every bound on every held-out field. A field is encoded, serialised into
the description container, parsed back and decoded from the parsed bytes, which is the path a reader of a description
takes. It then measures the rate and its streams, the largest pointwise error over the bound $`\varepsilon`$, the relative
L2 error (with equal and with quadrature weights), the share of the spectrum kept, the PSNR, the largest region-integral error over the
tolerance $`\tau`$ and a units check, and appends a result record. A method that guarantees the bound and leaves it, a non-finite value or a description that does not parse fails
the whole bake, naming case, method, bound and sample. A codec that raises an error marks only its own cell as failed. A
row whose model is absent or stale, or that has no validated parameters, is recorded as not measured with its reason.

### Export

`export` turns the records into the documents the site reads: the method matrix (`data/derived/matrix.json`), one manifest
per case, the case index, and, for the cases that may publish fields, a bundle and a recovery fixture per bound. A case
that publishes metrics only gets neither bundle nor fixture.

## Commands

`run.py` takes a command and a case identifier or `all`. Without a command it bakes, and without a case it takes `trl2d`.

| Command | Reads | Writes |
|---|---|---|
| `ingest <case>` | source manifest, split manifest | raw files in the data root |
| `splits <case>` | split specification | the split manifest; scans for non-finite values |
| `preprocess <case>` | raw files | statistics and field records |
| `calibrate <case> --device cuda` | training fields | step counts in the training settings |
| `train <case>` | training and validation fields | weights, checkpoint manifests, training log |
| `select <case>` | training and validation fields only | `data-pipeline/config/selection.json` |
| `<case>` or `all` | field records, models, selection | records, descriptions, `data/derived/` |
| `export <case>` | records of an earlier bake | `data/derived/`, with nothing encoded again |
| `platforms <case> [--decoder browser\|cuda]` | records and descriptions of an earlier bake | platform results, then a new export and readiness |
| `tolerance <case>` | held-out fields of the two-dimensional cases | `data/derived/tolerance.json` |
| `readiness` | derived documents | the readiness record |

The flags include `--seed` (42 by default), `--output` (a sandbox tree; the committed `data/derived/` is written only when it
is absent), `--bounds` (of the bake and of `select`), `--workers`, `--no-train` and `--no-cuda`. The other commands (`fixtures`, `pack-models`,
`fetch-models`) produce the provider fixtures of the contracts and move released weights between roots. Guide 01 shows the
order of a complete run.

## Selection, platforms and tolerance

**Selection** fixes the parameters of the rows that need them: patch sizes, codebook sizes, the trained variant of the
set-field tokenizer and, on a mesh, the order in which SZ3 and ZFP receive the values. It reads train and validation fields
only and chooses at each of the three bounds apart, on the same fields (at most 16), because a large patch can pay at a loose
bound and cost bits at a tight one. The choice is the candidate with the smallest median number of bits; within 0.5 percent a
tie goes to the smaller model, then to the smaller patch and, for the order of a mesh, to the space-filling curve. The document
keeps every candidate with its rate, the engine version that measured it and the hash of the split it was measured on: after a
new split, a new engine or a change of the candidates the values are refused until `select` runs again. An export refuses the
records of a row that ran with other values than the document holds, and those of another engine version. Test fields are never read
(`data-pipeline/pipeline/selection.py`).

**Platforms** decodes the stored descriptions again on another decoder and checks that the bound and the region integrals
hold there as they did on the CPU. `--decoder browser`, the default, runs the site's own decoder over the certified rows and needs a
temporary root (`CAOS_TEMP_ROOT` or `--temp-root`); `--decoder cuda` decodes the certified and the learned rows on the graphics card, so a
bake can run with `--no-cuda` and hold the card for minutes only. A platform that was not
measured stays empty in the matrix and is never counted as passing.

**Tolerance** sweeps the integral tolerance at the bound `e1e-3` over five shares of $`\varepsilon W`$ (0.3, 0.1, 0.03, 0.01
and 0.003, where $`W`$ is the measure of a region) on up to 12 held-out fields of the two-dimensional cases. A method that
refuses a setting produces a point marked not measured, with the reason.

## Determinism

Each command takes one seed, the records hold the engine version and the hash of each description, and a second run with
the same inputs gives the same records apart from the timings, whatever the number of workers. Chapter
[02](02_determinism-and-trace.md) describes what is and is not reproduced, and chapter [06](06_model-evaluation.md) how the
records become claims.
