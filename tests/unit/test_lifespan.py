from logging import Logger
from types import ModuleType
from unittest.mock import MagicMock, call

import pytest
from fastapi import FastAPI


@pytest.mark.anyio
async def test_lifespan_logs_app_lifetime(
    main_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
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
            assert logger_mock.info.call_count == 1
            raise body_error

    assert exception_info.value is body_error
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
