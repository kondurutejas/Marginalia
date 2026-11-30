"""Tests for auth endpoints."""

import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    res = await client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "securepass123"},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "new@example.com"
    assert "id" in data
    assert "marginalia_session" in res.cookies


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "dup@example.com", "password": "securepass123"},
    )
    res = await client.post(
        "/auth/register",
        json={"email": "dup@example.com", "password": "securepass456"},
    )
    assert res.status_code == 409
    assert "already exists" in res.json()["detail"]


@pytest.mark.asyncio
async def test_register_short_password(client: AsyncClient):
    res = await client.post(
        "/auth/register",
        json={"email": "short@example.com", "password": "1234567"},
    )
    assert res.status_code == 422  # Pydantic validation


@pytest.mark.asyncio
async def test_register_invalid_email(client: AsyncClient):
    res = await client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "securepass123"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "login@example.com", "password": "securepass123"},
    )
    res = await client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": "securepass123"},
    )
    assert res.status_code == 200
    assert res.json()["email"] == "login@example.com"
    assert "marginalia_session" in res.cookies


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "wrong@example.com", "password": "securepass123"},
    )
    res = await client.post(
        "/auth/login",
        json={"email": "wrong@example.com", "password": "wrongpassword"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    res = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "securepass123"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_authenticated(auth_client: AsyncClient):
    res = await auth_client.get("/auth/me")
    assert res.status_code == 200
    assert res.json()["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_me_unauthenticated(client: AsyncClient):
    res = await client.get("/auth/me")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_logout(auth_client: AsyncClient):
    res = await auth_client.post("/auth/logout")
    assert res.status_code == 200

    # After logout, /me should fail
    res2 = await auth_client.get("/auth/me")
    assert res2.status_code == 401
