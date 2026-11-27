from logging import Logger, getLogger
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.schemas import ErrorResponseSchema
from src.integrations.keitaro import KeitaroClientError
from src.integrations.keitaro.schemas import KeitaroCampaignResponseSchema
from src.modules.campaigns.dependencies import provide_campaign_service
from src.modules.campaigns.exceptions import OfferNotFoundError
from src.modules.campaigns.schemas import (
    CampaignResponseSchema,
    CreateCampaignRequestSchema,
)
from src.modules.campaigns.service import CampaignService

logger: Logger = getLogger(name=__name__)

router: APIRouter = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.post(
    path="",
    response_model=CampaignResponseSchema,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_201_CREATED: {"description": "Campaign created"},
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponseSchema,
            "description": "Offer not found",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponseSchema,
            "description": "Keitaro request failed",
        },
    },
)
async def create_campaign(
    request_schema: CreateCampaignRequestSchema,
    campaign_service: Annotated[
        CampaignService,
        Depends(dependency=provide_campaign_service),
    ],
) -> CampaignResponseSchema:
    """Create a campaign with country and offer streams."""
    try:
        keitaro_campaign_response_schema: KeitaroCampaignResponseSchema = (
            await campaign_service.create_campaign(
                campaign_name=request_schema.campaign_name,
                geo_country=request_schema.geo_country,
                offer_id=request_schema.offer_id,
            )
        )
    except OfferNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except KeitaroClientError as error:
        logger.exception(
            msg="Campaign creation failed.",
            extra={"event": "campaign_creation_failed"},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Keitaro request failed.",
        ) from error

    return CampaignResponseSchema(
        id=keitaro_campaign_response_schema.id,
        name=keitaro_campaign_response_schema.name,
        alias=keitaro_campaign_response_schema.alias,
    )
