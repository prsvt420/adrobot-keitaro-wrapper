import asyncio
from collections.abc import Sequence
from contextvars import Token
from importlib import import_module
from logging import INFO, Filter, Logger, LogRecord, getLogger
from types import ModuleType
from uuid import UUID

import pytest
from fastapi import FastAPI, status
from httpx import AsyncClient, Response
from starlette.types import Message, Receive, Scope, Send

from src.api.middlewares import RequestIDMiddleware
from src.core.context_vars import request_id_context_var


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames="headers", argvalues=[{}, {"X-Request-ID": ""}]
)
async def test_request_id_middleware_generates_uuid(
    http_client: AsyncClient,
    request_context_route: None,
    headers: dict[str, str],
) -> None:
    """Generate a UUID when no nonempty request ID was supplied."""
    response: Response = await http_client.get(
        url="/request-context", headers=headers
    )

    assert response.status_code == status.HTTP_200_OK
    response_request_id: str = response.headers["X-Request-ID"]
    request_uuid: UUID = UUID(hex=response_request_id)
    assert request_uuid.version == 4
    assert str(request_uuid) == response_request_id
    assert response.json() == {"request_id": response_request_id}
    assert request_id_context_var.get() is None


@pytest.mark.anyio
async def test_request_id_middleware_preserves_provided_id(
    http_client: AsyncClient,
    request_context_route: None,
) -> None:
    """Propagate the caller's request ID and restore the outer context."""
    previous_token: Token[str | None] = request_id_context_var.set(
        request_id="outer-request"
    )
    try:
        response: Response = await http_client.get(
            url="/request-context", headers={"x-request-id": "client-request"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.headers["X-Request-ID"] == "client-request"
        assert response.json() == {"request_id": "client-request"}
        assert request_id_context_var.get() == "outer-request"
    finally:
        request_id_context_var.reset(token=previous_token)


@pytest.mark.anyio
async def test_request_id_middleware_correlates_logs(
    http_app: FastAPI,
    http_client: AsyncClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Attach the response request ID to logs emitted by an endpoint."""
    logging_module: ModuleType = import_module(name="src.core.logging")
    request_context_filter: Filter = logging_module.RequestContextVarsFilter()
    logger: Logger = getLogger(name=__name__)

    async def log_request() -> dict[str, str]:
        """Emit an application log while the request context is active."""
        logger.info(msg="Request context observed.")
        return {"status": "ok"}

    http_app.add_api_route(
        path="/log-request", endpoint=log_request, methods=["GET"]
    )
    caplog.handler.addFilter(filter=request_context_filter)
    try:
        with caplog.at_level(level=INFO, logger=__name__):
            response: Response = await http_client.get(url="/log-request")
    finally:
        caplog.handler.removeFilter(filter=request_context_filter)

    assert response.status_code == status.HTTP_200_OK
    records: list[LogRecord] = [
        record for record in caplog.records if record.name == __name__
    ]
    assert len(records) == 1
    assert records[0].getMessage() == "Request context observed."
    assert records[0].__dict__["request_id"] == (
        response.headers["X-Request-ID"]
    )


@pytest.mark.anyio
async def test_request_id_middleware_restores_context_after_error(
    http_app: FastAPI,
    http_client: AsyncClient,
) -> None:
    """Preserve endpoint errors and restore the previous request context."""
    observed_request_ids: list[str | None] = []
    endpoint_error: RuntimeError = RuntimeError("Request failed.")

    async def fail_request() -> None:
        """Observe the request context before failing."""
        observed_request_ids.append(request_id_context_var.get())
        raise endpoint_error

    http_app.add_api_route(
        path="/failed-request", endpoint=fail_request, methods=["GET"]
    )
    previous_token: Token[str | None] = request_id_context_var.set(
        request_id="outer-request"
    )
    try:
        with pytest.raises(expected_exception=RuntimeError) as exception_info:
            await http_client.get(
                url="/failed-request",
                headers={"X-Request-ID": "failed-request"},
            )

        assert exception_info.value is endpoint_error
        assert observed_request_ids == ["failed-request"]
        assert request_id_context_var.get() == "outer-request"
    finally:
        request_id_context_var.reset(token=previous_token)


@pytest.mark.anyio
async def test_request_id_middleware_isolates_concurrent_requests(
    http_app: FastAPI,
    http_client: AsyncClient,
) -> None:
    """Keep overlapping requests separate while they suspend execution."""
    request_ready: dict[str, asyncio.Event] = {
        "first": asyncio.Event(),
        "second": asyncio.Event(),
    }

    async def overlap_requests(request_name: str) -> dict[str, str | None]:
        """Read context before and after the other request becomes active."""
        initial_request_id: str | None = request_id_context_var.get()
        request_ready[request_name].set()
        other_request: str = "second" if request_name == "first" else "first"
        await request_ready[other_request].wait()
        return {
            "before": initial_request_id,
            "after": request_id_context_var.get(),
        }

    http_app.add_api_route(
        path="/overlap/{request_name}",
        endpoint=overlap_requests,
        methods=["GET"],
    )
    responses: Sequence[Response] = await asyncio.wait_for(
        fut=asyncio.gather(
            http_client.get(
                url="/overlap/first",
                headers={"X-Request-ID": "first-request"},
            ),
            http_client.get(url="/overlap/second"),
        ),
        timeout=5.0,
    )

    first_response: Response
    second_response: Response
    first_response, second_response = responses
    assert first_response.status_code == status.HTTP_200_OK
    assert second_response.status_code == status.HTTP_200_OK
    assert first_response.headers["X-Request-ID"] == "first-request"
    assert second_response.headers["X-Request-ID"] != "first-request"
    for response in responses:
        response_request_id: str = response.headers["X-Request-ID"]
        assert response.json() == {
            "before": response_request_id,
            "after": response_request_id,
        }
    assert request_id_context_var.get() is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    argnames=("scope_type", "message_type"),
    argvalues=[
        ("lifespan", "lifespan.startup.complete"),
        ("websocket", "websocket.accept"),
    ],
)
async def test_request_id_middleware_bypasses_non_http_scope(
    scope_type: str, message_type: str
) -> None:
    """Delegate non-HTTP scopes and messages without changing context."""
    scope: Scope = {"type": scope_type}
    sent_messages: list[Message] = []
    response_message: Message = {"type": message_type}

    async def receive() -> Message:
        """Provide an unused receive callable."""
        return {"type": "lifespan.startup"}

    async def send(message: Message) -> None:
        """Capture the delegated response message."""
        sent_messages.append(message)

    async def app(
        app_scope: Scope, app_receive: Receive, app_send: Send
    ) -> None:
        """Observe the original ASGI call and outer request context."""
        assert app_scope is scope
        assert app_receive is receive
        assert app_send is send
        assert request_id_context_var.get() == "outer-request"
        await app_send(response_message)

    middleware: RequestIDMiddleware = RequestIDMiddleware(app=app)
    previous_token: Token[str | None] = request_id_context_var.set(
        request_id="outer-request"
    )
    try:
        await middleware(scope=scope, receive=receive, send=send)

        assert sent_messages == [response_message]
        assert sent_messages[0] is response_message
        assert request_id_context_var.get() == "outer-request"
    finally:
        request_id_context_var.reset(token=previous_token)
