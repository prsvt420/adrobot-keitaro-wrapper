from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from httpx import (
    ConnectError,
    ConnectTimeout,
    HTTPStatusError,
    PoolTimeout,
    ReadTimeout,
    RemoteProtocolError,
    RequestError,
    Response,
    WriteTimeout,
)
from pydantic import ValidationError

from tests.unit.integrations.keitaro.conftest import API_KEY

if TYPE_CHECKING:
    from src.integrations.keitaro import KeitaroClient, KeitaroHTTPError


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("error_type", "message"),
    argvalues=[
        (ConnectTimeout, "Keitaro request timed out."),
        (ReadTimeout, "Keitaro request timed out."),
        (WriteTimeout, "Keitaro request timed out."),
        (PoolTimeout, "Keitaro request timed out."),
        (ConnectError, "Keitaro request failed."),
        (RemoteProtocolError, "Keitaro request failed."),
    ],
)
async def test_client_translates_transport_errors(
    keitaro_client: KeitaroClient,
    keitaro_client_module: ModuleType,
    request_handler: MagicMock,
    error_type: type[RequestError],
    message: str,
) -> None:
    """Translate HTTPX failures while preserving their original causes."""
    transport_error: RequestError = error_type("Transport unavailable.")
    request_handler.side_effect = transport_error

    with pytest.raises(
        expected_exception=keitaro_client_module.KeitaroClientError
    ) as exception_info:
        await keitaro_client.get_campaign(campaign_id=101)

    assert type(exception_info.value) is (
        keitaro_client_module.KeitaroClientError
    )
    assert str(exception_info.value) == message
    assert exception_info.value.__cause__ is transport_error
    request_handler.assert_called_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="status_code", argvalues=[302, 400, 401, 404, 429, 500, 503]
)
async def test_client_preserves_http_status_without_exposing_response_body(
    keitaro_client: KeitaroClient,
    keitaro_client_module: ModuleType,
    request_handler: MagicMock,
    status_code: int,
) -> None:
    """Handle failed HTTP statuses before attempting to parse response JSON."""
    response: Response = Response(
        status_code=status_code,
        content=f"upstream diagnostic with {API_KEY}".encode(),
        headers={"Location": "https://redirect.invalid/"},
    )
    request_handler.return_value = response

    with pytest.raises(
        expected_exception=keitaro_client_module.KeitaroHTTPError
    ) as exception_info:
        await keitaro_client.get_campaign(campaign_id=101)

    error: KeitaroHTTPError = exception_info.value
    assert isinstance(error, keitaro_client_module.KeitaroClientError)
    assert error.status_code == status_code
    assert str(error) == f"Keitaro returned HTTP {status_code}."
    assert API_KEY not in str(error)
    assert isinstance(error.__cause__, HTTPStatusError)
    assert error.__cause__.response is response
    request_handler.assert_called_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="content", argvalues=[b"<html>unavailable</html>", b"{", b"\xff"]
)
async def test_client_rejects_invalid_json(
    keitaro_client: KeitaroClient,
    keitaro_client_module: ModuleType,
    request_handler: MagicMock,
    content: bytes,
) -> None:
    """Distinguish malformed JSON from JSON values of the wrong shape."""
    request_handler.return_value = Response(status_code=200, content=content)

    with pytest.raises(
        expected_exception=keitaro_client_module.KeitaroClientError
    ) as exception_info:
        await keitaro_client.get_campaign(campaign_id=101)

    assert str(exception_info.value) == "Keitaro returned invalid JSON."
    assert isinstance(exception_info.value.__cause__, ValueError)
    assert not isinstance(exception_info.value.__cause__, ValidationError)


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("method_name", "arguments", "status_code", "content"),
    argvalues=[
        ("get_campaign", {"campaign_id": 101}, 200, b"{}"),
        ("get_campaign", {"campaign_id": 101}, 200, b"[]"),
        ("get_campaign", {"campaign_id": 101}, 200, b"null"),
        (
            "get_campaign",
            {"campaign_id": 101},
            200,
            b'{"id":"invalid","name":"Campaign"}',
        ),
        ("get_campaign", {"campaign_id": 101}, 200, b""),
        ("get_campaign", {"campaign_id": 101}, 204, b""),
        ("get_campaigns", {}, 200, b"{}"),
        ("get_campaigns", {}, 200, b'[{"id":101}]'),
        ("get_campaigns", {}, 200, b""),
        ("get_campaigns", {}, 204, b""),
        (
            "get_stream",
            {"stream_id": 202},
            200,
            b'{"id":202,"campaign_id":101,"name":"Stream",'
            b'"offers":[{"share":100}]}',
        ),
    ],
)
async def test_client_rejects_invalid_response_shapes(
    keitaro_client: KeitaroClient,
    keitaro_client_module: ModuleType,
    request_handler: MagicMock,
    method_name: str,
    arguments: dict[str, int],
    status_code: int,
    content: bytes,
) -> None:
    """Reject missing entities, invalid lists and malformed nested models."""
    request_handler.return_value = Response(
        status_code=status_code, content=content
    )
    method: Callable[..., Awaitable[object]] = getattr(
        keitaro_client, method_name
    )

    with pytest.raises(
        expected_exception=keitaro_client_module.KeitaroClientError
    ) as exception_info:
        await method(**arguments)

    assert str(exception_info.value) == "Keitaro returned an invalid response."
    assert isinstance(exception_info.value.__cause__, ValidationError)


@pytest.mark.anyio
async def test_client_preserves_task_cancellation(
    keitaro_client: KeitaroClient,
    request_handler: MagicMock,
) -> None:
    """Allow task cancellation to stop a pending request unchanged."""
    cancellation: asyncio.CancelledError = asyncio.CancelledError()
    request_handler.side_effect = cancellation

    with pytest.raises(
        expected_exception=asyncio.CancelledError
    ) as exception_info:
        await keitaro_client.get_campaign(campaign_id=101)

    assert exception_info.value is cancellation
