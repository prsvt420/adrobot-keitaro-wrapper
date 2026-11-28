from types import ModuleType
from unittest.mock import ANY, AsyncMock, MagicMock, call

import pytest
from fastapi import Depends, FastAPI
from httpx import AsyncClient, Response


def _register_service_endpoint(
    http_app: FastAPI, campaign_module: ModuleType
) -> None:
    """Resolve the service through a real FastAPI dependency graph."""

    async def dependency_check() -> dict[str, str]:
        """Confirm that all dependencies have been resolved."""
        return {"status": "ok"}

    http_app.add_api_route(
        path="/dependency-check",
        endpoint=dependency_check,
        methods=["GET"],
        dependencies=[
            Depends(dependency=campaign_module.provide_campaign_service)
        ],
    )


@pytest.mark.anyio
async def test_dependencies_reuse_client_owned_by_lifespan(
    campaign_dependencies_module: ModuleType,
    keitaro_dependencies_module: ModuleType,
    main_module: ModuleType,
    http_app: FastAPI,
    http_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    database_engine_factory_mock: MagicMock,
    database_session_factory_mock: MagicMock,
) -> None:
    """Reuse the application client across requests and close on shutdown."""
    client_mock: AsyncMock = AsyncMock(
        spec=keitaro_dependencies_module.KeitaroClient
    )
    client_factory: AsyncMock = AsyncMock(return_value=client_mock)
    service_factory: MagicMock = MagicMock(
        wraps=campaign_dependencies_module.CampaignService
    )
    monkeypatch.setattr(
        target=main_module,
        name="create_keitaro_client",
        value=client_factory,
    )
    monkeypatch.setattr(
        target=campaign_dependencies_module,
        name="CampaignService",
        value=service_factory,
    )
    _register_service_endpoint(
        http_app=http_app,
        campaign_module=campaign_dependencies_module,
    )

    async with http_app.router.lifespan_context(http_app):
        for _ in range(2):
            response: Response = await http_client.get(url="/dependency-check")
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}

        client_factory.assert_awaited_once_with()
        assert http_app.state.keitaro_client is client_mock
        assert service_factory.call_args_list == [
            call(keitaro_client=client_mock, campaign_repository=ANY),
            call(keitaro_client=client_mock, campaign_repository=ANY),
        ]
        assert client_mock.mock_calls == []

    client_mock.aclose.assert_awaited_once_with()
    engine_mock: MagicMock = database_engine_factory_mock.return_value
    engine_mock.dispose.assert_awaited_once_with()


@pytest.mark.anyio
async def test_service_dependency_accepts_client_override(
    campaign_dependencies_module: ModuleType,
    keitaro_dependencies_module: ModuleType,
    http_app: FastAPI,
    http_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    campaign_repository_mock: MagicMock,
) -> None:
    """Allow replacing providers without populating application state."""
    client_mock: AsyncMock = AsyncMock(
        spec=keitaro_dependencies_module.KeitaroClient
    )
    service_factory: MagicMock = MagicMock(
        wraps=campaign_dependencies_module.CampaignService
    )

    async def override_keitaro_client() -> object:
        """Supply a client independently of the application lifespan."""
        return client_mock

    monkeypatch.setitem(
        dic=http_app.dependency_overrides,
        name=keitaro_dependencies_module.provide_keitaro_client,
        value=override_keitaro_client,
    )
    monkeypatch.setattr(
        target=campaign_dependencies_module,
        name="CampaignService",
        value=service_factory,
    )
    _register_service_endpoint(
        http_app=http_app,
        campaign_module=campaign_dependencies_module,
    )

    async def override_repository() -> object:
        """Provide state storage without a real database session."""
        return campaign_repository_mock

    monkeypatch.setitem(
        dic=http_app.dependency_overrides,
        name=campaign_dependencies_module.provide_campaign_repository,
        value=override_repository,
    )
    response: Response = await http_client.get(url="/dependency-check")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    service_factory.assert_called_once_with(
        keitaro_client=client_mock,
        campaign_repository=campaign_repository_mock,
    )
    assert not hasattr(http_app.state, "keitaro_client")
    assert client_mock.mock_calls == []
