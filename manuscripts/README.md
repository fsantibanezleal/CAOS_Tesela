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

The tolerance document and the recovery fixtures are read beside the matrix; the CSV files of `manuscripts/data/`
([data/README.md](data/README.md)) come with the repository. All three documents:

```bash
python manuscripts/causal_contexts.py     # first: writes contexts.json, which tab-contexts reads
python manuscripts/build_results.py --doc all
```

Exit code 0: every output was written. Exit code 3: at least one was skipped; each is named with the source it lacks,
and the file an earlier run wrote for it is removed. Exit code 1: the matrix cannot be read or departs from its
contract.

## Causal contexts

`causal_contexts.py` measures the alternative that needs no class map: the table of each value of the Lorenzo predictor's
residual chosen by quantile bins of the magnitudes of its decoded neighbours (one, 4, 8 or 16 bins, the cheapest taken),
with every bin's table and the thresholds counted, set beside the engine's one table and its class tree. It runs on the
held-out field records of the counted cases at every bound, with the engine's coder.

| Option | Default | Meaning |
|---|---|---|
| `--matrix` | `data/derived/matrix.json` | the method matrix, for the cases and bounds |
| `--out-root` | `manuscripts/` | writes `bound-targeted-tessellation/generated/contexts.json` |
| `--cases` | the counted cases of the matrix | the cases to measure |

It needs `CAOS_DATA_ROOT` (field records, training statistics and, for a mesh case, the raw file that holds its points).
Exit code 0: every case measured; 3: at least one skipped, named with what it lacks; 1: the inputs disagree.

## Outputs

Under `<slug>/generated/`:

- `tables/<id>.tex`: booktabs `tabular` or `longtable`, without a float or a caption; the document owns both and inputs
  the file. The document loads `booktabs` and `longtable`. A `longtable` file takes the caption and label through
  `\tslcaption`, which the document defines before the `\input`, for example
  `\newcommand{\tslcaption}{\caption{...}\label{tab:...}}` (and `\renewcommand` for the next one). A file holds one
  `longtable` a panel of four cases; the head of each repeats on every page and only the first steps the table counter. A cell without an interval says "no interval"; a cell whose interval
  is over the fields of one run carries a dagger; a cell that is not applicable, not measured or failed says so.
- `tables/tab-contract-<id>.tex` (technical report): one table per data contract of the catalogue, written from the schema files with
  its own caption and its label `tab:contract-<id>`; the report inputs it as it is. `python manuscripts/results/contracts.py`
  writes these alone, with no matrix.
- `figures/<id>.pdf`: vector figures; series are told apart by line style, marker and fill as well as colour; no title
  inside. The data-flow figure is TikZ in the document and is not generated.
- `numbers.tex`: one `\newcommand` per quoted number (names start with `tsl`, letters only, digits spelled), each
  preceded by a comment with its matrix path and form.

| Document | Tables | Long tables (`\tslcaption`) | Figures |
|---|---|---|---|
| `tesela-technical-report` | tab-cases, tab-ladder, tab-selection, tab-rate-`<bound>`, tab-bound, tab-integrals, tab-integrals-lsq, tab-accuracy-`<weighted, spectrum, relative, psnr>`-`<bound>`, tab-criteria, tab-platforms, tab-timing-`<encode, decode>`-e1e-3, tab-learned, tab-residual, tab-precision, tab-budget-settings, tab-contract-`<contract>` | tab-rate, tab-bound, tab-integrals, tab-accuracy, tab-timing | fig-fields, fig-rd-`<case>`, fig-pareto, fig-spectrum, fig-cert-overhead, fig-lsq-excess, fig-tess-tree, fig-prefix-tightness, fig-tess-ratio, fig-streams, fig-classes, fig-training |
| `certified-conservative-recovery` | tab-main, tab-bases, tab-platforms, tab-ablation, tab-tolerance, tab-hypotheses, tab-price, tab-checks | tab-main, tab-bases, tab-ablation | fig-overhead, fig-ratio-tightened, fig-lsq-excess, fig-integral-errors, fig-offset-sweep, fig-tolerance, fig-conserving-share |
| `bound-targeted-tessellation` | tab-main, tab-criteria, tab-ablation, tab-guard, tab-prefix, tab-attribution, tab-kept, tab-contexts, tab-hypotheses, tab-published | tab-main, tab-ablation, tab-published | fig-ratio, fig-tree, fig-levels, fig-prefix, fig-era5, fig-rd, fig-classes |

The criteria, their limits and whether they are met are read from the matrix and never computed a second time. The rate
figures `fig-rd-<case>` and `fig-pareto` draw one panel a method family, with the Lorenzo predictor in grey in each.
`fig-prefix-tightness` shows every leaf and prefix of the one field a case bundle holds, then the median over leaves of
every held-out field from the result records. In `fig-levels` the residual energy of a patch is the mean square of the
field minus the patch mean.

Result records are read only when they agree with the matrix (same count and median bits per value), so records of
another bake are never drawn beside it. Where the matrix holds a median ratio without an interval, the interval is the
pipeline's bootstrap over the independent runs of the paired records.

**Generated files are never edited by hand.** A new bake runs the script again and commits the result.

## Code

`build_results.py` runs the outputs of a document; `results/sources.py` reads, `results/tables.py`, `results/figures.py`
and `results/numbers.py` hold the shared forms, `results/contracts.py` reads the schemas, and `results/report.py`, `results/certified.py` and
`results/tessellation.py` list the outputs of the three documents.

Tests: `pytest tests/manuscripts` (they need matplotlib and the engine).
