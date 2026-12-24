# data/, what is committed and what lives in the data root

Tesela measures how well error-bounded descriptions of physical fields keep their pointwise bound and their region
integrals. This folder holds the authored inputs of the pipeline and the documents its bake commits; the large files live
outside the repository, in the data root.

## Layout

| Path | What | Git |
|---|---|---|
| `sources/<dataset_id>.json` | the source manifest of a public dataset: host, licence, citation, files with size and SHA-256 (contract `source-manifest`); the SHA-256 of each file is recorded by the first download | committed |
| `splits/<case_id>.json` | the split of a case: selectors over the dataset's samples, with counts (contract `split-manifest`) | committed |
| `derived/manifests/` | `index.json` (the inventory of baked cases) and `<case_id>.json` (contract `case-manifest`) | committed |
| `derived/matrix.json` | the method matrix: every method at every bound with intervals, comparisons and criteria (contract `method-matrix`) | committed |
| `derived/<case_id>/<bound>/` | `bundle.json`, `bundle.bin` and `recovery.json` of one bound (contracts `case-bundle` and `recovery-fixture`); not written by the metrics-only cases (`nyx`, `miranda`, `isabel`) | committed |
| `derived/readiness.json` | what is real in this build, computed from `docs/contracts/catalog.md` (contract `readiness`) | committed |
| `raw/`, `artifacts/`, `demo/`, `examples/`, `samples/` | placeholders kept by the template; the pipeline does not write them | `.gitkeep` only |

## The data root

Raw files, field records, descriptions and result records are not committed. They live under `<CAOS_DATA_ROOT>/tesela/`
and the pipeline stops with a message naming the variable when it is not set:

| Path under the root | What |
|---|---|
| `raw/<dataset_id>/<file>` | the dataset's own files, as the source manifest names them (downloaded by `ingest`, size and SHA-256 checked) |
| `fields/<case_id>/<sample_id>.json` and `.bin` | a preprocessed held-out field: a header (contract `field-record`) and a raw little-endian float32 array |
| `stats/<case_id>.json` | the statistics of the training split (min, max, mean, std); the range of every relative bound |
| `descriptions/<case_id>/<method>/<bound>/<sample_id>.tsd` | the description container each method wrote for each held-out field |
| `results/<case_id>/<method>/<bound>.jsonl` | one result record per held-out field (contract `result-record`) |

The baseline tokenizer (a principal-components model of 16 x 16 patches) is kept in the models root,
`<CAOS_MODELS_ROOT>/tesela/baseline/<case_id>.npz`, with its SHA-256.

The weights of the learned models are not committed either: each has a checkpoint manifest in `models/tokenizer/` with its
size and SHA-256, and its file lives under `<CAOS_MODELS_ROOT>/tesela/<case_id>/<key>/`. To get the trained weights, run
`python data-pipeline/run.py fetch-models`, available with the release, which installs each file only when it matches its
manifest (`--from <URL or path>` names an archive); or retrain them with `python data-pipeline/run.py train all`. A model
whose weights are absent is answered by the baseline tokenizer. Weights trained on a dataset carry that dataset's licence,
which the archive states per model in `tesela/LICENSES.txt`.

## The first case, trl2d

The gas density of the turbulent radiative layer in two dimensions (The Well, Polymathic AI, licence CC-BY-4.0; 27 files,
7.85 GB; each field is 128 x 384 cells). The split is the dataset's own: 7272 training fields (nine files of eight
simulations), 909 validation, 909 test, and 36 held-out fields (time steps 25, 50, 75 and 100 of the nine test simulations)
on which every method is measured. A bound is a fraction of the training range: `e1e-2`, `e1e-3` (the default) and `e1e-4`;
the tolerance `tau` on the integral of a 16 x 16 block is one hundredth of what the pointwise bound allows over a full block.

```
python data-pipeline/run.py ingest trl2d        # download and check the 27 files (add --plan-only to see what is needed)
python data-pipeline/run.py preprocess trl2d    # training statistics and the 36 held-out field records
python data-pipeline/run.py trl2d               # bake: evaluate, export, readiness (the canonical bake; --output for a sandbox)
```

## The other nine cases

| Case | Dataset (host, licence) | Download | Field |
|---|---|---|---|
| `darcy` | PDEBench Darcy flow, beta 1.0 (DaRUS, CC-BY-4.0) | 1.31 GB | pressure |
| `swe` | PDEBench 2D shallow water (DaRUS, CC-BY-4.0) | see `sources/pdebench-swe.json` | water depth |
| `diffreact` | PDEBench 2D diffusion-reaction (DaRUS, CC-BY-4.0) | see `sources/pdebench-diffreact.json` | activator |
| `cavity` | CFDBench cavity flow (Hugging Face, Apache-2.0) | `cavity.zip` | velocity u |
| `era5` | WeatherBench 2 ERA5 at 64 x 32 (Google Cloud Storage, Copernicus licence) | 951 files of one Zarr array | 2 m temperature |
| `airfrans` | AirfRANS (data.isir.upmc.fr, ODbL-1.0, share-alike) | 10.03 GB | pressure |
| `nyx`, `miranda`, `isabel` | SDRBench (Hugging Face mirrors, no licence stated, so the fields are not published) | one raw file each | baryon density, density, pressure |

DaRUS and Google Cloud Storage publish MD5 only and AirfRANS publishes no hash: `ingest` verifies size and MD5 where there is
one, and writes the SHA-256 of the first download into the source manifest, which is the pin every later run checks. Archives
are unpacked beside the download (`<archive>.members/`) and are not committed. `python data-pipeline/run.py splits <case>`
writes `splits/<case>.json` from the case's declaration, scanning every sample and leaving out any with a non-finite value
(none were found).

```
python data-pipeline/run.py ingest --dataset pdebench-darcy   # every file of a source manifest
python data-pipeline/run.py splits darcy                      # build the split
python data-pipeline/run.py preprocess darcy
python data-pipeline/run.py darcy
```

## Provenance and licence

The committed documents are derived from the dataset above and carry its attribution in each case manifest. The provider
tree `docs/contracts/fixtures/` holds a synthetic 32 x 32 field generated by the pipeline itself (seeded, no third-party
data); `python data-pipeline/run.py fixtures` regenerates it byte for byte.
