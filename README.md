# Tesela

[![CI](https://img.shields.io/github/actions/workflow/status/fsantibanezleal/CAOS_Tesela/ci.yml?branch=main&label=CI)](https://github.com/fsantibanezleal/CAOS_Tesela/actions)
[![License](https://img.shields.io/github/license/fsantibanezleal/CAOS_Tesela)](LICENSE)
[![Version](https://img.shields.io/github/v/tag/fsantibanezleal/CAOS_Tesela?label=version&sort=semver)](https://github.com/fsantibanezleal/CAOS_Tesela/tags)

Certified recovery of physical fields from learned discrete descriptions

*Recuperación certificada de campos físicos desde descripciones discretas aprendidas*

## Areas

The repository by area: its folder, whether the area is active or dormant, and what it holds.

| Area | Folder | Status | What it holds |
|---|---|---|---|
| Web | [`frontend/`](frontend/) | active | The workbench and the documentation routes on the shared shell. Build and test: `cd frontend && npm ci && npm run build && npm test`. |
| API | [`app/`](app/) | dormant: this solution does not require it at the moment | Ships dormant; activation is [guide 04](docs/guides/04_run-the-api.md). |
| Core pipelines | [`data-pipeline/`](data-pipeline/) | active | The named pipeline stages and the bake: `./scripts/precompute.sh`. See [data-pipeline/README.md](data-pipeline/README.md). |
| Packages | (PyPI) [numpy](https://pypi.org/project/numpy/) | active: consumes numpy | Each package the product publishes or consumes for its methods, with its version and its PyPI and repository links. |
| Notebooks | [`notebooks/`](notebooks/) | active | The didactic notebooks in English and Spanish, by topic and level. Run: `./scripts/setup.sh --notebooks`, then `python scripts/run_notebooks.py`. Guide: [guide 08](docs/guides/08_notebooks.md). |
| Data | [`data/`](data/) | active | The committed derived artifacts and the sources with their licence classes. |
| Contracts | [`docs/contracts/`](docs/contracts/) | active | The contract catalog and the schemas. |
| Documentation | [`docs/`](docs/) | active | The SDD ([docs/design/SDD.md](docs/design/SDD.md)), the [guides](docs/guides.md) and the case pages. |
| Tests and gates | [`tests/`](tests/), [`scripts/`](scripts/) | active | `python -m pytest` and the checks (`scripts/check_*.py`). See [scripts/README.md](scripts/README.md). |
| Deploy | [`deploy/`](deploy/) | active: configured for pages | Where it is deployed and how, never credentials. |

## Run it

```bash
: "${CAOS_VENVS_ROOT:?Export the absolute external runtime role root}"
: "${CAOS_TEMP_ROOT:?Export the absolute external scratch role root}"
bash scripts/local/00_install-prereqs.sh
bash scripts/local/01_init.sh          # external declared runtimes and locked frontend dependencies
bash scripts/local/02_generate-data.sh # only when generation is needed; writes a fresh external stage
# Inspect the stage, then explicitly use --release --from-stage '<stage>' for local artifact promotion.
bash scripts/local/03_dev.sh           # validated local artifacts and owned frontend/API processes
pipeline_python="$CAOS_VENVS_ROOT/tesela/.venv-pipeline/bin/python"
[ -f "$pipeline_python" ] || pipeline_python="$CAOS_VENVS_ROOT/tesela/.venv-pipeline/Scripts/python.exe"
"$pipeline_python" -m pytest --basetemp "$CAOS_TEMP_ROOT/tesela-tests"
bash scripts/setup.sh --notebooks     # optional external teaching runtime; setup.ps1 -Notebooks on Windows
notebook_python="$CAOS_VENVS_ROOT/tesela/.venv-notebooks/bin/python"
[ -f "$notebook_python" ] || notebook_python="$CAOS_VENVS_ROOT/tesela/.venv-notebooks/Scripts/python.exe"
"$notebook_python" scripts/run_notebooks.py --check --tmp "$CAOS_TEMP_ROOT"
cd frontend && npm ci && npm run build && npm test && npm run gate
```

## Documentation

- [docs/design/SDD.md](docs/design/SDD.md): the design, every requirement with its gate.
- [docs/](docs/README.md): architecture, guides, cases and frameworks.

Licensed under the MIT License (see [LICENSE](LICENSE)). Configured deployment target: pages at https://tesela.fasl-work.com.
