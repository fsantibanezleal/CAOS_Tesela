"""Authorship checks for the template's executive example, removed at instantiation.

The example's citation count is not a minimum for every consumer product. Portable
schema, citation and illustration refusal tests remain in test_spec_guards.py.
"""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_view_the_example_is_a_frame_of_the_problem_space_with_sourced_links():
    data = json.loads((ROOT / "content/executive.json").read_text(encoding="utf-8"))
    assert set(data["illustrations"]) == {"pain", "situation", "proposal"}
    assert [c["c"]["en"] for c in data["proposal"]["four_cs"]] == ["Choice", "Context", "Cost", "Control"]
    assert len(data["sources"]) >= 8
    assert all(s["url"].startswith("https://") for s in data["sources"])
    for old in ("executive", "organisation", "initiative", "why_now", "vision", "outcomes", "dialogue", "four_cs"):
        assert old not in data, old
