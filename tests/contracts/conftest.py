"""The synthetic case baked once per module in a sandbox, for the contract tests that read a fresh bake."""
from __future__ import annotations

from pathlib import Path

import pytest
from pipeline import fixtures


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> fixtures.World:
    return fixtures.sandbox(tmp_path_factory.mktemp("world"))


@pytest.fixture
def data_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    data, models = tmp_path / "data-root", tmp_path / "models-root"
    data.mkdir()
    models.mkdir()
    monkeypatch.setenv("CAOS_DATA_ROOT", str(data))
    monkeypatch.setenv("CAOS_MODELS_ROOT", str(models))
    return {"data": data, "models": models}
