# 08. Data contracts

Every boundary between a producer and a consumer of data in Tesela is a contract: a versioned schema, the code on both
sides, a behaviour when data is missing and a test on each side. The list is `docs/contracts/catalog.md`, one row per
boundary and per model slot, and the schema files under `docs/contracts/schemas/` are the single source of each shape.
The TypeScript types of the web application are generated from them
(`frontend/src/lib/contract.gen.ts`, from `docs/contracts/api.openapi.json`).

![Producers, contracts and consumers of Tesela's data](../svg/contracts.svg)

## The contracts by group

### Inputs

| Contract | Producer | What it fixes | Consumers |
|---|---|---|---|
| source-manifest 1.0.0 | `stages/ingest.py` | host, licence, citation, files with sizes and hashes, variables | ingest, split |
| split-manifest 1.1.1 | `stages/split.py` | training, validation, test and evaluate selectors of a case | preprocess, train, evaluate |
| field-record 2.0.0 | `stages/preprocess.py` | header of one field in the data root, with the independent run it belongs to | every stage that reads fields |

The committed source manifests are in `data/sources/`, the split manifests in `data/splits/`; a field record stays in the
data root.

### Coding and models

| Contract | Producer | What it fixes | Consumers |
|---|---|---|---|
| description-container 1.2.0 | the engine `teselado` | the header and streams of a description | evaluate, export, the web recovery |
| tokenizer 1.2.0 | `stages/train.py` | the record of one trained model of one case | infer, the matrix |

The schema of the description is the one the engine ships; the copy in this repository is held identical to the installed
package by a test. Weights are not committed: the manifest holds their hash, and a model is current while the engine still
trains as it did when the model was made.

### Results

| Contract | Producer | What it fixes | Consumers |
|---|---|---|---|
| result-record 4.0.0 | `stages/evaluate.py` | one measurement of one method on one held-out field at one bound | export |
| method-matrix 4.1.0 | `stages/export.py` | cells, comparisons, criteria and ablations | the Benchmark page, the API |

### Published documents

| Contract | Producer | What it fixes | Consumers |
|---|---|---|---|
| case-index 3.0.0 | `core/manifest.py` | the cases, their domains and the further files | web, API |
| case-manifest 5.2.0 | `core/manifest.py` | source and licence, domain, range, split counts, bounds, artifacts | web, API |
| case-bundle 2.2.0 | `stages/export.py` | one field at one bound: arrays, tessellation with the tree the encoder kept and the bits of the others it coded, prefixes, errors, and the class of every value where the residual is coded by regions | web |
| recovery-fixture 2.0.0 | `stages/export.py` | the inputs and reference output of the recovery the browser reproduces | the web engine and its test |
| tolerance-sweep 1.0.0 | `tolerance.py` | the sweep of the integral tolerance on the two-dimensional cases | web |
| readiness 2.0.0 | `core/readiness.py` | the state of every row of the catalog | web, API |
| api 2.1.0 | `app/` | the read-only routes and their responses | web |

The paths in the producer columns are under `data-pipeline/pipeline/`, except `app/`.

## Versions, lock and checks

A version moves by semantic versioning: a removed or renamed field, a narrowed type or a new required field is major, a new
optional field is minor, a change of wording is a patch. Every version has a row in the History section of the catalog, and
`docs/contracts/versions.lock.json` holds the version and digest of each schema.

| Check | What it verifies |
|---|---|
| `python scripts/check_contracts.py docs/contracts/catalog.md --repo-root .` | every field and every path of the catalog |
| `python scripts/check_contract_versions.py` | no schema changed under the same version, no version went down, the lock is current, each version has a history row; with `--base <ref>` it also applies a mechanical floor for breaking changes |
| `python scripts/check_documents.py` | every committed document against its schema |
| `python scripts/check_skeleton.py docs/contracts/catalog.md` | which rows are still served by a provider (exit 2); never acceptable at a release |
| `python scripts/check_readiness.py` | the committed readiness document is current |

Each row also names a producer test, a consumer test, a provider and a swap test under `tests/contracts/` or the frontend
tests. A swap test runs the same assertions against the provider and against the committed artifacts.

## Changing a contract

A change to a contract moves its version and updates both sides in one pull request. The order is: edit the schema, raise
the version in the catalog row and add its History row, run `python scripts/check_contract_versions.py --update`, and commit
the lock together with the schema, the producer and the consumer. Editing the catalog makes the committed readiness
document stale until `python data-pipeline/run.py readiness` runs again, and `scripts/check_readiness.py` fails meanwhile.
A row names the committed files that its schema governs, and those globs apply to the repository and to the provider tree
alike, so that a change cannot pass on the real artifacts and leave the provider behind.

## Providers

`docs/contracts/fixtures/` holds a provider tree in the layout of `data/derived/` with one synthetic case, `fx-grid`, a
32 by 32 smooth field, with its manifest, one bound, bundle, recovery fixture, matrix, index and readiness document. It
lets the web application and the API be built before any bake
(`CAOS_DATA_ROOT=docs/contracts/fixtures/data/derived` for the frontend build, `DATA_DIR` for the API). It is written
deterministically by `python data-pipeline/run.py fixtures`. A provider is scaffolding: the readiness document labels it on
every surface, and it never counts as the real producer.

## Missing data, non-finite values and outliers

Each row declares what happens when its data is absent, stale, partial or served by a provider, with one vocabulary of
states. `data-pipeline/pipeline/core/readiness.py` computes the state of each row from the catalog and the repository.

| State | What the site shows | What the API answers |
|---|---|---|
| `available` | the result | 200 |
| `partial` | what exists, and each absent case, bound or file as not available yet | 200 for what exists, 404 for the absent |
| `stale` | the result with the version that baked it | 200 |
| `provider` | the result with a note naming the provider | 200 |
| `training` | the result with a note naming the model that answered | 200 |
| `missing` | an explicit not available yet with the reason, never an empty chart | 503 with the state and reason |

A cell of the matrix that did not run is `failed`, `not-measured` or `not-applicable` with its reason, and is never filled by
another model. A partial bake still builds: the copy step of the frontend and `scripts/check_artifacts.py` accept an absent
file only when the readiness document lists it.

For the values themselves:

- **Missing raw files** are downloaded and checked; an unreachable host or a wrong hash stops the cases of that dataset with
  the reason, while the other cases go on.
- **Non-finite values** are excluded when the split manifest is written: the samples are left out of every selection and
  named in its note. A non-finite value found later stops the stage with the file and the sample, and a decode that produces
  one fails the bake.
- **A damaged field record** fails its size, hash or finiteness check and is derived again from the raw file.
- **Outliers** are neither removed nor clipped. An extreme value in the training selection widens the range, and with it
  every relative bound.
- **Unexpected values** are caught by the expectations of each case: a measured value outside the range the case declares
  fails the bake and names it.
- **After decoding**, the units gate counts a reconstruction outside the extended range of the field, or constant where the
  field varies, and the matrix reports the count.

The API is read-only and dormant in the current deployment; the site reads the committed documents (see
[deploy](07_deploy.md) and [running the API](../guides/04_run-the-api.md)).
