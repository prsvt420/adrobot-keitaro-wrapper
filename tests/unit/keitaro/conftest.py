from __future__ import annotations

from collections.abc import AsyncIterator
from functools import partial
from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient, MockTransport, Response
from pydantic import HttpUrl, SecretStr

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings
    from src.keitaro import KeitaroClient

API_BASE_URL: str = "https://keitaro.invalid/admin_api/v1"
API_KEY: str = "keitaro-client-tests-only"


@pytest.fixture
def keitaro_client_module(
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
) -> ModuleType:
    """Import the client with isolated credentials and an inert API URL."""
    module: ModuleType = import_module(name="src.keitaro.keitaro_client")
    settings: AppSettings = app_settings_class(
        _env_file=None,
        keitaro_api_base_url=HttpUrl(API_BASE_URL),
        keitaro_api_key=SecretStr(API_KEY),
    )
    monkeypatch.setattr(target=module, name="app_settings", value=settings)
    return module


@pytest.fixture
def request_handler() -> MagicMock:
    """Handle outbound HTTP requests entirely in memory."""
    return MagicMock(return_value=Response(status_code=200, json=[]))


@pytest.fixture
def http_client_factory(
    keitaro_client_module: ModuleType,
    request_handler: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> MagicMock:
    """Keep real HTTPX serialization while replacing network transport."""
    factory: MagicMock = MagicMock(
        side_effect=partial(
            AsyncClient, transport=MockTransport(handler=request_handler)
        )
    )
    monkeypatch.setattr(
        target=keitaro_client_module, name="AsyncClient", value=factory
    )
    return factory


@pytest.fixture
async def keitaro_client(
    keitaro_client_module: ModuleType,
    http_client_factory: MagicMock,
) -> AsyncIterator[KeitaroClient]:
    """Close each client after a test, including failed assertions."""
    client: KeitaroClient = keitaro_client_module.KeitaroClient()
    try:
        yield client
    finally:
        await client.aclose()
