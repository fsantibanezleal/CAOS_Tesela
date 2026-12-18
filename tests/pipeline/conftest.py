"""Shared fixtures of the pipeline tests: a data root and a models root in a temporary directory (a stage that
forgets them stops with a message naming the variable instead of writing next to the repository), and the synthetic
case baked once per module through every stage."""
from __future__ import annotations

from pathlib import Path

import pytest

from pipeline import fixtures


@pytest.fixture
def data_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    data, models = tmp_path / "data-root", tmp_path / "models-root"
    data.mkdir()
    models.mkdir()
    monkeypatch.setenv("CAOS_DATA_ROOT", str(data))
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(models))
    return {"data": data, "models": models}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> fixtures.World:
    """The synthetic case ``fx-grid`` baked through ingest planning, preprocess, evaluate, export and readiness in a
    sandbox (never ``data/`` or ``models/``)."""
    return fixtures.sandbox(tmp_path_factory.mktemp("world"))
