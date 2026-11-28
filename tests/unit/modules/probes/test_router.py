from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient, Response


@pytest.mark.anyio
async def test_livez_endpoint_returns_alive_status(
    http_client: AsyncClient,
) -> None:
    """Report that the app process is alive."""
    response: Response = await http_client.get(url="/livez")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "alive"}
    assert response.headers["content-type"] == "application/json"


@pytest.mark.anyio
async def test_openapi_documents_livez_endpoint(
    http_client: AsyncClient,
) -> None:
    """Publish the liveness probe under the probes tag."""
    response: Response = await http_client.get(url="/openapi.json")

    assert response.status_code == status.HTTP_200_OK
    operation: dict[str, Any] = response.json()["paths"]["/livez"]["get"]
    assert operation["tags"] == ["probes"]
    assert operation["responses"]["200"]["description"] == "App is alive"
