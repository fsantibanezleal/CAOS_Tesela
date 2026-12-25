# Architecture, overview

Tesela measures error-bounded descriptions of physical fields. A field on a domain with weights is coded into a
description whose recovery keeps a pointwise bound $`\varepsilon`$ and, for the conserving methods, every region
integral within a tolerance $`\tau`$, on ten public cases at three bounds. Its problem and guarantees are stated in
[problem and guarantees](../methodologies/01_problem-and-guarantees.md). This repository holds the pipeline, the cases,
the benchmark, the web companion and the documentation; the methods are in the engine package
[`teselado`](https://github.com/fsantibanezleal/CAOS_Teselado), and the design with every requirement and its gate is
[the design document](../design/SDD.md).

The repository is an instance of the CAOS product archetype: the science runs offline, its results are committed, and a
static web workbench replays them.

![The lanes of Tesela and what runs in each](../svg/lanes.svg)

## The lanes

| Lane | Where | What runs |
|---|---|---|
| Offline | `data-pipeline/`, run as `python data-pipeline/run.py`, on a workstation | ingest, split, preprocess, train, evaluate and export; never in CI |
| Replay | `data/derived/`, copied into the site | the committed artifacts, fetched with the release version in the address |
| Live | `frontend/src/engine/` | the recovery of a baked description in the browser ([the live lane](04_live-lane.md)) |
| API | `app/` | dormant: a read-only layer over `data/derived`, started only when a product needs a server |

Two things make the split between lanes matter. First, the encoders (the codecs, the fits of the learned models, the
tessellation) need a workstation, its data root and sometimes its GPU, so nothing they produce is recomputed on a
visitor's machine. Second, the numbers on the site have to be traceable to a bake, so the site reads documents and does
not invent values. The rule that says which artifact may be labelled live is [the lane gate](03_the-gate.md).

## What the browser computes

One thing is computed again in the browser: the certified recovery of the baked field, at the tolerance on the regional
integrals that the reader picks among five. The browser takes the prediction, the residual codes, the offset of every region,
the weights, the labels and the source field from the case bundle and the step and number of offsets from the recovery
fixture. At another tolerance than the published one it chooses a conserving offset for every region, decodes, and checks the
pointwise bound and every region integral before anything is drawn. It encodes nothing and runs no learned decoder: those
results arrive as arrays of the bake ([the live lane](04_live-lane.md)).

## The flow of data

The pipeline reads a dataset's own files, listed by URL, size, hash and licence in `data/sources/`. A split manifest in
`data/splits/` names the train, validation, test and evaluate selections of each case. Preprocess computes the training
statistics and writes one record per held-out field under the data root. Evaluate runs every method of the ladder at
every bound on every held-out field, writes the description each produced and one result record per measurement, and
decodes from the bytes a reader would receive. Export turns the records into the committed documents: the method matrix,
the case bundles and recovery fixtures, the manifests, the index and the readiness document. The stages, their inputs
and their outputs are listed in [the staged pipeline](05_precompute-pipeline.md), and each boundary has a contract in
[data contracts](08_data-contracts.md).

The data root (`CAOS_DATA_ROOT`) and the models root (`CAOS_MODELS_ROOT`) hold everything large. The repository holds
the code, the manifests, the splits, the checkpoint manifests of the released models and the derived documents.

## The method ladder

The rows the pipeline can measure are declared in `data-pipeline/pipeline/methods.py`: a lossless reference, the
established error-bounded codecs (prediction, transform and patch methods), the learned tokenizers, the published ways of
keeping region integrals, the certified recovery on several bases, the bound-targeted tessellation and the full codec,
plus the ablation rows. A row that does not apply to a domain or a dimension shows as not applicable, and a learned row
whose model is absent shows as not measured, with the reason. The methods themselves are explained in the
[methodology pages](../methodologies.md), and which rows run on which case is in
[the case taxonomy](../cases.md). No measured result is written in this wiki: the numbers are in `data/derived/matrix.json`
and on the Benchmark page.

## How the web app works, from a committed artifact to a view

1. The build copies the files the case index declares from `data/derived/` into `frontend/public/data/`, including the
   readiness document ([deploy](07_deploy.md)).
2. The app is a single-page React application on the shared shell, with a landing on the Introduction and the App,
   Methodology, Implementation, Experiments and Benchmark routes, plus the five-step story (`/story/measure`,
   `/story/describe`, `/story/recover`, `/story/certify`, `/story/decide`).
3. The artifact layer (`frontend/src/api/artifacts.ts`) fetches each document from the site's base path with the version
   appended, and refuses an answer that is not JSON, so a missing file served as a page is an error where it happens.
   Before fetching, it consults the readiness document: a file listed as absent is shown as not available yet, with its
   reason in the reader's language.
4. A case view loads the case manifest, then the bundle of the selected bound. The binary file of the bundle is checked
   for its size and its SHA-256 before any array is read. A case that publishes metrics only never requests a bundle.
5. The workbench (`frontend/src/workbench/`) draws the views of the design's visualization catalog from those arrays: the
   field and its tessellation on the domain, one patch opened in layers, the rate against the error, the arrival of the
   symbol prefixes, the recovery step by step and the comparison of the methods. Each view declares its own state while it
   loads or when it lacks an array, never an empty drawing.

Every number in a story step comes from the exported artifacts of the release.

## The API, dormant

`app/` is a GET-only FastAPI layer that serves the committed documents unchanged and answers 503 with a declared state
when a document is absent. The site does not call it. Running it and its tests is in [run the API](../guides/04_run-the-api.md).

## What holds it

The pipeline has tests that bake a synthetic case in a temporary tree and compare bytes between runs
([determinism](02_determinism-and-trace.md)). Each contract has a test on both sides and a provider tree that stands in
for the real producer ([data contracts](08_data-contracts.md)). The web has a contract test that reads the committed
documents against the generated types, parity tests for the recovery code against the Python reference, and a measured
interface gate run locally before a release. CI runs cheap checks on committed files only, and never trains or downloads.
The design document names the gate of every requirement, and `scripts/check_sdd.py` checks that each named gate exists.

## Sources

`docs/design/SDD.md`, `data-pipeline/run.py`, `data-pipeline/pipeline/pipeline.py`, `data-pipeline/pipeline/methods.py`,
`data-pipeline/README.md`, `frontend/src/App.tsx`, `frontend/src/api/artifacts.ts`,
`frontend/src/workbench/case-state.tsx`, `app/routers/content.py`, `.github/workflows/ci.yml`.
