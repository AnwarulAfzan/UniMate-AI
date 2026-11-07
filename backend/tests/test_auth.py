import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login_flow(client: AsyncClient):
    # 1. Register a new student
    register_payload = {
        "email": "student@university.edu",
        "password": "StrongPassword123!",
        "full_name": "Alex Mercer"
    }
    reg_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert reg_response.status_code == 201
    user_data = reg_response.json()
    assert user_data["email"] == "student@university.edu"
    assert user_data["full_name"] == "Alex Mercer"
    assert "id" in user_data
    assert "hashed_password" not in user_data

    # 2. Reject duplicate registration
    dup_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert dup_response.status_code == 400
    assert "already exists" in dup_response.json()["detail"]

    # 3. Login with wrong password
    bad_login = await client.post("/api/v1/auth/login", json={
        "email": "student@university.edu",
        "password": "WrongPassword!"
    })
    assert bad_login.status_code == 401

    # 4. Login with correct password
    login_response = await client.post("/api/v1/auth/login", json={
        "email": "student@university.edu",
        "password": "StrongPassword123!"
    })
    assert login_response.status_code == 200
    token_data = login_response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"
    token = token_data["access_token"]

    # 5. Access protected /me route without token -> 401
    unauth_me = await client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401

    # 6. Access protected /me route with token -> 200
    auth_me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert auth_me.status_code == 200
    me_data = auth_me.json()
    assert me_data["email"] == "student@university.edu"
    assert me_data["id"] == user_data["id"]


@pytest.mark.asyncio
async def test_dashboard_stats_empty(client: AsyncClient):
    # Register and login
    await client.post("/api/v1/auth/register", json={
        "email": "student2@university.edu",
        "password": "Password123!",
        "full_name": "Jordan Lee"
    })
    login_res = await client.post("/api/v1/auth/login", json={
        "email": "student2@university.edu",
        "password": "Password123!"
    })
    token = login_res.json()["access_token"]

    # Check dashboard stats for new student
    dash_res = await client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert dash_res.status_code == 200
    dash_data = dash_res.json()
    assert dash_data["total_assignments"] == 0
    assert dash_data["lms_connected"] is False
    assert dash_data["recent_assignments"] == []
