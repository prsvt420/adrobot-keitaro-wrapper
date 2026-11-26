from typing import Annotated

from fastapi import Depends

from src.integrations.keitaro import KeitaroClient
from src.integrations.keitaro.dependencies import provide_keitaro_client
from src.modules.campaigns.service import CampaignService


async def provide_campaign_service(
    keitaro_client: Annotated[
        KeitaroClient,
        Depends(dependency=provide_keitaro_client),
    ],
) -> CampaignService:
    """Provide the campaign service."""
    return CampaignService(keitaro_client=keitaro_client)
