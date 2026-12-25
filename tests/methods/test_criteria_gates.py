"""Every criterion the matrix can carry is either a guarantee that a method gate requires met, or one declared as reported
and not gated, which the matrix must state and no page or document may claim while it is missed."""
from __future__ import annotations

from pathlib import Path

from conftest import GATED, REPORTED, claim_lines, criterion_problems

from pipeline.stages import export

HERE = Path(__file__).resolve().parent


def emitted() -> set[str]:
    return {c["id"] for c in export.criteria([], [])}


def criterion(cid: str, met: bool, es: str = "Medido.") -> dict:
    return {"id": cid, "met": met, "measured": {"en": "Measured.", "es": es}}


def test_every_criterion_is_gated_or_declared_as_reported_and_no_other() -> None:
    gated = [cid for ids in GATED.values() for cid in ids]
    reported = [cid for cid, _ in REPORTED]
    assert sorted(gated + reported) == sorted(emitted()), "an id is in neither list, in both, twice, or no longer emitted"
    assert all(reason for _, reason in REPORTED)


def test_every_gated_row_has_a_gate() -> None:
    source = "".join(p.read_text(encoding="utf-8") for p in sorted(HERE.glob("test_*.py")) if p.name != Path(__file__).name)
    assert [row for row in GATED if f'"{row}"' not in source] == []


def test_a_guarantee_must_be_met_and_a_reported_criterion_only_stated(tmp_path) -> None:
    matrix = {"criteria": [criterion("g", False), criterion("r", False)]}
    assert criterion_problems(matrix, met=("g",), root=tmp_path) == ["criterion 'g' is not met: Measured."]
    assert criterion_problems(matrix, stated=("r",), root=tmp_path) == []
    assert criterion_problems(matrix, met=("x",), stated=("y",), root=tmp_path) == [
        "the committed matrix has no criterion 'x'", "the committed matrix has no criterion 'y'"]
    assert criterion_problems({"criteria": [criterion("r", False, es="")]}, stated=("r",), root=tmp_path) == [
        "criterion 'r' has no measured sentence in both languages"]


def test_a_missed_criterion_that_a_page_or_a_document_claims_fails(tmp_path) -> None:
    page, doc = tmp_path / "frontend" / "src" / "pages" / "A.tsx", tmp_path / "docs" / "a.md"
    for path, text in ((page, "const shown = 'r'\n"), (doc, "The criterion `r` is met.\nThe criterion `r` is declared.\n"
                                                        "The criterion `r` is not met.\n")):
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    assert claim_lines(tmp_path, "r") == ["docs/a.md:1", "frontend/src/pages/A.tsx:1"]
    assert claim_lines(tmp_path, "rr") == []
    assert criterion_problems({"criteria": [criterion("r", False)]}, stated=("r",), root=tmp_path) == [
        "criterion 'r' is missed and claimed at docs/a.md:1", "criterion 'r' is missed and claimed at frontend/src/pages/A.tsx:1"]
    assert criterion_problems({"criteria": [criterion("r", True)]}, stated=("r",), root=tmp_path) == []


def test_the_reported_criteria_are_stated_and_not_claimed(committed) -> None:
    problems = criterion_problems(committed, stated=tuple(cid for cid, _ in REPORTED))
    assert not problems, "\n".join(problems)
