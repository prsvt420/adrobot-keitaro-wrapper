from __future__ import annotations

from logging import ERROR, LogRecord
from typing import Any
from unittest.mock import AsyncMock, call

import pytest
from httpx import AsyncClient, HTTPStatusError, ReadTimeout, Request, Response

CAMPAIGN_URL: str = "/api/v1/campaigns"
LOGGER_NAME: str = "src.modules.campaigns.router"


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("params", "offset", "limit"),
    argvalues=[
        ({}, None, None),
        ({"offset": "0"}, 0, None),
        ({"limit": "10001"}, None, 10001),
        ({"offset": "10", "limit": "25"}, 10, 25),
    ],
)
async def test_get_campaigns_returns_public_list_with_requested_pagination(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    params: dict[str, str],
    offset: int | None,
    limit: int | None,
) -> None:
    """Pass pagination through the service and expose only public fields."""
    from src.integrations.keitaro.schemas import KeitaroCampaignResponseSchema

    campaign_router_client.get_campaigns.return_value = [
        KeitaroCampaignResponseSchema.model_validate(
            obj={
                "id": 401,
                "name": "Campaign A",
                "alias": "campaign-a",
                "notes": "Internal campaign notes",
                "upstream_only": {"debug": True},
            }
        ),
        KeitaroCampaignResponseSchema(id=402, name="Campaign B", alias=None),
    ]

    response: Response = await http_client.get(
        url=CAMPAIGN_URL,
        params=params,
        headers={"X-Request-ID": "campaign-list-request"},
    )

    assert response.status_code == 200
    assert response.json() == [
        {"id": 401, "name": "Campaign A", "alias": "campaign-a"},
        {"id": 402, "name": "Campaign B", "alias": None},
    ]
    assert response.headers["X-Request-ID"] == "campaign-list-request"
    campaign_router_client.get_campaigns.assert_awaited_once_with(
        offset=offset, limit=limit
    )
    assert campaign_router_client.mock_calls == [
        call.get_campaigns(offset=offset, limit=limit)
    ]


@pytest.mark.anyio
async def test_get_campaigns_returns_empty_list(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
) -> None:
    """Return an empty catalog as a successful bare list."""
    campaign_router_client.get_campaigns.return_value = []

    response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 200
    assert response.json() == []
    campaign_router_client.get_campaigns.assert_awaited_once_with(
        offset=None, limit=None
    )
    assert campaign_router_client.mock_calls == [
        call.get_campaigns(offset=None, limit=None)
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="params",
    argvalues=[
        {"offset": "-1"},
        {"offset": "invalid"},
        {"limit": "0"},
        {"limit": "-1"},
        {"limit": "invalid"},
    ],
)
async def test_get_campaigns_rejects_invalid_pagination_without_api_calls(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    params: dict[str, str],
) -> None:
    """Reject invalid query values before reading upstream campaigns."""
    response: Response = await http_client.get(url=CAMPAIGN_URL, params=params)

    assert response.status_code == 422
    details: list[dict[str, Any]] = response.json()["detail"]
    assert len(details) == 1
    assert details[0]["loc"] == ["query", next(iter(params))]
    assert campaign_router_client.mock_calls == []


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="status_code", argvalues=[None, 401, 404])
async def test_get_campaigns_reports_upstream_failures_as_gateway_errors(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
    status_code: int | None,
) -> None:
    """Keep upstream errors private and preserve their diagnostic cause."""
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError

    request: Request = Request(
        method="GET", url="https://keitaro.invalid/admin_api/v1/campaigns"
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
    campaign_router_client.get_campaigns.side_effect = error

    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        response: Response = await http_client.get(url=CAMPAIGN_URL)

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    campaign_router_client.get_campaigns.assert_awaited_once_with(
        offset=None, limit=None
    )
    assert campaign_router_client.mock_calls == [
        call.get_campaigns(offset=None, limit=None)
    ]
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == LOGGER_NAME
    ]
    assert len(records) == 1
    assert records[0].__dict__["event"] == "campaigns_retrieval_failed"
    assert records[0].exc_info is not None
    assert records[0].exc_info[1] is error
    assert error.__cause__ is original_cause


@pytest.mark.anyio
async def test_openapi_documents_campaign_list_and_pagination(
    http_client: AsyncClient,
) -> None:
    """Document a public list and optional pagination without extra limits."""
    response: Response = await http_client.get(url="/openapi.json")

    assert response.status_code == 200
    schema: dict[str, Any] = response.json()
    operation: dict[str, Any] = schema["paths"][CAMPAIGN_URL]["get"]
    assert operation["tags"] == ["campaigns"]
    assert {"200", "422", "502"} <= set(operation["responses"])
    parameters: dict[str, dict[str, Any]] = {
        item["name"]: item for item in operation["parameters"]
    }
    assert set(parameters) == {"offset", "limit"}
    for name in ("offset", "limit"):
        parameter: dict[str, Any] = parameters[name]
        assert parameter["in"] == "query"
        assert parameter["required"] is False
        assert parameter["schema"].get("default") is None
        integer_schema: dict[str, Any] = next(
            variant
            for variant in parameter["schema"]["anyOf"]
            if variant.get("type") == "integer"
        )
        assert "maximum" not in integer_schema
        if name == "offset":
            assert integer_schema["minimum"] == 0
        else:
            assert integer_schema["exclusiveMinimum"] == 0

    response_schema: dict[str, Any] = operation["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    assert response_schema["type"] == "array"
    item_ref: str = response_schema["items"]["$ref"]
    item_schema: dict[str, Any] = schema["components"]["schemas"][
        item_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(item_schema["properties"]) == {"id", "name", "alias"}
