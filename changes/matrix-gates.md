- The evaluate stage measures every prefix of the tessellation rows against its certified bound and the codebook usage and perplexity of the vector-quantized row; result-record 1.2.0 (additive: `prefixes`, `learned_stats`).
- The method matrix computes every declared criterion from its cells and comparisons (the certified recovery on three decoder platforms, the integrals, the rate against the Lorenzo base and the tightened bound, the recovery over SZ3 and the set-field tokenizer, the tessellation rate, prefix bounds and bound tightness, the full codec, and one criterion per ladder row), a paired Wilcoxon test that is null with a stated reason for fewer than two pairs, and an `ablation` section per counted case; method-matrix 1.2.0 (additive).
- The case bundles carry the prefix decodes, the tessellation and its pruning record, the residual codes, the radial spectra and the error of every measured row; a bundle over 25 MB or a derived tree over 120 MB fails `check_artifacts.py`. case-bundle stays 1.1.0 (the geometry fits the budget).
- `run.py platforms <case>|all` decodes the recovery inputs of the certified rows with the web's own projection (`frontend/scripts/browser-decoder.mjs`, node) and writes the browser decoder's errors into the result records; a field that cannot be decoded is a named failure.
- `tests/methods/` holds the method gates: each reads the committed matrix and fails naming the rows it lacks, and runs a live engine check on a fixture field (the certified gate perturbs the decoder within delta; the tessellation gate compares the pruned tree with every fixed tree).
- `scripts/check_unit_constants.py` and its baseline: every float literal of the pipeline has a justification naming its quantity; a CI step runs it.
- A criterion now counts every cell that the registry of cases declares and the matrix lacks as not measured, so a criterion on every case
  and bound is not met while a case, a bound or a row is absent, and its sentence names the absent cases. A prefix level whose violations
  were not counted is no longer read as zero. The criterion `learned-decoders-agree` is now `learned-bound-cuda`.
- The rate counts the streams of a description, and the texts now say that the header is left out and what it holds. Result records state
  `header_bytes` (result-record 4.1.0; a record without it gets it from its stored description on load), matrix cells its median
  (method-matrix 4.2.0), the Benchmark table gives it beside the rate and the technical report's generator writes a table of it.
- The rate figure of the Benchmark page compares like with like: each view is one case, and the view over all cases draws for each
  method the ratio of its rate to the Lorenzo rate on the same cases, with the number of cases it rests on. A method with no case in
  common with the reference is named and not drawn.
- An error over its bound, or an integral error over its tolerance, is printed with enough digits that a value above 1 never reads as 1,
  in the Benchmark tables and in the tables and numbers of the manuscripts.
- The case index follows the method matrix: an export drops the entries of the cases the matrix does not hold and removes their
  manifest and folder, and `check_artifacts.py` fails when the two list different cases or when a manifest or a folder belongs to
  no indexed case.
- The method gates require a criterion to be met only where it is a guarantee (the bound, the integrals, lossless recovery, prefixes,
  never longer than the predictor). The other criteria are declared as reported: the matrix must state them, and no page or document
  may claim one that is missed. A test fails for a criterion in neither list.
- The Spanish sentences of the criteria count the cells that are missing in Spanish, and the case pages print a value over its limit
  with enough digits to be read as over it.
- Every constant of the projection fixtures names its quantity in the unit baseline.
