# Measured resources

What Tesela costs to rebuild and to serve, stage by stage: time, memory and size. The tables are written by
[`scripts/measure_resources.py`](../../scripts/measure_resources.py) from the records each stage leaves, so no figure is
typed by hand, and the CI compares the table of the committed artifacts with the tree. The Resources section of
[`SDD.md`](SDD.md) quotes this page.

The development workstation is a laptop with Windows 11, an 8 GB graphics card (RTX 4070 Laptop) and a disk for the data
connected by USB. It ran other work during the measurements, so a time says what order of magnitude to expect and not what
the code can do at best.

## Training

The released models, one line per case: 52 in all, for the learned tokenizers and the tessellation. Steps and time come
from the train log, matched to the committed manifests by the SHA-256 of the weights, so a run that was replaced is not
counted. Time includes the evaluation on the validation fields that picks the released step.

<!-- training:start -->
<!-- training:end -->

Rebuild with `python data-pipeline/run.py train <case>`. The CI never trains: it reads the manifests.

## Coding the held-out fields

Every method encodes every held-out field it applies to, at the three bounds, and decodes what it wrote. The sums add the
time of each call on the processor, so they are independent of the number of worker processes; the wall time of the stage
is in the next table. The median decode is the time a reader waits for one field, over every method and bound of the case.

<!-- coding:start -->
<!-- coding:end -->

## The stages of the bake

Wall time and peak memory of each command, the memory counted over all its processes. The commands are the ones that
produce the committed results.

<!-- runs:start -->
<!-- runs:end -->

`python scripts/measure_resources.py run --step <name> -- <command>` starts a command and records it.

## The committed artifacts

What `data/derived` holds: per case a bundle for each bound (the published field, its recovery and the arrays of the
views), and the documents that cover every case. The gate `scripts/check_artifacts.py` refuses a bundle over 25 MB or a
tree over 120 MB.

<!-- artifacts:start -->
<!-- artifacts:end -->

The mesh case is the largest because its bundle carries the mesh: 175,021 points and 347,598 triangles, repeated for each
bound so that a page loads one file.

## The site

The content of `frontend/dist` after `npm run build`. The site loads the bundle of one case and one bound at a time.

<!-- site:start -->
<!-- site:end -->

## The recovery in the browser

<!-- FILL after offsets-web: the time of the field-wide pass per case at the published share and at the tightest one, with
the script that measures it (frontend/scripts), the browser and the machine. -->
