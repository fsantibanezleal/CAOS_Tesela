"""Actual source-delivery policy; mocked contexts are unit inputs, never CI results."""
from __future__ import annotations
import ast
import importlib.util
import re
from pathlib import Path
import pytest
from planting import guard, make_tree

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = "fsantibanezleal/CAOS_PRODUCT_TEMPLATE"
FLAG = "CAOS_TEMPLATE_WEBSITE_DELIVERY"
# Stands for the template's .template-source sentinel, which instantiate.py removes from a product. The guard judges only
# that it is a regular file (not a directory or a link), never its content.
MARKER = "planted template source sentinel\n"


def deploy_condition():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert text.count("\n  deploy:\n") == 1
    body = text.split("\n  deploy:\n", 1)[1]
    body = re.split(r"(?m)^  [A-Za-z][^:\n]*:\s*$", body, maxsplit=1)[0]
    values = [line[len("    if: "):] for line in body.splitlines() if line.startswith("    if: ")]
    assert len(values) == 1
    return values[0]


def actual_predicate(repository, flag, ref="refs/heads/main", condition=None):
    expression = deploy_condition() if condition is None else condition
    for name, value in (("github.ref", ref), ("github.repository", repository), ("vars." + FLAG, flag)):
        expression = expression.replace(name, repr(value))
    expression = expression.replace("&&", " and ").replace("||", " or ")
    tree = ast.parse(expression, mode="eval")
    permitted = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.Eq, ast.NotEq, ast.Constant)
    assert all(isinstance(node, permitted) for node in ast.walk(tree)), "Unsupported predicate syntax"
    # Actions string == and != ignore case; all predicate strings here are ASCII.
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            node.value = node.value.casefold()
    return eval(compile(tree, "<actual workflow predicate>", "eval"), {"__builtins__": {}})


@pytest.mark.parametrize(("repository", "flag", "expected"), [
    (TEMPLATE, "", False), (TEMPLATE, "true", True),
    ("fsantibanezleal/CAOS_EntropyForge", "", True),
    ("fsantibanezleal/CAOS_EntropyForge", "true", True),
])
def test_adversarial_actual_workflow_predicate_four_contexts(repository, flag, expected):
    assert actual_predicate(repository, flag) is expected


@pytest.mark.parametrize("repository", [TEMPLATE, "fsantibanezleal/CAOS_EntropyForge"])
@pytest.mark.parametrize("flag", ["", "true"])
@pytest.mark.parametrize("ref", ["refs/heads/develop", "refs/tags/arbitrary-release"])
def test_adversarial_nonmain_refs_never_deploy(repository, flag, ref):
    assert actual_predicate(repository, flag, ref) is False


def test_adversarial_guard_and_workflow_share_the_flag():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    match = re.search(r"(?ms)^      - name: One deploy place\n(.*?)(?=^      - |\Z)", text)
    assert match
    assert re.search(r"(?m)^          CAOS_TEMPLATE_WEBSITE_DELIVERY: \$\{\{ vars\.CAOS_TEMPLATE_WEBSITE_DELIVERY \}\}$", match[1])
    assert "run: python scripts/check_deploy_place.py" in match[1]
    assert "continue-on-error" not in match[1]


@pytest.mark.parametrize(("repository", "marker", "flag", "cname", "vps", "expected"), [
    (TEMPLATE, True, "", None, True, 0),
    (TEMPLATE, True, "", "product.example.org", True, 1),
    (TEMPLATE, True, "true", "product.example.org", True, 0),
    (TEMPLATE, True, "true", None, True, 1),
    (TEMPLATE, True, "true", "user.github.io", True, 1),
    ("other/CAOS_PRODUCT_TEMPLATE", True, "", None, True, 1),
    ("other/CAOS_PRODUCT_TEMPLATE", True, "true", "product.example.org", True, 1),
    (None, True, "", None, True, 1),
    (TEMPLATE, False, "", None, True, 1),
    ("fsantibanezleal/CAOS_EntropyForge", False, "", "product.example.org", False, 0),
    ("fsantibanezleal/CAOS_EntropyForge", False, "true", "product.example.org", False, 0),
    ("fsantibanezleal/CAOS_EntropyForge", False, "true", None, False, 1),
])
def test_adversarial_guard_context_and_delivery_policy(tmp_path, monkeypatch, repository, marker, flag, cname, vps, expected):
    root = make_tree(tmp_path / "subject", "scripts/check_deploy_place.py")
    (root / "deploy").mkdir()
    (root / "deploy/TARGET").write_text("pages\n", encoding="utf-8")
    workflow = root / ".github/workflows/deploy-pages.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: Deploy Pages\n", encoding="utf-8")
    if marker:
        (root / ".template-source").write_text(MARKER, encoding="utf-8")
    if cname is not None:
        name = root / "frontend/public/CNAME"
        name.parent.mkdir(parents=True)
        name.write_text(cname + "\n", encoding="utf-8")
    if vps:
        (root / "deploy/app.service").write_text("[Service]\n", encoding="utf-8")
    if repository is None:
        monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    else:
        monkeypatch.setenv("GITHUB_REPOSITORY", repository)
    monkeypatch.setenv(FLAG, flag)
    result = guard(root, "check_deploy_place.py")
    assert result.returncode == expected, result.stdout


@pytest.mark.parametrize("marker_kind", ["directory", "symlink_classification"])
def test_adversarial_nonfile_marker_cannot_select_source_role(tmp_path, monkeypatch, marker_kind):
    spec = importlib.util.spec_from_file_location("actual_delivery_guard", ROOT / "scripts/check_deploy_place.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = tmp_path / "subject"
    (root / "deploy").mkdir(parents=True)
    (root / "deploy/TARGET").write_text("pages\n", encoding="utf-8")
    sentinel = root / ".template-source"
    if marker_kind == "directory":
        sentinel.mkdir()
    else:
        sentinel.write_text("classification control\n", encoding="utf-8")
        actual_is_symlink = Path.is_symlink
        # This controls the classification branch only, not OS symlink privilege.
        monkeypatch.setattr(Path, "is_symlink", lambda path: path == sentinel or actual_is_symlink(path))
    monkeypatch.setattr(module, "ROOT", root)
    monkeypatch.setenv("GITHUB_REPOSITORY", TEMPLATE)
    monkeypatch.setenv(FLAG, "")
    assert module.main() == 1


def actual_step_body(name):
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    match = re.search(r"(?ms)^      - name: " + re.escape(name) + r"\n(.*?)(?=^      - |\Z)", text)
    assert match, name
    return match[1]


@pytest.mark.parametrize("name", ["Set the Pages base path for the release build", "Upload the validated Pages artifact"])
def test_adversarial_pages_only_steps_share_the_boundary(name):
    body = actual_step_body(name)
    conditions = re.findall(r"(?m)^        if: (.+)$", body)
    assert len(conditions) == 1
    for repository, flag, expected in [
        (TEMPLATE, "", False), (TEMPLATE, "true", True),
        ("fsantibanezleal/CAOS_EntropyForge", "", True),
        ("fsantibanezleal/CAOS_EntropyForge", "true", True),
    ]:
        assert actual_predicate(repository, flag, condition=conditions[0]) is expected
        assert actual_predicate(repository, flag, "refs/heads/develop", conditions[0]) is False


@pytest.mark.parametrize("name", [
    "Build (copy the declared artifacts, type-check, bundle, materialise the routes)",
    "Unit tests (contract both ways, engine parity, artifact layer)",
])
def test_adversarial_code_build_and_unit_remain_unconditional(name):
    assert not re.search(r"(?m)^        if:", actual_step_body(name))


def test_adversarial_absent_cname_link_classification_is_rejected(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("actual_artifact_absence_guard", ROOT / "scripts/check_deploy_place.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = tmp_path / "subject"
    (root / "deploy").mkdir(parents=True)
    (root / "deploy/TARGET").write_text("pages\n", encoding="utf-8")
    (root / ".template-source").write_text("classification control\n", encoding="utf-8")
    cname = root / "frontend/public/CNAME"
    assert not cname.exists()
    actual_is_symlink = Path.is_symlink
    # Classification control only; this does not establish native symlink support.
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == cname or actual_is_symlink(path))
    monkeypatch.setattr(module, "ROOT", root)
    monkeypatch.setenv("GITHUB_REPOSITORY", TEMPLATE)
    monkeypatch.setenv(FLAG, "")
    assert module.main() == 1


@pytest.mark.parametrize("flag", ["TRUE", "True", "FALSE", "1", "garbage"])
@pytest.mark.parametrize("cname", [None, "product.example.org"])
def test_adversarial_noncanonical_source_flag_refuses(tmp_path, monkeypatch, flag, cname):
    test_adversarial_guard_context_and_delivery_policy(
        tmp_path, monkeypatch, TEMPLATE, True, flag, cname, True, 1)
    # A refused source context is not an accepted artifact/website boundary.
    assert actual_predicate(TEMPLATE, flag) is (flag.casefold() == "true")


@pytest.mark.parametrize("flag", ["TRUE", "True", "FALSE", "1", "garbage"])
def test_adversarial_product_flag_independence_for_noncanonical_values(tmp_path, monkeypatch, flag):
    test_adversarial_guard_context_and_delivery_policy(
        tmp_path, monkeypatch, "fsantibanezleal/CAOS_EntropyForge", False,
        flag, "product.example.org", False, 0)
    assert actual_predicate("fsantibanezleal/CAOS_EntropyForge", flag) is True


def test_adversarial_canonical_false_selects_source_artifact(tmp_path, monkeypatch):
    test_adversarial_guard_context_and_delivery_policy(
        tmp_path, monkeypatch, TEMPLATE, True, "false", None, True, 0)
    assert actual_predicate(TEMPLATE, "false") is False
