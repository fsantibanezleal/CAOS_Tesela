# Deploy: GitHub Pages

The template's configured product URL is `https://product-template.fasl-work.com/`; delivery is complete only after
DNS, the GitHub Pages custom domain, HTTPS and the live checks are verified. Its committed artifacts are served
statically. `.github/workflows/deploy-pages.yml` runs after CI
succeeds on `main`, on that commit: it checks the committed artifacts, builds the site with its base path, deploys,
and checks the live site (`scripts/check_live.py`). It never rebakes, trains or recomputes.

## Once per product, before the first deploy

1. Enable Pages with GitHub Actions as the source:
   `gh api -X POST repos/<owner>/<repo>/pages -f build_type=workflow`
2. The template example uses `product-template.fasl-work.com`; instantiated Pages products use the hostname passed to
   `scripts/instantiate.py --domain`. Set that exact domain on the repository as well (the file alone does not set it for an Actions deploy):
   `gh api -X PUT repos/<owner>/<repo>/pages -f cname=<sub>.fasl-work.com`
3. Create the DNS record as a CNAME to `<owner>.github.io`, DNS only (not proxied), so GitHub can issue the
   certificate; enforce HTTPS once it is issued:
   `gh api -X PUT repos/<owner>/<repo>/pages -F https_enforced=true`

A CAOS product is delivered at its own-domain URL. A raw Pages project URL is infrastructure, not a valid product URL. Domain selection and the owner's DNS action precede deployment; the file alone proves neither ownership nor availability. After certificate issuance and HTTPS enforcement, check the own-domain routes, assets and `build.json` against the exact released commit before claiming the product is deployed.
