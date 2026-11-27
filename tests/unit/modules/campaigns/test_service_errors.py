from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest
from httpx import ConnectError

if TYPE_CHECKING:
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError
    from src.integrations.keitaro.schemas import KeitaroCampaignResponseSchema
    from src.modules.campaigns.service import CampaignService


@pytest.mark.anyio
async def test_campaign_service_reports_missing_offer_before_creation(
    campaign_service: CampaignService,
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
) -> None:
    """Identify a missing offer without creating upstream resources."""
    upstream_error: KeitaroHTTPError = (
        campaign_service_module.KeitaroHTTPError(status_code=404)
    )
    keitaro_client_mock.get_offer.side_effect = upstream_error

    with pytest.raises(
        expected_exception=campaign_service_module.OfferNotFoundError
    ) as exception_info:
        await campaign_service.create_campaign(
            campaign_name="Campaign", geo_country="RU", offer_id=902
        )

    assert exception_info.value.offer_id == 902
    assert str(exception_info.value) == "Offer 902 was not found."
    assert exception_info.value.__cause__ is upstream_error
    keitaro_client_mock.get_offer.assert_awaited_once_with(offer_id=902)
    assert [
        method_call[0] for method_call in keitaro_client_mock.method_calls
    ] == ["get_offer"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method_name", "status_code"),
    argvalues=[
        ("get_offer", 401),
        ("get_offer", 500),
        ("create_campaign", 404),
    ],
)
async def test_campaign_service_preserves_other_upstream_http_errors(
    campaign_service: CampaignService,
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
    failed_method_name: str,
    status_code: int,
) -> None:
    """Keep upstream HTTP failures distinct from a missing offer."""
    upstream_error: KeitaroHTTPError = (
        campaign_service_module.KeitaroHTTPError(status_code=status_code)
    )
    failed_method: AsyncMock = getattr(keitaro_client_mock, failed_method_name)
    failed_method.side_effect = upstream_error

    with pytest.raises(
        expected_exception=campaign_service_module.KeitaroHTTPError
    ) as exception_info:
        await campaign_service.create_campaign(
            campaign_name="Campaign", geo_country="RU", offer_id=902
        )

    assert exception_info.value is upstream_error
    failed_method.assert_awaited_once()
    keitaro_client_mock.create_stream.assert_not_awaited()
    keitaro_client_mock.delete_campaign.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method_name", "expected_methods"),
    argvalues=[
        ("get_offer", ["get_offer"]),
        ("create_campaign", ["get_offer", "create_campaign"]),
    ],
)
async def test_campaign_service_preserves_errors_before_campaign_creation(
    campaign_service: CampaignService,
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
    failed_method_name: str,
    expected_methods: list[str],
) -> None:
    """Stop on upstream failures without deleting an uncreated campaign."""
    original_error: KeitaroClientError = (
        campaign_service_module.KeitaroClientError("Keitaro unavailable.")
    )
    original_cause: ConnectError = ConnectError("Connection failed.")
    original_error.__cause__ = original_cause
    failed_method: AsyncMock = getattr(keitaro_client_mock, failed_method_name)
    failed_method.side_effect = original_error

    with pytest.raises(
        expected_exception=campaign_service_module.KeitaroClientError
    ) as exception_info:
        await campaign_service.create_campaign(
            campaign_name="Campaign", geo_country="RU", offer_id=902
        )

    assert exception_info.value is original_error
    assert original_error.__cause__ is original_cause
    keitaro_client_mock.get_offer.assert_awaited_once_with(offer_id=902)
    failed_method.assert_awaited_once()
    keitaro_client_mock.create_stream.assert_not_awaited()
    keitaro_client_mock.delete_campaign.assert_not_awaited()
    assert [
        method_call[0] for method_call in keitaro_client_mock.method_calls
    ] == expected_methods


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="failed_stream_number", argvalues=[1, 2])
async def test_campaign_service_rolls_back_after_stream_failure(
    campaign_service: CampaignService,
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
    campaign_response: KeitaroCampaignResponseSchema,
    failed_stream_number: int,
) -> None:
    """Delete the newly created campaign when either stream cannot be saved."""
    creation_error: KeitaroClientError = (
        campaign_service_module.KeitaroClientError("Stream creation failed.")
    )
    original_cause: ConnectError = ConnectError("Connection failed.")
    creation_error.__cause__ = original_cause
    keitaro_client_mock.create_stream.side_effect = [
        *([None] * (failed_stream_number - 1)),
        creation_error,
    ]

    with pytest.raises(
        expected_exception=campaign_service_module.KeitaroClientError
    ) as exception_info:
        await campaign_service.create_campaign(
            campaign_name="Campaign", geo_country="RU", offer_id=902
        )

    assert exception_info.value is creation_error
    assert creation_error.__cause__ is original_cause
    assert keitaro_client_mock.create_stream.await_count == (
        failed_stream_number
    )
    keitaro_client_mock.delete_campaign.assert_awaited_once_with(
        campaign_id=campaign_response.id
    )
    assert [
        method_call[0] for method_call in keitaro_client_mock.method_calls
    ] == [
        "get_offer",
        "create_campaign",
        *(["create_stream"] * failed_stream_number),
        "delete_campaign",
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="failed_stream_number", argvalues=[1, 2])
async def test_campaign_service_preserves_creation_error_when_rollback_fails(
    campaign_service: CampaignService,
    campaign_service_module: ModuleType,
    keitaro_client_mock: AsyncMock,
    campaign_response: KeitaroCampaignResponseSchema,
    failed_stream_number: int,
) -> None:
    """Retain the creation failure and identify a campaign needing cleanup."""
    creation_error: KeitaroClientError = (
        campaign_service_module.KeitaroClientError("Stream creation failed.")
    )
    cleanup_error: KeitaroClientError = (
        campaign_service_module.KeitaroClientError("Campaign deletion failed.")
    )
    original_cause: ConnectError = ConnectError("Connection failed.")
    creation_error.__cause__ = original_cause
    keitaro_client_mock.create_stream.side_effect = [
        *([None] * (failed_stream_number - 1)),
        creation_error,
    ]
    keitaro_client_mock.delete_campaign.side_effect = cleanup_error

    with pytest.raises(
        expected_exception=campaign_service_module.KeitaroClientError
    ) as exception_info:
        await campaign_service.create_campaign(
            campaign_name="Campaign", geo_country="RU", offer_id=902
        )

    assert exception_info.value is creation_error
    assert creation_error.__cause__ is original_cause
    assert any(
        str(campaign_response.id) in note and str(cleanup_error) in note
        for note in creation_error.__notes__
    )
    keitaro_client_mock.delete_campaign.assert_awaited_once_with(
        campaign_id=campaign_response.id
    )
    assert [
        method_call[0] for method_call in keitaro_client_mock.method_calls
    ] == [
        "get_offer",
        "create_campaign",
        *(["create_stream"] * failed_stream_number),
        "delete_campaign",
    ]
