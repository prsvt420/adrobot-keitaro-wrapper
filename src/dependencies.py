from typing import Annotated, cast

from fastapi import Depends, Request

from src.keitaro import KeitaroClient
from src.services import CampaignService


async def provide_keitaro_client(request: Request) -> KeitaroClient:
    """Return the Keitaro client managed by the application."""
    return cast(KeitaroClient, request.app.state.keitaro_client)


async def provide_campaign_service(
    keitaro_client: Annotated[
        KeitaroClient,
        Depends(dependency=provide_keitaro_client),
    ],
) -> CampaignService:
    """Provide the campaign service."""
    return CampaignService(keitaro_client=keitaro_client)
