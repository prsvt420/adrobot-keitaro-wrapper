from logging import Logger, getLogger
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.schemas import ErrorResponseSchema
from src.integrations.keitaro import KeitaroClient, KeitaroClientError
from src.integrations.keitaro.dependencies import provide_keitaro_client
from src.integrations.keitaro.schemas import KeitaroOfferResponseSchema
from src.modules.offers.schemas import OfferResponseSchema

logger: Logger = getLogger(name=__name__)

router: APIRouter = APIRouter(prefix="/offers", tags=["offers"])


@router.get(
    path="",
    response_model=list[OfferResponseSchema],
    responses={
        status.HTTP_502_BAD_GATEWAY: {
            "model": ErrorResponseSchema,
            "description": "Keitaro request failed",
        },
    },
)
async def get_offers(
    keitaro_client: Annotated[
        KeitaroClient, Depends(dependency=provide_keitaro_client)
    ],
) -> list[OfferResponseSchema]:
    """Return offers available for campaign selection."""
    try:
        offers: list[KeitaroOfferResponseSchema] = (
            await keitaro_client.get_offers()
        )
    except KeitaroClientError as error:
        logger.exception(
            msg="Offer retrieval failed.",
            extra={"event": "offers_retrieval_failed"},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Keitaro request failed.",
        ) from error

    return [
        OfferResponseSchema(id=offer.id, name=offer.name) for offer in offers
    ]
