from typing import cast

from fastapi import Request

from src.integrations.keitaro import KeitaroClient


async def provide_keitaro_client(request: Request) -> KeitaroClient:
    """Return the Keitaro client managed by the application."""
    return cast(KeitaroClient, request.app.state.keitaro_client)
