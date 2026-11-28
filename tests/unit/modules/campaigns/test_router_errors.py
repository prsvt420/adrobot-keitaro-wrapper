from __future__ import annotations

from logging import ERROR, LogRecord
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient, ConnectError, Response

from tests.unit.modules.campaigns.test_router import (
    CAMPAIGN_JSON,
    CAMPAIGN_URL,
)

LOGGER_NAME: str = "src.modules.campaigns.router"


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method_name", "status_code"),
    argvalues=[
        ("get_offer", None),
        ("get_offer", 401),
        ("create_campaign", 404),
    ],
)
async def test_create_campaign_handles_upstream_failure(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
    failed_method_name: str,
    status_code: int | None,
) -> None:
    """Report upstream faults without exposing their internal details."""
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError

    error: KeitaroClientError = (
        KeitaroClientError("Internal upstream data.")
        if status_code is None
        else KeitaroHTTPError(status_code=status_code)
    )
    failed_method: AsyncMock = getattr(
        campaign_router_client, failed_method_name
    )
    failed_method.side_effect = error

    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        response: Response = await http_client.post(
            url=CAMPAIGN_URL, json=CAMPAIGN_JSON
        )

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    failed_method.assert_awaited_once()
    campaign_router_client.create_stream.assert_not_awaited()
    campaign_router_client.delete_campaign.assert_not_awaited()
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == LOGGER_NAME
    ]
    assert len(records) == 1
    assert records[0].exc_info is not None
    assert records[0].exc_info[1] is error


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="failed_stream_number", argvalues=[1, 2])
async def test_create_campaign_rolls_back_on_stream_not_found(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    failed_stream_number: int,
) -> None:
    """Treat stream creation errors as upstream faults and roll back."""
    from src.integrations.keitaro import KeitaroHTTPError

    campaign_router_client.create_stream.side_effect = [
        *([None] * (failed_stream_number - 1)),
        KeitaroHTTPError(status_code=404),
    ]

    response: Response = await http_client.post(
        url=CAMPAIGN_URL, json=CAMPAIGN_JSON
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    assert campaign_router_client.create_stream.await_count == (
        failed_stream_number
    )
    campaign_router_client.delete_campaign.assert_awaited_once_with(
        campaign_id=401
    )


@pytest.mark.anyio
async def test_create_campaign_logs_failed_rollback(
    http_client: AsyncClient,
    campaign_router_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log the original cause and the ID of an incomplete campaign."""
    from src.integrations.keitaro import KeitaroClientError

    creation_error: KeitaroClientError = KeitaroClientError("Stream failed.")
    original_cause: ConnectError = ConnectError("Connection failed.")
    creation_error.__cause__ = original_cause
    campaign_router_client.create_stream.side_effect = creation_error
    campaign_router_client.delete_campaign.side_effect = KeitaroClientError(
        "Deletion failed."
    )

    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        response: Response = await http_client.post(
            url=CAMPAIGN_URL, json=CAMPAIGN_JSON
        )

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    campaign_router_client.delete_campaign.assert_awaited_once_with(
        campaign_id=401
    )
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == LOGGER_NAME
    ]
    assert len(records) == 1
    assert records[0].exc_info is not None
    assert records[0].exc_info[1] is creation_error
    assert records[0].exc_info[1].__cause__ is original_cause
    assert any("401" in note for note in creation_error.__notes__)
