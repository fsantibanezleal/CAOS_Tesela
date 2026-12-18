"""Product identity requires an explicit domain before any filesystem mutation."""

import argparse
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def identity(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("instantiate_domain", ROOT / "scripts/instantiate.py")
    inst = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inst)
    root = tmp_path / "fresh product"
    files = {
        ".template-source": "sentinel\n", "VERSION": (ROOT / "VERSION").read_text(encoding="utf-8"),
        "frontend/package.json": '{"name":"template-frontend","version":"0.1.0"}',
        "scripts/local/workflow.json": '{}',
        "frontend/public/CNAME": "template.example.org\n",
        "deploy/fasl-slug.service": "service <slug> <domain>\n",
        "deploy/domain.nginx": "server_name <domain>; # <slug>\n",
        "deploy/pages.md": "Pages setup\n",
        ".github/workflows/deploy-pages.yml": "name: Deploy Pages\n",
        ".github/workflows/ci.yml": (
            "name: CI\njobs:\n  # BEGIN TEMPLATE-ONLY PLANTS\n  template-plants:\n"
            "    runs-on: ubuntu-latest\n    steps:\n"
            "        run: pip install pytest==9.1.1 && python -m pytest tests/template/adversarial -q\n"
            "  # END TEMPLATE-ONLY PLANTS\n"),
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(inst, "ROOT", root)
    return inst, root


def argv(deploy, domain):
    args = ["instantiate", "--slug", "fresh-product", "--name", "Fresh product", "--repo", "CAOS_FreshProduct",
            "--deploy", deploy, "--visibility", "public", "--tagline-en", "An actual product.",
            "--tagline-es", "Un producto real.", "--no-run"]
    return args if domain is None else args + ["--domain=" + domain]


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


INVALID = [None, "", "github.io", "user.github.io", "https://product.example.org", "product.example.org/path",
           "product.example.org:443", "u@product.example.org", "*.example.org", "product..example.org",
           "Product.example.org", "product.example.org.", "-product.example.org", "product-.example.org",
           "localhost", "127.0.0.1", "127.1", "0x7f.0x0.0x0.0x1", "product.example.org\n",
           "a" * 64 + ".example.org", "caf\u00e9.example.org"]


@pytest.mark.parametrize("deploy", ["pages", "vps"])
@pytest.mark.parametrize("domain", INVALID)
def test_adversarial_domain_refusal_preserves_every_identity_file(identity, monkeypatch, deploy, domain):
    inst, root = identity
    before = snapshot(root)
    monkeypatch.setattr(sys, "argv", argv(deploy, domain))
    assert inst.main() == 2
    assert snapshot(root) == before


@pytest.mark.parametrize("deploy", ["pages", "vps"])
@pytest.mark.parametrize("domain", ["product.example.org", "xn--bcher-kva.example.org",
                                    ".".join(["a" * 63, "b" * 63, "c" * 63, "d" * 60]),
                                    ".".join(["a" * 63, "b" * 63, "c" * 63, "d" * 61])])
def test_adversarial_explicit_domain_replaces_or_removes_inherited_cname(identity, monkeypatch, deploy, domain):
    inst, root = identity
    monkeypatch.setattr(sys, "argv", argv(deploy, domain))
    assert inst.main() == 0
    cname = root / "frontend/public/CNAME"
    if deploy == "pages":
        assert cname.read_bytes() == (domain + "\n").encode()
        assert (root / ".github/workflows/deploy-pages.yml").exists()
        assert not (root / "deploy/fasl-slug.service").exists()
    else:
        assert not cname.exists()
        assert not (root / ".github/workflows/deploy-pages.yml").exists()
        sites = list((root / "deploy").glob("site-*.nginx"))
        assert len(sites) == 1 and len(sites[0].name) <= 255
        assert domain in sites[0].read_text()
    text = (root / "README.md").read_text(encoding="utf-8")
    assert "https://" + domain in text
    assert "site-live" not in text and "active: deployed" not in text
    assert "configured for " + deploy in text
    assert "github.io" not in text
    assert not (root / ".template-source").exists()


@pytest.mark.parametrize("domain", [None, "", "github.io", "https://evil.example.org", "a@evil.example.org"])
def test_adversarial_readme_helper_cannot_invent_a_delivery_url(identity, domain):
    inst, _ = identity
    args = argparse.Namespace(slug="fresh", name="Fresh", repo="CAOS_Fresh", deploy="pages", domain=domain,
                              visibility="public", tagline_en="English.", tagline_es="Spanish.")
    with pytest.raises(ValueError, match="domain"):
        inst.readme(args)


def test_adversarial_pages_domain_is_created_without_inherited_cname(identity, monkeypatch):
    inst, root = identity
    (root / "frontend/public/CNAME").unlink()
    domain = "actual-product.example.org"
    monkeypatch.setattr(sys, "argv", argv("pages", domain))
    assert inst.main() == 0
    assert (root / "frontend/public/CNAME").read_bytes() == (domain + "\n").encode()
    assert not (root / ".template-source").exists()
    assert "https://" + domain in (root / "README.md").read_text(encoding="utf-8")
