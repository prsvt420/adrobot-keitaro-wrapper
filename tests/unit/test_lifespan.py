from logging import Logger
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from fastapi import FastAPI


@pytest.fixture(autouse=True)
def keitaro_client_factory_mock(
    main_module: ModuleType, monkeypatch: pytest.MonkeyPatch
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
    reuse_app: bool,
) -> None:
    """Keep client instances separate across apps and repeated lifespans."""
    first_app: FastAPI = FastAPI()
    second_app: FastAPI = first_app if reuse_app else FastAPI()
    first_client: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    second_client: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    keitaro_client_factory_mock.side_effect = [first_client, second_client]

    async with main_module.lifespan(app=first_app):
        assert first_app.state.keitaro_client is first_client
        first_client.aclose.assert_not_awaited()

    first_client.aclose.assert_awaited_once_with()

    async with main_module.lifespan(app=second_app):
        assert second_app.state.keitaro_client is second_client
        second_client.aclose.assert_not_awaited()

    assert keitaro_client_factory_mock.await_args_list == [call(), call()]
    first_client.aclose.assert_awaited_once_with()
    second_client.aclose.assert_awaited_once_with()


@pytest.mark.anyio
async def test_lifespan_preserves_client_startup_error(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    keitaro_client_factory_mock: AsyncMock,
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
    keitaro_client_factory_mock.assert_awaited_once_with()
    keitaro_client_factory_mock.return_value.aclose.assert_not_awaited()
    logger_mock.info.assert_not_called()
