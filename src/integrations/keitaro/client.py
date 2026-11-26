from http import HTTPStatus
from typing import TypeVar

from httpx import (
    AsyncClient,
    HTTPStatusError,
    RequestError,
    Response,
    TimeoutException,
)
from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from src.core.settings import settings
from src.integrations.keitaro.exceptions import (
    KeitaroClientError,
    KeitaroHTTPError,
)
from src.integrations.keitaro.schemas import (
    KeitaroCampaignGroupResponseSchema,
    KeitaroCampaignResponseSchema,
    KeitaroCreateCampaignRequestSchema,
    KeitaroCreateStreamRequestSchema,
    KeitaroDomainResponseSchema,
    KeitaroOfferResponseSchema,
    KeitaroStreamResponseSchema,
    KeitaroTrafficSourceResponseSchema,
    KeitaroUpdateCampaignRequestSchema,
    KeitaroUpdateStreamRequestSchema,
)

ResponseT = TypeVar("ResponseT")

_CAMPAIGN_ADAPTER: TypeAdapter[KeitaroCampaignResponseSchema] = TypeAdapter(
    KeitaroCampaignResponseSchema
)
_CAMPAIGNS_ADAPTER: TypeAdapter[list[KeitaroCampaignResponseSchema]] = (
    TypeAdapter(list[KeitaroCampaignResponseSchema])
)
_STREAM_ADAPTER: TypeAdapter[KeitaroStreamResponseSchema] = TypeAdapter(
    KeitaroStreamResponseSchema
)
_STREAMS_ADAPTER: TypeAdapter[list[KeitaroStreamResponseSchema]] = TypeAdapter(
    list[KeitaroStreamResponseSchema]
)
_OFFER_ADAPTER: TypeAdapter[KeitaroOfferResponseSchema] = TypeAdapter(
    KeitaroOfferResponseSchema
)
_OFFERS_ADAPTER: TypeAdapter[list[KeitaroOfferResponseSchema]] = TypeAdapter(
    list[KeitaroOfferResponseSchema]
)
_CAMPAIGN_GROUPS_ADAPTER: TypeAdapter[
    list[KeitaroCampaignGroupResponseSchema]
] = TypeAdapter(list[KeitaroCampaignGroupResponseSchema])
_DOMAINS_ADAPTER: TypeAdapter[list[KeitaroDomainResponseSchema]] = TypeAdapter(
    list[KeitaroDomainResponseSchema]
)
_TRAFFIC_SOURCES_ADAPTER: TypeAdapter[
    list[KeitaroTrafficSourceResponseSchema]
] = TypeAdapter(list[KeitaroTrafficSourceResponseSchema])
_JSON_ADAPTER: TypeAdapter[JsonValue] = TypeAdapter(JsonValue)


class KeitaroClient:
    """Send requests to the Keitaro API."""

    def __init__(self) -> None:
        self._async_client: AsyncClient = AsyncClient(
            base_url=str(settings.keitaro_api_base_url),
            headers={"Api-Key": settings.keitaro_api_key.get_secret_value()},
        )

    async def get_campaigns(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
    ) -> list[KeitaroCampaignResponseSchema]:
        """Return campaigns using the requested pagination."""
        params: dict[str, str | int] = {}
        if offset is not None:
            params["offset"] = offset
        if limit is not None:
            params["limit"] = limit

        return await self._request(
            method="GET",
            url="campaigns",
            response_adapter=_CAMPAIGNS_ADAPTER,
            params=params,
        )

    async def get_campaign(
        self, campaign_id: int
    ) -> KeitaroCampaignResponseSchema:
        """Return a campaign by its ID."""
        return await self._request(
            method="GET",
            url=f"campaigns/{campaign_id}",
            response_adapter=_CAMPAIGN_ADAPTER,
        )

    async def create_campaign(
        self, json: KeitaroCreateCampaignRequestSchema
    ) -> KeitaroCampaignResponseSchema:
        """Create a campaign using the supplied fields."""
        return await self._request(
            method="POST",
            url="campaigns",
            response_adapter=_CAMPAIGN_ADAPTER,
            json=json,
        )

    async def update_campaign(
        self, campaign_id: int, json: KeitaroUpdateCampaignRequestSchema
    ) -> KeitaroCampaignResponseSchema:
        """Update the supplied campaign fields."""
        return await self._request(
            method="PUT",
            url=f"campaigns/{campaign_id}",
            response_adapter=_CAMPAIGN_ADAPTER,
            json=json,
        )

    async def delete_campaign(self, campaign_id: int) -> JsonValue:
        """Delete a campaign and return the server acknowledgement."""
        return await self._request(
            method="DELETE",
            url=f"campaigns/{campaign_id}",
            response_adapter=_JSON_ADAPTER,
        )

    async def enable_campaign(
        self, campaign_id: int
    ) -> KeitaroCampaignResponseSchema:
        """Enable a campaign."""
        return await self._request(
            method="POST",
            url=f"campaigns/{campaign_id}/enable",
            response_adapter=_CAMPAIGN_ADAPTER,
        )

    async def disable_campaign(
        self, campaign_id: int
    ) -> KeitaroCampaignResponseSchema:
        """Disable a campaign."""
        return await self._request(
            method="POST",
            url=f"campaigns/{campaign_id}/disable",
            response_adapter=_CAMPAIGN_ADAPTER,
        )

    async def get_campaign_streams(
        self, campaign_id: int
    ) -> list[KeitaroStreamResponseSchema]:
        """Return a campaign's streams in their configured order."""
        return await self._request(
            method="GET",
            url=f"campaigns/{campaign_id}/streams",
            response_adapter=_STREAMS_ADAPTER,
        )

    async def get_stream(self, stream_id: int) -> KeitaroStreamResponseSchema:
        """Return a stream with its filters and offers."""
        return await self._request(
            method="GET",
            url=f"streams/{stream_id}",
            response_adapter=_STREAM_ADAPTER,
        )

    async def create_stream(
        self, json: KeitaroCreateStreamRequestSchema
    ) -> KeitaroStreamResponseSchema:
        """Create a stream using fields including campaign_id and name."""
        return await self._request(
            method="POST",
            url="streams",
            response_adapter=_STREAM_ADAPTER,
            json=json,
        )

    async def update_stream(
        self, stream_id: int, json: KeitaroUpdateStreamRequestSchema
    ) -> KeitaroStreamResponseSchema:
        """Update a stream, replacing supplied offers and filters entirely."""
        return await self._request(
            method="PUT",
            url=f"streams/{stream_id}",
            response_adapter=_STREAM_ADAPTER,
            json=json,
        )

    async def delete_stream(self, stream_id: int) -> JsonValue:
        """Delete a stream and return the server acknowledgement."""
        return await self._request(
            method="DELETE",
            url=f"streams/{stream_id}",
            response_adapter=_JSON_ADAPTER,
        )

    async def enable_stream(
        self, stream_id: int
    ) -> KeitaroStreamResponseSchema:
        """Enable a stream."""
        return await self._request(
            method="POST",
            url=f"streams/{stream_id}/enable",
            response_adapter=_STREAM_ADAPTER,
        )

    async def disable_stream(
        self, stream_id: int
    ) -> KeitaroStreamResponseSchema:
        """Disable a stream."""
        return await self._request(
            method="POST",
            url=f"streams/{stream_id}/disable",
            response_adapter=_STREAM_ADAPTER,
        )

    async def get_offers(self) -> list[KeitaroOfferResponseSchema]:
        """Return the available offers."""
        return await self._request(
            method="GET",
            url="offers",
            response_adapter=_OFFERS_ADAPTER,
        )

    async def get_offer(self, offer_id: int) -> KeitaroOfferResponseSchema:
        """Return an offer by its ID."""
        return await self._request(
            method="GET",
            url=f"offers/{offer_id}",
            response_adapter=_OFFER_ADAPTER,
        )

    async def get_campaign_groups(
        self,
    ) -> list[KeitaroCampaignGroupResponseSchema]:
        """Return the available campaign groups."""
        return await self._request(
            method="GET",
            url="groups",
            response_adapter=_CAMPAIGN_GROUPS_ADAPTER,
            params={"type": "campaigns"},
        )

    async def get_domains(self) -> list[KeitaroDomainResponseSchema]:
        """Return the available domains."""
        return await self._request(
            method="GET",
            url="domains",
            response_adapter=_DOMAINS_ADAPTER,
        )

    async def get_traffic_sources(
        self,
    ) -> list[KeitaroTrafficSourceResponseSchema]:
        """Return the available traffic sources."""
        return await self._request(
            method="GET",
            url="traffic_sources",
            response_adapter=_TRAFFIC_SOURCES_ADAPTER,
        )

    async def _request(
        self,
        method: str,
        url: str,
        response_adapter: TypeAdapter[ResponseT],
        params: dict[str, str | int] | None = None,
        json: BaseModel | None = None,
    ) -> ResponseT:
        """Send a request, validate its response and translate API errors."""
        try:
            response: Response = await self._async_client.request(
                method=method,
                url=url,
                json=(
                    json.model_dump(
                        mode="json", by_alias=True, exclude_unset=True
                    )
                    if json is not None
                    else None
                ),
                params=params,
            )
            response.raise_for_status()
        except TimeoutException as error:
            raise KeitaroClientError("Keitaro request timed out.") from error
        except HTTPStatusError as error:
            raise KeitaroHTTPError(
                status_code=error.response.status_code
            ) from error
        except RequestError as error:
            raise KeitaroClientError("Keitaro request failed.") from error

        response_json: object = None
        if response.status_code != HTTPStatus.NO_CONTENT and response.content:
            try:
                response_json = response.json()
            except ValueError as error:
                raise KeitaroClientError(
                    "Keitaro returned invalid JSON."
                ) from error

        try:
            return response_adapter.validate_python(response_json)
        except ValidationError as error:
            raise KeitaroClientError(
                "Keitaro returned an invalid response."
            ) from error

    async def aclose(self) -> None:
        """Close the underlying HTTP client."""
        await self._async_client.aclose()


async def create_keitaro_client() -> KeitaroClient:
    """Create a Keitaro API client."""
    return KeitaroClient()
