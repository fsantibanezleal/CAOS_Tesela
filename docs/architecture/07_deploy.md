# Deploy

Tesela is delivered as a static site on GitHub Pages at `tesela.fasl-work.com`. The site holds the web app and the
committed artifacts of the release, and nothing else: there is no server, no secret and no recomputation at request
time. The decision and its driver are stated in [the design document](../design/SDD.md) (section "Deploy driver"), the
target is written as the single word `pages` in `deploy/TARGET`, and the own domain is the single line of
`frontend/public/CNAME`. The DNS record of the domain is created by its owner; a file in the repository is not proof
that the address answers.

## What is deployed and what is not

| Part | Deployed | Where it comes from |
|---|---|---|
| The web app (pages, workbench, browser recovery) | yes | `frontend/` built by `npm run build` |
| The artifacts of the release (index, case manifests, method matrix, readiness, case bundles, recovery fixtures) | yes | `data/derived/`, copied into the site by the build |
| Raw datasets, field records, descriptions, result records | no | the data root (`CAOS_DATA_ROOT`) |
| Weights of the learned models | no | the models root (`CAOS_MODELS_ROOT`); their manifests are in `models/tokenizer/` |
| The API in `app/` | no | dormant; see [run the API](../guides/04_run-the-api.md) |

The branch of release is `main`. The workflow `.github/workflows/ci.yml` runs on pushes to `main` and `develop` and on
a manual run; only a run on `main` sets the base path, uploads the site as a Pages artifact and starts the deploy job.

## What the build copies

The script `frontend/scripts/copy-data.mjs` runs before `npm run dev` and before `npm run build`. It rebuilds
`frontend/public/data` from scratch and copies into it exactly the files the case index declares, as computed by
`frontend/scripts/declared.mjs`: the index of the cases, the readiness document `readiness.json`, the further
files the index lists (the method matrix among them), every case manifest and every artifact a manifest names. A file
removed from the bake therefore never lingers in the site. A declared file that is absent stops the build, unless the
readiness document lists it as missing in a row whose state is `partial`, in which case the build prints a warning and
leaves it out. A path that leaves the selected data tree, is not portable across file systems or collides with another by
case or normalisation is refused.

A case whose manifest says `publish.mode` is `metrics` names no artifact: the three volume cases (`nyx`, `miranda`,
`isabel`) publish numbers and no field. The reason is licence: their source states none for redistribution.

One hazard follows from the name of an environment variable. The copy script reads its source tree from
`CAOS_DATA_ROOT` when that variable is set, and from `data/derived` when it is not. The pipeline uses the same variable
for its data root, which holds no case index. Build the web app in a shell where `CAOS_DATA_ROOT` is unset, or point it
at a tree that has the layout of `data/derived`.

## The build

`npm run build`, in `frontend/`, does in order:

1. the copy above;
2. a check that the generated contract types match the schemas (`frontend/scripts/gen-contract-types.mjs --check`);
3. the TypeScript type check;
4. the Vite bundle, which writes `dist/build.json` with the version read from `VERSION`, the commit and the time;
5. `frontend/scripts/materialize-routes.mjs`, which writes every standard route and every story route declared in
   `product.json` (`showcase.story_routes`) as its own `index.html`, and writes the app as `404.html` too.

The release build uses the base path `/` (`VITE_BASE=/`), so deep links work below the root of the own domain. The
workflow fails the release if `frontend/public/CNAME` is empty.

## Checks before the upload

The `checks` job runs on committed files only and never trains, downloads or bakes: lint, the workflows parse, the
artifacts agree with their manifests (`scripts/check_artifacts.py`), the unit constants, the version, the design
document, the notebooks, the manuscripts, the contract catalog and versions, readiness, schema validation, then the
build and the web tests. A separate `guards` job checks base integrity, template residue, that every path a document
names exists, the content standards and the CI budget. The planted-defect suite runs on `develop` when a guard changed.

`scripts/check_artifacts.py` also holds the size budget of the site: everything under `data/derived` at most 120 MB, and
the `bundle.json` and `bundle.bin` of one bound of one case at most 25 MB. The design document's resource table names a
smaller expected payload; the enforced limits are those of the script.

## The deploy and the live check

On `main`, after `checks` and `guards` succeed, `ci.yml` calls `.github/workflows/deploy-pages.yml`. That workflow
publishes the uploaded artifact with `actions/deploy-pages` and then runs `scripts/check_live.py` against the deployed
address. The check retries for a bounded number of attempts and requires:

- `build.json` names the commit that was pushed;
- the root and the standard routes answer 200 with HTML, with and without a trailing slash;
- a file that does not exist answers 404, so a missing artifact cannot be hidden by a fallback;
- the index of the cases, at `<site>/data/manifests/index.json`, answers JSON.

The address must be the HTTPS root of the domain in `frontend/public/CNAME`. The story routes are materialised by the
build but are not in the list the live check walks.

## Before a release, locally

The measured interface gate `npm run gate` serves `dist/` the way Pages would, with no fallback, and walks routes, tabs
and cases in both themes and both languages; it is a local step and does not run in CI. The canonical bake is run only
when the science changed, and its cost is recorded in [measured resources](../design/measured-resources.md). The order
of the pipeline commands is in [the pipeline guide](../guides/01_precompute-pipeline.md).

## Sources

`.github/workflows/ci.yml`, `.github/workflows/deploy-pages.yml`, `frontend/scripts/copy-data.mjs`,
`frontend/scripts/declared.mjs`, `frontend/scripts/materialize-routes.mjs`, `frontend/vite.config.ts`,
`scripts/check_artifacts.py`, `scripts/check_live.py`, `scripts/check_deploy_place.py`, `docs/design/SDD.md`.
