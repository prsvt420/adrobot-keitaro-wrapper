from collections.abc import Iterator
from importlib import import_module
from logging import ERROR, INFO, Filter, LogRecord
from types import ModuleType
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from starlette.types import Message, Receive, Scope, Send

from src.context_vars import request_id_context_var
from src.middlewares import RequestLoggingMiddleware

LOGGER_NAME: str = "src.middlewares.request_logging_middleware"
REQUEST_LOGGING_MODULE: ModuleType = import_module(name=LOGGER_NAME)


def _http_scope() -> Scope:
    """Create an HTTP scope for middleware outcome tests."""
    return {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/campaigns",
        "query_string": b"ignored=value",
    }


async def _receive() -> Message:
    """Return an empty HTTP request."""
    return {"type": "http.request", "body": b"", "more_body": False}


def _request_records(caplog: pytest.LogCaptureFixture) -> list[LogRecord]:
    """Select outcomes emitted by the request logging middleware."""
    return [record for record in caplog.records if record.name == LOGGER_NAME]


@pytest.fixture
def fixed_request_timer(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make a completed request take exactly 2.345 milliseconds."""
    monkeypatch.setattr(
        target=REQUEST_LOGGING_MODULE,
        name="perf_counter_ns",
        value=MagicMock(side_effect=[1_000_000, 3_345_000]),
    )


@pytest.fixture
def request_context_logs(
    main_module: ModuleType, caplog: pytest.LogCaptureFixture
) -> Iterator[None]:
    """Capture request IDs using the configured application log filter."""
    logging_config_module: ModuleType = import_module(
        name="src.config.logging_config"
    )
    request_context_filter: Filter = (
        logging_config_module.RequestContextVarsFilter()
    )
    caplog.handler.addFilter(filter=request_context_filter)
    try:
        yield
    finally:
        caplog.handler.removeFilter(filter=request_context_filter)


@pytest.mark.anyio
async def test_request_logging_middleware_logs_completed_stream(
    caplog: pytest.LogCaptureFixture,
    fixed_request_timer: None,
) -> None:
    """Log once after the response stream completes and preserve its data."""
    response_messages: list[Message] = [
        {"type": "http.response.start", "status": 201, "headers": []},
        {"type": "http.response.body", "body": b"first", "more_body": True},
        {"type": "http.response.body", "body": b"last", "more_body": False},
    ]
    sent_messages: list[Message] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        """Stream a response before completing the ASGI call."""
        for message in response_messages:
            await send(message)
            assert _request_records(caplog=caplog) == []

    async def send(message: Message) -> None:
        """Capture each unchanged response message."""
        sent_messages.append(message)

    middleware: RequestLoggingMiddleware = RequestLoggingMiddleware(app=app)
    with caplog.at_level(level=INFO, logger=LOGGER_NAME):
        await middleware(scope=_http_scope(), receive=_receive, send=send)

    records: list[LogRecord] = _request_records(caplog=caplog)
    assert len(records) == 1
    record: LogRecord = records[0]
    assert record.levelno == INFO
    assert record.getMessage() == "HTTP request completed."
    assert record.__dict__["event"] == "http_request_completed"
    assert record.__dict__["method"] == "POST"
    assert record.__dict__["path"] == "/api/v1/campaigns"
    assert record.__dict__["status_code"] == 201
    assert record.__dict__["duration_ms"] == 2.345
    assert sent_messages == response_messages


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="scope_type", argvalues=["lifespan", "websocket"]
)
async def test_request_logging_middleware_bypasses_non_http_scope(
    scope_type: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Delegate non-HTTP scopes without generating request logs."""
    scope: Scope = {"type": scope_type}
    observed_scopes: list[Scope] = []

    async def send(message: Message) -> None:
        """Accept unused ASGI messages."""

    async def app(
        app_scope: Scope, app_receive: Receive, app_send: Send
    ) -> None:
        """Receive the original ASGI arguments."""
        observed_scopes.append(app_scope)
        assert app_receive is _receive
        assert app_send is send

    middleware: RequestLoggingMiddleware = RequestLoggingMiddleware(app=app)
    with caplog.at_level(level=INFO, logger=LOGGER_NAME):
        await middleware(scope=scope, receive=_receive, send=send)

    assert observed_scopes == [scope]
    assert observed_scopes[0] is scope
    assert _request_records(caplog=caplog) == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("response_status_code", "logged_status_code"),
    argvalues=[(None, 500), (418, 418)],
)
async def test_request_logging_middleware_logs_failed_request(
    response_status_code: int | None,
    logged_status_code: int,
    caplog: pytest.LogCaptureFixture,
    fixed_request_timer: None,
) -> None:
    """Log failures with traceback and preserve the original exception."""
    request_error: RuntimeError = RuntimeError("Request failed.")

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        """Fail before or after starting an HTTP response."""
        if response_status_code is not None:
            await send(
                {
                    "type": "http.response.start",
                    "status": response_status_code,
                    "headers": [],
                }
            )
        raise request_error

    async def send(message: Message) -> None:
        """Accept response messages preceding the error."""

    middleware: RequestLoggingMiddleware = RequestLoggingMiddleware(app=app)
    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        with pytest.raises(expected_exception=RuntimeError) as exception_info:
            await middleware(scope=_http_scope(), receive=_receive, send=send)

    assert exception_info.value is request_error
    records: list[LogRecord] = _request_records(caplog=caplog)
    assert len(records) == 1
    record: LogRecord = records[0]
    assert record.levelno == ERROR
    assert record.getMessage() == "HTTP request failed."
    assert record.__dict__["event"] == "http_request_failed"
    assert record.__dict__["method"] == "POST"
    assert record.__dict__["path"] == "/api/v1/campaigns"
    assert record.__dict__["status_code"] == logged_status_code
    assert record.__dict__["duration_ms"] == 2.345
    assert record.__dict__["exception_type"] == "RuntimeError"
    assert record.exc_info is not None
    assert record.exc_info[1] is request_error


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("url", "status_code", "headers"),
    argvalues=[
        ("/livez?ignored=value", 200, {}),
        ("/missing?ignored=value", 404, {"X-Request-ID": "client-request"}),
    ],
)
async def test_request_logging_middleware_correlates_completed_requests(
    http_client: AsyncClient,
    caplog: pytest.LogCaptureFixture,
    request_context_logs: None,
    url: str,
    status_code: int,
    headers: dict[str, str],
) -> None:
    """Correlate successful and handled-error outcomes with response IDs."""
    with caplog.at_level(level=INFO, logger=LOGGER_NAME):
        response: Response = await http_client.get(url=url, headers=headers)

    assert response.status_code == status_code
    records: list[LogRecord] = _request_records(caplog=caplog)
    assert len(records) == 1
    record: LogRecord = records[0]
    assert record.__dict__["event"] == "http_request_completed"
    assert record.__dict__["request_id"] == response.headers["X-Request-ID"]
    assert record.__dict__["method"] == "GET"
    assert record.__dict__["path"] == url.split("?", maxsplit=1)[0]
    assert record.__dict__["status_code"] == status_code
    assert record.__dict__["duration_ms"] >= 0
    assert request_id_context_var.get() is None


@pytest.mark.anyio
async def test_request_logging_middleware_correlates_failed_request(
    http_app: FastAPI,
    http_client: AsyncClient,
    caplog: pytest.LogCaptureFixture,
    request_context_logs: None,
) -> None:
    """Retain request context while logging an unhandled endpoint error."""
    request_error: RuntimeError = RuntimeError("Request failed.")

    async def fail_request() -> None:
        """Raise an unhandled application error."""
        raise request_error

    http_app.add_api_route(
        path="/failed-request", endpoint=fail_request, methods=["GET"]
    )
    with caplog.at_level(level=ERROR, logger=LOGGER_NAME):
        with pytest.raises(expected_exception=RuntimeError) as exception_info:
            await http_client.get(
                url="/failed-request",
                headers={"X-Request-ID": "failed-request"},
            )

    assert exception_info.value is request_error
    records: list[LogRecord] = _request_records(caplog=caplog)
    assert len(records) == 1
    record: LogRecord = records[0]
    assert record.__dict__["event"] == "http_request_failed"
    assert record.__dict__["request_id"] == "failed-request"
    assert record.__dict__["status_code"] == 500
    assert record.exc_info is not None
    assert request_id_context_var.get() is None
