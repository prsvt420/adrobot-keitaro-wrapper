from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

if TYPE_CHECKING:
    from src.core.settings import Settings
    from src.modules.campaigns.repository import CampaignRepository


@pytest.fixture
async def campaign_repository(
    settings_class: type[Settings],
) -> AsyncIterator[CampaignRepository]:
    """Use real SQLAlchemy transactions in an isolated test database."""
    from src.database.base import Base
    from src.modules.campaigns.repository import CampaignRepository

    engine: AsyncEngine = create_async_engine(url="sqlite+aiosqlite://")
    try:
        connection: AsyncConnection
        async with engine.begin() as connection:
            await connection.run_sync(fn=Base.metadata.create_all)
        factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=engine, expire_on_commit=False
        )
        session: AsyncSession
        async with factory() as session:
            yield CampaignRepository(database_session=session)
    finally:
        await engine.dispose()


@pytest.mark.anyio
async def test_repository_replaces_only_the_selected_stream(
    campaign_repository: CampaignRepository,
) -> None:
    """Commit flags and retain other campaigns and streams."""
    from src.modules.campaigns.models import StreamOfferState

    for campaign_id, stream_id in ((1, 2), (1, 3), (4, 2)):
        await campaign_repository.replace_offer_states(
            campaign_id=campaign_id,
            stream_id=stream_id,
            offer_states=[
                StreamOfferState(
                    campaign_id=campaign_id,
                    stream_id=stream_id,
                    offer_id=5,
                    pinned=True,
                )
            ],
        )
    await campaign_repository.replace_offer_states(
        campaign_id=1,
        stream_id=2,
        offer_states=[
            StreamOfferState(
                campaign_id=1,
                stream_id=2,
                offer_id=6,
                removed=True,
            )
        ],
    )
    states: list[StreamOfferState] = (
        await campaign_repository.get_offer_states(campaign_id=1)
    )
    assert [
        (state.stream_id, state.offer_id, state.pinned, state.removed)
        for state in states
    ] == [(2, 6, False, True), (3, 5, True, False)]
    assert len(await campaign_repository.get_offer_states(campaign_id=4)) == 1
    assert await campaign_repository.get_offer_states(campaign_id=99) == []
    await campaign_repository.replace_offer_states(
        campaign_id=1,
        stream_id=2,
        offer_states=[],
    )
    states = await campaign_repository.get_offer_states(campaign_id=1)
    assert [(state.stream_id, state.offer_id) for state in states] == [(3, 5)]


@pytest.mark.anyio
async def test_repository_rolls_back_the_whole_replacement(
    campaign_repository: CampaignRepository,
) -> None:
    """Retain saved rows when inserting the replacement fails."""
    from src.modules.campaigns.models import StreamOfferState

    await campaign_repository.replace_offer_states(
        campaign_id=1,
        stream_id=2,
        offer_states=[
            StreamOfferState(
                campaign_id=1,
                stream_id=2,
                offer_id=5,
                pinned=True,
            )
        ],
    )
    with pytest.raises(expected_exception=IntegrityError):
        await campaign_repository.replace_offer_states(
            campaign_id=1,
            stream_id=2,
            offer_states=[
                StreamOfferState(
                    campaign_id=1,
                    stream_id=2,
                    offer_id=6,
                    pinned=True,
                    removed=True,
                )
            ],
        )
    states: list[StreamOfferState] = (
        await campaign_repository.get_offer_states(campaign_id=1)
    )
    assert [(state.offer_id, state.pinned) for state in states] == [(5, True)]
