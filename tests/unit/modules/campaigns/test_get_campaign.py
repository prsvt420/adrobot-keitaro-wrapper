from __future__ import annotations

from logging import ERROR, LogRecord
from typing import Any
from unittest.mock import AsyncMock, _Call, call

import pytest
from httpx import AsyncClient, HTTPStatusError, ReadTimeout, Request, Response

CAMPAIGN_URL: str = "/api/v1/campaigns/401"
LOGGER_NAME: str = "src.modules.campaigns.router"


@pytest.mark.anyio
async def test_get_campaign_returns_public_details_in_upstream_order(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
) -> None:
    """Preserve configured streams and shares without exposing metadata."""
    from src.integrations.keitaro.schemas import (
        KeitaroCampaignResponseSchema,
        KeitaroStreamResponseSchema,
    )

    campaign_router_client.get_campaign.return_value = (
        KeitaroCampaignResponseSchema.model_validate(
            obj={
                "id": 401,
                "name": "Campaign",
                "alias": None,
                "notes": "Internal campaign notes",
                "upstream_only": True,
            }
        )
    )
    campaign_router_client.get_campaign_streams.return_value = [
        KeitaroStreamResponseSchema.model_validate(
            obj={
                "id": 502,
                "campaign_id": 401,
                "name": "Offers",
                "type": "default",
                "state": "active",
                "position": 9,
                "schema": "landings",
                "action_payload": "Internal action payload",
                "upstream_only": True,
                "offers": [
                    {
                        "id": 601,
                        "offer_id": 903,
                        "share": 0,
                        "state": None,
                        "upstream_only": True,
                    },
                    {"offer_id": 902, "share": 150, "state": "active"},
                ],
            }
        ),
        KeitaroStreamResponseSchema(
            id=501, campaign_id=401, name="Minimal stream", offers=None
        ),
    ]

    response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 200
    assert response.json() == {
        "id": 401,
        "name": "Campaign",
        "alias": None,
        "streams": [
            {
                "id": 502,
                "name": "Offers",
                "type": "default",
                "state": "active",
                "position": 9,
                "schema": "landings",
                "offer_states": [],
                "offers": [
                    {"offer_id": 903, "share": 0, "state": None},
                    {"offer_id": 902, "share": 150, "state": "active"},
                ],
            },
            {
                "id": 501,
                "name": "Minimal stream",
                "type": None,
                "state": None,
                "position": None,
                "schema": None,
                "offers": [],
                "offer_states": [],
            },
        ],
    }
    campaign_router_client.get_campaign.assert_awaited_once_with(
        campaign_id=401
    )
    campaign_router_client.get_campaign_streams.assert_awaited_once_with(
        campaign_id=401
    )
    assert campaign_router_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_campaign_streams(campaign_id=401),
    ]


@pytest.mark.anyio
async def test_get_campaign_accepts_empty_streams(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    campaign_response: object,
) -> None:
    """Return an existing campaign even when it does not contain streams."""
    campaign_router_client.get_campaign.return_value = campaign_response
    campaign_router_client.get_campaign_streams.return_value = []

    response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 200
    assert response.json() == {
        "id": 401,
        "name": "Campaign returned by Keitaro",
        "alias": "generated",
        "streams": [],
    }
    assert campaign_router_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_campaign_streams(campaign_id=401),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="campaign_id", argvalues=["0", "-1", "invalid", "1.5"]
)
async def test_get_campaign_rejects_invalid_ids_without_api_calls(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    campaign_id: str,
) -> None:
    """Validate identifiers before reading any upstream data."""
    response: Response = await http_client.get(
        url=f"/api/v1/campaigns/{campaign_id}"
    )

    assert response.status_code == 422
    details: list[dict[str, Any]] = response.json()["detail"]
    assert len(details) == 1
    assert details[0]["loc"] == ["path", "campaign_id"]
    assert campaign_router_client.mock_calls == []


@pytest.mark.anyio
async def test_get_campaign_returns_not_found_without_fetching_streams(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
) -> None:
    """Report a missing campaign without reading streams or changing data."""
    from src.integrations.keitaro import KeitaroHTTPError

    campaign_router_client.get_campaign.side_effect = KeitaroHTTPError(
        status_code=404
    )

    response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 404
    assert response.json() == {"detail": "Campaign 401 was not found."}
    campaign_router_client.get_campaign.assert_awaited_once_with(
        campaign_id=401
    )
    assert campaign_router_client.mock_calls == [
        call.get_campaign(campaign_id=401)
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method_name", "status_code"),
    argvalues=[
        ("get_campaign", None),
        ("get_campaign", 401),
        ("get_campaign_streams", None),
        ("get_campaign_streams", 404),
    ],
)
async def test_get_campaign_logs_upstream_failures_as_gateway_errors(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    campaign_response: object,
    caplog: pytest.LogCaptureFixture,
    failed_method_name: str,
    status_code: int | None,
) -> None:
    """Distinguish campaign absence from faults while loading its details."""
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError

    campaign_router_client.get_campaign.return_value = campaign_response
    path: str = (
        "campaigns/401"
        if failed_method_name == "get_campaign"
        else "campaigns/401/streams"
    )
    request: Request = Request(
        method="GET", url=f"https://keitaro.invalid/admin_api/v1/{path}"
    )
    original_cause: ReadTimeout | HTTPStatusError = (
        ReadTimeout("Internal timeout details.", request=request)
        if status_code is None
        else HTTPStatusError(
            "Internal upstream details.",
            request=request,
            response=Response(status_code=status_code, request=request),
        )
    )
    error: KeitaroClientError = (
        KeitaroClientError("Internal timeout details.")
        if status_code is None
        else KeitaroHTTPError(status_code=status_code)
    )
    error.__cause__ = original_cause
    failed_method: AsyncMock = getattr(
        campaign_router_client, failed_method_name
    )
    failed_method.side_effect = error

    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    expected_calls: list[_Call] = [call.get_campaign(campaign_id=401)]
    if failed_method_name == "get_campaign_streams":
        expected_calls.append(call.get_campaign_streams(campaign_id=401))
    assert campaign_router_client.mock_calls == expected_calls
    failed_method.assert_awaited_once_with(campaign_id=401)
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == LOGGER_NAME
    ]
    assert len(records) == 1
    assert records[0].__dict__["event"] == "campaign_retrieval_failed"
    assert records[0].exc_info is not None
    assert records[0].exc_info[1] is error
    assert error.__cause__ is original_cause


@pytest.mark.anyio
async def test_openapi_documents_campaign_details_and_nested_offers(
    http_client: AsyncClient,
) -> None:
    """Document a positive ID and the public nested response contracts."""
    response: Response = await http_client.get(url="/openapi.json")

    assert response.status_code == 200
    schema: dict[str, Any] = response.json()
    operation: dict[str, Any] = schema["paths"][
        "/api/v1/campaigns/{campaign_id}"
    ]["get"]
    assert operation["tags"] == ["campaigns"]
    assert {"200", "404", "422", "502"} <= set(operation["responses"])
    parameter: dict[str, Any] = operation["parameters"][0]
    assert parameter["name"] == "campaign_id"
    assert parameter["in"] == "path"
    assert parameter["required"] is True
    assert parameter["schema"]["type"] == "integer"
    assert parameter["schema"]["exclusiveMinimum"] == 0

    details_ref: str = operation["responses"]["200"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    components: dict[str, Any] = schema["components"]["schemas"]
    details_schema: dict[str, Any] = components[
        details_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(details_schema["properties"]) == {
        "id",
        "name",
        "alias",
        "streams",
    }
    stream_ref: str = details_schema["properties"]["streams"]["items"]["$ref"]
    stream_schema: dict[str, Any] = components[
        stream_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(stream_schema["properties"]) == {
        "id",
        "name",
        "type",
        "state",
        "position",
        "schema",
        "offers",
        "offer_states",
    }
    offer_ref: str = stream_schema["properties"]["offers"]["items"]["$ref"]
    offer_schema: dict[str, Any] = components[
        offer_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(offer_schema["properties"]) == {"offer_id", "share", "state"}
    assert offer_schema["properties"]["share"]["minimum"] == 0
    assert "maximum" not in offer_schema["properties"]["share"]
