from collections.abc import AsyncIterator
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def provide_database_session(
    request: Request,
) -> AsyncIterator[AsyncSession]:
    """Provide a database session for the current request."""
    session_factory: async_sessionmaker[AsyncSession] = cast(
        async_sessionmaker[AsyncSession],
        request.app.state.database_session_factory,
    )
    async with session_factory() as session:
        yield session
