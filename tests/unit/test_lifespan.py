from logging import Logger
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker


@pytest.fixture(autouse=True)
def keitaro_client_factory_mock(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
) -> AsyncMock:
    """Replace the HTTP client factory with an isolated async mock."""
    client_mock: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    factory_mock: AsyncMock = AsyncMock(
        spec=main_module.create_keitaro_client,
        return_value=client_mock,
    )
    monkeypatch.setattr(
        target=main_module,
        name="create_keitaro_client",
        value=factory_mock,
    )
    return factory_mock


@pytest.mark.anyio
async def test_lifespan_logs_app_lifetime(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
) -> None:
    """Log startup metadata and application uptime during shutdown."""
    app: FastAPI = FastAPI(debug=True, title="Test app", version="1.2.3")
    monotonic_mock: MagicMock = MagicMock(side_effect=[1.0, 3.3456])
    logger_mock: MagicMock = MagicMock(spec=Logger)
    monkeypatch.setattr(
        target=main_module, name="monotonic", value=monotonic_mock
    )
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)

    async with main_module.lifespan(app=app):
        keitaro_client_factory_mock.assert_awaited_once_with()
        assert app.state.keitaro_client is (
            keitaro_client_factory_mock.return_value
        )
        assert app.state.database_engine is (
            database_engine_factory_mock.return_value
        )
        assert app.state.database_session_factory is (
            database_session_factory_mock.return_value
        )
        database_engine_factory_mock.assert_called_once_with()
        database_session_factory_mock.assert_called_once_with(
            engine=database_engine_factory_mock.return_value
        )
        database_engine_factory_mock.return_value.dispose.assert_not_awaited()
        keitaro_client_factory_mock.return_value.aclose.assert_not_awaited()
        monotonic_mock.assert_called_once_with()
        logger_mock.info.assert_called_once_with(
            msg="App started.",
            extra={
                "event": "app_started",
                "debug": True,
                "title": "Test app",
                "version": "1.2.3",
            },
        )

    keitaro_client_factory_mock.return_value.aclose.assert_awaited_once_with()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()
    assert monotonic_mock.call_count == 2
    assert logger_mock.info.call_args_list == [
        call(
            msg="App started.",
            extra={
                "event": "app_started",
                "debug": True,
                "title": "Test app",
                "version": "1.2.3",
            },
        ),
        call(
            msg="App stopped.",
            extra={"event": "app_stopped", "uptime_seconds": 2.346},
        ),
    ]


@pytest.mark.anyio
async def test_lifespan_logs_shutdown_after_body_error(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
) -> None:
    """Log shutdown and preserve an error from the running application."""
    app: FastAPI = FastAPI()
    body_error: RuntimeError = RuntimeError("App operation failed.")
    monotonic_mock: MagicMock = MagicMock(side_effect=[10.0, 12.5])
    logger_mock: MagicMock = MagicMock(spec=Logger)
    monkeypatch.setattr(
        target=main_module, name="monotonic", value=monotonic_mock
    )
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)

    with pytest.raises(expected_exception=RuntimeError) as exception_info:
        async with main_module.lifespan(app=app):
            assert app.state.keitaro_client is (
                keitaro_client_factory_mock.return_value
            )
            assert logger_mock.info.call_count == 1
            raise body_error

    assert exception_info.value is body_error
    keitaro_client_factory_mock.assert_awaited_once_with()
    keitaro_client_factory_mock.return_value.aclose.assert_awaited_once_with()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()
    assert monotonic_mock.call_count == 2
    assert logger_mock.info.call_args_list == [
        call(
            msg="App started.",
            extra={
                "event": "app_started",
                "debug": False,
                "title": app.title,
                "version": app.version,
            },
        ),
        call(
            msg="App stopped.",
            extra={"event": "app_stopped", "uptime_seconds": 2.5},
        ),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="reuse_app", argvalues=[False, True])
async def test_lifespan_creates_a_client_for_each_startup(
    main_module: ModuleType,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
    reuse_app: bool,
) -> None:
    """Keep resources separate across apps and repeated lifespans."""
    first_app: FastAPI = FastAPI()
    second_app: FastAPI = first_app if reuse_app else FastAPI()
    first_client: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    second_client: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    keitaro_client_factory_mock.side_effect = [first_client, second_client]
    first_engine: MagicMock = MagicMock(spec=AsyncEngine)
    second_engine: MagicMock = MagicMock(spec=AsyncEngine)
    first_session_factory: MagicMock = MagicMock(spec=async_sessionmaker)
    second_session_factory: MagicMock = MagicMock(spec=async_sessionmaker)
    database_engine_factory_mock.side_effect = [first_engine, second_engine]
    database_session_factory_mock.side_effect = [
        first_session_factory,
        second_session_factory,
    ]

    async with main_module.lifespan(app=first_app):
        assert first_app.state.keitaro_client is first_client
        assert first_app.state.database_engine is first_engine
        assert (
            first_app.state.database_session_factory is first_session_factory
        )
        first_engine.dispose.assert_not_awaited()
        first_client.aclose.assert_not_awaited()

    first_client.aclose.assert_awaited_once_with()
    first_engine.dispose.assert_awaited_once_with()

    async with main_module.lifespan(app=second_app):
        assert second_app.state.keitaro_client is second_client
        assert second_app.state.database_engine is second_engine
        assert (
            second_app.state.database_session_factory is second_session_factory
        )
        second_engine.dispose.assert_not_awaited()
        second_client.aclose.assert_not_awaited()

    assert keitaro_client_factory_mock.await_args_list == [call(), call()]
    first_client.aclose.assert_awaited_once_with()
    second_client.aclose.assert_awaited_once_with()
    first_engine.dispose.assert_awaited_once_with()
    second_engine.dispose.assert_awaited_once_with()
    assert database_engine_factory_mock.call_args_list == [call(), call()]
    assert database_session_factory_mock.call_args_list == [
        call(engine=first_engine),
        call(engine=second_engine),
    ]


@pytest.mark.anyio
async def test_lifespan_preserves_client_startup_error(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
) -> None:
    """Stop startup when the client cannot be created."""
    app: FastAPI = FastAPI()
    startup_error: RuntimeError = RuntimeError("Client startup failed.")
    logger_mock: MagicMock = MagicMock(spec=Logger)
    keitaro_client_factory_mock.side_effect = startup_error
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)

    with pytest.raises(expected_exception=RuntimeError) as exception_info:
        async with main_module.lifespan(app=app):
            pytest.fail("Startup must fail before entering the application.")

    assert exception_info.value is startup_error
    assert not hasattr(app.state, "keitaro_client")
    assert not hasattr(app.state, "database_engine")
    assert not hasattr(app.state, "database_session_factory")
    keitaro_client_factory_mock.assert_awaited_once_with()
    keitaro_client_factory_mock.return_value.aclose.assert_not_awaited()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()
    logger_mock.info.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="failed_factory", argvalues=["engine", "session"]
)
async def test_lifespan_cleans_up_after_database_startup_failure(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
    failed_factory: str,
) -> None:
    """Release a created engine when startup cannot finish."""
    app: FastAPI = FastAPI()
    startup_error: RuntimeError = RuntimeError("Database setup failed.")
    logger_mock: MagicMock = MagicMock(spec=Logger)
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)
    if failed_factory == "engine":
        database_engine_factory_mock.side_effect = startup_error
    else:
        database_session_factory_mock.side_effect = startup_error

    with pytest.raises(expected_exception=RuntimeError) as exception_info:
        async with main_module.lifespan(app=app):
            pytest.fail("Startup must not yield with incomplete resources.")

    assert exception_info.value is startup_error
    assert not hasattr(app.state, "database_engine")
    assert not hasattr(app.state, "database_session_factory")
    assert not hasattr(app.state, "keitaro_client")
    keitaro_client_factory_mock.assert_not_awaited()
    logger_mock.info.assert_not_called()
    if failed_factory == "engine":
        database_session_factory_mock.assert_not_called()
        database_engine_factory_mock.return_value.dispose.assert_not_awaited()
    else:
        engine_mock: MagicMock = database_engine_factory_mock.return_value
        engine_mock.dispose.assert_awaited_once_with()


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="failed_resource", argvalues=["client", "engine"]
)
async def test_lifespan_attempts_all_cleanup_when_one_close_fails(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
    failed_resource: str,
) -> None:
    """Attempt both cleanup operations even when one fails."""
    app: FastAPI = FastAPI()
    shutdown_error: RuntimeError = RuntimeError("Resource cleanup failed.")
    logger_mock: MagicMock = MagicMock(spec=Logger)
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)
    client_close: AsyncMock = keitaro_client_factory_mock.return_value.aclose
    engine_dispose: AsyncMock = (
        database_engine_factory_mock.return_value.dispose
    )
    failed_close: AsyncMock = (
        client_close if failed_resource == "client" else engine_dispose
    )
    failed_close.side_effect = shutdown_error

    with pytest.raises(expected_exception=RuntimeError) as exception_info:
        async with main_module.lifespan(app=app):
            client_close.assert_not_awaited()
            engine_dispose.assert_not_awaited()

    assert exception_info.value is shutdown_error
    client_close.assert_awaited_once_with()
    engine_dispose.assert_awaited_once_with()
    assert [
        log_call.kwargs["extra"]["event"]
        for log_call in logger_mock.info.call_args_list
    ] == ["app_started", "app_stopped"]


@pytest.mark.anyio
async def test_lifespan_keeps_body_error_context_when_client_close_fails(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
    database_engine_factory_mock: MagicMock,
) -> None:
    """Keep the original failure discoverable while disposing all resources."""
    app: FastAPI = FastAPI()
    body_error: RuntimeError = RuntimeError("App operation failed.")
    shutdown_error: RuntimeError = RuntimeError("Client cleanup failed.")
    logger_mock: MagicMock = MagicMock(spec=Logger)
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)
    client_close: AsyncMock = keitaro_client_factory_mock.return_value.aclose
    client_close.side_effect = shutdown_error

    with pytest.raises(expected_exception=RuntimeError) as exception_info:
        async with main_module.lifespan(app=app):
            raise body_error

    assert exception_info.value is shutdown_error
    assert shutdown_error.__context__ is body_error
    client_close.assert_awaited_once_with()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()
    assert [
        log_call.kwargs["extra"]["event"]
        for log_call in logger_mock.info.call_args_list
    ] == ["app_started", "app_stopped"]
