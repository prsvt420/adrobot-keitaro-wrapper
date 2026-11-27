from fastapi import APIRouter

from src.modules.campaigns.router import router as campaign_router
from src.modules.offers.router import router as offer_router

router: APIRouter = APIRouter(prefix="/api/v1")

router.include_router(router=campaign_router)
router.include_router(router=offer_router)
