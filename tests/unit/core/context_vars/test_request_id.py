import asyncio
from collections.abc import Sequence
from contextvars import Context, Token

from src.core.context_vars.request_id import (
    RequestIDContextVar,
)


def test_request_id_context_var_returns_none_by_default() -> None:
    """Return None before a request ID is assigned."""
    request_id_context_var: RequestIDContextVar = RequestIDContextVar()

    assert request_id_context_var.get() is None


def test_request_id_context_var_sets_and_restores_values() -> None:
    """Restore request IDs in reverse token order."""
    request_id_context_var: RequestIDContextVar = RequestIDContextVar()
    first_token: Token[str | None] = request_id_context_var.set(
        request_id="request-1"
    )
    second_token: Token[str | None] = request_id_context_var.set(
        request_id="request-2"
    )

    assert request_id_context_var.get() == "request-2"

    request_id_context_var.reset(token=second_token)

    assert request_id_context_var.get() == "request-1"

    request_id_context_var.reset(token=first_token)

    assert request_id_context_var.get() is None


def test_request_id_context_var_isolates_execution_contexts() -> None:
    """Keep request IDs isolated between execution contexts."""
    request_id_context_var: RequestIDContextVar = RequestIDContextVar()
    request_context: Context = Context()

    request_context.run(request_id_context_var.set, "request-1")

    assert request_id_context_var.get() is None
    assert request_context.run(request_id_context_var.get) == "request-1"


def test_request_id_context_var_isolates_async_tasks() -> None:
    """Keep concurrent request IDs separate and restore the parent context."""
    request_id_context_var: RequestIDContextVar = RequestIDContextVar()
    parent_token: Token[str | None] = request_id_context_var.set(
        request_id="parent-request"
    )

    async def run_request(
        request_id: str,
        ready: asyncio.Event,
        other_ready: asyncio.Event,
    ) -> str | None:
        """Read one task's request ID while another task is active."""
        token: Token[str | None] = request_id_context_var.set(
            request_id=request_id
        )
        try:
            ready.set()
            await other_ready.wait()
            return request_id_context_var.get()
        finally:
            request_id_context_var.reset(token=token)

    async def run_requests() -> list[str | None]:
        """Overlap two requests in their own task contexts."""
        first_ready: asyncio.Event = asyncio.Event()
        second_ready: asyncio.Event = asyncio.Event()
        request_ids: Sequence[str | None] = await asyncio.gather(
            run_request(
                request_id="request-1",
                ready=first_ready,
                other_ready=second_ready,
            ),
            run_request(
                request_id="request-2",
                ready=second_ready,
                other_ready=first_ready,
            ),
        )
        return list(request_ids)

    request_ids: list[str | None] = asyncio.run(main=run_requests())

    assert request_ids == ["request-1", "request-2"]
    assert request_id_context_var.get() == "parent-request"

    request_id_context_var.reset(token=parent_token)

    assert request_id_context_var.get() is None
