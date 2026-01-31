"""Tests for the API endpoints."""

import pytest
from httpx import AsyncClient, ASGITransport
from src.api.app import app


@pytest.fixture
def async_client():
    """Create an async test client."""
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health_check(async_client):
    """Test the health check endpoint."""
    async with async_client as client:
        response = await client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


@pytest.mark.asyncio
async def test_list_platforms(async_client):
    """Test listing supported platforms."""
    async with async_client as client:
        response = await client.get("/api/v1/platforms")

    assert response.status_code == 200
    data = response.json()
    assert "platforms" in data
    assert len(data["platforms"]) > 0

    # Check platform structure
    platform = data["platforms"][0]
    assert "id" in platform
    assert "name" in platform
    assert "base_url" in platform


@pytest.mark.asyncio
async def test_list_cuisines(async_client):
    """Test listing cuisine types."""
    async with async_client as client:
        response = await client.get("/api/v1/cuisines")

    assert response.status_code == 200
    data = response.json()
    assert "cuisines" in data
    assert len(data["cuisines"]) > 0
    assert "Pizza" in data["cuisines"]


@pytest.mark.asyncio
async def test_search_restaurants(async_client):
    """Test restaurant search endpoint."""
    async with async_client as client:
        response = await client.post(
            "/api/v1/search",
            json={
                "address": "123 Main St",
                "city": "New York",
                "state": "NY",
                "zip_code": "10001",
                "query": "pizza",
            },
        )

    assert response.status_code == 200
    data = response.json()

    assert "total_results" in data
    assert "platforms_searched" in data
    assert "matched_restaurants" in data
    assert "search_time_ms" in data


@pytest.mark.asyncio
async def test_search_with_filters(async_client):
    """Test restaurant search with filters."""
    async with async_client as client:
        response = await client.post(
            "/api/v1/search",
            json={
                "address": "456 Oak Ave",
                "city": "New York",
                "state": "NY",
                "max_delivery_fee": 3.00,
                "max_delivery_time": 30,
                "min_rating": 4.0,
                "sort_by": "price",
            },
        )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_compare_restaurant(async_client):
    """Test restaurant comparison endpoint."""
    async with async_client as client:
        response = await client.post(
            "/api/v1/compare",
            json={
                "restaurant_name": "Joe's Pizza",
                "address": "123 Main St",
                "city": "New York",
                "state": "NY",
            },
        )

    # May return 404 if restaurant not found, or 200 with data
    assert response.status_code in [200, 404]

    if response.status_code == 200:
        data = response.json()
        assert "restaurant_name" in data
        assert "platforms" in data
        assert "found_on_platforms" in data


@pytest.mark.asyncio
async def test_compare_order(async_client):
    """Test order comparison endpoint."""
    async with async_client as client:
        response = await client.post(
            "/api/v1/compare-order",
            json={
                "restaurant_name": "Burger Palace",
                "address": "456 Oak Ave",
                "city": "New York",
                "state": "NY",
                "items": [
                    {"name": "Classic Burger", "price": 12.99, "quantity": 2},
                    {"name": "Fries", "price": 4.99, "quantity": 1},
                ],
            },
        )

    # May return 404 if restaurant not found, or 200 with data
    assert response.status_code in [200, 404]


@pytest.mark.asyncio
async def test_search_validation(async_client):
    """Test request validation."""
    async with async_client as client:
        # Missing required field
        response = await client.post(
            "/api/v1/search",
            json={
                "city": "New York",
            },
        )

    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_search_empty_results(async_client):
    """Test search with unlikely query."""
    async with async_client as client:
        response = await client.post(
            "/api/v1/search",
            json={
                "address": "123 Main St",
                "city": "New York",
                "state": "NY",
                "query": "xyznonexistentrestaurant123",
            },
        )

    assert response.status_code == 200
    data = response.json()
    # Should return empty or minimal results
    assert "matched_restaurants" in data
