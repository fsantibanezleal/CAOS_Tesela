# Determinism and the trace of a bake

A bake of Tesela is meant to be a function of its inputs: the source files named by their hashes, the split, the engine
version, the released model weights, the chosen parameter values and the seed. This page says what fixes that, what a
bake records so that a number can be traced back to the bytes it came from, and where two runs may legitimately differ.

## Where the randomness comes from

Random draws go through seeded generators. The pipeline's factory is `make_rng(seed)` in
`data-pipeline/pipeline/core/rng.py`, and the command line takes `--seed` (default 42) for the bake, the baseline
tokenizer and the choice of fields of the selection. The other fixed seeds are stated where they act:

| Where | Seed | What it decides |
|---|---|---|
| The bake and the selection (`--seed`) | 42 by default | the patches the baseline tokenizer is fitted on, the validation fields a candidate is measured on |
| The bootstrap of the method matrix | 0 | the 2000 resamples of the independent runs, with a fresh generator per call, so a value does not depend on the call order |
| Each learned model | the `seed` key of `data-pipeline/config/training.json` | the training and validation fields when the split exceeds the caps, and the fit; a stuck fit is redone with the next seed |

A selection document written with one seed is refused by a run that uses another.

## The description container

Every method writes one byte string per held-out field: a magic, the header length, a canonical JSON header and the
streams. The layout is the engine's ([container document](https://github.com/fsantibanezleal/CAOS_Teselado/blob/main/docs/container.md)),
and its schema is vendored as `docs/contracts/schemas/description.schema.json`, held identical to the installed package
by `tests/contracts/test_description.py`. Three properties matter here:

- The header is serialised with sorted keys and no spaces, and a header that is not byte-identical to that form is
  refused, so one content has one serialisation.
- Each stream carries its CRC-32 and the header carries its own (container 1.2.0), so a flipped bit is detected before a
  field is decoded. The check is against accidents and is not authentication.
- A trained codec records the hash of its state (`state_sha256`), so decoding with other weights is refused.

The evaluate stage encodes a field, serialises the description, parses it back and decodes from the parsed bytes, which
is the decode a reader would run. A description that does not parse fails the bake with the case, method, bound and
sample.

## The records of a bake

One result record (contract `result-record`, `data-pipeline/pipeline/stages/evaluate.py`) is written for each method,
bound and held-out field, as one line of `results/<case>/<method>/<bound>.jsonl` under the data root. It carries what a
reader needs to reproduce or to doubt a number:

- `case_id`, `sample_id`, `run` (the independent run the field comes from), `method_id`, `bound`, `eps`, `tau`;
- `payload_bits`, `n_values`, bits per value, bits per named stream, and `description_sha256`, the SHA-256 of the
  container;
- the errors measured from the original and the decoded field, per decoder platform where one was run, and how the residual was
  coded where a row codes it by regions;
- the model block of the row, `engine_version` and `seed`.

The description files themselves stay under `descriptions/<case>/<method>/<bound>/` in the data root. The export stage
turns the records into the committed documents, and `python data-pipeline/run.py export <case>` rebuilds them from the
records without encoding any field again; a records file written under an older contract is refused.

The committed documents hold no wall-clock time. The readiness document carries the product version and the hash of the
contract catalog in place of a date. The site's `dist/build.json` does record a build time, but it describes a build of
the web app and not a measurement.

## How a rerun is compared

Deterministic writers are used for every document: JSON with sorted keys, two-space indentation, LF endings and no
non-finite values, JSON lines for the records, and little-endian arrays for the binaries
(`data-pipeline/pipeline/io/formats.py`). The comparison is byte equality, held by tests on a synthetic case:

| Test | What it holds |
|---|---|
| `tests/test_pipeline_smoke.py` | two bakes in two roots write the same bytes of the bundle, with a control that changes one byte |
| `tests/pipeline/test_export_streams.py` | exporting again from the records gives byte-identical bundles and matrix |
| `tests/pipeline/test_export.py` | the matrix is the same across runs apart from the timings |
| `tests/pipeline/test_selection.py` | the same inputs give the same selection |
| `tests/pipeline/test_train_stage.py` | the same seed gives the same weights hash, and a reloaded model decodes identically |
| `tests/pipeline/test_models_archive.py` | two packs of the same weights give the same archive bytes |

The number of worker processes (`--workers`) does not change the records, except for the timings.

Three things are expected to differ. Encode and decode times are measurements of the machine. The CUDA decode of a
certified or learned row is recorded only when a device with enough free memory exists, and is null otherwise. The learned codecs
are not bit exact across platforms: the engine's byte pins for them are checked only on the platform that recorded them.

## The engine's golden hashes

The engine holds its own bytes still across releases, with tests that live in its repository,
[CAOS_Teselado](https://github.com/fsantibanezleal/CAOS_Teselado), and not in this one. The
[tests of the offsets](https://github.com/fsantibanezleal/CAOS_Teselado/blob/v0.01.006/tests/certify/test_offsets.py) keep the SHA-256 of the
streams and decoded arrays written by release 0.01.001 and require the current code to reproduce them with the same
parameters. A [folder of pinned descriptions](https://github.com/fsantibanezleal/CAOS_Teselado/tree/v0.01.006/tests/codecs/pinned)
holds files with their decoded arrays for every codec; the ones named `double-*` must decode to the same values on another
system, which the [test of the portable decode](https://github.com/fsantibanezleal/CAOS_Teselado/blob/v0.01.006/tests/learned/test_portable_decode.py)
runs. The [tests of the tessellation](https://github.com/fsantibanezleal/CAOS_Teselado/blob/v0.01.006/tests/learned/test_tessellation.py) pin
the bytes of the set-field codec on its recording platform.

## The trace

There is no trajectory trace in Tesela: the template's trace contract was removed in favour of the case bundle and the
recovery fixture (catalog history, `trace` 2.0.0). What a reader can follow instead is the chain from a number on the
site to its origin: the matrix cell, the result records of that case, method and bound, the description hashes in them,
and the dataset files pinned by size and SHA-256 in `data/sources/`. The statistics built on these records are described
in [measures and statistics](../methodologies/09_measures-and-statistics.md).

## Sources

`data-pipeline/pipeline/core/rng.py`, `data-pipeline/pipeline/io/formats.py`, `data-pipeline/pipeline/stages/evaluate.py`,
`data-pipeline/pipeline/stages/export.py`, `data-pipeline/pipeline/stages/train.py`, `data-pipeline/pipeline/stats.py`,
`tests/`, and the engine's [page on the container](https://github.com/fsantibanezleal/CAOS_Teselado/blob/v0.01.006/docs/container.md) with
the tests linked above.
