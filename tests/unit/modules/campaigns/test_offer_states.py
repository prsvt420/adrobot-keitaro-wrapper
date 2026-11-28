from __future__ import annotations

from logging import ERROR, LogRecord
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.exc import SQLAlchemyError

if TYPE_CHECKING:
    from src.integrations.keitaro.schemas import (
        KeitaroUpdateStreamRequestSchema,
    )

CAMPAIGN_URL: str = "/api/v1/campaigns/401"
UPDATE_URL: str = f"{CAMPAIGN_URL}/streams/502/offers"


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="exists", argvalues=[True, False])
async def test_new_removed_rows_must_exist_in_the_catalog(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
    exists: bool,
) -> None:
    """Accept newly added then removed offers without storing invented IDs."""
    from src.integrations.keitaro.schemas import KeitaroOfferResponseSchema

    if exists:
        state_client.get_offers.return_value.append(
            KeitaroOfferResponseSchema(id=904, name="Newly removed offer")
        )
    response: Response = await http_client.put(
        url=UPDATE_URL,
        json={
            "offers": [{"offer_id": 902, "share": 100}],
            "offer_states": [{"offer_id": 904, "removed": True}],
        },
    )
    assert response.status_code == (200 if exists else 404)
    if exists:
        assert response.json()["offer_states"][-1] == {
            "offer_id": 904,
            "removed": True,
            "pinned": False,
        }
    else:
        state_client.update_stream.assert_not_awaited()
        campaign_repository_mock.replace_offer_states.assert_not_awaited()


@pytest.fixture
def state_client(
    campaign_router_client: AsyncMock, campaign_response: object
) -> AsyncMock:
    """Keep upstream assignments consistent across reads and writes."""
    from src.integrations.keitaro.schemas import (
        KeitaroOfferResponseSchema,
        KeitaroStreamOfferSchema,
        KeitaroStreamResponseSchema,
        KeitaroUpdateStreamRequestSchema,
    )

    stream: KeitaroStreamResponseSchema = KeitaroStreamResponseSchema(
        id=502,
        campaign_id=401,
        name="Offers",
        schema_="landings",
        offers=[
            KeitaroStreamOfferSchema(offer_id=offer_id, share=50)
            for offer_id in (902, 903)
        ],
    )
    campaign_router_client.get_campaign.return_value = campaign_response
    campaign_router_client.get_stream.return_value = stream
    campaign_router_client.get_campaign_streams.return_value = [stream]
    campaign_router_client.get_offers.return_value = [
        KeitaroOfferResponseSchema(id=offer_id, name=f"Offer {offer_id}")
        for offer_id in (902, 903)
    ]

    async def update_stream(
        stream_id: int,
        json: KeitaroUpdateStreamRequestSchema,
    ) -> KeitaroStreamResponseSchema:
        """Apply writes to the isolated upstream representation."""
        updated: KeitaroStreamResponseSchema = stream.model_copy(
            update={"offers": json.offers}
        )
        campaign_router_client.get_stream.return_value = updated
        campaign_router_client.get_campaign_streams.return_value = [updated]
        return updated

    campaign_router_client.update_stream.side_effect = update_stream
    return campaign_router_client


@pytest.mark.anyio
async def test_details_reconcile_saved_flags_with_keitaro(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
) -> None:
    """Restore pins and history while respecting externally restored offers."""
    from src.modules.campaigns.models import StreamOfferState

    campaign_repository_mock.get_offer_states.return_value = [
        StreamOfferState(
            campaign_id=401,
            stream_id=502,
            offer_id=902,
            pinned=True,
            removed=False,
        ),
        StreamOfferState(
            campaign_id=401,
            stream_id=502,
            offer_id=903,
            pinned=False,
            removed=True,
        ),
        StreamOfferState(
            campaign_id=401,
            stream_id=502,
            offer_id=904,
            pinned=True,
            removed=False,
        ),
        StreamOfferState(
            campaign_id=401,
            stream_id=999,
            offer_id=905,
            pinned=True,
            removed=False,
        ),
    ]
    response: Response = await http_client.get(url=CAMPAIGN_URL)
    assert response.status_code == 200
    assert response.json()["streams"][0]["offer_states"] == [
        {"offer_id": 902, "pinned": True, "removed": False},
        {"offer_id": 903, "pinned": False, "removed": False},
        {"offer_id": 904, "pinned": False, "removed": True},
    ]
    campaign_repository_mock.replace_offer_states.assert_not_awaited()


@pytest.mark.anyio
async def test_update_saves_flags_and_retains_removed_history(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
) -> None:
    """Save flags only after Keitaro succeeds and return them on a new read."""
    from src.modules.campaigns.models import StreamOfferState

    campaign_repository_mock.get_offer_states.return_value = [
        StreamOfferState(
            campaign_id=401,
            stream_id=502,
            offer_id=904,
            pinned=False,
            removed=True,
        ),
    ]
    response: Response = await http_client.put(
        url=UPDATE_URL,
        json={
            "offers": [{"offer_id": 902, "share": 100}],
            "offer_states": [
                {"offer_id": 902, "pinned": True},
                {"offer_id": 903, "removed": True},
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["offer_states"] == [
        {"offer_id": 902, "pinned": True, "removed": False},
        {"offer_id": 903, "pinned": False, "removed": True},
        {"offer_id": 904, "pinned": False, "removed": True},
    ]
    request: KeitaroUpdateStreamRequestSchema = (
        state_client.update_stream.await_args.kwargs["json"]
    )
    assert request.model_dump(exclude_unset=True) == {
        "offers": [{"offer_id": 902, "share": 100}],
    }
    saved: dict[str, object] = (
        campaign_repository_mock.replace_offer_states.await_args.kwargs
    )
    assert saved["campaign_id"] == 401
    assert saved["stream_id"] == 502
    campaign_repository_mock.get_offer_states.return_value = saved[
        "offer_states"
    ]
    refreshed: Response = await http_client.get(url=CAMPAIGN_URL)
    assert refreshed.json()["streams"][0] == response.json()


@pytest.mark.anyio
async def test_legacy_updates_preserve_saved_pins(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
) -> None:
    """Preserve pins when older clients replace only assignments."""
    from src.modules.campaigns.models import StreamOfferState

    campaign_repository_mock.get_offer_states.return_value = [
        StreamOfferState(
            campaign_id=401,
            stream_id=502,
            offer_id=902,
            pinned=True,
            removed=False,
        ),
    ]
    response: Response = await http_client.put(
        url=UPDATE_URL,
        json={
            "offers": [{"offer_id": 902, "share": 100}],
        },
    )
    assert response.status_code == 200
    assert response.json()["offer_states"] == [
        {"offer_id": 902, "pinned": True, "removed": False},
        {"offer_id": 903, "pinned": False, "removed": True},
    ]


@pytest.mark.anyio
async def test_failed_keitaro_update_does_not_write_editor_state(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
) -> None:
    """Retain saved state when the external assignment update fails."""
    from src.integrations.keitaro import KeitaroClientError

    state_client.update_stream.side_effect = KeitaroClientError("Timeout")
    response: Response = await http_client.put(
        url=UPDATE_URL,
        json={
            "offers": [{"offer_id": 902, "share": 100}],
            "offer_states": [{"offer_id": 902, "pinned": True}],
        },
    )
    assert response.status_code == 502
    campaign_repository_mock.replace_offer_states.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="error_type", argvalues=[SQLAlchemyError, OSError]
)
@pytest.mark.parametrize(
    argnames=("method", "operation"),
    argvalues=[
        ("GET", "get_offer_states"),
        ("PUT", "get_offer_states"),
        ("PUT", "replace_offer_states"),
    ],
)
async def test_storage_failures_are_logged_without_exposing_details(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
    caplog: pytest.LogCaptureFixture,
    method: str,
    operation: str,
    error_type: type[Exception],
) -> None:
    """Return a storage error both before and after the upstream write."""
    getattr(campaign_repository_mock, operation).side_effect = error_type(
        "Private database details"
    )
    with caplog.at_level(level=ERROR, logger="src.modules.campaigns.router"):
        response: Response = await http_client.request(
            method=method,
            url=CAMPAIGN_URL if method == "GET" else UPDATE_URL,
            json=None if method == "GET" else {"offers": []},
        )
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Campaign state storage is unavailable."
    }
    records: list[LogRecord] = [
        record
        for record in caplog.records
        if record.name == "src.modules.campaigns.router"
    ]
    assert len(records) == 1
    assert records[0].exc_info is not None
    if operation == "get_offer_states":
        state_client.update_stream.assert_not_awaited()
    else:
        state_client.update_stream.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="states",
    argvalues=[
        [{"offer_id": 902, "pinned": True, "removed": True}],
        [{"offer_id": 902}, {"offer_id": 902}],
        [{"offer_id": 902, "removed": True}],
        [{"offer_id": 903, "removed": False}],
        [{"offer_id": 0}],
        [{"offer_id": 902, "unexpected": True}],
    ],
)
async def test_invalid_editor_states_are_rejected_before_io(
    http_client: AsyncClient,
    state_client: AsyncMock,
    campaign_repository_mock: MagicMock,
    states: list[dict[str, object]],
) -> None:
    """Reject contradictory, duplicate, and invalid editor flags."""
    response: Response = await http_client.put(
        url=UPDATE_URL,
        json={
            "offers": [{"offer_id": 902, "share": 100}],
            "offer_states": states,
        },
    )
    assert response.status_code == 422
    assert state_client.mock_calls == []
    campaign_repository_mock.get_offer_states.assert_not_awaited()
