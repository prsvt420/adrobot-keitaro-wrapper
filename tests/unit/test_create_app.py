from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from fastapi import FastAPI
from pydantic import SecretStr

if TYPE_CHECKING:
    from src.core.settings import Settings

API_KEY: str = "app-factory-tests-only"


@pytest.fixture(autouse=True)
def configure_logging_mock(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
) -> MagicMock:
    """Keep factory calls from replacing pytest logging handlers."""
    logging_mock: MagicMock = MagicMock()
    monkeypatch.setattr(
        target=main_module, name="configure_logging", value=logging_mock
    )

    return logging_mock


@pytest.mark.parametrize(argnames="app_debug", argvalues=[False, True])
def test_create_app_configures_fastapi(
    main_module: ModuleType,
    settings_class: type[Settings],
    monkeypatch: pytest.MonkeyPatch,
    configure_logging_mock: MagicMock,
    app_debug: bool,
) -> None:
    """Apply configured metadata, debug mode and application routes."""
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        app_debug=app_debug,
        app_title="Factory test app",
        app_version="1.2.3",
        app_description="Application factory test description",
        log_level="DEBUG",
    )
    monkeypatch.setattr(target=main_module, name="settings", value=settings)

    app: FastAPI = main_module.create_app()

    assert app.debug is app_debug
    assert app.title == "Factory test app"
    assert app.version == "1.2.3"
    assert app.description == "Application factory test description"
    configure_logging_mock.assert_called_once_with(log_level="DEBUG")
    openapi_schema: dict[str, Any] = app.openapi()
    assert openapi_schema["info"]["title"] == "Factory test app"
    assert openapi_schema["info"]["version"] == "1.2.3"
    assert openapi_schema["info"]["description"] == (
        "Application factory test description"
    )
    assert "/livez" in openapi_schema["paths"]


def test_create_app_configures_logging_on_every_call(
    main_module: ModuleType,
    settings_class: type[Settings],
    configure_logging_mock: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configure logging with the current level on every factory call."""
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        log_level="DEBUG",
    )
    monkeypatch.setattr(target=main_module, name="settings", value=settings)

    main_module.create_app()
    settings.log_level = "ERROR"
    main_module.create_app()

    assert configure_logging_mock.call_args_list == [
        call(log_level="DEBUG"),
        call(log_level="ERROR"),
    ]


def test_create_app_returns_separate_instances(
    main_module: ModuleType,
) -> None:
    """Create an independent application for each factory call."""
    first_app: FastAPI = main_module.create_app()
    second_app: FastAPI = main_module.create_app()

    assert first_app is not second_app


def test_main_exposes_app(main_module: ModuleType) -> None:
    """Expose an initialized FastAPI application for ASGI servers."""
    assert isinstance(main_module.app, FastAPI)
    assert main_module.app.title == main_module.settings.app_title
    assert main_module.app.version == main_module.settings.app_version
    assert main_module.app.description == (
        main_module.settings.app_description
    )
    assert main_module.app.debug is main_module.settings.app_debug
    assert "/livez" in main_module.app.openapi()["paths"]


@pytest.mark.anyio
@pytest.mark.parametrize(argnames="use_global_app", argvalues=[False, True])
async def test_app_runs_lifespan(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
    use_global_app: bool,
) -> None:
    """Keep startup and shutdown hooks working with included routers."""
    app: FastAPI = (
        main_module.app if use_global_app else main_module.create_app()
    )
    logger_mock: MagicMock = MagicMock()
    client_mock: AsyncMock = AsyncMock(spec=main_module.KeitaroClient)
    client_factory_mock: AsyncMock = AsyncMock(
        spec=main_module.create_keitaro_client,
        return_value=client_mock,
    )
    monkeypatch.setattr(target=main_module, name="logger", value=logger_mock)
    monkeypatch.setattr(
        target=main_module,
        name="create_keitaro_client",
        value=client_factory_mock,
    )

    async with app.router.lifespan_context(app):
        client_factory_mock.assert_awaited_once_with()
        assert app.state.keitaro_client is client_mock
        assert app.state.database_engine is (
            database_engine_factory_mock.return_value
        )
        assert app.state.database_session_factory is (
            database_session_factory_mock.return_value
        )
        client_mock.aclose.assert_not_awaited()
        logger_mock.info.assert_called_once()
        assert logger_mock.info.call_args.kwargs["extra"]["event"] == (
            "app_started"
        )

    client_mock.aclose.assert_awaited_once_with()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()
    assert [
        log_call.kwargs["extra"]["event"]
        for log_call in logger_mock.info.call_args_list
    ] == ["app_started", "app_stopped"]
