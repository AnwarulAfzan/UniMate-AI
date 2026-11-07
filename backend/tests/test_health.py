import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Welcome to UniMate AI API" in data["message"]
    assert data["docs"] == "/api/docs"


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert "version" in data
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_system_info(client: AsyncClient):
    response = await client.get("/api/v1/system/info")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == "UniMate AI"
    assert "Engineering" in data["supported_disciplines"]
    assert data["features"]["human_in_the_loop_approval"] == "mandatory"
    assert data["features"]["independent_qa"] == "enforced"
