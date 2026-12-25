# 04. The live lane

The live lane is the part of a baked description that the reader's browser computes again. It answers one question: what
does the field look like when the tolerance on the regional integrals is different from the one the artifacts were published
with, and do the pointwise bound and every region integral still hold? Everything else on the site is replayed from committed
files. The theory of the recovery is on [the certified recovery page](../methodologies/07_certified-conservative-recovery.md);
this page says what runs, on which inputs, and what holds it to the Python reference.

![What the browser reads, computes and shows when the reader changes the tolerance](../svg/live-recovery.svg)

## What a reader changes, and what is recomputed

The reader changes one thing: the tolerance on every region integral, as a share of $`\varepsilon`$ times the weight of a
region. The five shares are `TOLERANCE_SHARES` in `frontend/src/workbench/case-state.tsx`: 0.3, 0.1, 0.03, 0.01 and 0.003.
The share 0.01 (`PUBLISHED_SHARE`) is the one every bundle is published at. The share is set in the rail
(`ToleranceControl` in `frontend/src/workbench/Workbench.tsx`) or by `?tol=` in the address; any other text falls back to the
published share (`parseTolerance`). The tolerance at a share is the published `tau` multiplied by the share over 0.01. The
pointwise bound does not move.

`computeLive` in `case-state.tsx` then does the following.

1. It groups the values by region and finds the heaviest region, $`W_{max}`$, and the largest number of values of a region.
2. `tauPrime` lowers the tolerance by what the decoder tolerance $`\delta`$ and the float arithmetic of the sums can move an
   integral: $`\tau' = \tau - (\delta + (2^{-24} + (n_{max} + 8)\,2^{-52})\,m)\,W_{max}`$, with
   $`m = \max(\lvert v_{min} \rvert, \lvert v_{max} \rvert) + \varepsilon`$. The browser does not know the type of the source, so
   it uses the engine's slack for a float32 source, the larger one; a smaller $`\tau'`$ only asks for more offsets.
3. At the published share it takes the encoder's own offsets and codes. At another share it computes the number of offsets
   `offsetCount`, $`K = \lfloor \varepsilon_q W_{max} / \tau' \rfloor + 1`$, takes in every region the conserving offset
   nearest in value to the encoder's own, the lower one on a tie (`nearestConserving`), and computes the codes of every value
   again with its region's offset (`quantizeOffsets`).
4. `decodeOffsets` gives the field, $`v = p + (s q + o)`$ in float64 and in that order, where $`p`$ is the prediction, $`q`$ the
   integer code, $`s`$ the quantizer step and $`o`$ the offset of the value's region. The offsets are
   $`(j - \lfloor K/2 \rfloor)\,s/K`$ for $`j = 0, \dots, K-1`$, so one of them is zero.
5. `checkRecovery` in `frontend/src/engine/recovery.ts` measures the largest error over $`\varepsilon`$ and the largest region
   integral error over $`\tau`$, against the source field.

The choice at another share is not the cheapest one that the encoder would make, so no bit figure belongs to it, and the
page says so. The bits per value shown beside it are those of the published description.

## What comes from the committed files

The browser does not read the description container. It reads arrays that the export stage wrote.

| File | What the live lane takes from it |
|---|---|
| `bundle.json` | the bound (`eps`, `eps_q`, `delta`, `tau`), the minimum and maximum of the variable and its unit |
| `recovery.json` | `mechanism`, `step` and `offset_count` |
| `bundle.bin`, the arrays named by the documents | `truth`, `prediction`, `residual.codes`, `offsets`, `weights`, `labels`, `expected_v` and, for a replay, `recovered` |

The export stage writes them for one held-out field per bound of a case that publishes fields, the field whose Lorenzo rate is
the median at the default bound. The description shown is the full codec's where it can be built, else the certified recovery
with classed residual coding, else the certified recovery (`data-pipeline/pipeline/stages/export.py`). The shape of
`recovery.json` is the contract `recovery-fixture`, version 2.0.0
(`docs/contracts/schemas/recovery-fixture.schema.json`). An integer array that stores a real quantity, such as a weight mask,
is decoded as origin plus scale times the stored value.

## Two ports, only one of them live

`frontend/src/engine/` holds two recoveries ported from the engine `teselado`.

- **The conserving offsets** (`offsets.ts`) run in the views. They need a quantizer grid that the codec exposes and one
  integral per region.
- **The box-constrained projection** (`recovery.ts`, `projectK1`) is the recovery for bases without a grid: it finds one
  multiplier per region and returns $`v = v^0 + \mathrm{clip}(\lambda, -b, b)`$, so that the pointwise error stays within the
  box. No view calls it. It exists so that the browser decoder platform can be measured on projection fields, and its tests
  keep it equal to the engine. The same file holds `groupByRegion` and `checkRecovery`, which the views do use.

A bundle whose fixture is not of the `offset` mechanism, or that lacks one of the arrays `prediction`, `residual.codes`,
`offsets` and `expected_v`, is shown as a replay of its committed field.

## What the view shows while it computes, and when a result is refused

The recovery runs synchronously when the bundle or the share changes (`useLive`), so there is no progress state of its own.
While the artifacts load, a view says "Loading the case artifacts". The time the computation took is kept in the `data-ms`
attribute of the engine note.

| Situation | What the reader sees |
|---|---|
| the published share | the engine note says whether the browser's values equal `expected_v` with no difference, or did NOT reproduce them |
| another share | a note that the choice of offsets is the browser's and has no bit figure |
| a region that no offset conserves | "No offset conserves this region", a failure of the recovery and not a normal case |
| the fixture is absent, or is not an offset fixture | the committed field, labelled as replayed, with the tolerance chips disabled and the missing arrays named |
| the binary file has the wrong size or SHA-256 | the load fails and names the file |
| an offset index outside 0 to K-1, or a region without one | `decodeOffsets` throws and no field is produced |

The readout of live values shows the error over $`\varepsilon`$ and the integral error over $`\tau`$ with 1 as the limit, and
the number of offsets K. The offsets view (`frontend/src/workbench/OffsetView.tsx`) draws, for one region, the integral error
of every offset with the band of the tolerance, the offsets that conserve the region and the one taken, and the error of each
of its values over $`\varepsilon`$. The five-step story uses the same state (`frontend/src/pages/Story.tsx`).

## What never runs in the browser

No encoding, no learned decoder and no tessellation search run in the browser. The prediction of a learned base arrives as
an array in the bundle, computed at bake time, and the browser only adds the quantized residual and the offset to it. The
errors of the other methods, the prefix decodes, the tessellation and the rate of every method are replayed. Which artifact
may be labelled live by its measured cost is [the lane gate](03_the-gate.md); the view labels itself from whether it
recomputed the recovery (`live` or `replay`), and does not read the gate's verdict.

## What holds each port to the Python reference

The reference values are the arrays that the export stage writes from the engine's own recovery inputs, among them
`expected_v`. The accepted difference is the fixture's `tolerance`: 0 for the offsets, which use the same float64 operations
in the same order, and the decoder tolerance $`\delta`$ for the projection.

| Test | Fixture | What it holds |
|---|---|---|
| `frontend/src/engine/offsets.test.ts` | the provider tree, `docs/contracts/fixtures/data/derived/fx-grid/e1e-3/` | the decode equals `expected_v` with a difference of exactly 0; every chosen offset keeps its region within `tau`; a wrong index is refused; `tauPrime`, the rounding of a half to even and the nearest choice |
| `frontend/src/workbench/live.test.ts` | the provider tree and a synthetic bundle (`synthetic.ts`) | at 0.01 the values equal `expected_v` and the note says so; at each of the five shares the bound and every integral hold; the offset taken is the nearest conserving one; without a fixture the field is a labelled replay |
| `frontend/src/engine/recovery.test.ts` | the projection fixtures, `docs/contracts/fixtures/projection/`: a grid, a latitude-longitude grid and scattered points, each at two bounds | the projection reproduces `expected_v` and the multipliers within the tolerance, keeps the bound and the integrals where the base alone does not, agrees with a brute-force search on built cases |
| `tests/contracts/test_projection_fixtures.py` | the same folder | the engine reproduces each fixture, `run.py fixtures` writes the committed bytes again, and `browser-decoder.mjs` decodes all of them |

The tests read the files that the pipeline wrote (`frontend/src/lib/bundle.disk.ts`), not copies of their values.

## The browser as a measured platform

The claim that the bound and the integrals hold in a browser is measured over the held-out fields, not inferred from the
fixtures. `python data-pipeline/run.py platforms <case>` (`run_platforms` in `data-pipeline/pipeline/pipeline.py`) takes the
rows `certified`, `certified-classes`, `certified-projection`, `certified-sz3`, `certified-sperr`, `certified-set-field` and
`tesela` that the case lists and writes, for every description, an input in the layout of the recovery fixture, with the
source field as one more array, under the temporary root (`CAOS_TEMP_ROOT` or `--temp-root`). `frontend/scripts/browser-decoder.mjs`
loads `decodeOffsets`, `projectK1` and `checkRecovery` from the web's own modules through node's type stripping, and prints
for each field the largest error over $`\varepsilon`$, the largest integral error over $`\tau`$ and the difference from the
engine's values. A projection with more than one functional per region is listed as excluded, because the web ships the
projection for one, and refuses more. A field the runner cannot decode, whose binary file does not match its SHA-256, that
decodes to a value that is not finite, or whose difference is above the tolerance (0 for offsets, at least
$`10^{-12}`$ for the projection), is a failure named in the output, and its record keeps no browser value. The others are
written into `decoders.browser` and `decoders_integral.browser` of the result records.

## Sources

`frontend/src/engine/offsets.ts`, `recovery.ts` and their tests; `frontend/src/workbench/case-state.tsx`,
`Workbench.tsx`, `OffsetView.tsx`, `live.test.ts`; `frontend/src/api/artifacts.ts`; `frontend/src/lib/bundle.disk.ts`;
`frontend/scripts/browser-decoder.mjs`; `data-pipeline/pipeline/pipeline.py`, `stages/export.py`;
`docs/contracts/schemas/recovery-fixture.schema.json`; and the engine's
[certified recovery theory](https://github.com/fsantibanezleal/CAOS_Teselado/blob/main/docs/certified_recovery_theory.md).
