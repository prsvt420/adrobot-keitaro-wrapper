from collections.abc import AsyncIterator
from types import ModuleType
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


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
