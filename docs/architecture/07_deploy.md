# Deploy

One deploy place per instantiated product is decided at instantiation and written in `deploy/TARGET`. The source
Template retains both deployment on-ramps, with Pages as the initializer default: a static site with no backend at
request time (ADR-0055). Its default source artifact delivery creates no separate website.
`scripts/check_deploy_place.py` fails an instantiated product that carries the files of two places. The instantiator
writes the plain `pages` or `vps` sentinel. A product that composes a static VPS site with a separately bounded service
may replace it with a structured record declaring one `target: vps-static+vps-service`; the guard requires both an
nginx site file and a systemd unit and rejects Pages workflow residue.

## Before a deploy

Locally: the sandboxed pipeline tests, the canonical bake when the science changed, `npm run build`, `npm test`, and
`npm run gate`, which serves `dist/` as Pages would (no fallback) and walks every route, tab and case at five sizes,
in both themes and both languages. A person reads its captures (written under `frontend/`, in gate-output/shots): the gate measures,
it does not judge content.

## The deploy

For an instantiated Pages product, `.github/workflows/ci.yml` builds the site once at the required own-domain root
path `/`, validates that build, and uploads the resulting artifact only on `main`. The actual
`scripts/instantiate.py` --domain option generates the product-owned CNAME file under frontend/public; a Pages
product without a valid custom hostname fails before deployment. After the checks and release guards pass, CI calls
`.github/workflows/deploy-pages.yml` in the same workflow run to deploy that exact artifact. The called workflow then
runs `scripts/check_live.py` against the live site: `build.json` names the pushed commit, every route answers with the
app with and without its trailing slash, a missing file answers 404, and the artifact index answers JSON. It never
installs web dependencies or rebuilds the already validated app (ADR-0069, ADR-0074).

In the exact source Template repository, default artifact-only delivery skips the Pages CNAME/base-path precheck,
Pages artifact upload and Pages deployment. Setting CAOS_TEMPLATE_WEBSITE_DELIVERY to true explicitly opts into a
website and requires a valid custom domain. Build, tests and guards remain mandatory in both modes; this flag never
relaxes an instantiated product's own-domain requirement.

After the deploy, run the gate against the deployed origin: `npm run gate -- --url https://<domain>`.

## CI

`.github/workflows/ci.yml`, on `develop` and `main`: lint, the workflow files parse, contract 2, the version, the
SDD, the deploy place; a checks job (one web install, static checks, build, unit tests, the web baseline); and the guards (tracked secrets,
venvs, binaries, raw data, machine paths, template residue, document paths, content standards, the CI budget).
Every step runs under `bash -eo pipefail`.
