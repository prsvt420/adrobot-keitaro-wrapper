import pytest
from fastapi import FastAPI

from src.core.context_vars import request_id_context_var


@pytest.fixture
def request_context_route(http_app: FastAPI) -> None:
    """Expose the request context through a test endpoint."""

    async def request_context() -> dict[str, str | None]:
        """Return the request ID seen by the endpoint."""
        return {"request_id": request_id_context_var.get()}

    http_app.add_api_route(
        path="/request-context", endpoint=request_context, methods=["GET"]
    )
