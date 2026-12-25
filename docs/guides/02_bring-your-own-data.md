# Guide: bring your own data

Tesela measures a field that a case module declares. Adding a field of your own means adding four things: a source
manifest that names the files, a reader, a case module and a split. None of the methods changes. This guide follows the
order in which the pipeline consumes them.

## 1. The source manifest

`data/sources/<dataset_id>.json` (contract `source-manifest`, schema `docs/contracts/schemas/source-manifest.schema.json`)
describes a public dataset:

| Field | What it holds |
|---|---|
| `dataset_id`, `title`, `publisher`, `url` | the identity of the dataset; titles are bilingual |
| `licence` | `id` (SPDX, `copernicus-c3s` or `none-stated`), `url`, `attribution`, `share_alike`, `publish_fields` |
| `citation` | text and DOI (or null) |
| `access` | `https` (files are downloaded) or `zarr-https` (a store read in place) |
| `files` | name, URL, byte size, SHA-256, MD5 and role of each file |
| `variables` | name, unit and bilingual description of each variable |
| `retrieved` | the date the licence, sizes and hashes were checked on the host |

`publish_fields` decides what the web may carry: with `false` the case publishes metrics only, and it must be `false`
when the licence is `none-stated`. When the host publishes no SHA-256, give the MD5 it publishes or leave both null, and
the first verified download records the SHA-256 that every later run checks.

## 2. The reader

A reader in `data-pipeline/pipeline/datasets/` answers for one file format:

- `n_samples(path)`: the number of samples;
- `group_sizes(path)`: the number of consecutive samples of each independent run (one simulation, one trajectory, one
  draw), which the statistics of the matrix resample;
- `read(path, indices)`: the arrays of those samples;
- `domain(path)`: a `teselado` domain (grid, latitude-longitude grid, triangle mesh or point cloud) with its quadrature
  weights; a case whose samples each carry a mesh also answers `domain_at(path, index)`.

The existing readers (The Well, PDEBench, CFDBench, WeatherBench 2, AirfRANS, SDRBench) are the models to follow. A
split by flows within kinds (`interleaved`) also needs `group_kinds(path)`, the kind of each run, and `group_flows(path)`,
which gives for each run the first run of the file that is the same physical solution up to a scale. Runs whose parameters
differ can still be copies of one another: in the cavity the velocity depends on density and viscosity only through their
ratio (`datasets/cfdbench.py`), and in shallow water the grid rounds the radius of the dam, so that 1,000 trajectories are 81
flows (`datasets/pdebench.py`). Before you trust a split, compare the evaluated fields with the training ones up to a scale.

## 3. The case module

`data-pipeline/pipeline/cases/<case_id>.py` defines `CASE = Case(...)` (`cases/base.py`):

| Field | Meaning |
|---|---|
| `id`, `title`, `category`, `real_or_synthetic` | the identity; titles and categories are bilingual |
| `dataset_id`, `variable`, `unit` | the dataset and the scalar variable, with the unit the source manifest states |
| `domain_kind`, `shape`, `weights`, `per_sample` | the domain: `grid`, `latlon` or `mesh2d`, its shape and weights |
| `bounds`, `default_bound` | the three bounds `e1e-2`, `e1e-3`, `e1e-4`, the default the middle one |
| `methods`, `expect` | the rows the case lists (`declared(kind, criterion=...)`) and the ranges a result must fall in (`make_expect`) |
| `publish`, `publish_reason` | `fields` or `metrics-only`, with the reason for the latter |
| `reader`, `split_spec` | the reader and the split policy |
| `baseline_tokenizer`, `max_bpv` | whether the patch-components baseline is defined, and the width of the stored type |

A vector field is described component by component: a case evaluates one scalar variable. Register the module in
`data-pipeline/pipeline/registry.py`. A case with a 3D grid runs no learned row (the learned codecs are
two-dimensional).

## 4. The split

A split manifest `data/splits/<case_id>.json` (contract `split-manifest`) selects training, validation, test and
evaluate samples of the source files with `{file, start, stop, step}` selectors. The three training-time selections may
not overlap, evaluate is a subset of test, and the counts must equal what the selectors expand to. Either write it by
hand for a dataset with its own split, or declare a `split_spec` and let the pipeline derive it:

| Policy | Use it for | What it does |
|---|---|---|
| `official` | a host's own train and test | the last share of train is validation |
| `contiguous` | independent draws or trajectories | 80/10/10 of the runs in file order |
| `interleaved` | files listed in parameter order, or that repeat their flows | whole flows, each with every run that repeats it, at fixed positions within each kind |
| `temporal` | a time series | date ranges for each selection |
| `spatial` | one volume | blocks on either side of a mid plane |

```bash
python data-pipeline/run.py ingest <case_id>       # download and verify
python data-pipeline/run.py splits <case_id>       # derive data/splits/<case_id>.json
python data-pipeline/run.py preprocess <case_id>   # training statistics and held-out records
python data-pipeline/run.py <case_id> --output <dir>   # a sandbox bake
```

The test members are never used for tuning: the selection of parameters reads train and validation only.

## 5. The bounds

A bound is a fraction of the value range of the training fields: $`\varepsilon = b \cdot (\max - \min)`$ with
$`b \in \{10^{-2}, 10^{-3}, 10^{-4}\}`$. The tolerance on the integral of a region of 16 values per side is
$`\tau = 0.01 \, \varepsilon \, W`$, with $`W`$ the weight of a full region; on the sphere grid and on meshes, where the weights
vary, $`W`$ is that of the heaviest region. A case with no training selection takes the range of its evaluate fields and
records that it did.

## Missing values, non-finite values and outliers

- A file the manifest names and the data root lacks is downloaded; a size or hash that differs stops that dataset's cases
  with the reason, and the others go on.
- `splits` reads every sample once and leaves any with a non-finite value out of every selection, naming them in the
  split's note. A non-finite value found later (in the training statistics or in a field) stops the stage with the file
  and sample.
- A field record whose array fails its size, hash or finiteness check is rejected with the reason and derived again from
  the raw file.
- No stage removes, clips or flags outliers. An extreme value in the training selection widens the range and therefore
  every relative bound; if that is not what you want, change the selection, not the data.
- After decoding, the units gate counts a reconstruction outside the field's range extended by itself, or constant where
  the field varies, and the matrix reports the count.

## 6. What else to add

A page under `docs/cases/`, the case's context text in `frontend/src/content/cases/` with its entry in the index, and the
test `tests/pipeline/test_cases_declared.py`, which runs over every registered case and checks the variable and unit
against the source manifest, the publish flag against the licence, the bounds and the split. Do not loosen a contract to
let bad data through: change it deliberately, with its version and both sides ([data contracts](../architecture/08_data-contracts.md)).

## Sources

`data-pipeline/pipeline/cases/base.py` and the case modules, `data-pipeline/pipeline/registry.py`,
`data-pipeline/pipeline/datasets/pdebench.py`, `data-pipeline/pipeline/stages/split.py`,
`data-pipeline/pipeline/stages/preprocess.py`, `data-pipeline/pipeline/stages/ingest.py`,
`data-pipeline/pipeline/bounds.py`, the three schemas, `tests/pipeline/test_cases_declared.py`.
