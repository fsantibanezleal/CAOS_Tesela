# 06. Model evaluation

Every statement Tesela makes about a method is computed from the result records of the held-out fields by the export
stage (`data-pipeline/pipeline/stages/export.py`) and written into the method matrix, `data/derived/matrix.json`, whose
schema is `docs/contracts/schemas/method-matrix.schema.json`. The Benchmark page reads that document. No page of this wiki
quotes a measured rate, error or ranking; the values live in the matrix.

## What is compared

The matrix has one cell per case, method and bound. A cell is `measured`, `failed`, `not-measured` or `not-applicable`,
and a cell that is not measured carries the reason. A method is not applicable when the case has a dimension or a domain it
cannot work on. The rows are declared in `data-pipeline/pipeline/methods.py`:

| Rows | What they do |
|---|---|
| Lossless reference | the raw floats compressed with zstandard |
| Lorenzo predictor; SZ3; ZFP; SPERR | error-bounded coders that predict or transform the values |
| Lorenzo coded by regions | the same predictor, its residual coded with a few entropy tables and a tree that says where each applies |
| Patch principal components; shape-gain vector quantization; Legendre polynomial patch fits | patch bases with an error-bounded residual |
| VQ-VAE, FSQ and residual FSQ tokenizers; autoencoder prediction; set-field tokenizer | learned models with an error-bounded residual or inside the quantizer |
| Certified conservative recovery, by offsets over Lorenzo, Lorenzo coded by regions, the set-field tokenizer and the tessellation, and by projection over Lorenzo, SZ3 and SPERR | keeps the pointwise bound and every region integral |
| Least-squares projection; tightened pointwise bound; running budget of the region error; exact restore | other ways of keeping region integrals |
| Bound-targeted tessellation | patches and symbol levels chosen from the coded bits, with certified prefixes |
| Ablations | one component of the tessellation or of the certified recovery removed or fixed |

The cases are the ten of the catalog of cases; the bounds are `e1e-2`, `e1e-3` and `e1e-4`, which are shares of the range of
the training fields. A method gets a pointwise bound $`\varepsilon`$ and, for region integrals over blocks, the tolerance
$`\tau = 0.01\,\varepsilon W`$, where $`W`$ is the measure of the block.

## The quantities in a cell

For every held-out field the record holds the bits per value of the description, the largest error over $`\varepsilon`$,
the relative L2 error with equal weights and with the quadrature weights, the share of the spectrum kept within one percent (on
domains with an index grid), the PSNR, the largest region-integral error over $`\tau`$ and the times. A cell aggregates them
as medians with an interval, and the errors over their limits as the largest value. Where the residual is coded by regions, the
cell also says in what share of the fields more than one table paid, and what the map costs. A cell of a method with prefixes also holds the measurement of every prefix, and the learned
vector-quantized row holds the use of its codebook and its perplexity.

A guarantee is checked twice. A method that guarantees the bound and leaves it fails the bake, naming case, method, bound and
field. The matrix criteria then read the same cells again, so that a claim never depends on an assumption about the code.

## Intervals and comparisons

The unit of evidence is the independent run (a simulation or trajectory, a draw, a time step of a reanalysis, a volume) and
not the field, because fields of one run resemble each other (`data-pipeline/pipeline/stats.py`). Each median comes with a
95 percent percentile interval of 2000 bootstrap resamples of the runs from a generator with seed 0
([Efron 1979](https://doi.org/10.1214/aos/1176344552)): as many runs as there are, drawn with replacement, every field of a
drawn run included. A cell with one field has no interval and says why. A cell whose fields are blocks of one volume
resamples those fields and says that the interval describes that volume only.

A paired comparison reports the median ratio of bits over the fields both methods coded, and a two-sided Wilcoxon
signed-rank test ([Wilcoxon 1945](https://doi.org/10.2307/3001968)) on one pair per run, the mean bits of the paired fields
of the run. With fewer than two paired runs there is no p value, and when every pair is equal p is 1. The matrix states the
number of runs behind every cell, comparison and ablation row, so that a reader can judge a small sample.

The comparisons are fixed in the code: the certified recovery against the least-squares projection, the tightened bound, the
running budget, the exact restore, the recovery by projection and Lorenzo (with and without offsets); Lorenzo coded by regions,
and the certified recovery over it, against Lorenzo; the tessellation
against the set-field tokenizer; the full codec against the tessellation, the certified recovery and SZ3; the recovery over
SZ3, over SPERR and over the set-field tokenizer against its base; the set-field variants against the chosen one; and each ablation
against its full method.

## The declared criteria

The matrix carries a list of criteria, each with a statement, the measured value as a sentence in two languages and whether
it is met. A criterion whose inputs are absent is not met and says what is missing, and a decoder platform that was not
measured is never counted as passing.

- **Certified recovery, bound and integrals.** The bound holds on every value on the CPU, CUDA and browser decoders, each
  platform a criterion of its own, and every region integral holds on every platform.
- **Rate limits.** The median rate is at most 1.05 times that of the Lorenzo predictor and at most 0.70 times that of the
  tightened bound. Both limits are held on every case and bound comparison, not on the median of the comparisons, and a failed
  or missing cell of either method counts as a comparison not made.
- **Price of the integrals.** On the six counted cases, the certified recovery codes at most 1.10 times the bits of the same offsets
  chosen for rate alone at `e1e-3` and `e1e-4`. The ratio at `e1e-2` and on the other four cases is stated with no limit: on the
  validation fields it exceeded 1.10 on three cases at `e1e-2` and on one Nyx block.
- **Offsets against the projection.** At every bound the recovery by offsets codes less than the recovery by projection over the same
  Lorenzo predictor, in the median, on at least nine of the ten cases.
- **Lorenzo coded by regions.** On every held-out field and bound it codes at most the bits of the Lorenzo predictor, and at every
  bound its median ratio to that predictor is at most 0.90 on at least three of the six counted cases.
- **Recovery over Lorenzo coded by regions.** With both guarantees held on every platform measured, its median ratio to the Lorenzo
  predictor is at most 1 on at least eight of the ten cases at every bound.
- **Learned decoders.** Every learned description decoded on CUDA stays within the bound there; a cell not decoded there leaves the
  criterion unmet.
- **Recovery over other bases** (by projection, over SZ3, over SPERR, over the set-field tokenizer, over the tessellation). The bound and
  the integrals hold on every platform measured, and for the full codec on every platform.
- **Tessellation rate.** The tessellation codes at most 0.90 of the bits of the set-field tokenizer with a paired Wilcoxon p
  below 0.01, on at least four of the six counted cases (`trl2d`, `darcy`, `swe`, `diffreact`, `cavity`, `airfrans`) at every
  bound. Other cases are listed as not counted.
- **Where the tessellation's gain comes from.** On at least four of the six counted cases at `e1e-3` and `e1e-4`, coding the residual by
  regions with no learned part gives at least half of what the tessellation saves over the Lorenzo predictor. At every bound, less
  than half of the tessellation's descriptions of those cases keep a learned symbol.
- **Prefix bounds.** No value of a prefix decode of the tessellation or of the full codec has an error above its certified
  bound.
- **Tightness.** The median over prefix levels of the certified bound over the measured error of the leaves is at most 1.25.
- **Each method of the ladder.** Lossless decoding is exact; the listed coders keep the pointwise bound; the four ways of
  keeping integrals keep them within tolerance; every prefix of the residual quantizer decodes; the codebook use of the
  vector-quantized tokenizer is reported.

The methods of the software design document, with their criteria and the tests that hold each one, are in
[the design document](../design/SDD.md).

## Ablations

Ablation rows remove one component: the free tree, the free symbol levels, the prefix-bound stream, the tree guard, the coding of the
residual by regions or the learned symbols of the tessellation, and one parameter of the recovery by projection (a fixed share, no anchor, a region-mean anchor, no grid
offsets), plus an offset chosen for the smallest region error and Lorenzo with offsets chosen for rate that holds no
integral. Most run at the bound `e1e-3` on six cases; the two offset ablations run on every case at all three bounds, because
the price of conservation changes with both. The full methods are their references. A last group puts the coding of the residual by regions beside the plain
one on three bases (Lorenzo, the set-field tokenizer and the tessellation), which separates its gain from that of the tree and the
symbols.

## Where the numbers go next

The export stage also writes, per bound, a bundle and a recovery fixture for the field whose Lorenzo rate is the median of
the case at its default bound, so that the application shows a typical field and not the best one. See chapter
[08](08_data-contracts.md) for the documents and [the measures and statistics
page](../methodologies/09_measures-and-statistics.md) for the definitions of every metric.
