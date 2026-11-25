from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings


@pytest.fixture
def logging_config_module(
    app_settings_class: type[AppSettings],
) -> ModuleType:
    """Import logging configuration after isolating app settings."""
    return import_module(name="src.config.logging_config")
