from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from httpx import Request, Response
from pydantic import BaseModel, JsonValue

from tests.unit.integrations.keitaro.conftest import API_BASE_URL, API_KEY

if TYPE_CHECKING:
    from src.integrations.keitaro import KeitaroClient
    from src.integrations.keitaro.schemas import KeitaroCampaignResponseSchema


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=(
        "method_name",
        "arguments",
        "http_method",
        "path",
        "response_json",
        "schema_name",
        "query",
    ),
    argvalues=[
        pytest.param(
            "get_campaigns",
            {},
            "GET",
            "campaigns",
            [{"id": 101, "name": "Campaign"}],
            "KeitaroCampaignResponseSchema",
            {},
            id="campaigns",
        ),
        pytest.param(
            "get_campaign",
            {"campaign_id": 101},
            "GET",
            "campaigns/101",
            {"id": 101, "name": "Campaign"},
            "KeitaroCampaignResponseSchema",
            {},
            id="campaign",
        ),
        pytest.param(
            "enable_campaign",
            {"campaign_id": 101},
            "POST",
            "campaigns/101/enable",
            {"id": 101, "name": "Campaign", "state": "active"},
            "KeitaroCampaignResponseSchema",
            {},
            id="enable-campaign",
        ),
        pytest.param(
            "disable_campaign",
            {"campaign_id": 101},
            "POST",
            "campaigns/101/disable",
            {"id": 101, "name": "Campaign", "state": "disabled"},
            "KeitaroCampaignResponseSchema",
            {},
            id="disable-campaign",
        ),
        pytest.param(
            "get_campaign_streams",
            {"campaign_id": 101},
            "GET",
            "campaigns/101/streams",
            [{"id": 202, "campaign_id": 101, "name": "Stream"}],
            "KeitaroStreamResponseSchema",
            {},
            id="campaign-streams",
        ),
        pytest.param(
            "get_stream",
            {"stream_id": 202},
            "GET",
            "streams/202",
            {"id": 202, "campaign_id": 101, "name": "Stream"},
            "KeitaroStreamResponseSchema",
            {},
            id="stream",
        ),
        pytest.param(
            "enable_stream",
            {"stream_id": 202},
            "POST",
            "streams/202/enable",
            {"id": 202, "campaign_id": 101, "name": "Stream"},
            "KeitaroStreamResponseSchema",
            {},
            id="enable-stream",
        ),
        pytest.param(
            "disable_stream",
            {"stream_id": 202},
            "POST",
            "streams/202/disable",
            {"id": 202, "campaign_id": 101, "name": "Stream"},
            "KeitaroStreamResponseSchema",
            {},
            id="disable-stream",
        ),
        pytest.param(
            "get_offers",
            {},
            "GET",
            "offers",
            [{"id": 303, "name": "Offer"}],
            "KeitaroOfferResponseSchema",
            {},
            id="offers",
        ),
        pytest.param(
            "get_offer",
            {"offer_id": 303},
            "GET",
            "offers/303",
            {"id": 303, "name": "Offer"},
            "KeitaroOfferResponseSchema",
            {},
            id="offer",
        ),
        pytest.param(
            "get_campaign_groups",
            {},
            "GET",
            "groups",
            [{"id": 404, "name": "Group"}],
            "KeitaroCampaignGroupResponseSchema",
            {"type": "campaigns"},
            id="campaign-groups",
        ),
        pytest.param(
            "get_domains",
            {},
            "GET",
            "domains",
            [{"id": 505, "name": "example.test"}],
            "KeitaroDomainResponseSchema",
            {},
            id="domains",
        ),
        pytest.param(
            "get_traffic_sources",
            {},
            "GET",
            "traffic_sources",
            [{"id": 606, "name": "Source"}],
            "KeitaroTrafficSourceResponseSchema",
            {},
            id="traffic-sources",
        ),
    ],
)
async def test_client_routes_requests_and_parses_response_models(
    keitaro_client: KeitaroClient,
    request_handler: MagicMock,
    method_name: str,
    arguments: dict[str, int],
    http_method: str,
    path: str,
    response_json: JsonValue,
    schema_name: str,
    query: dict[str, str],
) -> None:
    """Keep endpoint paths, methods, catalog filters and result types."""
    request_handler.return_value = Response(
        status_code=200, json=response_json
    )
    schemas_module: ModuleType = import_module(
        name="src.integrations.keitaro.schemas"
    )
    schema_class: type[BaseModel] = getattr(schemas_module, schema_name)
    method: Callable[..., Awaitable[object]] = getattr(
        keitaro_client, method_name
    )

    result: object = await method(**arguments)

    request_handler.assert_called_once()
    request: Request = request_handler.call_args.args[0]
    assert request.method == http_method
    assert str(request.url).split("?", maxsplit=1)[0] == (
        f"{API_BASE_URL}/{path}"
    )
    assert dict(request.url.params) == query
    assert request.headers["Api-Key"] == API_KEY
    assert request.content == b""
    if isinstance(response_json, list):
        assert isinstance(result, list)
        assert all(isinstance(item, schema_class) for item in result)
        assert [item.model_dump(exclude_unset=True) for item in result] == (
            response_json
        )
    else:
        assert isinstance(result, schema_class)
        assert result.model_dump(exclude_unset=True) == response_json


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("offset", "limit", "query"),
    argvalues=[
        (None, None, {}),
        (0, None, {"offset": "0"}),
        (None, 25, {"limit": "25"}),
        (10, 25, {"offset": "10", "limit": "25"}),
    ],
)
async def test_get_campaigns_sends_only_supplied_pagination(
    keitaro_client: KeitaroClient,
    request_handler: MagicMock,
    offset: int | None,
    limit: int | None,
    query: dict[str, str],
) -> None:
    """Preserve zero offsets and leave omitted pagination to the server."""
    result: list[KeitaroCampaignResponseSchema] = (
        await keitaro_client.get_campaigns(offset=offset, limit=limit)
    )

    request: Request = request_handler.call_args.args[0]
    assert dict(request.url.params) == query
    assert result == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=(
        "method_name",
        "arguments",
        "schema_name",
        "request_json",
        "expected_json",
        "http_method",
        "path",
        "response_json",
        "response_schema_name",
    ),
    argvalues=[
        pytest.param(
            "create_campaign",
            {},
            "KeitaroCreateCampaignRequestSchema",
            {"name": "test_tokarev_campaign_тест"},
            {"name": "test_tokarev_campaign_тест"},
            "POST",
            "campaigns",
            {"id": 101, "name": "test_tokarev_campaign_тест"},
            "KeitaroCampaignResponseSchema",
            id="create-campaign-minimal",
        ),
        pytest.param(
            "update_campaign",
            {"campaign_id": 101},
            "KeitaroUpdateCampaignRequestSchema",
            {"group_id": None},
            {"group_id": None},
            "PUT",
            "campaigns/101",
            {"id": 101, "name": "Campaign", "group_id": None},
            "KeitaroCampaignResponseSchema",
            id="update-campaign-explicit-null",
        ),
        pytest.param(
            "create_stream",
            {},
            "KeitaroCreateStreamRequestSchema",
            {
                "campaign_id": 101,
                "name": "Stream",
                "schema_": "rotator",
                "filters": [
                    {"name": "country", "mode": "accept", "payload": ["RU"]}
                ],
                "offers": [{"offer_id": 303, "share": 100}],
                "custom": {"enabled": True},
            },
            {
                "campaign_id": 101,
                "name": "Stream",
                "schema": "rotator",
                "filters": [
                    {"name": "country", "mode": "accept", "payload": ["RU"]}
                ],
                "offers": [{"offer_id": 303, "share": 100}],
                "custom": {"enabled": True},
            },
            "POST",
            "streams",
            {"id": 202, "campaign_id": 101, "name": "Stream"},
            "KeitaroStreamResponseSchema",
            id="create-stream-alias-nested-and-extra-fields",
        ),
        pytest.param(
            "update_stream",
            {"stream_id": 202},
            "KeitaroUpdateStreamRequestSchema",
            {"filters": [], "offers": []},
            {"filters": [], "offers": []},
            "PUT",
            "streams/202",
            {"id": 202, "campaign_id": 101, "name": "Stream"},
            "KeitaroStreamResponseSchema",
            id="update-stream-clear-assignments",
        ),
        pytest.param(
            "update_stream",
            {"stream_id": 202},
            "KeitaroUpdateStreamRequestSchema",
            {"name": "Renamed"},
            {"name": "Renamed"},
            "PUT",
            "streams/202",
            {"id": 202, "campaign_id": 101, "name": "Renamed"},
            "KeitaroStreamResponseSchema",
            id="update-stream-leave-assignments-omitted",
        ),
    ],
)
async def test_client_serializes_request_schemas(
    keitaro_client: KeitaroClient,
    request_handler: MagicMock,
    method_name: str,
    arguments: dict[str, int],
    schema_name: str,
    request_json: dict[str, JsonValue],
    expected_json: dict[str, JsonValue],
    http_method: str,
    path: str,
    response_json: dict[str, JsonValue],
    response_schema_name: str,
) -> None:
    """Send only supplied fields with API aliases and nested JSON values."""
    schemas_module: ModuleType = import_module(
        name="src.integrations.keitaro.schemas"
    )
    schema_class: type[BaseModel] = getattr(schemas_module, schema_name)
    payload: BaseModel = schema_class.model_validate(obj=request_json)
    request_handler.return_value = Response(
        status_code=201 if http_method == "POST" else 200, json=response_json
    )
    method: Callable[..., Awaitable[BaseModel]] = getattr(
        keitaro_client, method_name
    )

    result: BaseModel = await method(**arguments, json=payload)

    request_handler.assert_called_once()
    request: Request = request_handler.call_args.args[0]
    assert request.method == http_method
    assert str(request.url) == f"{API_BASE_URL}/{path}"
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == expected_json
    response_class: type[BaseModel] = getattr(
        schemas_module, response_schema_name
    )
    assert isinstance(result, response_class)
    assert result.model_dump(exclude_unset=True) == response_json


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("method_name", "arguments", "path"),
    argvalues=[
        ("delete_campaign", {"campaign_id": 101}, "campaigns/101"),
        ("delete_stream", {"stream_id": 202}, "streams/202"),
    ],
)
@pytest.mark.parametrize(
    argnames=("status_code", "content", "expected"),
    argvalues=[
        (204, b"", None),
        (200, b"", None),
        (204, b"not-json", None),
        (200, b'{"success":true}', {"success": True}),
        (200, b'[1,"removed"]', [1, "removed"]),
        (200, b"true", True),
        (200, b"null", None),
    ],
)
async def test_delete_accepts_empty_or_json_acknowledgement(
    keitaro_client: KeitaroClient,
    request_handler: MagicMock,
    method_name: str,
    arguments: dict[str, int],
    path: str,
    status_code: int,
    content: bytes,
    expected: JsonValue,
) -> None:
    """Accept empty responses and arbitrary JSON deletion acknowledgements."""
    request_handler.return_value = Response(
        status_code=status_code, content=content
    )
    method: Callable[..., Awaitable[JsonValue]] = getattr(
        keitaro_client, method_name
    )

    result: JsonValue = await method(**arguments)

    request_handler.assert_called_once()
    request: Request = request_handler.call_args.args[0]
    assert request.method == "DELETE"
    assert str(request.url) == f"{API_BASE_URL}/{path}"
    assert result == expected


@pytest.mark.anyio
async def test_client_uses_configured_connection_and_credentials(
    keitaro_client: KeitaroClient,
    http_client_factory: MagicMock,
) -> None:
    """Configure the base API path and the actual secret in the header."""
    http_client_factory.assert_called_once_with(
        base_url=API_BASE_URL, headers={"Api-Key": API_KEY}
    )
    assert keitaro_client._async_client.is_closed is False

    await keitaro_client.aclose()

    assert keitaro_client._async_client.is_closed is True


@pytest.mark.anyio
async def test_factory_creates_separate_clients(
    keitaro_client_module: ModuleType,
    http_client_factory: MagicMock,
) -> None:
    """Give independent application lifetimes separate connection pools."""
    first: KeitaroClient = await keitaro_client_module.create_keitaro_client()
    second: KeitaroClient = await keitaro_client_module.create_keitaro_client()
    try:
        assert isinstance(first, keitaro_client_module.KeitaroClient)
        assert first is not second
        assert first._async_client is not second._async_client
        assert http_client_factory.call_count == 2
    finally:
        await first.aclose()
        await second.aclose()
