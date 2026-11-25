from __future__ import annotations

import os
from importlib import import_module
from logging import config
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings


@pytest.fixture(autouse=True)
def _isolate_settings_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Keep unit tests independent from local configuration."""
    monkeypatch.chdir(tmp_path)
    for name in tuple(os.environ):
        normalized_name = name.upper()
        if normalized_name.startswith(("APP_", "KEITARO_")) or (
            normalized_name == "LOG_LEVEL"
        ):
            monkeypatch.delenv(name)


@pytest.fixture
def app_settings_class(
    monkeypatch: pytest.MonkeyPatch,
    _isolate_settings_environment: None,
) -> type[AppSettings]:
    """Import settings with a temporary placeholder API key."""
    with monkeypatch.context() as bootstrap:
        bootstrap.setenv("KEITARO_API_KEY", "pytest-bootstrap-key")
        from src.config.app_settings import AppSettings

    return AppSettings


@pytest.fixture
def main_module(
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
) -> ModuleType:
    """Import the ASGI entry point without replacing pytest handlers."""
    with monkeypatch.context() as logging_patch:
        logging_patch.setattr(
            target=config, name="dictConfig", value=MagicMock()
        )
        return import_module(name="src.main")
