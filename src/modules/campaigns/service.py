import re

from src.core.settings import settings
from src.integrations.keitaro import (
    KeitaroClient,
    KeitaroClientError,
    KeitaroHTTPError,
)
from src.integrations.keitaro.schemas import (
    KeitaroCampaignResponseSchema,
    KeitaroCreateCampaignRequestSchema,
    KeitaroCreateStreamRequestSchema,
    KeitaroStreamFilterSchema,
    KeitaroStreamOfferSchema,
    KeitaroStreamResponseSchema,
    KeitaroUpdateStreamRequestSchema,
)
from src.modules.campaigns.exceptions import (
    CampaignNotFoundError,
    CampaignStreamNotFoundError,
    OfferNotFoundError,
    StreamOffersNotSupportedError,
)
from src.modules.campaigns.schemas import (
    CampaignDetailsResponseSchema,
    CampaignOfferResponseSchema,
    CampaignStreamResponseSchema,
    UpdateStreamOfferRequestSchema,
)


class CampaignService:
    """Manage campaigns and their streams."""

    def __init__(
        self,
        keitaro_client: KeitaroClient,
    ) -> None:
        """Initialize the service with a Keitaro client."""
        self._keitaro_client: KeitaroClient = keitaro_client

    async def get_campaigns(
        self,
        offset: int | None = None,
        limit: int | None = None,
    ) -> list[KeitaroCampaignResponseSchema]:
        """Return campaigns using the requested pagination."""
        return await self._keitaro_client.get_campaigns(
            offset=offset, limit=limit
        )

    async def get_campaign(
        self, campaign_id: int
    ) -> CampaignDetailsResponseSchema:
        """Return a campaign with its streams and assigned offers."""
        campaign: KeitaroCampaignResponseSchema = await self._get_campaign(
            campaign_id=campaign_id
        )

        streams: list[KeitaroStreamResponseSchema] = (
            await self._keitaro_client.get_campaign_streams(
                campaign_id=campaign_id
            )
        )

        return CampaignDetailsResponseSchema(
            id=campaign.id,
            name=campaign.name,
            alias=campaign.alias,
            streams=[self._stream_response(stream) for stream in streams],
        )

    async def update_stream_offers(
        self,
        campaign_id: int,
        stream_id: int,
        offers: list[UpdateStreamOfferRequestSchema],
    ) -> CampaignStreamResponseSchema:
        """Replace offers belonging to a campaign's offer stream."""
        await self._get_campaign(campaign_id=campaign_id)
        stream: KeitaroStreamResponseSchema = await self._get_campaign_stream(
            campaign_id=campaign_id, stream_id=stream_id
        )
        if stream.schema_ != "landings":
            raise StreamOffersNotSupportedError(stream_id=stream_id)

        await self._ensure_offers_exist(offers=offers)

        try:
            stream = await self._keitaro_client.update_stream(
                stream_id=stream_id,
                json=KeitaroUpdateStreamRequestSchema(
                    offers=self._stream_offers(stream=stream, offers=offers)
                ),
            )
        except KeitaroHTTPError as error:
            if error.status_code == 404:
                raise CampaignStreamNotFoundError(
                    campaign_id=campaign_id, stream_id=stream_id
                ) from error
            raise

        return self._stream_response(stream=stream)

    async def create_campaign(
        self,
        campaign_name: str,
        geo_country: str,
        offer_id: int,
    ) -> KeitaroCampaignResponseSchema:
        """Create a campaign with country and offer streams."""
        campaign_name = campaign_name.strip()
        geo_country = geo_country.strip().upper()

        if not campaign_name:
            raise ValueError("Campaign name must not be empty.")
        if not re.fullmatch(pattern=r"[A-Z]{2}", string=geo_country):
            raise ValueError("Geo must contain two ASCII letters.")
        if offer_id <= 0:
            raise ValueError("Offer ID must be positive.")

        await self._ensure_offer_exists(offer_id=offer_id)

        keitaro_campaign_prefix: str = settings.keitaro_campaign_prefix

        if not campaign_name.startswith(keitaro_campaign_prefix):
            campaign_name = f"{keitaro_campaign_prefix}{campaign_name}"

        campaign: KeitaroCampaignResponseSchema = (
            await self._keitaro_client.create_campaign(
                json=KeitaroCreateCampaignRequestSchema(
                    name=campaign_name,
                    domain_id=settings.keitaro_default_domain_id,
                    group_id=settings.keitaro_default_group_id,
                    traffic_source_id=(
                        settings.keitaro_default_traffic_source_id
                    ),
                )
            )
        )

        campaign_id: int = campaign.id

        try:
            await self._create_geo_stream(
                campaign_id=campaign_id,
                geo_country=geo_country,
            )
            await self._create_offer_stream(
                campaign_id=campaign_id,
                offer_id=offer_id,
            )
        except KeitaroClientError as creation_error:
            try:
                await self._rollback_campaign(campaign_id=campaign_id)
            except KeitaroClientError as cleanup_error:
                creation_error.add_note(
                    f"Could not delete incomplete campaign "
                    f"{campaign_id}: {cleanup_error}"
                )
            raise

        return campaign

    async def _get_campaign(
        self, campaign_id: int
    ) -> KeitaroCampaignResponseSchema:
        """Load a campaign and distinguish absence from upstream failures."""
        try:
            return await self._keitaro_client.get_campaign(
                campaign_id=campaign_id
            )
        except KeitaroHTTPError as error:
            if error.status_code == 404:
                raise CampaignNotFoundError(campaign_id=campaign_id) from error
            raise

    async def _get_campaign_stream(
        self, campaign_id: int, stream_id: int
    ) -> KeitaroStreamResponseSchema:
        """Load a stream belonging to the selected campaign."""
        try:
            stream: KeitaroStreamResponseSchema = (
                await self._keitaro_client.get_stream(stream_id=stream_id)
            )
        except KeitaroHTTPError as error:
            if error.status_code == 404:
                raise CampaignStreamNotFoundError(
                    campaign_id=campaign_id, stream_id=stream_id
                ) from error
            raise

        if stream.campaign_id != campaign_id:
            raise CampaignStreamNotFoundError(
                campaign_id=campaign_id, stream_id=stream_id
            )
        return stream

    async def _ensure_offers_exist(
        self, offers: list[UpdateStreamOfferRequestSchema]
    ) -> None:
        """Validate replacement offers against the catalog in one request."""
        if not offers:
            return

        offer_ids: set[int] = {
            offer.id for offer in await self._keitaro_client.get_offers()
        }
        for offer in offers:
            if offer.offer_id not in offer_ids:
                raise OfferNotFoundError(offer_id=offer.offer_id)

    @staticmethod
    def _stream_offers(
        stream: KeitaroStreamResponseSchema,
        offers: list[UpdateStreamOfferRequestSchema],
    ) -> list[KeitaroStreamOfferSchema]:
        """Build replacement offers while preserving existing offer states."""
        existing_offers: dict[int, KeitaroStreamOfferSchema] = {
            offer.offer_id: offer for offer in stream.offers or []
        }
        stream_offers: list[KeitaroStreamOfferSchema] = []
        for offer in offers:
            stream_offer: KeitaroStreamOfferSchema = KeitaroStreamOfferSchema(
                offer_id=offer.offer_id, share=offer.share
            )
            existing_offer: KeitaroStreamOfferSchema | None = (
                existing_offers.get(offer.offer_id)
            )
            if existing_offer is None:
                stream_offer.state = "active"
            elif existing_offer.state is not None:
                stream_offer.state = existing_offer.state
            stream_offers.append(stream_offer)
        return stream_offers

    @staticmethod
    def _stream_response(
        stream: KeitaroStreamResponseSchema,
    ) -> CampaignStreamResponseSchema:
        """Expose public stream fields and assigned offer shares."""
        return CampaignStreamResponseSchema(
            id=stream.id,
            name=stream.name,
            type=stream.type,
            state=stream.state,
            position=stream.position,
            schema_=stream.schema_,
            offers=[
                CampaignOfferResponseSchema(
                    offer_id=offer.offer_id,
                    share=offer.share,
                    state=offer.state,
                )
                for offer in stream.offers or []
            ],
        )

    async def _ensure_offer_exists(self, offer_id: int) -> None:
        """Check the selected offer before creating a campaign."""
        try:
            await self._keitaro_client.get_offer(offer_id=offer_id)
        except KeitaroHTTPError as error:
            if error.status_code == 404:
                raise OfferNotFoundError(offer_id=offer_id) from error
            raise

    async def _create_geo_stream(
        self, campaign_id: int, geo_country: str
    ) -> None:
        """Create a redirect stream filtered by country."""
        await self._keitaro_client.create_stream(
            json=KeitaroCreateStreamRequestSchema(
                campaign_id=campaign_id,
                name=f"Geo {geo_country}",
                type="regular",
                state="active",
                schema_="redirect",
                action_type="http",
                action_payload=str(settings.keitaro_geo_redirect_url),
                position=1,
                filters=[
                    KeitaroStreamFilterSchema(
                        name="country",
                        mode="accept",
                        payload=[geo_country],
                    )
                ],
            )
        )

    async def _create_offer_stream(
        self, campaign_id: int, offer_id: int
    ) -> None:
        """Create the default stream for the selected offer."""
        await self._keitaro_client.create_stream(
            json=KeitaroCreateStreamRequestSchema(
                campaign_id=campaign_id,
                name="Offers",
                type="default",
                state="active",
                schema_="landings",
                position=2,
                offers=[
                    KeitaroStreamOfferSchema(
                        offer_id=offer_id,
                        share=100,
                        state="active",
                    )
                ],
            )
        )

    async def _rollback_campaign(self, campaign_id: int) -> None:
        """Delete an incomplete campaign and its streams."""
        await self._keitaro_client.delete_campaign(campaign_id=campaign_id)
