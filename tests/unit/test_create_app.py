from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, call

import pytest
from fastapi import FastAPI
from pydantic import SecretStr

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings

API_KEY: str = "app-factory-tests-only"


@pytest.fixture(autouse=True)
def configure_logging_mock(
    main_module: ModuleType, monkeypatch: pytest.MonkeyPatch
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
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
    configure_logging_mock: MagicMock,
    app_debug: bool,
) -> None:
    """Apply configured metadata, debug mode and application lifespan."""
    app_settings: AppSettings = app_settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        app_debug=app_debug,
        app_title="Factory test app",
        app_version="1.2.3",
        app_description="Application factory test description",
        log_level="DEBUG",
    )
    monkeypatch.setattr(
        target=main_module, name="app_settings", value=app_settings
    )

    app: FastAPI = main_module.create_app()

    assert app.debug is app_debug
    assert app.title == "Factory test app"
    assert app.version == "1.2.3"
    assert app.description == "Application factory test description"
    assert app.router.lifespan_context is main_module.lifespan
    configure_logging_mock.assert_called_once_with(log_level="DEBUG")
    openapi_schema: dict[str, Any] = app.openapi()
    assert openapi_schema["info"]["title"] == "Factory test app"
    assert openapi_schema["info"]["version"] == "1.2.3"
    assert openapi_schema["info"]["description"] == (
        "Application factory test description"
    )


def test_create_app_configures_logging_on_every_call(
    main_module: ModuleType,
    app_settings_class: type[AppSettings],
    configure_logging_mock: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configure logging with the current level on every factory call."""
    app_settings: AppSettings = app_settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        log_level="DEBUG",
    )
    monkeypatch.setattr(
        target=main_module, name="app_settings", value=app_settings
    )

    main_module.create_app()
    app_settings.log_level = "ERROR"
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
    assert main_module.app.title == main_module.app_settings.app_title
    assert main_module.app.version == main_module.app_settings.app_version
    assert main_module.app.description == (
        main_module.app_settings.app_description
    )
    assert main_module.app.debug is main_module.app_settings.app_debug
    assert main_module.app.router.lifespan_context is main_module.lifespan
