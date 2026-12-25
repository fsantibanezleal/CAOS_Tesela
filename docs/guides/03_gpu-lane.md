# Training the learned models (the GPU lane)

The learned rows of the method ladder (the VQ-VAE and finite scalar quantization tokenizers, the residual tokenizer, the
autoencoder predictor, the set-field tokenizer and the tessellation) need trained weights. This guide covers how they are
trained on a workstation, what is committed and what is not, and how to use a GPU that other jobs share. The methods are
described in [learned tokenizers](../methodologies/05_learned-tokenizers.md) and the training itself in the engine's
[training document](https://github.com/fsantibanezleal/CAOS_Teselado/blob/main/docs/training.md). The bound does not
depend on the weights: a codec with any weights keeps the pointwise bound, and the weights only change the rate.

## Before training

1. The pipeline environment with the pinned requirements of `data-pipeline/requirements.txt`. The CUDA build of torch
   comes from the PyTorch index for CUDA 13.2: `pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cu132`.
2. `CAOS_DATA_ROOT` for the raw files of the case (run `ingest` first, see the [pipeline guide](01_precompute-pipeline.md))
   and `CAOS_MODELS_ROOT` for the weights.
3. A committed split of the case in `data/splits/`. A released model records the hash of that file.

## What is trained

A model key is one unit of training: one weights file and one checkpoint manifest. Two-dimensional grid and
latitude-longitude cases train `vqvae`, `fsq`, `rfsq`, `ae-predictor`, `set-field-p8`, `set-field-p16`, `set-field-p32` and
`tessellation`. The mesh case trains `set-field-l64`, `set-field-l256`, `set-field-l1024` and `tessellation`. The volume
cases train none: the learned codecs are two-dimensional, a non-goal of the design. The table is
`data-pipeline/pipeline/model/learned.py`.

The settings per key (steps, batch, learning rate, warm-up, evaluation interval, precision, seed and the calibration
block) are in `data-pipeline/config/training.json`. A file named by `--training` or by `TESELA_TRAINING` overlays keys for
one run. A fit reads at most 1,000 training fields of a grid case, 128 of the mesh case (memory), and 64 validation fields.

## Calibrate, then train

```bash
python data-pipeline/run.py calibrate trl2d --device cuda --cap-minutes 20     # measure the step budgets
python data-pipeline/run.py train trl2d --device cuda                          # the models of one case
python data-pipeline/run.py train all --device cuda --keys tessellation        # one key, every case that has it
```

Calibration times a short fit to get seconds per step, sets a cap from the time limit, trains to that cap and takes as
the step budget the first evaluation within 2% of the best validation error (rounded up, at least 2,000 steps, at most
the cap). It writes the result into the settings file. The calibration case keeps its calibration model; the other cases
train at the calibrated steps. A key with no calibrated steps is refused with the command that measures it.

`--device cuda` never falls back to the CPU: without CUDA the fit raises. `--device cpu` exists for tests and small runs.

## Sharing the GPU, plateau and failures

Before a CUDA model starts, the stage waits until at least 3 GiB of GPU memory are free, checking every 30 seconds for up
to 30 minutes; then the model is logged `gpu-busy` and not trained. A job therefore does not take a card another process
is using. Running out of memory is logged `oom`, any other error `failed`, and the job goes on with the next key.

A fit whose best validation error never improves on its first evaluation (or on the error of the patch means alone, where
the record holds it) by at least 5% is stuck: the network never left its initial output. It is fitted again with the next
seed on the same fields, at most twice more, and if none succeeds the model is logged `stuck` and nothing is written.

A finished model (manifest valid, same split, same engine training fingerprint, same settings, weights matching size and
hash) is skipped, so a stopped job can be run again. `--force` retrains. Every model asked for adds one line to
`tesela/train-log.jsonl` in the models root with its outcome.

## What is committed

| Item | Place | In git |
|---|---|---|
| Weights `<case>-<key>.pt` | `tesela/<case>/<key>/` under the models root | no |
| Checkpoint manifest | `models/tokenizer/<case>/<key>.json` | yes |
| Training log | `tesela/train-log.jsonl` under the models root | no |

The manifest (contract `tokenizer`, schema `docs/contracts/schemas/checkpoint-manifest.schema.json`) records the
architecture, the training settings with the split hash and the restarts, the validation metrics, the weights file with
its size and SHA-256, and the engine version with its training fingerprint.

## The training fingerprint

A released model stays current while the engine trains its codec the same way, not while the version number stays the
same. The engine states a fingerprint per codec (`teselado.training_abi`); the pipeline compares the manifest's
`training_abi` with the installed one, or the recorded version when the field is absent. A model trained on another
split, or whose weights are absent or fail their hash, is not used: the baseline tokenizer (patch principal components
fitted on the training split, no GPU) answers, and the case manifest and the Benchmark page say so.

## Using and moving the weights

A bake reads the manifests of `models/tokenizer/` (or `--manifests-dir`) and the weights from the models root.
`python data-pipeline/run.py pack-models --output <path.zip>` writes one archive of the weights the manifests name, with
the dataset licences; `python data-pipeline/run.py fetch-models --from <URL or path>` installs them after checking each
size and hash. Weights trained on a dataset carry that dataset's licence.

## Sources

`data-pipeline/pipeline/stages/train.py`, `data-pipeline/pipeline/stages/infer.py`,
`data-pipeline/pipeline/model/learned.py`, `data-pipeline/config/training.json`, `data-pipeline/pipeline/pipeline.py`,
`data-pipeline/requirements.txt`, `data/README.md`, and the engine's
[training notes](https://github.com/fsantibanezleal/CAOS_Teselado/blob/main/docs/training.md).
