"""Real SDD named-gate readers over ordinary source fixtures; no JavaScript runs."""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest


SUFFIXES = ("py", "ts", "tsx", "js", "jsx", "mjs")
JS_SUFFIXES = ("js", "jsx", "mjs")
TITLE = "adversarial: live"
RID = "FX-001"


@pytest.fixture
def checker(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1] / "scripts" / "check_sdd.py"
    module = types.ModuleType("_actual_named_gate_checker")
    module.__file__ = str(source)
    monkeypatch.setattr(sys, "argv", [str(source), str(tmp_path)])
    # Execute the actual reviewed source, not a copied reader or timestamp pyc.
    exec(compile(source.read_bytes(), str(source), "exec"), module.__dict__)
    return module


def put(checker, rel, source):
    path = checker.ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(source.encode("utf-8"))
    return path


def gate(checker, rel, name, *, adversarial=False):
    return checker.gate_findings(
        "docs/design/features/fixture/requirements.md", RID,
        f"`{rel}::{name}`", adversarial=adversarial,
    )


def live(suffix, *, healthy=False):
    if suffix == "py":
        name = "test_live" if healthy else "test_adversarial_live"
        return "tests/test_live.py", name, f"def {name}():\n    assert True\n"
    name = "healthy live" if healthy else TITLE
    return f"frontend/src/live.test.{suffix}", name, f"test('{name}', () => {{}})\n"


@pytest.mark.parametrize("suffix", SUFFIXES)
@pytest.mark.parametrize("adversarial", (False, True), ids=("requirement", "validation"))
def test_adversarial_named_test_suffixes_reach_the_existing_live_parser(checker, suffix, adversarial):
    rel, name, source = live(suffix)
    put(checker, rel, source)
    assert checker.is_test_file(rel)
    assert gate(checker, rel, name, adversarial=adversarial) == []


LIVE_JS_FORMS = {
    "describe": f"describe('group', () => {{\n  it('{TITLE}', () => {{}})\n}})\n",
    "backtick": f"it(`{TITLE}`, () => {{}})\n",
    "crlf-skip-false": f"// ordinary note\r\ntest('{TITLE}', {{ skip: false }}, () => {{}})\r\n",
}


@pytest.mark.parametrize("suffix", JS_SUFFIXES)
@pytest.mark.parametrize("form", sorted(LIVE_JS_FORMS))
def test_adversarial_live_js_forms_reuse_existing_parser(checker, suffix, form):
    rel = f"frontend/src/forms.test.{suffix}"
    put(checker, rel, LIVE_JS_FORMS[form])
    assert gate(checker, rel, TITLE, adversarial=True) == []


NONLIVE_JS = {
    "line-comment": f"// it('{TITLE}', () => {{}})\n",
    "block-comment": f"/* it('{TITLE}', () => {{}}) */\n",
    "string": f'const DOC = "test(\'{TITLE}\', () => {{}})";\n',
    "template": f"const DOC = `\nit('{TITLE}', () => {{}})\n`;\n",
    "another-body": f'it(\'real one\', () => {{ const s = "it(\'{TITLE}\'"; }})\n',
    "nested": f"it('real one', () => {{\n  it('{TITLE}', () => {{}})\n}})\n",
    "skip": f"it.skip('{TITLE}', () => {{}})\n",
    "todo": f"it.todo('{TITLE}')\n",
    "xit": f"xit('{TITLE}', () => {{}})\n",
    "skip-option": f"it('{TITLE}', {{ skip: true }}, () => {{}})\n",
    "todo-option": f"test('{TITLE}', {{ todo: true }}, () => {{}})\n",
    "describe": f"describe('{TITLE}', () => {{}})\n",
    "empty-describe": f"describe('{TITLE}', () => {{}})\nit('other', () => {{}})\n",
}


@pytest.mark.parametrize("suffix", JS_SUFFIXES)
@pytest.mark.parametrize("form", sorted(NONLIVE_JS))
def test_adversarial_nonlive_js_test_text_is_rejected(checker, suffix, form):
    rel = f"frontend/src/ghost.test.{suffix}"
    put(checker, rel, NONLIVE_JS[form])
    findings = gate(checker, rel, TITLE, adversarial=True)
    assert findings and all(RID in finding for finding in findings)


@pytest.mark.parametrize("suffix", SUFFIXES)
@pytest.mark.parametrize("case", ("missing-file", "short-name", "long-name"))
def test_adversarial_missing_and_partial_named_tests_are_rejected(checker, suffix, case):
    rel, name, source = live(suffix)
    if case != "missing-file":
        put(checker, rel, source)
        name = name[:-4] if case == "short-name" else name + " and more"
    findings = gate(checker, rel, name)
    assert findings and all(RID in finding for finding in findings)


@pytest.mark.parametrize("rel", (
    "frontend/src/helper.js", "frontend/src/helper.jsx", "frontend/src/helper.mjs",
    "frontend/src/helper.ts", "README.md", "frontend/src/unsupported.test.cjs",
))
def test_adversarial_nontest_source_paths_still_refuse_named_gates(checker, rel):
    put(checker, rel, f"test('{TITLE}', () => {{}})\n")
    findings = gate(checker, rel, TITLE)
    assert findings and all(RID in finding for finding in findings)


@pytest.mark.parametrize("suffix", SUFFIXES)
def test_adversarial_healthy_titles_do_not_become_validation_gates(checker, suffix):
    rel, name, source = live(suffix, healthy=True)
    put(checker, rel, source)
    assert gate(checker, rel, name) == [], "coherent healthy requirement is the positive control"
    findings = gate(checker, rel, name, adversarial=True)
    assert findings and any("not adversarial" in finding for finding in findings)


@pytest.mark.parametrize("suffix", JS_SUFFIXES)
def test_adversarial_validation_rows_use_live_js_gate_recognition(checker, suffix):
    rel, name, source = live(suffix)
    put(checker, rel, source)
    feature = checker.ROOT / "docs/design/features/fixture"
    req_rel = "docs/design/features/fixture/requirements.md"
    put(checker, req_rel, f"| ID | Requirement | Gate |\n|---|---|---|\n| {RID} | THE reader SHALL refuse ghosts. | `{rel}::{name}` |\n")
    put(checker, "docs/design/features/fixture/validation.md",
        f"| requirement | adversarial check | gate |\n|---|---|---|\n| {RID} | A live gate is not rejected solely for its supported suffix. | `{rel}::{name}` |\n")
    assert checker.validation_findings(feature, req_rel, [RID]) == []


@pytest.mark.parametrize("suffix", JS_SUFFIXES)
@pytest.mark.parametrize("style", ("test", "spec"))
def test_adversarial_test_and_spec_js_paths_share_gate_admission(checker, suffix, style):
    rel = f"frontend/src/live.{style}.{suffix}"
    put(checker, rel, f"test('{TITLE}', () => {{}})\n")
    assert checker.is_test_file(rel)
    assert gate(checker, rel, TITLE, adversarial=True) == []


def test_adversarial_unsupported_canonical_suffix_is_refused(checker, monkeypatch):
    # An authored resolution port, not a real redirect or a claim about OS behavior.
    rel = "frontend/src/alias.test.js"
    source = f"test('{TITLE}', () => {{}})\n"
    alias = put(checker, rel, source)
    canonical = put(checker, "README.md", source)
    assert checker.is_test_file(rel)
    assert alias.is_file() and canonical.is_file() and canonical.suffix == ".md"
    resolve_path, read_text = Path.resolve, Path.read_text
    resolutions, unsupported_reads = [], []

    def authored_resolution(path, *args, **kwargs):
        if path == alias:
            resolutions.append(str(path))
            return canonical
        return resolve_path(path, *args, **kwargs)

    def observe_read(path, *args, **kwargs):
        if path == canonical:
            unsupported_reads.append(str(path))
        return read_text(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "resolve", authored_resolution)
        patch.setattr(Path, "read_text", observe_read)
        findings = gate(checker, rel, TITLE)
    assert resolutions == [str(alias)]
    assert unsupported_reads == [], "unsupported canonical suffix must refuse before its test reader"
    assert findings and any("not a Python" in finding for finding in findings)
