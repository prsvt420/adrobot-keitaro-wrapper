from __future__ import annotations

from logging import ERROR, LogRecord
from typing import TYPE_CHECKING, Any
from unittest.mock import ANY, AsyncMock, _Call, call

import pytest
from httpx import AsyncClient, Response

if TYPE_CHECKING:
    from src.integrations.keitaro.schemas import (
        KeitaroUpdateStreamRequestSchema,
    )

STREAM_OFFERS_URL: str = "/api/v1/campaigns/401/streams/502/offers"
LOGGER_NAME: str = "src.modules.campaigns.router"


@pytest.fixture
def stream_offers_client(
    campaign_router_client: AsyncMock,
    campaign_response: object,
) -> AsyncMock:
    """Provide an existing campaign, editable stream, and offer catalog."""
    from src.integrations.keitaro.schemas import (
        KeitaroOfferResponseSchema,
        KeitaroStreamResponseSchema,
    )

    campaign_router_client.get_campaign.return_value = campaign_response
    stream: KeitaroStreamResponseSchema = KeitaroStreamResponseSchema(
        id=502,
        campaign_id=401,
        name="Offers",
        schema_="landings",
        offers=None,
    )
    campaign_router_client.get_stream.return_value = stream
    campaign_router_client.get_offers.return_value = [
        KeitaroOfferResponseSchema(id=902, name="Offer")
    ]
    campaign_router_client.update_stream.return_value = stream
    return campaign_router_client


@pytest.mark.anyio
async def test_update_stream_offers_preserves_states_and_requested_order(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
) -> None:
    """Replace only offer assignments, preserving known states and weights."""
    from src.integrations.keitaro.schemas import (
        KeitaroOfferResponseSchema,
        KeitaroStreamResponseSchema,
    )

    stream_offers_client.get_stream.return_value = (
        KeitaroStreamResponseSchema.model_validate(
            obj={
                "id": 502,
                "campaign_id": 401,
                "name": "Original name",
                "schema": "landings",
                "state": "active",
                "position": 2,
                "offers": [
                    {"offer_id": 903, "share": 100, "state": "disabled"},
                    {"offer_id": 902, "share": 0, "state": None},
                    {"offer_id": 904, "share": 0, "state": "active"},
                ],
            }
        )
    )
    stream_offers_client.get_offers.return_value = [
        KeitaroOfferResponseSchema(id=offer_id, name=f"Offer {offer_id}")
        for offer_id in (902, 903, 904, 905)
    ]
    updated_offers: list[dict[str, int | str | None]] = [
        {"offer_id": 905, "share": 150, "state": "active"},
        {"offer_id": 903, "share": 25, "state": "disabled"},
        {"offer_id": 902, "share": 25, "state": None},
        {"offer_id": 904, "share": 0, "state": "active"},
    ]
    stream_offers_client.update_stream.return_value = (
        KeitaroStreamResponseSchema.model_validate(
            obj={
                "id": 502,
                "campaign_id": 401,
                "name": "Returned by Keitaro",
                "schema": "landings",
                "type": "default",
                "state": "active",
                "position": 2,
                "action_payload": "Internal redirect target",
                "upstream_only": True,
                "offers": [
                    {**offer, "id": index, "upstream_only": True}
                    for index, offer in enumerate(updated_offers, start=1)
                ],
            }
        )
    )

    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL,
        json={
            "offers": [
                {"offer_id": offer["offer_id"], "share": offer["share"]}
                for offer in updated_offers
            ]
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 502,
        "name": "Returned by Keitaro",
        "schema": "landings",
        "type": "default",
        "state": "active",
        "position": 2,
        "offers": updated_offers,
        "offer_states": [
            {"offer_id": offer_id, "pinned": False, "removed": False}
            for offer_id in (902, 903, 904, 905)
        ],
    }
    update_request: KeitaroUpdateStreamRequestSchema = (
        stream_offers_client.update_stream.await_args.kwargs["json"]
    )
    assert update_request.model_fields_set == {"offers"}
    assert update_request.model_dump(by_alias=True, exclude_unset=True) == {
        "offers": [
            {"offer_id": 905, "share": 150, "state": "active"},
            {"offer_id": 903, "share": 25, "state": "disabled"},
            {"offer_id": 902, "share": 25},
            {"offer_id": 904, "share": 0, "state": "active"},
        ]
    }
    assert stream_offers_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
        call.get_offers(),
        call.update_stream(stream_id=502, json=update_request),
    ]


@pytest.mark.anyio
async def test_update_stream_offers_clears_assignments_without_catalog_lookup(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
) -> None:
    """Allow an empty assignment list without validating unused offers."""
    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL, json={"offers": []}
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 502,
        "name": "Offers",
        "type": None,
        "state": None,
        "position": None,
        "schema": "landings",
        "offers": [],
        "offer_states": [],
    }
    update_request: KeitaroUpdateStreamRequestSchema = (
        stream_offers_client.update_stream.await_args.kwargs["json"]
    )
    assert update_request.model_dump(exclude_unset=True) == {"offers": []}
    assert stream_offers_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
        call.update_stream(stream_id=502, json=update_request),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="offers",
    argvalues=[
        [{"offer_id": 902, "share": 25}, {"offer_id": 903, "share": 25}],
        [{"offer_id": 902, "share": 150}, {"offer_id": 903, "share": 0}],
    ],
)
async def test_update_stream_offers_accepts_independent_nonnegative_shares(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    offers: list[dict[str, int]],
) -> None:
    """Do not impose a total of 100 or cap an individual offer share."""
    from src.integrations.keitaro.schemas import KeitaroOfferResponseSchema

    stream_offers_client.get_offers.return_value = [
        KeitaroOfferResponseSchema(id=902, name="First"),
        KeitaroOfferResponseSchema(id=903, name="Second"),
    ]

    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL, json={"offers": offers}
    )

    assert response.status_code == 200
    update_request: KeitaroUpdateStreamRequestSchema = (
        stream_offers_client.update_stream.await_args.kwargs["json"]
    )
    assert update_request.model_dump(exclude_unset=True) == {
        "offers": [{**offer, "state": "active"} for offer in offers]
    }
    stream_offers_client.get_offers.assert_awaited_once_with()
    stream_offers_client.update_stream.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="body",
    argvalues=[
        {},
        {"offers": None},
        {"offers": {}},
        {"offers": [{"share": 100}]},
        {"offers": [{"offer_id": 902}]},
        {"offers": [{"offer_id": 0, "share": 100}]},
        {"offers": [{"offer_id": -1, "share": 100}]},
        {"offers": [{"offer_id": "invalid", "share": 100}]},
        {"offers": [{"offer_id": 902, "share": -1}]},
        {"offers": [{"offer_id": 902, "share": 1.5}]},
        {"offers": [{"offer_id": 902, "share": 100, "state": "active"}]},
        {"offers": [], "state": "disabled"},
        {
            "offers": [
                {"offer_id": 902, "share": 50},
                {"offer_id": 902, "share": 50},
            ]
        },
    ],
)
async def test_update_stream_offers_validates_body_before_upstream_calls(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    body: object,
) -> None:
    """Reject invalid or ambiguous replacements without changing the stream."""
    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL, json=body
    )

    assert response.status_code == 422
    assert response.json()["detail"]
    assert stream_offers_client.mock_calls == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("campaign_id", "stream_id"),
    argvalues=[
        ("0", "502"),
        ("-1", "502"),
        ("invalid", "502"),
        ("1.5", "502"),
        ("401", "0"),
        ("401", "-1"),
        ("401", "invalid"),
        ("401", "1.5"),
    ],
)
async def test_update_stream_offers_validates_path_before_upstream_calls(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    campaign_id: str,
    stream_id: str,
) -> None:
    """Require positive integer identifiers for both parent and stream."""
    response: Response = await http_client.put(
        url=f"/api/v1/campaigns/{campaign_id}/streams/{stream_id}/offers",
        json={"offers": []},
    )

    assert response.status_code == 422
    assert stream_offers_client.mock_calls == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method", "detail"),
    argvalues=[
        ("get_campaign", "Campaign 401 was not found."),
        (
            "get_stream",
            "Stream 502 was not found in campaign 401.",
        ),
        (
            "update_stream",
            "Stream 502 was not found in campaign 401.",
        ),
    ],
)
async def test_update_stream_offers_reports_missing_resources_at_their_stage(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    failed_method: str,
    detail: str,
) -> None:
    """Map missing parents, streams, and a disappearing write target to 404."""
    from src.integrations.keitaro import KeitaroHTTPError

    getattr(stream_offers_client, failed_method).side_effect = (
        KeitaroHTTPError(status_code=404)
    )

    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL,
        json={"offers": [{"offer_id": 902, "share": 100}]},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": detail}
    expected_calls: list[_Call] = [call.get_campaign(campaign_id=401)]
    if failed_method != "get_campaign":
        expected_calls.append(call.get_stream(stream_id=502))
    if failed_method == "update_stream":
        expected_calls.extend(
            [
                call.get_offers(),
                call.update_stream(stream_id=502, json=ANY),
            ]
        )
    assert stream_offers_client.mock_calls == expected_calls


@pytest.mark.anyio
async def test_update_stream_offers_rejects_a_stream_from_another_campaign(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
) -> None:
    """Check stream ownership before consulting the catalog or writing."""
    from src.integrations.keitaro.schemas import KeitaroStreamResponseSchema

    stream_offers_client.get_stream.return_value = KeitaroStreamResponseSchema(
        id=502, campaign_id=402, name="Foreign", schema_="landings"
    )

    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL,
        json={"offers": [{"offer_id": 902, "share": 100}]},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Stream 502 was not found in campaign 401."
    }
    assert stream_offers_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="stream_schema", argvalues=[None, "redirect"]
)
async def test_update_stream_offers_rejects_streams_without_offer_support(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    stream_schema: str | None,
) -> None:
    """Leave redirect and unknown stream schemas unchanged."""
    from src.integrations.keitaro.schemas import KeitaroStreamResponseSchema

    stream_offers_client.get_stream.return_value = KeitaroStreamResponseSchema(
        id=502, campaign_id=401, name="Geo", schema_=stream_schema
    )

    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL, json={"offers": []}
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Stream 502 does not support offers."}
    assert stream_offers_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
    ]


@pytest.mark.anyio
async def test_update_stream_offers_rejects_missing_offer_without_writing(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
) -> None:
    """Validate every requested offer against one catalog snapshot."""
    response: Response = await http_client.put(
        url=STREAM_OFFERS_URL,
        json={
            "offers": [
                {"offer_id": 902, "share": 25},
                {"offer_id": 903, "share": 25},
            ]
        },
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Offer 903 was not found."}
    assert stream_offers_client.mock_calls == [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
        call.get_offers(),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("failed_method", "status_code"),
    argvalues=[
        ("get_campaign", None),
        ("get_campaign", 401),
        ("get_stream", None),
        ("get_stream", 403),
        ("get_offers", None),
        ("get_offers", 404),
        ("update_stream", None),
        ("update_stream", 500),
    ],
)
async def test_update_stream_offers_logs_upstream_failures_without_retrying(
    http_client: AsyncClient,
    stream_offers_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
    failed_method: str,
    status_code: int | None,
) -> None:
    """Report upstream failures privately without retry or rollback writes."""
    from src.integrations.keitaro import KeitaroClientError, KeitaroHTTPError

    error: KeitaroClientError = (
        KeitaroClientError("Private timeout details.")
        if status_code is None
        else KeitaroHTTPError(status_code=status_code)
    )
    getattr(stream_offers_client, failed_method).side_effect = error

    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        response: Response = await http_client.put(
            url=STREAM_OFFERS_URL,
            json={"offers": [{"offer_id": 902, "share": 100}]},
        )

    assert response.status_code == 502
    assert response.json() == {"detail": "Keitaro request failed."}
    all_calls: list[_Call] = [
        call.get_campaign(campaign_id=401),
        call.get_stream(stream_id=502),
        call.get_offers(),
        call.update_stream(stream_id=502, json=ANY),
    ]
    call_count: int = {
        "get_campaign": 1,
        "get_stream": 2,
        "get_offers": 3,
        "update_stream": 4,
    }[failed_method]
    assert stream_offers_client.mock_calls == all_calls[:call_count]
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == LOGGER_NAME
    ]
    assert len(records) == 1
    assert records[0].__dict__["event"] == "stream_offers_update_failed"
    assert records[0].getMessage() == "Stream offer update failed."
    assert records[0].exc_info is not None
    assert records[0].exc_info[1] is error


@pytest.mark.anyio
async def test_openapi_documents_stream_offer_replacement(
    http_client: AsyncClient,
) -> None:
    """Document replacement validation, public fields, and error responses."""
    response: Response = await http_client.get(url="/openapi.json")

    assert response.status_code == 200
    schema: dict[str, Any] = response.json()
    operation: dict[str, Any] = schema["paths"][
        "/api/v1/campaigns/{campaign_id}/streams/{stream_id}/offers"
    ]["put"]
    assert operation["tags"] == ["campaigns"]
    assert {"200", "404", "422", "502"} <= set(operation["responses"])
    parameters: dict[str, dict[str, Any]] = {
        item["name"]: item for item in operation["parameters"]
    }
    assert set(parameters) == {"campaign_id", "stream_id"}
    for parameter in parameters.values():
        assert parameter["in"] == "path"
        assert parameter["required"] is True
        assert parameter["schema"]["exclusiveMinimum"] == 0

    components: dict[str, Any] = schema["components"]["schemas"]
    body: dict[str, Any] = operation["requestBody"]
    assert body["required"] is True
    body_ref: str = body["content"]["application/json"]["schema"]["$ref"]
    body_schema: dict[str, Any] = components[
        body_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert body_schema["required"] == ["offers"]
    assert set(body_schema["properties"]) == {"offers", "offer_states"}
    assert body_schema["additionalProperties"] is False
    offers: dict[str, Any] = body_schema["properties"]["offers"]
    assert offers["type"] == "array"
    assert offers.get("minItems", 0) == 0
    offer_ref: str = offers["items"]["$ref"]
    offer_schema: dict[str, Any] = components[
        offer_ref.rsplit("/", maxsplit=1)[-1]
    ]
    assert set(offer_schema["properties"]) == {"offer_id", "share"}
    assert set(offer_schema["required"]) == {"offer_id", "share"}
    assert offer_schema["additionalProperties"] is False
    assert offer_schema["properties"]["offer_id"]["exclusiveMinimum"] == 0
    assert offer_schema["properties"]["share"]["minimum"] == 0
    assert "maximum" not in offer_schema["properties"]["share"]

    stream_ref: str = operation["responses"]["200"]["content"][
        "application/json"
    ]["schema"]["$ref"]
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
