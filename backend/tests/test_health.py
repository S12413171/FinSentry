"""Smoke tests for the public liveness contract."""

import asyncio

from httpx import ASGITransport, AsyncClient, Response

from finsentry.main import app


def get_health_response() -> Response:
    async def request() -> Response:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            return await client.get("/healthz")

    return asyncio.run(request())


def test_health_endpoint_returns_typed_minimal_response() -> None:
    response = get_health_response()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "finsentry"}


def test_health_endpoint_does_not_expose_configuration() -> None:
    response = get_health_response()

    assert "policy_version" not in response.json()
    assert "database_url" not in response.json()
