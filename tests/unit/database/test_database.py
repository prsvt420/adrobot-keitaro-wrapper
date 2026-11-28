from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator, Callable
from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from fastapi import Depends, FastAPI, Request
from httpx import ASGITransport, AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

if TYPE_CHECKING:
    from src.core.settings import Settings

DATABASE_URL: str = (
    "postgresql+asyncpg://database-test:database-test"
    "@db.invalid:5544/test_database"
)


@pytest.fixture
def database_engine_module(
    settings_class: type[Settings], monkeypatch: pytest.MonkeyPatch
) -> ModuleType:
    """Import the engine factory with isolated connection settings."""
    module: ModuleType = import_module(name="src.database.engine")
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr("database-tests-only"),
        database_host="db.invalid",
        database_port=5544,
        database_name="test_database",
        database_user="database-test",
        database_password=SecretStr("database-test"),
    )
    monkeypatch.setattr(target=module, name="settings", value=settings)
    return module


@pytest.fixture
def database_dependencies_module(
    settings_class: type[Settings],
) -> ModuleType:
    """Import request session provisioning without a real connection."""
    return import_module(name="src.database.dependencies")


@pytest.mark.anyio
async def test_engine_factory_uses_configured_async_postgresql_url(
    database_engine_module: ModuleType,
) -> None:
    """Construct independent async engines without contacting PostgreSQL."""
    first_engine: AsyncEngine = database_engine_module.create_database_engine()
    second_engine: AsyncEngine = (
        database_engine_module.create_database_engine()
    )

    try:
        assert isinstance(first_engine, AsyncEngine)
        assert first_engine is not second_engine
        assert first_engine.sync_engine is not second_engine.sync_engine
        assert first_engine.url.drivername == "postgresql+asyncpg"
        assert first_engine.url.host == "db.invalid"
        assert first_engine.url.port == 5544
        assert first_engine.url.database == "test_database"
        assert first_engine.url.username == "database-test"
        assert first_engine.url.render_as_string(hide_password=False) == (
            DATABASE_URL
        )
        assert first_engine.dialect.is_async is True
    finally:
        await first_engine.dispose()
        await second_engine.dispose()


@pytest.mark.anyio
async def test_session_factory_creates_bound_sessions_without_expiration(
    database_engine_module: ModuleType,
) -> None:
    """Keep session instances separate while retaining committed attributes."""
    from src.database.session import create_database_session_factory

    engine: AsyncEngine = database_engine_module.create_database_engine()
    factory: async_sessionmaker[AsyncSession] = (
        create_database_session_factory(engine=engine)
    )

    try:
        async with factory() as first_session, factory() as second_session:
            assert isinstance(first_session, AsyncSession)
            assert first_session is not second_session
            assert first_session.bind is engine
            assert second_session.bind is engine
            assert first_session.sync_session.expire_on_commit is False
            assert second_session.sync_session.expire_on_commit is False
    finally:
        await engine.dispose()


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="handler_error", argvalues=[False, True])
async def test_session_provider_closes_after_request_without_implicit_commit(
    database_dependencies_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    handler_error: bool,
) -> None:
    """Close sessions after success or failure without implicit commits."""
    app: FastAPI = FastAPI()
    session: AsyncSession = AsyncSession()
    close_mock: AsyncMock = AsyncMock(wraps=session.close)
    commit_mock: AsyncMock = AsyncMock()
    rollback_mock: AsyncMock = AsyncMock()
    monkeypatch.setattr(target=session, name="close", value=close_mock)
    monkeypatch.setattr(target=session, name="commit", value=commit_mock)
    monkeypatch.setattr(target=session, name="rollback", value=rollback_mock)
    session_factory: MagicMock = MagicMock(
        spec=async_sessionmaker, return_value=session
    )
    app.state.database_session_factory = session_factory
    request: Request = Request(scope={"type": "http", "app": app})
    provider: AsyncGenerator[AsyncSession, None] = (
        database_dependencies_module.provide_database_session(request=request)
    )

    assert await anext(provider) is session
    close_mock.assert_not_awaited()
    if handler_error:
        error: RuntimeError = RuntimeError("Request failed.")
        with pytest.raises(expected_exception=RuntimeError) as exception_info:
            await provider.athrow(error)
        assert exception_info.value is error
    else:
        with pytest.raises(expected_exception=StopAsyncIteration):
            await anext(provider)

    session_factory.assert_called_once_with()
    close_mock.assert_awaited_once_with()
    commit_mock.assert_not_awaited()
    rollback_mock.assert_not_awaited()


@pytest.mark.anyio
async def test_fastapi_reuses_a_session_within_each_request_and_closes_it(
    database_dependencies_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resolve and close one session per request through real dependencies."""
    app: FastAPI = FastAPI()
    first_session: AsyncSession = AsyncSession()
    second_session: AsyncSession = AsyncSession()
    first_close: AsyncMock = AsyncMock(wraps=first_session.close)
    second_close: AsyncMock = AsyncMock(wraps=second_session.close)
    monkeypatch.setattr(target=first_session, name="close", value=first_close)
    monkeypatch.setattr(
        target=second_session, name="close", value=second_close
    )
    session_factory: MagicMock = MagicMock(
        spec=async_sessionmaker, side_effect=[first_session, second_session]
    )
    app.state.database_session_factory = session_factory
    provide_session: Callable[[Request], AsyncIterator[AsyncSession]] = (
        database_dependencies_module.provide_database_session
    )

    async def dependency_check() -> dict[str, str]:
        """Check that cleanup has not run before the request handler."""
        second_close.assert_not_awaited()
        return {"status": "ok"}

    app.add_api_route(
        path="/database-dependency-check",
        endpoint=dependency_check,
        methods=["GET"],
        dependencies=[
            Depends(dependency=provide_session),
            Depends(dependency=provide_session),
        ],
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        first_response: Response = await client.get(
            url="/database-dependency-check"
        )
        assert first_response.status_code == 200
        assert first_response.json() == {"status": "ok"}
        first_close.assert_awaited_once_with()
        second_close.assert_not_awaited()

        second_response: Response = await client.get(
            url="/database-dependency-check"
        )
        assert second_response.status_code == 200

    assert session_factory.call_args_list == [call(), call()]
    first_close.assert_awaited_once_with()
    second_close.assert_awaited_once_with()
