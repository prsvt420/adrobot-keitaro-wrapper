from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest
from pydantic import HttpUrl, SecretStr

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings
    from src.keitaro.schemas import KeitaroCampaignResponseSchema
    from src.services import CampaignService


@pytest.fixture
def service_settings(app_settings_class: type[AppSettings]) -> AppSettings:
    """Use distinct configuration values without reading a local dotenv."""
    return app_settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr("campaign-service-tests-only"),
        keitaro_campaign_prefix="test_service_campaign_",
        keitaro_default_domain_id=101,
        keitaro_default_group_id=202,
        keitaro_default_traffic_source_id=303,
        keitaro_geo_redirect_url=HttpUrl("https://redirect.invalid/geo"),
    )


@pytest.fixture
def campaign_service_module(
    service_settings: AppSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> ModuleType:
    """Import the service after settings isolation and inject test settings."""
    module: ModuleType = import_module(name="src.services.campaign_service")
    monkeypatch.setattr(
        target=module, name="app_settings", value=service_settings
    )
    return module


@pytest.fixture
def campaign_response(
    campaign_service_module: ModuleType,
) -> KeitaroCampaignResponseSchema:
    """Return the campaign entity supplied by the upstream client."""
    response: KeitaroCampaignResponseSchema = (
        campaign_service_module.KeitaroCampaignResponseSchema(
            id=401, name="Campaign returned by Keitaro", alias="generated"
        )
    )
    return response


@pytest.fixture
def keitaro_client_mock(
    campaign_service_module: ModuleType,
    campaign_response: KeitaroCampaignResponseSchema,
) -> AsyncMock:
    """Replace all Keitaro operations with isolated asynchronous mocks."""
    from src.keitaro.schemas import (
        KeitaroOfferResponseSchema,
        KeitaroStreamResponseSchema,
    )

    client: AsyncMock = AsyncMock(spec=campaign_service_module.KeitaroClient)
    client.get_offer.return_value = KeitaroOfferResponseSchema(
        id=902, name="Offer"
    )
    client.create_campaign.return_value = campaign_response
    client.create_stream.side_effect = [
        KeitaroStreamResponseSchema(
            id=501, campaign_id=401, name="Geo stream"
        ),
        KeitaroStreamResponseSchema(id=502, campaign_id=401, name="Offers"),
    ]
    client.delete_campaign.return_value = None
    return client


@pytest.fixture
def campaign_service(
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
) -> CampaignService:
    """Create the service without constructing an HTTP client."""
    service: CampaignService = campaign_service_module.CampaignService(
        keitaro_client=keitaro_client_mock
    )
    return service
