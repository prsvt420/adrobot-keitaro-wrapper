from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from logging import Logger, getLogger
from time import monotonic

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from src.api.middlewares import RequestIDMiddleware, RequestLoggingMiddleware
from src.api.v1.router import router as api_v1_router
from src.core.logging import configure_logging
from src.core.settings import settings
from src.database.engine import create_database_engine
from src.database.session import create_database_session_factory
from src.integrations.keitaro import KeitaroClient, create_keitaro_client
from src.modules.probes import router as probes_router

logger: Logger = getLogger(name=__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage app lifespan."""
    started_at: float | int = monotonic()

    database_engine: AsyncEngine = create_database_engine()
    try:
        database_session_factory: async_sessionmaker[AsyncSession] = (
            create_database_session_factory(engine=database_engine)
        )
        keitaro_client: KeitaroClient = await create_keitaro_client()
        try:
            app.state.database_engine = database_engine
            app.state.database_session_factory = database_session_factory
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
            yield
        finally:
            try:
                await keitaro_client.aclose()
            finally:
                logger.info(
                    msg="App stopped.",
                    extra={
                        "event": "app_stopped",
                        "uptime_seconds": round(monotonic() - started_at, 3),
                    },
                )
    finally:
        await database_engine.dispose()


def create_app() -> FastAPI:
    """Create and configure FastAPI app."""
    configure_logging(log_level=settings.log_level)

    app: FastAPI = FastAPI(
        debug=settings.app_debug,
        title=settings.app_title,
        version=settings.app_version,
        description=settings.app_description,
        lifespan=lifespan,
    )

    app.add_middleware(middleware_class=RequestLoggingMiddleware)
    app.add_middleware(middleware_class=RequestIDMiddleware)

    app.include_router(router=probes_router)
    app.include_router(router=api_v1_router)

    return app


app: FastAPI = create_app()
