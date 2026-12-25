- `scripts/local/workflow.json` lists the split and the source manifest of every case in `stage_inputs`, so a stage built
  by `scripts/local/02_generate-data.ps1` or its `.sh` twin is judged current; `tests/test_stage_inputs.py` fails for a case that is not listed.
- The adversarial tests plant their defects in the product's own catalog rows, schemas, pins and story routes, and plant the
  template marker themselves.
- The guard on tests that need the template's tree reads the syntax tree: only an `unlink` of `.template-source` counts.
