from sqlalchemy import ScalarResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.campaigns.models import StreamOfferState


class CampaignRepository:
    """Store campaign editor state."""

    def __init__(self, database_session: AsyncSession) -> None:
        self._database_session: AsyncSession = database_session

    async def get_offer_states(
        self, campaign_id: int
    ) -> list[StreamOfferState]:
        """Return saved offer states for a campaign."""
        async with self._database_session.begin():
            result: ScalarResult[StreamOfferState] = (
                await self._database_session.scalars(
                    statement=select(StreamOfferState)
                    .where(StreamOfferState.campaign_id == campaign_id)
                    .order_by(
                        StreamOfferState.stream_id, StreamOfferState.offer_id
                    )
                )
            )
            return list(result.all())

    async def replace_offer_states(
        self,
        campaign_id: int,
        stream_id: int,
        offer_states: list[StreamOfferState],
    ) -> None:
        """Replace one stream's editor state in a single transaction."""
        async with self._database_session.begin():
            await self._database_session.execute(
                statement=delete(StreamOfferState).where(
                    StreamOfferState.campaign_id == campaign_id,
                    StreamOfferState.stream_id == stream_id,
                )
            )
            self._database_session.add_all(instances=offer_states)
