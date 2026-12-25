"""Plants for the guard over the wiki's mathematics (ADR-0056): each form GitHub's Markdown changes is written into a
throwaway page and the guard is run on it as CI runs it."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[2] / "scripts" / "check_wiki_math.py"
GOOD = """# A page

The bound `$HOME` is code, 5 USD is money, and $`\\lvert u_i - v_i \\rvert \\le \\varepsilon`$ is a formula.

```math
\\begin{aligned}
a &= b \\,,
\\\\ c &= d \\\\[2pt]
\\end{aligned}
```

| symbol | meaning |
|---|---|
| $`\\lvert P \\rvert`$ | the size of a region |

```sh
echo $PATH $$
```
"""


def run(root: Path, page: str) -> subprocess.CompletedProcess[str]:
    target = root / "docs" / "methodologies" / "01_page.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return subprocess.run([sys.executable, str(GUARD), str(root)], capture_output=True, text=True, encoding="utf-8")


def test_the_two_accepted_forms_pass(tmp_path: Path) -> None:
    result = run(tmp_path, GOOD)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK, 3 formulas on 1 pages" in result.stdout


@pytest.mark.parametrize(
    ("planted", "message"),
    [
        ("$$\na = b\n$$", "a dollar block"),
        ("the bound $\\varepsilon$ holds", "a dollar sign outside code"),
        ("it costs $5", "a dollar sign outside code"),
        ("so $`a < b`$ holds", "a bare < or >"),
        ("```math\na > b\n```", "a bare < or >"),
        ("| $`|P|`$ | size |", "a bare | inside a formula"),
        ("```math\n\\begin{aligned}\na &= b \\\\\nc &= d\n\\end{aligned}\n```", "a row break ends the line"),
        ("in $`\\R`$ the value", "\\R is not defined"),
        ("```math\n\\norm{u} \\le 1\n```", "\\norm is not defined"),
        ("```math\na = b \\label{eq:x}\n```", "\\label is not defined"),
        ("```math\na = b", "never closes"),
    ],
)
def test_a_form_that_github_changes_is_refused(tmp_path: Path, planted: str, message: str) -> None:
    result = run(tmp_path, GOOD + "\n" + planted + "\n")
    assert result.returncode == 1, result.stdout + result.stderr
    assert message in result.stdout
    assert "docs/methodologies/01_page.md:" in result.stdout


def test_a_command_that_begins_like_a_macro_is_not_one(tmp_path: Path) -> None:
    page = GOOD + "\n$`a \\Rightarrow b, \\operatorname{median}(x), \\normalsize y`$\n"
    assert run(tmp_path, page).returncode == 0


def test_a_tree_without_pages_fails(tmp_path: Path) -> None:
    result = subprocess.run([sys.executable, str(GUARD), str(tmp_path)], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 1
    assert "no Markdown page" in result.stdout
