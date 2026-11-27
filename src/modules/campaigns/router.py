from logging import Logger, getLogger
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from src.api.schemas import ErrorResponseSchema
from src.integrations.keitaro import KeitaroClientError
from src.integrations.keitaro.schemas import KeitaroCampaignResponseSchema
from src.modules.campaigns.dependencies import provide_campaign_service
from src.modules.campaigns.exceptions import (
    CampaignNotFoundError,
    OfferNotFoundError,
)
from src.modules.campaigns.schemas import (
    CampaignDetailsResponseSchema,
    CampaignResponseSchema,
    CreateCampaignRequestSchema,
)
from src.modules.campaigns.service import CampaignService

logger: Logger = getLogger(name=__name__)

router: APIRouter = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get(
    path="",
    response_model=list[CampaignResponseSchema],
    responses={
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponseSchema,
            "description": "Keitaro request failed",
        },
    },
)
async def get_campaigns(
    campaign_service: Annotated[
        CampaignService,
        Depends(dependency=provide_campaign_service),
    ],
    offset: Annotated[
        int | None,
        Query(ge=0, description="Number of campaigns to skip."),
    ] = None,
    limit: Annotated[
        int | None,
        Query(gt=0, description="Maximum number of campaigns to return."),
    ] = None,
) -> list[CampaignResponseSchema]:
    """Return campaigns available in Keitaro."""
    try:
        campaigns: list[KeitaroCampaignResponseSchema] = (
            await campaign_service.get_campaigns(offset=offset, limit=limit)
        )
    except KeitaroClientError as error:
        logger.exception(
            msg="Campaign retrieval failed.",
            extra={"event": "campaigns_retrieval_failed"},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Keitaro request failed.",
        ) from error

    return [
        CampaignResponseSchema(
            id=campaign.id, name=campaign.name, alias=campaign.alias
        )
        for campaign in campaigns
    ]


@router.get(
    path="/{campaign_id}",
    response_model=CampaignDetailsResponseSchema,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponseSchema,
            "description": "Campaign not found",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponseSchema,
            "description": "Keitaro request failed",
        },
    },
)
async def get_campaign(
    campaign_id: Annotated[
        int, Path(gt=0, description="Campaign identifier.")
    ],
    campaign_service: Annotated[
        CampaignService,
        Depends(dependency=provide_campaign_service),
    ],
) -> CampaignDetailsResponseSchema:
    """Return a campaign with its streams and assigned offers."""
    try:
        return await campaign_service.get_campaign(campaign_id=campaign_id)
    except CampaignNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except KeitaroClientError as error:
        logger.exception(
            msg="Campaign retrieval failed.",
            extra={"event": "campaign_retrieval_failed"},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Keitaro request failed.",
        ) from error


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
        campaign: KeitaroCampaignResponseSchema = (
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
        id=campaign.id,
        name=campaign.name,
        alias=campaign.alias,
    )
