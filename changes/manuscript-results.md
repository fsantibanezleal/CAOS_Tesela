- `manuscripts/build_results.py` writes the tables, figures and quoted numbers of the technical report from the method
  matrix, the documents beside it and the result records, and names every output it cannot write with the source it
  lacks. `manuscripts/README.md` says how to rebuild them.
- The same script writes every table, figure and quoted number of the two manuscripts, on certified recovery and on the
  bound-targeted tessellation. `manuscripts/causal_contexts.py` compares the tessellation's class tree with causal
  contexts on the held-out fields, and `manuscripts/data/` holds two measurement files of the engine `teselado` with
  their source and checksums.
- Long tables of the technical report are written as `longtable`, its rate and accuracy tables are one file per bound
  and measure, its rate figures draw one panel per method family, and the generator no longer writes `tab-contracts`.
