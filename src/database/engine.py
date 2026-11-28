from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from src.core.settings import settings


def create_database_engine() -> AsyncEngine:
    """Create the application's PostgreSQL engine."""
    return create_async_engine(url=settings.database_url)
