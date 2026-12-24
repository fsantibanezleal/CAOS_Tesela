- The method matrix's intervals and paired tests now treat the independent runs of a dataset (simulation, draw, time step,
  volume) as the unit of evidence, decided before the full bake: the bootstrap resamples runs with all their fields and the
  Wilcoxon test takes one pair per run. The point estimates are unchanged, and with one field per run so are the intervals
  and p values, bit for bit.
- field-record 2.0.0 and result-record 2.0.0 carry the required `run` id; method-matrix 2.0.0 states `n_runs` in every
  cell, comparison and ablation row. Cached field records of 1.0.0 are derived again from the raw files; result records of
  1.3.0 are refused, so a case is baked again.
- The Experiments, Benchmark and workbench pages and the SDD state the rule in English and Spanish; the comparisons table
  shows the runs behind the fields.
