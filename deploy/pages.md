# Deploy: GitHub Pages

The product URL is `https://tesela.fasl-work.com/`; delivery is complete only after
DNS, the GitHub Pages custom domain, HTTPS and the live checks are verified. Its committed artifacts are served
statically. `.github/workflows/deploy-pages.yml` runs after CI
succeeds on `main`, on that commit: it checks the committed artifacts, builds the site with its base path, deploys,
and checks the live site (`scripts/check_live.py`). It never rebakes, trains or recomputes.

## Once, before the first deploy

1. Enable Pages with GitHub Actions as the source:
   `gh api -X POST repos/<owner>/<repo>/pages -f build_type=workflow`
2. `frontend/public/CNAME` holds `tesela.fasl-work.com`. Set the same domain on the repository (the file alone does not set it for an Actions deploy):
   `gh api -X PUT repos/<owner>/<repo>/pages -f cname=tesela.fasl-work.com`
3. Create the DNS record as a CNAME to `<owner>.github.io`, DNS only (not proxied), so GitHub can issue the
   certificate; enforce HTTPS once it is issued:
   `gh api -X PUT repos/<owner>/<repo>/pages -F https_enforced=true`

A CAOS product is delivered at its own-domain URL. A raw Pages project URL is infrastructure, not a valid product URL. Domain selection and the owner's DNS action precede deployment; the file alone proves neither ownership nor availability. After certificate issuance and HTTPS enforcement, check the own-domain routes, assets and `build.json` against the exact released commit before claiming the product is deployed.
