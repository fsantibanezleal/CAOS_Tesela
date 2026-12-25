# Run the API (dormant)

The `app/` folder holds a read-only FastAPI layer over the committed documents. It is dormant: the deployed site is
static, fetches the files itself and never calls a server. Activate it only when something needs a server, such as
server-side processing of uploaded data, data behind authentication or paid heavy computation. Whatever it serves, it
serves what the pipeline baked: it never re-implements a method and it has no write path.

## What it answers

| Route | Returns |
|---|---|
| `GET /api/cases` | the case index |
| `GET /api/cases/{case_id}/manifest` | a case manifest |
| `GET /api/artifacts/{path}` | any artifact a manifest names, by its path under the derived tree; a binary file as `application/octet-stream` |
| `GET /api/matrix` | the method matrix |
| `GET /api/tolerance` | the tolerance sweep |
| `GET /api/readiness` | the readiness document, with the `api` row shown available |
| `GET /health`, `GET /healthz` | `{"status": "ok"}` |

The description of every response is `docs/contracts/api.openapi.json` (OpenAPI), whose components reference the schema
files of the contract catalog. When a document is absent, or is not JSON, the answer is 503 with a declared state and a
bilingual reason:

```json
{"detail": {"state": "missing", "reason": {"en": "The method matrix has not been exported.", "es": "La matriz de métodos no se ha exportado."}}}
```

An unknown case or artifact is a 404. The API reads nothing outside the derived tree.

## Configuration

Settings are read from the environment when the application is created (`app/config.py`):

| Variable | Default | Meaning |
|---|---|---|
| `DATA_DIR` | `data/derived` | the derived tree to serve |
| `APP_ENV` | `dev` | selects which origin list applies |
| `APP_HOST`, `APP_PORT` | `127.0.0.1`, `8000` | host and port |
| `DEV_ORIGINS`, `PROD_ORIGINS` | `http://localhost:5173`, empty | allowed origins |

`DATA_DIR=docs/contracts/fixtures/data/derived` serves the provider tree of the synthetic case instead of the bake,
which is how a consumer can be developed before any bake exists.

## Activate it

1. Uncomment the pins in `requirements-api.txt` (`fastapi` and `uvicorn[standard]`). While every line there is a comment
   the setup scripts treat the lane as inactive.
2. Run `scripts/setup.sh` or `scripts/setup.ps1` (see the [pipeline guide](01_precompute-pipeline.md)); with the lane
   active it also creates the `.venv` environment for the API.
3. Start it: `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, or run `scripts/dev.sh` (`scripts/dev.ps1`),
   which starts the API, waits for `/health` and then starts the web server.

## Test it

The service layer uses only the standard library, so one test runs without the API installed:

```bash
python -m pytest tests/test_dormant_api.py
```

It checks that the index, every manifest and every artifact they name are served, and that the volume cases list no
artifact. The contract tests need `fastapi` and `httpx`, which `requirements-dev.txt` pins:

```bash
python -m pytest tests/contracts/test_api.py
```

They check each response against the OpenAPI document, the 503 state for an absent document, the 404 for an unknown
case or artifact, and that no path escapes the derived root. `DATA_DIR` selects the tree, so the same assertions run on
the provider tree and on the bake: that is the swap test of the `api` row in [data contracts](../architecture/08_data-contracts.md).

## Sources

`app/main.py`, `app/config.py`, `app/routers/content.py`, `app/README.md`, `requirements-api.txt`,
`requirements-dev.txt`, `scripts/local/workflow.json`, `tests/test_dormant_api.py`, `tests/contracts/test_api.py`.
