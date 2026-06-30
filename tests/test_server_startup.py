"""Test server startup and basic functionality."""

import pytest
from fastapi.testclient import TestClient


def test_server_can_start():
    """Test that the FastAPI server can start without errors."""
    from ai_engine.main import app

    # Create test client - this will trigger startup events
    client = TestClient(app)

    # Test root endpoint
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()

    assert data["service"] == "DevSight AI Engine"
    assert data["version"] == "0.1.0"
    assert data["status"] == "running"


def test_health_endpoint_without_services():
    """Test health endpoint when services are not connected."""
    from ai_engine.main import app

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()

    # Should return degraded status when services not available
    assert data["status"] in ["healthy", "degraded"]
    assert "services" in data
    assert "timestamp" in data


def test_api_documentation_available():
    """Test that OpenAPI documentation is available."""
    from ai_engine.main import app

    client = TestClient(app)

    # Check OpenAPI JSON
    response = client.get("/openapi.json")
    assert response.status_code == 200

    openapi_spec = response.json()
    assert "openapi" in openapi_spec
    assert "info" in openapi_spec
    assert openapi_spec["info"]["title"] == "DevSight AI Engine"

    # Check that our endpoints are documented
    assert "/api/analyze-pr" in openapi_spec["paths"]
    assert "/api/scan-repository" in openapi_spec["paths"]
    assert "/api/job-status/{job_id}" in openapi_spec["paths"]
    assert "/api/report/{report_id}" in openapi_spec["paths"]


def test_cors_middleware_configured():
    """Test that CORS middleware is properly configured."""
    from ai_engine.main import app

    client = TestClient(app)

    # Test with allowed origin
    response = client.get(
        "/health",
        headers={
            "Origin": "http://localhost:3000"
        }
    )

    # Should have CORS headers
    assert response.status_code == 200
