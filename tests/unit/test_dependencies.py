from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI, Request

if TYPE_CHECKING:
    from src.keitaro import KeitaroClient
    from src.services import CampaignService


@pytest.mark.anyio
async def test_provide_keitaro_client_returns_the_request_app_client(
    dependencies_module: ModuleType,
) -> None:
    """Return each application's existing client without managing its life."""
    first_client: AsyncMock = AsyncMock(spec=dependencies_module.KeitaroClient)
    second_client: AsyncMock = AsyncMock(
        spec=dependencies_module.KeitaroClient
    )
    for expected_client in (first_client, second_client):
        app: FastAPI = FastAPI()
        app.state.keitaro_client = expected_client
        request: Request = Request(scope={"type": "http", "app": app})

        client: KeitaroClient = (
            await dependencies_module.provide_keitaro_client(request=request)
        )

        assert client is expected_client
        assert expected_client.mock_calls == []


@pytest.mark.anyio
async def test_provide_campaign_service_passes_the_injected_client(
    dependencies_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Build a service with the supplied client and return that instance."""
    client_mock: AsyncMock = AsyncMock(spec=dependencies_module.KeitaroClient)
    service_mock: MagicMock = MagicMock(
        spec=dependencies_module.CampaignService
    )
    service_factory: MagicMock = MagicMock(return_value=service_mock)
    monkeypatch.setattr(
        target=dependencies_module,
        name="CampaignService",
        value=service_factory,
    )

    service: CampaignService = (
        await dependencies_module.provide_campaign_service(
            keitaro_client=client_mock
        )
    )

    assert service is service_mock
    service_factory.assert_called_once_with(keitaro_client=client_mock)
    assert client_mock.mock_calls == []
