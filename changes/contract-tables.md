- The results script writes one table per data contract of the catalogue for the technical report, from the schema files: every field with
  its type, its unit, whether it is required and what it means. `python manuscripts/results/contracts.py` writes these alone. A number
  without a declared unit, or a schema rule the writer does not know, stops it.
