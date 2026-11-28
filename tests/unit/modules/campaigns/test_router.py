from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient, Response

if TYPE_CHECKING:
    from src.integrations.keitaro.schemas import (
        KeitaroCreateCampaignRequestSchema,
        KeitaroCreateStreamRequestSchema,
    )

CAMPAIGN_URL: str = "/api/v1/campaigns"
CAMPAIGN_JSON: dict[str, str | int] = {
    "campaign_name": "Campaign",
    "geo_country": "RU",
    "offer_id": 902,
}


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="alias", argvalues=["generated", None])
async def test_create_campaign_returns_public_result(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    alias: str | None,
) -> None:
    """Create both streams from normalized input and return public fields."""
    campaign_router_client.create_campaign.return_value.alias = alias
    campaign_router_client.create_campaign.return_value.upstream_only = (
        "internal-data"
    )

    response: Response = await http_client.post(
        url=CAMPAIGN_URL,
        json={
            "campaign_name": "  Campaign  ",
            "geo_country": " ru ",
            "offer_id": 902,
        },
        headers={"X-Request-ID": "campaign-request"},
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 401,
        "name": "Campaign returned by Keitaro",
        "alias": alias,
    }
    assert response.headers["X-Request-ID"] == "campaign-request"
    campaign_router_client.get_offer.assert_awaited_once_with(offer_id=902)
    campaign_router_client.create_campaign.assert_awaited_once()
    campaign_request: KeitaroCreateCampaignRequestSchema = (
        campaign_router_client.create_campaign.await_args.kwargs["json"]
    )
    assert campaign_request.name == "test_service_campaign_Campaign"
    assert campaign_router_client.create_stream.await_count == 2
    geo_request: KeitaroCreateStreamRequestSchema = (
        campaign_router_client.create_stream.await_args_list[0].kwargs["json"]
    )
    offer_request: KeitaroCreateStreamRequestSchema = (
        campaign_router_client.create_stream.await_args_list[1].kwargs["json"]
    )
    assert geo_request.filters is not None
    assert geo_request.filters[0].payload == ["RU"]
    assert offer_request.offers is not None
    assert offer_request.offers[0].offer_id == 902
    campaign_router_client.delete_campaign.assert_not_awaited()
    campaign_router_client.aclose.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="payload",
    argvalues=[
        {},
        {**CAMPAIGN_JSON, "campaign_name": " \t "},
        {**CAMPAIGN_JSON, "geo_country": "RUS"},
        {**CAMPAIGN_JSON, "geo_country": "РФ"},
        {**CAMPAIGN_JSON, "offer_id": 0},
        {**CAMPAIGN_JSON, "offer_id": "invalid"},
        {**CAMPAIGN_JSON, "unexpected": True},
        [],
    ],
)
async def test_create_campaign_rejects_invalid_request_without_api_calls(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    payload: object,
) -> None:
    """Reject invalid bodies before reading or changing upstream data."""
    response: Response = await http_client.post(url=CAMPAIGN_URL, json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert campaign_router_client.mock_calls == []


@pytest.mark.anyio
async def test_create_campaign_returns_not_found_for_missing_offer(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
) -> None:
    """Identify an absent selected offer without creating a campaign."""
    from src.integrations.keitaro import KeitaroHTTPError

    campaign_router_client.get_offer.side_effect = KeitaroHTTPError(
        status_code=404
    )

    response: Response = await http_client.post(
        url=CAMPAIGN_URL, json=CAMPAIGN_JSON
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Offer 902 was not found."}
    campaign_router_client.get_offer.assert_awaited_once_with(offer_id=902)
    campaign_router_client.create_campaign.assert_not_awaited()
    campaign_router_client.create_stream.assert_not_awaited()
    campaign_router_client.delete_campaign.assert_not_awaited()


@pytest.mark.anyio
async def test_openapi_documents_campaign_creation(
    http_client: AsyncClient,
) -> None:
    """Document the versioned endpoint and its public response contracts."""
    response: Response = await http_client.get(url="/openapi.json")

    assert response.status_code == 200
    schema: dict[str, Any] = response.json()
    operation: dict[str, Any] = schema["paths"][CAMPAIGN_URL]["post"]
    assert operation["tags"] == ["campaigns"]
    assert {"201", "404", "422", "502"} <= set(operation["responses"])
    response_ref: str = operation["responses"]["201"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    response_schema: dict[str, Any] = schema["components"]["schemas"][
        response_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(response_schema["properties"]) == {"id", "name", "alias"}


@pytest.mark.anyio
async def test_liveness_stays_outside_the_versioned_api(
    http_client: AsyncClient,
) -> None:
    """Keep liveness available at the established application path."""
    response: Response = await http_client.get(url="/livez")
    versioned_response: Response = await http_client.get(url="/api/v1/livez")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert versioned_response.status_code == 404
