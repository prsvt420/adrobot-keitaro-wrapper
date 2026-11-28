from __future__ import annotations

import os
from collections.abc import AsyncIterator
from importlib import import_module
from logging import config
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

if TYPE_CHECKING:
    from src.core.settings import Settings


@pytest.fixture(autouse=True)
def _isolate_settings_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Keep unit tests independent from local configuration."""
    monkeypatch.chdir(tmp_path)
    for name in tuple(os.environ):
        normalized_name: str = name.upper()
        if normalized_name.startswith(("APP_", "KEITARO_", "DATABASE_")) or (
            normalized_name == "LOG_LEVEL"
        ):
            monkeypatch.delenv(name)


@pytest.fixture
def settings_class(
    monkeypatch: pytest.MonkeyPatch,
    _isolate_settings_environment: None,
) -> type[Settings]:
    """Import settings with a temporary placeholder API key."""
    with monkeypatch.context() as bootstrap:
        bootstrap.setenv("KEITARO_API_KEY", "pytest-bootstrap-key")
        from src.core.settings import Settings

    return Settings


@pytest.fixture
def keitaro_dependencies_module(
    settings_class: type[Settings],
) -> ModuleType:
    """Import Keitaro providers after isolating application settings."""
    return import_module(name="src.integrations.keitaro.dependencies")


@pytest.fixture
def campaign_dependencies_module(
    settings_class: type[Settings],
) -> ModuleType:
    """Import campaign providers after isolating application settings."""
    return import_module(name="src.modules.campaigns.dependencies")


@pytest.fixture
def campaign_repository_mock(
    campaign_dependencies_module: ModuleType,
) -> MagicMock:
    """Keep campaign state storage independent from PostgreSQL."""
    repository: MagicMock = MagicMock(
        spec=campaign_dependencies_module.CampaignRepository
    )
    repository.get_offer_states.return_value = []
    repository.replace_offer_states.return_value = None
    return repository


@pytest.fixture
def main_module(
    settings_class: type[Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> ModuleType:
    """Import the ASGI entry point without replacing pytest handlers."""
    with monkeypatch.context() as logging_patch:
        logging_patch.setattr(
            target=config, name="dictConfig", value=MagicMock()
        )
        return import_module(name="src.main")


@pytest.fixture
def database_engine_factory_mock(
    main_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> MagicMock:
    """Replace lifespan engine construction without opening a connection."""
    engine_mock: MagicMock = MagicMock(spec=AsyncEngine)
    factory_mock: MagicMock = MagicMock(
        spec=main_module.create_database_engine,
        return_value=engine_mock,
    )
    monkeypatch.setattr(
        target=main_module,
        name="create_database_engine",
        value=factory_mock,
    )
    return factory_mock


@pytest.fixture
def database_session_factory_mock(
    main_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> MagicMock:
    """Keep the lifespan session factory independent from a real database."""
    factory_mock: MagicMock = MagicMock(
        spec=main_module.create_database_session_factory,
        return_value=MagicMock(spec=async_sessionmaker),
    )
    monkeypatch.setattr(
        target=main_module,
        name="create_database_session_factory",
        value=factory_mock,
    )
    return factory_mock


@pytest.fixture
def http_app(
    main_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> FastAPI:
    """Create an application without replacing pytest logging handlers."""
    monkeypatch.setattr(
        target=main_module, name="configure_logging", value=MagicMock()
    )
    app: FastAPI = main_module.create_app()
    return app


@pytest.fixture
async def http_client(http_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Send HTTP requests directly to the ASGI application."""
    async with AsyncClient(
        transport=ASGITransport(app=http_app), base_url="http://test"
    ) as client:
        yield client
