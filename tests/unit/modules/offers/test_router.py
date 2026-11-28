from logging import ERROR, LogRecord
from types import ModuleType
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response


@pytest.fixture
def offer_client(
    http_app: FastAPI,
    keitaro_dependencies_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncMock:
    """Resolve the catalog endpoint with an isolated upstream client."""
    client: AsyncMock = AsyncMock(
        spec=keitaro_dependencies_module.KeitaroClient
    )

    async def override_client() -> object:
        """Return the client without creating a network connection."""
        return client

    monkeypatch.setitem(
        dic=http_app.dependency_overrides,
        name=keitaro_dependencies_module.provide_keitaro_client,
        value=override_client,
    )
    return client


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="empty", argvalues=[False, True])
async def test_get_offers_returns_public_catalog(
    http_client: AsyncClient, offer_client: AsyncMock, empty: bool
) -> None:
    """Expose selectable offers without forwarding upstream metadata."""
    from src.integrations.keitaro.schemas import KeitaroOfferResponseSchema

    offer_client.get_offers.return_value = (
        []
        if empty
        else [
            KeitaroOfferResponseSchema(
                id=902, name="Offer", action_payload="upstream-only"
            )
        ]
    )

    response: Response = await http_client.get(url="/api/v1/offers")

    assert response.status_code == 200
    assert response.json() == ([] if empty else [{"id": 902, "name": "Offer"}])
    offer_client.get_offers.assert_awaited_once_with()
    offer_client.aclose.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="status_code", argvalues=[None, 401, 404])
async def test_get_offers_handles_upstream_failures(
    http_client: AsyncClient,
    offer_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
    status_code: int | None,
) -> None:
    """Return a generic gateway error and preserve diagnostic details."""
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError

    error: KeitaroClientError = (
        KeitaroClientError("Internal upstream details")
        if status_code is None
        else KeitaroHTTPError(status_code=status_code)
    )
    offer_client.get_offers.side_effect = error

    with caplog.at_level(level=ERROR, logger="src.modules.offers.router"):
        response: Response = await http_client.get(url="/api/v1/offers")

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    record: LogRecord = next(
        item
        for item in caplog.records
        if item.name == "src.modules.offers.router"
    )
    assert record.exc_info is not None
    assert record.exc_info[1] is error
