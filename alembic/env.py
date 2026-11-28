import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

import src.modules.campaigns.models  # noqa: F401
from alembic import context
from src.core.settings import settings
from src.database.base import Base

if context.config.config_file_name is not None:
    fileConfig(fname=context.config.config_file_name)


def run_migrations_offline() -> None:
    """Generate migration SQL without connecting to PostgreSQL."""
    context.configure(
        url=settings.database_url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Apply migrations using the supplied database connection."""
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations with the application's connection settings."""
    engine: AsyncEngine = create_async_engine(
        url=settings.database_url, poolclass=pool.NullPool
    )
    try:
        async with engine.connect() as connection:
            await connection.run_sync(fn=do_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(main=run_async_migrations())
