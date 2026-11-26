from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings


@pytest.fixture
def keitaro_schemas_module(
    app_settings_class: type[AppSettings],
) -> ModuleType:
    """Import Keitaro schemas with isolated application settings."""
    return import_module(name="src.keitaro.schemas")
