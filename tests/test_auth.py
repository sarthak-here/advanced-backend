import pytest
from tests.conftest import _register_and_login


@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "alice@example.com", "username": "alice", "password": "secure123",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert body["username"] == "alice"
    assert "hashed_password" not in body


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {"email": "dup@example.com", "username": "dup1", "password": "pass1234"}
    await client.post("/api/v1/auth/register", json=payload)
    payload["username"] = "dup2"
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_login_returns_tokens(client):
    await client.post("/api/v1/auth/register", json={
        "email": "bob@example.com", "username": "bob", "password": "password123",
    })
    resp = await client.post("/api/v1/auth/login", json={"email": "bob@example.com", "password": "password123"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()
    assert "refresh_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/v1/auth/register", json={
        "email": "carol@example.com", "username": "carol", "password": "realpass1",
    })
    resp = await client.post("/api/v1/auth/login", json={"email": "carol@example.com", "password": "wrongpass"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(client):
    await client.post("/api/v1/auth/register", json={
        "email": "dan@example.com", "username": "dan", "password": "password123",
    })
    login_resp = await client.post("/api/v1/auth/login", json={"email": "dan@example.com", "password": "password123"})
    refresh_token = login_resp.json()["refresh_token"]

    refresh_resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_resp.status_code == 200
    assert "access_token" in refresh_resp.json()


@pytest.mark.asyncio
async def test_get_me(client):
    token = await _register_and_login(client, "eve@example.com", "eve")
    resp = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == "eve"
