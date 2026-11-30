"""Tests for health endpoint and general API behavior."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    res = await client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["service"] == "marginalia"


@pytest.mark.asyncio
async def test_openapi_docs_available(client: AsyncClient):
    res = await client.get("/docs")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_404_for_unknown_route(client: AsyncClient):
    res = await client.get("/nonexistent-route")
    assert res.status_code in (404, 405)


@pytest.mark.asyncio
async def test_chat_unauthenticated(client: AsyncClient):
    res = await client.post(
        "/chat",
        json={"question": "What is machine learning?"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_chats_list_unauthenticated(client: AsyncClient):
    res = await client.get("/chats")
    assert res.status_code == 401
