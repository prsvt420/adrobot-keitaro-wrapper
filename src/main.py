from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from logging import Logger, getLogger
from time import monotonic

from fastapi import FastAPI

from src.config import app_settings, configure_logging
from src.keitaro import KeitaroClient, create_keitaro_client
from src.middlewares import RequestIDMiddleware, RequestLoggingMiddleware
from src.routers import probe_router

logger: Logger = getLogger(name=__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage app lifespan."""
    started_at: float | int = monotonic()
    keitaro_client: KeitaroClient = await create_keitaro_client()

    app.state.keitaro_client = keitaro_client

    logger.info(
        msg="App started.",
        extra={
            "event": "app_started",
            "debug": app.debug,
            "title": app.title,
            "version": app.version,
        },
    )

    try:
        yield
    finally:
        await keitaro_client.aclose()

        logger.info(
            msg="App stopped.",
            extra={
                "event": "app_stopped",
                "uptime_seconds": round(monotonic() - started_at, 3),
            },
        )


def create_app() -> FastAPI:
    """Create and configure FastAPI app."""
    configure_logging(log_level=app_settings.log_level)

    app: FastAPI = FastAPI(
        debug=app_settings.app_debug,
        title=app_settings.app_title,
        version=app_settings.app_version,
        description=app_settings.app_description,
        lifespan=lifespan,
    )

    app.add_middleware(middleware_class=RequestLoggingMiddleware)
    app.add_middleware(middleware_class=RequestIDMiddleware)

    app.include_router(router=probe_router)

    return app


app: FastAPI = create_app()
