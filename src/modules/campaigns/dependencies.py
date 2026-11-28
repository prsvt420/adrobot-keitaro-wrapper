from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.dependencies import provide_database_session
from src.integrations.keitaro import KeitaroClient
from src.integrations.keitaro.dependencies import provide_keitaro_client
from src.modules.campaigns.repository import CampaignRepository
from src.modules.campaigns.service import CampaignService


async def provide_campaign_repository(
    database_session: Annotated[
        AsyncSession, Depends(dependency=provide_database_session)
    ],
) -> CampaignRepository:
    """Provide the campaign repository with a request session."""
    return CampaignRepository(database_session=database_session)


async def provide_campaign_service(
    keitaro_client: Annotated[
        KeitaroClient,
        Depends(dependency=provide_keitaro_client),
    ],
    campaign_repository: Annotated[
        CampaignRepository, Depends(dependency=provide_campaign_repository)
    ],
) -> CampaignService:
    """Provide the campaign service."""
    return CampaignService(
        keitaro_client=keitaro_client,
        campaign_repository=campaign_repository,
    )
