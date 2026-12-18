"""Actual SDD readers: content-sensitive reuse must never hide a planted mutation."""
from __future__ import annotations
import os
import sys
import types
from pathlib import Path
import pytest

@pytest.fixture
def checker(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[3] / "scripts" / "check_sdd.py"
    module = types.ModuleType("_actual_sdd_parse_reuse")
    module.__file__ = str(source)
    monkeypatch.setattr(sys, "argv", [str(source), str(tmp_path)])
    exec(compile(source.read_bytes(), str(source), "exec"), module.__dict__)
    return module

def test_repeated_gate_and_skip_share_the_same_parse(checker, tmp_path, monkeypatch):
    p = tmp_path / "test_gate.py"
    p.write_text("def test_live():\n    assert True\n", encoding="utf-8")
    calls = []
    original = checker.ast.parse
    def counted(source, *args, **kwargs):
        calls.append(source)
        return original(source, *args, **kwargs)
    monkeypatch.setattr(checker.ast, "parse", counted)
    for _ in range(3):
        assert checker.py_test_state(p, "test_live") == "ok"
        assert checker.py_skip_condition(p, "test_live") is None
    assert len(calls) == 1
    assert checker._python_tree.cache_info().maxsize == 128
    for i in range(129):
        checker._python_tree(p, f"x = {i}")
    assert checker._python_tree.cache_info().currsize == 128

@pytest.mark.parametrize("replacement,expected,skip", [
    ("def test_gone():\n    assert True\n", "absent", None),
    ("def test_live():\n    pytest.skip()\n", "skipped", "pytest.skip"),
])
def test_adversarial_mutation_same_size_and_mtime_is_reread(checker, tmp_path, replacement, expected, skip):
    p = tmp_path / "test_gate.py"
    original = "def test_live():\n    assert True\n"
    size = max(len(original), len(replacement))
    p.write_bytes(original.ljust(size).encode())
    st = p.stat()
    assert checker.py_test_state(p, "test_live") == "ok"
    assert checker.py_skip_condition(p, "test_live") is None
    p.write_bytes(replacement.ljust(size).encode())
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert p.stat().st_size == st.st_size
    assert p.stat().st_mtime_ns == st.st_mtime_ns
    assert checker.py_test_state(p, "test_live") == expected
    assert checker.py_skip_condition(p, "test_live") == skip

def test_adversarial_parse_failure_is_not_cached(checker, tmp_path, monkeypatch):
    p = tmp_path / "test_gate.py"
    p.write_text("def broken(\n", encoding="utf-8")
    calls = []
    original = checker.ast.parse
    def counted(source, *args, **kwargs):
        calls.append(source)
        return original(source, *args, **kwargs)
    monkeypatch.setattr(checker.ast, "parse", counted)
    for _ in range(2):
        assert checker.py_test_state(p, "test_live") == "unparsable"
        assert checker.py_skip_condition(p, "test_live") is None
    assert len(calls) == 4
    p.write_text("def test_live():\n    pass\n", encoding="utf-8")
    assert checker.py_test_state(p, "test_live") == "ok"
