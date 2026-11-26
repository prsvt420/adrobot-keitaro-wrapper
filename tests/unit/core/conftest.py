from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from src.core.settings import Settings


@pytest.fixture
def logging_module(
    settings_class: type[Settings],
) -> ModuleType:
    """Import logging configuration after isolating app settings."""
    return import_module(name="src.core.logging")
