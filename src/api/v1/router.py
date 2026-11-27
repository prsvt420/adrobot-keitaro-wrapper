from fastapi import APIRouter

from src.modules.campaigns.router import router as campaign_router

router: APIRouter = APIRouter(prefix="/api/v1")

router.include_router(router=campaign_router)
