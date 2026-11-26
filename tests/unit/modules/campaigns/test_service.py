from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, call

import pytest

if TYPE_CHECKING:
    from src.integrations.keitaro.schemas import (
        KeitaroCampaignResponseSchema,
        KeitaroCreateCampaignRequestSchema,
        KeitaroCreateStreamRequestSchema,
    )
    from src.modules.campaigns.service import CampaignService


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("campaign_name", "geo_country", "expected_name", "expected_geo"),
    argvalues=[
        (
            "  Campaign  ",
            " ru ",
            "test_service_campaign_Campaign",
            "RU",
        ),
        (
            " test_service_campaign_Campaign ",
            " de ",
            "test_service_campaign_Campaign",
            "DE",
        ),
    ],
    ids=["add-prefix", "preserve-prefix"],
)
async def test_create_campaign_configures_campaign_and_ordered_streams(
    campaign_service: CampaignService,
    keitaro_client_mock: AsyncMock,
    campaign_response: KeitaroCampaignResponseSchema,
    campaign_name: str,
    geo_country: str,
    expected_name: str,
    expected_geo: str,
) -> None:
    """Create both streams using normalized input and configured defaults."""
    response: KeitaroCampaignResponseSchema = (
        await campaign_service.create_campaign(
            campaign_name=campaign_name,
            geo_country=geo_country,
            offer_id=902,
        )
    )

    assert response is campaign_response
    keitaro_client_mock.get_offer.assert_awaited_once_with(offer_id=902)
    keitaro_client_mock.create_campaign.assert_awaited_once()
    campaign_request: KeitaroCreateCampaignRequestSchema = (
        keitaro_client_mock.create_campaign.await_args.kwargs["json"]
    )
    assert campaign_request.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    ) == {
        "name": expected_name,
        "domain_id": 101,
        "group_id": 202,
        "traffic_source_id": 303,
    }

    assert keitaro_client_mock.create_stream.await_count == 2
    geo_request: KeitaroCreateStreamRequestSchema = (
        keitaro_client_mock.create_stream.await_args_list[0].kwargs["json"]
    )
    offer_request: KeitaroCreateStreamRequestSchema = (
        keitaro_client_mock.create_stream.await_args_list[1].kwargs["json"]
    )
    assert geo_request.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    ) == {
        "campaign_id": 401,
        "name": f"Geo {expected_geo}",
        "type": "regular",
        "state": "active",
        "schema": "redirect",
        "action_type": "http",
        "action_payload": "https://redirect.invalid/geo",
        "position": 1,
        "filters": [
            {"name": "country", "mode": "accept", "payload": [expected_geo]}
        ],
    }
    assert offer_request.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    ) == {
        "campaign_id": 401,
        "name": "Offers",
        "type": "default",
        "state": "active",
        "schema": "landings",
        "position": 2,
        "offers": [{"offer_id": 902, "share": 100, "state": "active"}],
    }
    assert keitaro_client_mock.mock_calls == [
        call.get_offer(offer_id=902),
        call.create_campaign(json=campaign_request),
        call.create_stream(json=geo_request),
        call.create_stream(json=offer_request),
    ]
    keitaro_client_mock.delete_campaign.assert_not_awaited()
    keitaro_client_mock.aclose.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("campaign_name", "geo_country", "offer_id", "message"),
    argvalues=[
        ("", "RU", 902, "Campaign name must not be empty."),
        (" \t\n", "RU", 902, "Campaign name must not be empty."),
        ("Campaign", "", 902, "Geo must contain two ASCII letters."),
        ("Campaign", " \t", 902, "Geo must contain two ASCII letters."),
        ("Campaign", "R", 902, "Geo must contain two ASCII letters."),
        ("Campaign", "RUS", 902, "Geo must contain two ASCII letters."),
        ("Campaign", "R1", 902, "Geo must contain two ASCII letters."),
        ("Campaign", "РФ", 902, "Geo must contain two ASCII letters."),
        ("Campaign", "RU", 0, "Offer ID must be positive."),
        ("Campaign", "RU", -1, "Offer ID must be positive."),
    ],
)
async def test_create_campaign_rejects_invalid_input_before_client_calls(
    campaign_service: CampaignService,
    keitaro_client_mock: AsyncMock,
    campaign_name: str,
    geo_country: str,
    offer_id: int,
    message: str,
) -> None:
    """Reject invalid input before reading or changing any upstream data."""
    with pytest.raises(expected_exception=ValueError) as exception_info:
        await campaign_service.create_campaign(
            campaign_name=campaign_name,
            geo_country=geo_country,
            offer_id=offer_id,
        )

    assert str(exception_info.value) == message
    assert keitaro_client_mock.mock_calls == []
