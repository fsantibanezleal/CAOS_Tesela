# Contract catalog: Tesela

Phase 2 of contract-first parallel delivery (ADR-0080; rule 11 sections 11 to 20 in CAOS_MANAGE). One row per
boundary and per model slot of Tesela: public dataset hosts to ingest (B1), preprocess to the stages that read fields
(B2), the split (B3), the description container the engine writes (B4), the tokenizer checkpoints (B5), the result
records (B6), the method matrix (B7), the case bundles the web shows and recovers (B8), the recovery fixtures the browser
reproduces (B9), the readiness document (B10). The executive view (B11) is validated by the shell's own schema
(`validateExecutive`, schema 2.1.0) in `scripts/check_sdd.py` and `frontend/src/content/executive.test.ts`, not here.

Each schema file is the single source of its contract: the Python producers and consumers validate against it in their
tests, and the TypeScript types are generated from it (`frontend/src/lib/contract.gen.ts`, from
`docs/contracts/api.openapi.json`, whose components reference the schema files). The description schema is the engine's
(`teselado/schemas/description.schema.json` in the `teselado` package); the copy here is held identical to the installed
package by `tests/contracts/test_description.py::test_vendored_schema_is_the_engine_schema`. A change to a contract bumps
its row's version and updates both sides in one pull request.

Checks: `python scripts/check_contracts.py docs/contracts/catalog.md --repo-root .` (every field, every path) and
`python scripts/check_skeleton.py docs/contracts/catalog.md` (exit 2 lists the rows still served by a provider;
allowed while the product is being built, never at a release). The readiness document (`data/derived/readiness.json`)
is computed from this file; editing the catalog makes it stale until `python data-pipeline/run.py readiness` runs again
(`scripts/check_readiness.py` fails meanwhile).

Versions and history: a contract's version moves with its schema, by semver (a removed or renamed field, a narrowed
type or a new required field is major; a new optional field is minor; a description or example change is patch), and
every version has a row in the History section below, whose `kind` is the semver step from the contract's previous row
(the first row is `initial`). `docs/contracts/versions.lock.json` holds each schema's version and digest (line endings
normalised to LF); `python scripts/check_contract_versions.py` fails when a schema changed under the same version, when
a version went down, when the lock is not current with the catalog, or when a row has no History entry for its current
version. After a deliberate bump and its History row, run `python scripts/check_contract_versions.py --update` and
commit the lock with the schema and both sides in one pull request. CI also runs it with `--base <ref>` against the
previous push, which applies the mechanical floor of breaking changes described in that script.

The `documents` column says which committed files a row's schema governs (`scripts/check_documents.py` validates each
one): `-` for a contract exchanged only at run time or kept in the data root, or globs relative to the repository root
separated by `, ` (`!` excludes; `path#ComponentName` on the OpenAPI row). Globs under `data/` and `models/` apply twice,
at the repository root and in the provider tree `docs/contracts/fixtures/`. The `example` cell is validated too when it
is a file under `docs/contracts/examples/`.

## Contracts

| id | version | owner | schema file | example | documents | producer test | consumer test | missing-data behavior | provider | model io | swap test | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| source-manifest | 1.0.0 | data-pipeline/pipeline/stages/ingest.py | docs/contracts/schemas/source-manifest.schema.json | docs/contracts/examples/source-manifest.json | data/sources/*.json | tests/contracts/test_sources.py::test_committed_source_manifests_validate | tests/contracts/test_sources.py::test_ingest_plans_any_valid_manifest | missing: a file the manifest names is not in the data root; ingest downloads it and checks its size and hash, and when the host is unreachable or the hash differs it stops that dataset's cases with the reason; the bake goes on with the other cases and readiness lists the absent manifests (case-manifest partial) | fixture:docs/contracts/fixtures/data/sources/fx-grid.json | - | tests/contracts/test_sources.py::test_swap_fixture_and_committed_sources | real |
| split-manifest | 1.1.1 | data-pipeline/pipeline/stages/split.py | docs/contracts/schemas/split-manifest.schema.json | docs/contracts/examples/split-manifest.json | data/splits/*.json | tests/contracts/test_splits.py::test_committed_splits_validate_and_are_disjoint | tests/contracts/test_splits.py::test_selectors_expand_to_the_declared_counts | missing: a case without a split manifest is not baked; readiness lists the case's manifest as absent (case-manifest partial) and the other cases bake | fixture:docs/contracts/fixtures/data/splits/fx-grid.json | - | tests/contracts/test_splits.py::test_swap_fixture_and_committed_splits | real |
| field-record | 2.0.0 | data-pipeline/pipeline/stages/preprocess.py | docs/contracts/schemas/field-record.schema.json | docs/contracts/examples/field-record.json | - | tests/contracts/test_fields.py::test_preprocess_writes_valid_records | tests/contracts/test_fields.py::test_reader_accepts_any_valid_record | missing: a field the split selects is absent from the data root; preprocess derives it again from the raw file, and when the raw file is absent ingest's behavior applies. A record whose array fails its size, hash or finiteness check, or that departs from the schema (one of 1.0.0 has no `run`), is rejected with the reason and the field is derived again | fixture:docs/contracts/fixtures/fields/fx-grid/test-0000.json | - | tests/contracts/test_fields.py::test_swap_fixture_and_preprocessed_records | real |
| description-container | 1.2.0 | teselado/description.py (package teselado) | docs/contracts/schemas/description.schema.json | docs/contracts/examples/description-header.json | - | tests/contracts/test_description.py::test_engine_headers_validate | tests/contracts/test_description.py::test_vendored_schema_is_the_engine_schema | failed: a description that does not parse, or whose decode breaks its bound, makes its matrix cell failed with the reason and the count; it is never dropped silently | fixture:docs/contracts/fixtures/descriptions/fx-grid-lorenzo.tsd | - | tests/contracts/test_description.py::test_swap_fixture_and_engine_descriptions | real |
| tokenizer | 1.2.0 | data-pipeline/pipeline/stages/train.py | docs/contracts/schemas/checkpoint-manifest.schema.json | docs/contracts/examples/checkpoint-manifest.json | models/tokenizer/*/*.json | tests/contracts/test_checkpoints.py::test_trained_checkpoint_manifests_validate | tests/contracts/test_checkpoints.py::test_infer_loads_any_valid_checkpoint_or_the_baseline | training: the released manifests of the train stage (`models/tokenizer/<case_id>/<key>.json`) answer; for a case with no released manifest the baseline tokenizer answers (patch principal components fitted on the training split, no GPU), also for a manifest trained on another split, one that is not current, or whose weights are absent or fail their hash, and the case manifest's models says baseline; or the marker models/training/tokenizer exists, the released checkpoints answer while newer ones train. Current is judged by the engine's training fingerprint of the codec: the manifest's `engine.training_abi` equals the installed one, or, without the field, its engine version lies between the release that set the fingerprint and the installed one (an engine without fingerprints: equal versions). The Benchmark page labels the learned rows with the model that answered | baseline:data-pipeline/pipeline/model/baseline.py | in: one patch of P x P values (float32, P in 8, 16, 32), scaled by the case's training range to [-1, 1]; out: token indices per level (L levels of K codes) and the decoded patch (P x P float32, same scaling) | tests/contracts/test_checkpoints.py::test_adversarial_swap_baseline_and_trained | real |
| result-record | 4.1.0 | data-pipeline/pipeline/stages/evaluate.py | docs/contracts/schemas/result-record.schema.json | docs/contracts/examples/result-record.json | - | tests/contracts/test_results.py::test_evaluate_writes_valid_records | tests/contracts/test_results.py::test_matrix_aggregates_any_valid_records | partial: a (case, method, bound) with fewer records than the split's evaluate count becomes a failed matrix cell that states the count; the matrix is still written. The optional field `guard` (the tree the tessellation's tree guard kept) is null on a row without a guard and is not aggregated into the matrix | fixture:docs/contracts/examples/result-record.json | - | tests/contracts/test_results.py::test_swap_fixture_and_evaluated_records | real |
| method-matrix | 4.2.0 | data-pipeline/pipeline/stages/export.py | docs/contracts/schemas/method-matrix.schema.json | docs/contracts/fixtures/data/derived/matrix.json | data/derived/matrix.json | tests/contracts/test_documents.py::test_matrix_validates | frontend/src/lib/contract.test.ts | missing: the site build stops at copy-data (the index declares the matrix in files), readiness says missing. stale: the matrix engine_version older than VERSION; readiness says stale with both versions and the Benchmark page shows it | fixture:docs/contracts/fixtures/data/derived/matrix.json | - | frontend/src/lib/contract.test.ts, tests/contracts/test_documents.py::test_fixture_tree_validates | real |
| case-index | 3.0.0 | data-pipeline/pipeline/core/manifest.py | docs/contracts/schemas/case-index.schema.json | docs/contracts/fixtures/data/derived/manifests/index.json | data/derived/manifests/index.json | tests/contracts/test_documents.py::test_index_validates | frontend/src/lib/contract.test.ts | missing: the site build stops at copy-data (no site without an inventory), the API answers 503 missing, readiness says missing. stale: engine_version older than VERSION; readiness says stale with both versions and the views show it | fixture:docs/contracts/fixtures/data/derived/manifests/index.json | - | frontend/src/lib/contract.test.ts, tests/contracts/test_documents.py::test_fixture_tree_validates | real |
| case-manifest | 5.2.0 | data-pipeline/pipeline/core/manifest.py | docs/contracts/schemas/case-manifest.schema.json | docs/contracts/fixtures/data/derived/manifests/fx-grid.json | data/derived/manifests/*.json, !data/derived/manifests/index.json | tests/contracts/test_documents.py::test_manifests_validate | frontend/src/lib/contract.test.ts | partial: a manifest the index lists is absent; readiness lists its path, the case selector marks the case not available yet and the other cases work, the API answers 404 for it. stale: as case-index | fixture:docs/contracts/fixtures/data/derived/manifests/fx-grid.json | - | frontend/src/lib/contract.test.ts, tests/contracts/test_documents.py::test_fixture_tree_validates | real |
| case-bundle | 2.2.0 | data-pipeline/pipeline/stages/export.py | docs/contracts/schemas/case-bundle.schema.json | docs/contracts/fixtures/data/derived/fx-grid/e1e-3/bundle.json | data/derived/*/*/bundle.json | tests/contracts/test_documents.py::test_bundles_validate | frontend/src/lib/contract.test.ts | partial: a bundle or its binary file a present manifest names is absent; readiness lists its path, that case and bound show not available yet with the reason, the other bounds and cases work, the API answers 404 for it. stale: as case-index | fixture:docs/contracts/fixtures/data/derived/fx-grid/e1e-3/bundle.json | - | frontend/src/lib/contract.test.ts, tests/contracts/test_documents.py::test_fixture_tree_validates | real |
| recovery-fixture | 2.0.0 | data-pipeline/pipeline/stages/export.py | docs/contracts/schemas/recovery-fixture.schema.json | docs/contracts/fixtures/data/derived/fx-grid/e1e-3/recovery.json | data/derived/*/*/recovery.json | tests/contracts/test_documents.py::test_recovery_fixtures_validate_and_reproduce | frontend/src/engine/recovery.test.ts | partial: a recovery fixture a present manifest names is absent; readiness lists its path and the live lane of that case and bound shows the precomputed recovered field, labelled as replayed, never a silent fallback. stale: as case-index | fixture:docs/contracts/fixtures/data/derived/fx-grid/e1e-3/recovery.json | - | frontend/src/engine/recovery.test.ts, tests/contracts/test_documents.py::test_fixture_tree_validates | real |
| tolerance-sweep | 1.0.0 | data-pipeline/pipeline/tolerance.py | docs/contracts/schemas/tolerance-sweep.schema.json | docs/contracts/fixtures/data/derived/tolerance.json | data/derived/tolerance.json | tests/contracts/test_tolerance.py::test_the_fixture_case_sweep_is_valid_and_complete | frontend/src/lib/contract.test.ts | missing: `data/derived/tolerance.json` is absent; readiness says missing with the reason (the tolerance sweep has not been measured), the case index does not list it and the API answers 503. stale: the document's own engine_version differs from VERSION (a command of its own writes it, so the index says nothing about it); readiness says stale with both versions | fixture:docs/contracts/fixtures/data/derived/tolerance.json | - | frontend/src/lib/contract.test.ts, tests/contracts/test_tolerance.py::test_swap_fixture_and_baked_sweeps | real |
| readiness | 2.0.0 | data-pipeline/pipeline/core/readiness.py | docs/contracts/schemas/readiness.schema.json | docs/contracts/fixtures/data/derived/readiness.json | data/derived/readiness.json | tests/contracts/test_readiness.py::test_committed_readiness_is_current | frontend/src/readiness/readiness.test.ts | missing: the site build stops at copy-data; if the document cannot be loaded at run time the views keep working and each says readiness unknown; the API answers 503 missing | fixture:docs/contracts/fixtures/data/derived/readiness.json | - | frontend/src/readiness/readiness.test.ts | real |
| api | 2.1.0 | app/ | docs/contracts/api.openapi.json | docs/contracts/examples/api-unavailable.json | docs/contracts/examples/api-unavailable.json#UnavailableBody | tests/contracts/test_api.py::test_responses_match_the_openapi_document | frontend/src/lib/api.contract.test.ts | missing: a document the route serves is absent, the API answers 503 with state missing and the reason (never an empty body); an unknown case or artifact is 404. The static readiness says missing for this row while the API lane is dormant; /api/readiness says available | fixture:docs/contracts/fixtures/data/derived | - | tests/contracts/test_api.py::test_swap_fixture_tree_and_bake | real |

## Missing-data states

One vocabulary for every row (ADR-0080 decision 3). `data-pipeline/pipeline/core/readiness.py` computes each row's
state from this catalog and the repository; the frontend and the API show it. Rules, applied in this order, first
match wins:

| Row kind | Condition | state | provenance | reason en | reason es |
|---|---|---|---|---|---|
| any | the catalog `status` is `active` | `provider` | the provider kind | Served by its provider ({provider}); the real producer is not built yet. | Lo sirve su proveedor ({provider}); el productor real aún no está construido. |
| case-index, case-manifest, case-bundle, recovery-fixture, method-matrix, tolerance-sweep | `data/derived/manifests/index.json` is absent | `missing` | null | The pipeline has not baked this build. | El pipeline no ha generado esta versión. |
| case-manifest | a manifest the index lists is absent | `partial` | `real` | {n} of {total} manifests are absent. | Faltan {n} de {total} manifiestos. |
| case-bundle | a bundle or binary artifact a present manifest names is absent | `partial` | `real` | {n} of {total} bundle files are absent. | Faltan {n} de {total} archivos de paquete. |
| recovery-fixture | a recovery artifact a present manifest names is absent | `partial` | `real` | {n} of {total} recovery fixtures are absent. | Faltan {n} de {total} fixtures de recuperación. |
| method-matrix | `data/derived/matrix.json` is absent | `missing` | null | The method matrix has not been exported. | La matriz de métodos no se ha exportado. |
| tolerance-sweep | `data/derived/tolerance.json` is absent | `missing` | null | The tolerance sweep has not been measured. | El barrido de tolerancias no se ha medido. |
| case-index, case-manifest, case-bundle, recovery-fixture, method-matrix | the index `engine_version` differs from `VERSION` | `stale` | `real` | Baked by {engine_version}; the product is {version}. | Generado por {engine_version}; el producto es {version}. |
| tolerance-sweep | the sweep's own `engine_version` differs from `VERSION` | `stale` | `real` | Baked by {engine_version}; the product is {version}. | Generado por {engine_version}; el producto es {version}. |
| source-manifest | `data/sources/` holds no source manifest | `missing` | null | No source manifest is committed. | No hay un manifiesto de fuentes versionado. |
| split-manifest | a baked case has no split manifest in `data/splits/` | `partial` | `real` | {n} of {total} baked cases have no split manifest. | {n} de {total} casos generados no tienen manifiesto de partición. |
| tokenizer | `models/tokenizer/` holds no valid checkpoint manifest | `training` | `baseline` | No released tokenizer; the principal-components baseline answers. | No hay un tokenizador publicado; responde la línea base de componentes principales. |
| tokenizer | a manifest records that the baseline produced its learned descriptions (`models` of the manifest) | `training` | `baseline` | The bake's learned descriptions come from the baseline; bake again to use the released tokenizers. | Las descripciones aprendidas de la generación vienen de la línea base; genere de nuevo para usar los tokenizadores publicados. |
| tokenizer | the marker file `models/training/tokenizer` exists | `training` | `real` | The released tokenizers answer; newer ones are training. | Responden los tokenizadores publicados; hay otros más nuevos en entrenamiento. |
| api | always, in the static document | `missing` | null | The API lane is dormant; the site reads the committed documents. | La API está inactiva; el sitio lee los documentos versionados. |
| any | otherwise | `available` | `real` | null | null |

The `status` column holds `real` or `active` only, in lower case; any other value fails the readiness computation (and so
`scripts/check_readiness.py`), because a status the rules do not know would be published as real. `{provider}` is
the row's provider cell (`kind:path`); `{n}`, `{total}`, `{engine_version}` and `{version}` are filled from the
repository. `missing` is a list of strings, non-empty exactly when the state is `partial`: the absent paths relative to
`data/derived/` (manifests, bundles, binaries, recovery fixtures) or the case ids without a split manifest, sorted.
`/api/readiness` returns the committed document with the `api` row set to status `real`, state `available`, provenance
`real`, reason null. What each surface does:

| state | the frontend shows | the API answers |
|---|---|---|
| `available` | the result | 200 |
| `partial` | the result for what exists; each absent case, bound or file says not available yet | 200 for what exists, 404 for the absent paths |
| `stale` | the result and a note with the version that baked it | 200 |
| `provider` | the result and a note naming the provider kind | 200 |
| `training` | the result and a note naming the model that answered, and that newer ones are training (or that none is released) | 200 |
| `missing` | an explicit not available yet with the reason, never an empty chart | 503 with `{"detail": {"state": "missing", "reason": {...}}}` |

A `partial` bake builds: `frontend/scripts/copy-data.mjs` and `scripts/check_artifacts.py` accept an absent manifest or
artifact only when the readiness document lists it in the `missing` of a `partial` row (and the readiness is current,
`scripts/check_readiness.py`); any other absent file stops them.

## Providers

- `docs/contracts/fixtures/data/derived/`: a provider tree in the layout of `data/derived/` with one synthetic case,
  `fx-grid` (a 32 x 32 smooth field on a unit grid, marked `synthetic`), its manifest, one bound (`e1e-3`) with its
  bundle, binary file and recovery fixture, the matrix, the index and a readiness document that says `provider` for
  every row but `api`, which is dormant and so `missing`. The frontend builds on it with
  `CAOS_DATA_ROOT=docs/contracts/fixtures/data/derived` (a walking skeleton before any bake), the API serves it with
  `DATA_DIR=docs/contracts/fixtures/data/derived`, and the contract tests run against it and against `data/derived/`
  with the same assertions (the swap tests).
- `docs/contracts/fixtures/data/sources/fx-grid.json` and `docs/contracts/fixtures/data/splits/fx-grid.json`: the source
  and split manifests of the synthetic case; its single source file is generated, never downloaded.
- `docs/contracts/fixtures/fields/fx-grid/`: one preprocessed field record with its array.
- `docs/contracts/fixtures/descriptions/fx-grid-lorenzo.tsd`: one description container written by the engine's Lorenzo
  codec for the fixture field.
- `data-pipeline/pipeline/model/baseline.py`: the tokenizer slot's baseline, patch principal components fitted on the
  training split with uniform scalar quantization of the coefficients; it needs no trained checkpoint and no GPU.

The provider tree is written by `python data-pipeline/run.py fixtures`, deterministically; a provider is scaffolding,
labelled on every surface by the readiness document, never counted as done for the unit that owes the real producer.

## History

One row per version of every contract, newest last within a contract. `kind` is initial, major, minor or patch, per
the rules above. The template's rows record the versions the instantiated template shipped; the product's rows start on
2026-12-18.

| contract | version | date | change | kind |
|---|---|---|---|---|
| params-record | 1.0.0 | 2026-10-11 | the template example's ingestion record | initial |
| params-record | 2.0.0 | 2026-12-18 | removed: Tesela ingests public datasets through source-manifest and field-record | major |
| case-index | 2.0.0 | 2026-10-11 | the template example's index of cases (`example.index/v2`) | initial |
| case-index | 3.0.0 | 2026-12-18 | Tesela's index (`tesela.index/v1`): engine and package versions, domain kind and bound count per case, further files | major |
| case-manifest | 4.0.0 | 2026-10-11 | the template example's per-case manifest (`example.manifest/v4`) | initial |
| case-manifest | 5.0.0 | 2026-12-18 | Tesela's case manifest (`tesela.manifest/v1`): source and licence, domain, variable range, split counts, bounds, artifacts per bound | major |
| case-manifest | 5.1.0 | 2026-12-18 | split policies `contiguous` and `spatial` accepted; optional `publish` (`bundle` or `metrics` with a bilingual reason) added; `artifacts` may be empty exactly when `publish.mode` is `metrics` | minor |
| case-manifest | 5.2.0 | 2026-12-24 | split policy `interleaved` accepted | minor |
| trace | 1.0.0 | 2026-10-11 | the template example's per-case trace | initial |
| trace | 2.0.0 | 2026-12-18 | removed: Tesela's per-case artifacts are the case bundle and the recovery fixture | major |
| surrogate-model | 1.0.0 | 2026-10-11 | the template example's model slot | initial |
| surrogate-model | 2.0.0 | 2026-12-18 | removed: Tesela's model slot is the tokenizer | major |
| readiness | 1.0.0 | 2026-10-11 | what is real in a build, row by row, in one of six declared states | initial |
| readiness | 2.0.0 | 2026-12-18 | Tesela's readiness document (`tesela.readiness/v1`) over Tesela's rows | major |
| api | 1.0.0 | 2026-10-11 | the dormant read-only API, GET only, 503 with the declared state when a document is absent | initial |
| api | 2.0.0 | 2026-12-18 | the components are Tesela's schemas; the example components are removed | major |
| api | 2.1.0 | 2026-12-24 | the route `/api/tolerance` | minor |
| source-manifest | 1.0.0 | 2026-12-18 | one public dataset: host, licence, citation, files with sizes and hashes, variables | initial |
| split-manifest | 1.0.0 | 2026-12-18 | training, validation, test and evaluation selectors of a case | initial |
| split-manifest | 1.1.0 | 2026-12-24 | split policy `interleaved`: whole runs taken at fixed positions within each kind of run | minor |
| split-manifest | 1.1.1 | 2026-12-25 | `interleaved` keeps the runs of one flow, copies up to a scale, in one selection; the shape is the same | patch |
| field-record | 1.0.0 | 2026-12-18 | the header of one preprocessed field in the data root | initial |
| field-record | 2.0.0 | 2026-12-24 | required `run`: the independent run of the field (`<file position>-<run in the file>`), the unit the intervals and paired tests resample | major |
| description-container | 1.0.0 | 2026-12-18 | the engine's description container header (`teselado.description/v1`) | initial |
| description-container | 1.1.0 | 2026-12-18 | optional `crc32` per stream (CRC-32 of its bytes), written by every encoder and checked on read; 1.0.0 headers still read; the row's id was `description` until 2026-12-18 (the template's document guard reads that word in its own help text as a contract name) | minor |
| description-container | 1.2.0 | 2026-12-24 | the engine's description 1.2.0 (teselado 0.1.4): the stream coder `ans-classes`, the header parameter `residual_coding` where it is not `plain` and the optional header property `crc32`, written by every encoder and checked by every decoder | minor |
| tokenizer | 1.0.0 | 2026-12-18 | the record of one trained tokenizer for one case (`tesela.checkpoint/v1`) | initial |
| tokenizer | 1.1.0 | 2026-12-21 | one manifest per trained model (`models/tokenizer/<case_id>/<key>.json`); optional `key`; `training` gains `split_sha256` semantics (hash of the committed split file); `metrics` declares `val_rel_l2`, `codebook_usage`, `perplexity`; the stale-checkpoint rule | minor |
| tokenizer | 1.2.0 | 2026-12-24 | optional `engine.training_abi` (the engine's training fingerprint of the codec) and `training.restarts` (stuck fits discarded before the released one); a model is current by the fingerprint, no longer by the engine version | minor |
| result-record | 1.0.0 | 2026-12-18 | one measurement of one method on one held-out field at one bound | initial |
| result-record | 1.1.0 | 2026-12-22 | `model` (the released or fitted state behind the row), `units` (the units gate), `decoders_integral` (the largest integral error over tau per decoder) and `stream_bits` (bits per named stream); every row of the method ladder is a `method_id` | minor |
| result-record | 1.2.0 | 2026-12-22 | `prefixes` (per prefix level of the description: its bits, the largest error over eps and, where the row certifies a bound per value, the largest certified bound, the violated bounds and the median tightness) and `learned_stats` (codebook usage and perplexity of a vector-quantized row); both optional | minor |
| result-record | 1.3.0 | 2026-12-24 | optional `guard`: the tree the tessellation's tree guard kept, its patch and the payload bits of each candidate tree | minor |
| result-record | 2.0.0 | 2026-12-24 | required `run`, copied from the field record | major |
| result-record | 3.0.0 | 2026-12-24 | required `conservation`: null, or the mechanism of the certified recovery with the offset count, offset bits, distinct offsets and conserving share (null for the projection); a candidate of `guard` may name `priced_on` (`codes` or `differences`), which the engine writes under the adaptive residual coding | major |
| result-record | 4.0.0 | 2026-12-24 | required `rel_l2_weighted` and `spectrum_kept`; optional `residual_classes` of the classed residual coding | major |
| result-record | 4.1.0 | 2026-12-25 | optional `header_bytes`, the bytes of the stored description that are no stream payload | minor |
| method-matrix | 1.0.0 | 2026-12-18 | every method on every case at every bound, comparisons and declared criteria | initial |
| method-matrix | 1.1.0 | 2026-12-22 | status `not-measured`; per cell `model`, `units_violations` and `decoders` (cpu, cuda, browser); `model_bytes` filled from the released weights and the fitted states | minor |
| method-matrix | 1.2.0 | 2026-12-22 | per cell `decoders_integral`, `prefixes`, `learned_stats` and `interval_reason`; per comparison a nullable `wilcoxon_p` with its `reason`; the top-level `ablation` tables; criteria for the tessellation, the full codec, the other certified bases and every ladder row, the decoder platforms never met unless measured | minor |
| method-matrix | 2.0.0 | 2026-12-24 | required `n_runs` in every cell, comparison and ablation row; the intervals resample independent runs and the Wilcoxon test takes one pair per run | major |
| method-matrix | 3.0.0 | 2026-12-24 | every cell has `conservation`; the ablation groups gain `projection`, which alone carries the refine share | major |
| method-matrix | 4.0.0 | 2026-12-24 | every cell has `rel_l2_weighted` and `spectrum_kept`; optional `residual_classes` and `cuda_difference` per cell and `max_ratio` per comparison; the ablation groups gain `residual` | major |
| method-matrix | 4.1.0 | 2026-12-25 | optional `symbols_share` per cell: the share of the fields whose description keeps a learned symbol of the tessellation; four criteria (`certified-price-of-integrals`, `certified-offsets-below-projection`, `residual-coding-share`, `learned-symbols-rare`) and the comparisons with the Lorenzo predictor that they read | minor |
| method-matrix | 4.2.0 | 2026-12-25 | optional `header_bytes` per cell, the median over its fields; the criterion `learned-decoders-agree` is renamed to `learned-bound-cuda` | minor |
| case-bundle | 1.0.0 | 2026-12-18 | one held-out field at one bound for the web: arrays, tessellation, prefixes, method errors | initial |
| case-bundle | 1.1.0 | 2026-12-18 | the named arrays of a bundle: domain geometry per kind, prefix decodes, tessellation, pruning record, residual codes, radial spectra | minor |
| case-bundle | 2.0.0 | 2026-12-24 | arrays `prediction`, `residual.codes` (always) and `offsets` replace `v0`, `box`, `targets` and `expected_lambda` | major |
| case-bundle | 2.1.0 | 2026-12-24 | optional `classes` with the array `residual.class`: the residual classes of the main description | minor |
| case-bundle | 2.2.0 | 2026-12-25 | optional `tessellation.guard`: the tree guard's choice in the tessellation block, with the payload bits of each candidate | minor |
| recovery-fixture | 1.0.0 | 2026-12-18 | the inputs and reference output of the certified recovery the browser reproduces | initial |
| recovery-fixture | 2.0.0 | 2026-12-24 | required `mechanism`: the offsets (`step`, `offset_count`, prediction, codes, offsets) or the projection (the document of 1.0.0) | major |
| tolerance-sweep | 1.0.0 | 2026-12-24 | the tolerance sweep of the 2-D cases at e1e-3 (`tesela.tolerance/v1`) | initial |
