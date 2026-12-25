# Manuscripts

The technical report and the two manuscripts are LaTeX documents, one folder each:
`tesela-technical-report/`, `certified-conservative-recovery/` and `bound-targeted-tessellation/`. Every table, figure
and quoted number that reports a result is written by one script; no number is typed by hand.

## Rebuild

With the notebooks environment (`.venv-notebooks`: matplotlib, the pipeline's readers and the engine):

```bash
export CAOS_DATA_ROOT=<data root>      # result and field records, under tesela/
export CAOS_MODELS_ROOT=<models root>  # tesela/train-log.jsonl
python manuscripts/build_results.py --doc tesela-technical-report   # or a manuscript slug, or all
```

| Option | Default | Meaning |
|---|---|---|
| `--doc` | required | one of the three slugs, or `all` |
| `--matrix` | `data/derived/matrix.json` | the method matrix; the case manifests, bundles, split and source manifests are read beside it, the selection and checkpoint manifests from the same tree |
| `--out-root` | `manuscripts/` | where `<slug>/generated/` is written |

Exit code 0: every output was written. Exit code 3: at least one was skipped; each is named with the source it lacks,
and the file an earlier run wrote for it is removed. Exit code 1: the matrix cannot be read or departs from its
contract. The outputs of the two manuscripts are not in the script yet: asking for them exits 3 and says so.

## Outputs

Under `<slug>/generated/`:

- `tables/<id>.tex`: `tabular` blocks with booktabs rules, without a float or a caption; the document owns both and
  inputs the file. The document loads `booktabs`. A cell without an interval says "no interval"; a cell whose interval
  is over the fields of one run carries a dagger; a cell that is not applicable, not measured or failed says so.
- `figures/<id>.pdf`: vector figures; series are told apart by line style, marker and fill as well as colour; no title
  inside. The data-flow figure is TikZ in the document and is not generated.
- `numbers.tex`: one `\newcommand` per quoted number (names start with `tsl`, letters only, digits spelled), each
  preceded by a comment with its matrix path and form.

`fig-prefix-tightness` shows every leaf and prefix of the one field a case bundle holds, then the median over leaves of
every held-out field from the result records.

Result records are read only when they agree with the matrix (same count and median bits per value), so records of
another bake are never drawn beside it. The interval of the ratio in `tab-residual` is the pipeline's bootstrap over the
independent runs of the paired records, because the matrix stores the median ratio only.

**Generated files are never edited by hand.** A new bake runs the script again and commits the result.

## Code

`build_results.py` runs the outputs of a document; `results/sources.py` reads, `results/tables.py`, `results/figures.py`
and `results/numbers.py` hold the shared forms, and `results/report.py` lists the technical report's outputs. A new
document adds one module with its own `outputs(src)` and an entry in `DOCS`.

Tests: `pytest tests/manuscripts` (they need matplotlib and the engine).
