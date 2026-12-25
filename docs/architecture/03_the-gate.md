# The lane gate

A lane is where the numbers on a page are computed. Tesela's artifacts are produced offline and committed; a few of
them are also light enough to be recomputed while a reader looks. The gate is the rule that decides, by measurement and
per artifact, which label an artifact may carry. It lives in `data-pipeline/pipeline/core/gate.py` and it is written
into the case manifests, so a heavy artifact cannot be presented as live by editing a page.

## What the gate classifies

The export stage writes three files for each bound of a case that publishes fields, and classifies each one:

| Artifact | Contract | Lane | Why |
|---|---|---|---|
| `bundle.json` | `case-bundle` | precompute | the encoders that produced it run offline |
| `bundle.bin` | binary of the bundle | precompute | the same |
| `recovery.json` | `recovery-fixture` | live or precompute | by the measured budgets below |

A bundle holds what only an encoder can make: the description of the field, the decoded prefixes, the tessellation, the
errors of every method. Nothing in it is re-run in a browser. The recovery fixture holds the inputs of the recovery of a
decoded description together with the Python reference output, which is why it is the one candidate for the live lane.

## The two budgets

A recovery fixture is classed live only when both hold, otherwise precompute with the reason recorded:

- the run time of the Python computation that stands for what the browser does is within 1500 ms (`RUN_MS_GATE`);
- its binary is at most 8 MiB (`BINARY_BYTES_GATE`).

The run time is the median of five calls after one warm-up call (`measure_ms`). The function that is timed
(`recovery_run` in `data-pipeline/pipeline/stages/export.py`) depends on the mechanism of the description: for the
offsets mechanism it decodes the field and computes the error of every region over all of its offsets; for the
projection mechanism it runs the closed-form projection over the regions.

The verdict is stored in the manifest's `gate` block with the budgets, the binary size and the reasons; the measured
milliseconds are used for the decision and are not stored, because a committed manifest is a pure function of its inputs
and a timing is not. The engine is described in the block as pure Python with NumPy wheels, a statement about what the
recovery needs, not about the learned models, which are never run by the recovery.

`scripts/check_artifacts.py` fails when a manifest's `lane` disagrees with the lane its own `gate` block states, and
when the byte sizes of the artifacts differ from those the manifest records. That check runs in CI without installing
the pipeline, so it holds on every push to `main` and `develop`.

## What the browser computes

In the web app the computation that is live is the recovery by the conserving offsets: for the tolerance of the rail, the
number of offsets, a conserving offset per region, the codes, the decoded field and the two checks. The encoders, the learned
decoders, the tessellation search and the errors of the other methods stay baked, and the port of the projection is used only
to measure the browser platform below. The function the gate times (`recovery_run`) is the Python counterpart of the decode
and of the region errors over all offsets; it does not include the choice of an offset at another tolerance.

## What this gate does not say

Passing the gate means the computation is small enough to run interactively under these budgets on the machine that
measured it. It does not say how fast a particular reader's browser is, and it does not say that the web page recomputes
anything: that is a property of the web app, described in [the live lane](04_live-lane.md). It also says nothing about
the encoders. Every rate-distortion number, every tessellation and every learned symbol is produced by a bake on a
workstation, as the design document states in its lanes section.

## The decoder platforms are measured separately

The bound and the region integrals are claimed only for the decoder platforms that were measured. There are three: the
CPU reference, the CUDA decoder and the browser. The evaluate stage records the CPU values for every row and decodes the
certified and the learned rows again with the torch backend on CUDA when a device with enough free memory exists; otherwise, or with
`--no-cuda`, the CUDA value stays null, which the matrix reads as not measured, never as met. The same pass runs later over the stored
descriptions with `python data-pipeline/run.py platforms <case> --decoder cuda`. The browser values come from
`python data-pipeline/run.py platforms <case>`, which writes the recovery inputs of the certified rows into the
temporary root (`CAOS_TEMP_ROOT` or `--temp-root`), runs them through `frontend/scripts/browser-decoder.mjs` with node,
and writes the worst errors into `decoders.browser` and `decoders_integral.browser` of the result records. The runner
loads the recovery code of the web itself, so what is measured is what ships and no second port exists in the script.
A field it cannot decode, or whose decode leaves the tolerance of the engine's reference, is listed as a failure and
keeps null. The command then re-exports the case from its records.

## The measured web gate is a different thing

The web has its own gate, `npm run gate`, which measures the built site in a browser: the App stays within the
viewport, the drawing occupies its share of it, every declared route and case is reachable, and the Focus mode exists.
It is described in [deploy](07_deploy.md). The two share only the habit of deciding by a measurement rather than by a
claim.

## Where the decision is written

| Element | Place |
|---|---|
| Budgets and classification | `data-pipeline/pipeline/core/gate.py` |
| The timed computation | `data-pipeline/pipeline/stages/export.py` |
| Agreement of lane and gate | `scripts/check_artifacts.py` |
| Declared lanes of the product | [design document](../design/SDD.md), section "Lanes" |
| Measured resources of the bake | [measured resources](../design/measured-resources.md) |

## Sources

`data-pipeline/pipeline/core/gate.py`, `data-pipeline/pipeline/stages/export.py`,
`data-pipeline/pipeline/stages/evaluate.py`, `data-pipeline/pipeline/pipeline.py`,
`frontend/scripts/browser-decoder.mjs`, `frontend/scripts/gate.mjs`, `scripts/check_artifacts.py`,
`docs/design/SDD.md`.
