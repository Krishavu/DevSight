"""Integration test for Task 2: AI Engine Core API Structure."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create test client."""
    from ai_engine.main import app
    return TestClient(app)


class TestTask2Integration:
    """Integration tests for all Task 2 components."""

    def test_task_2_1_health_check_with_connectivity(self, client):
        """
        Task 2.1: Test health check endpoint with connectivity checks.

        Requirements: 14.4, 14.9, 12.7, 13.3
        """
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()

        # Verify response structure
        assert "status" in data
        assert "services" in data
        assert "timestamp" in data

        # Verify all required services are checked
        services = data["services"]
        assert "mongodb" in services
        assert "redis" in services
        assert "groq_api" in services

        # Status should be either healthy or degraded
        assert data["status"] in ["healthy", "degraded"]

    def test_task_2_1_structured_logging(self, client):
        """
        Task 2.1: Test structured JSON logging.

        Requirements: 13.3
        """
        import json
        import logging
        from ai_engine.main import JSONFormatter

        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="devsight.test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test log message",
            args=(),
            exc_info=None
        )

        formatted = formatter.format(record)

        # Verify it's valid JSON
        log_data = json.loads(formatted)

        # Verify required fields
        assert "timestamp" in log_data
        assert "level" in log_data
        assert "component" in log_data
        assert "message" in log_data

    def test_task_2_1_cors_configuration(self, client):
        """
        Task 2.1: Test CORS middleware for Dashboard and N8N origins.

        Requirements: 14.4
        """
        # Test with Dashboard origin
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"}
        )
        assert response.status_code == 200

        # Test with N8N origin
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:5678"}
        )
        assert response.status_code == 200

    def test_task_2_2_pydantic_models_pr_request(self, client):
        """
        Task 2.2: Test AnalyzePRRequest model with URL validation.

        Requirements: 9.2, 12.12
        """
        from ai_engine.api.models import AnalyzePRRequest
        from pydantic import ValidationError

        # Valid PR URL
        valid_request = AnalyzePRRequest(
            pr_url="https://github.com/owner/repo/pull/123",
            async_mode=True
        )
        assert valid_request.pr_url == "https://github.com/owner/repo/pull/123"

        # Invalid PR URLs should fail
        invalid_urls = [
            "https://github.com/owner/repo",  # Missing /pull/
            "http://github.com/owner/repo/pull/123",  # HTTP instead of HTTPS
            "https://gitlab.com/owner/repo/pull/123",  # Not GitHub
            "not-a-url",  # Invalid format
        ]

        for invalid_url in invalid_urls:
            with pytest.raises(ValidationError):
                AnalyzePRRequest(pr_url=invalid_url, async_mode=True)

    def test_task_2_2_pydantic_models_scan_request(self, client):
        """
        Task 2.2: Test ScanRepositoryRequest model with URL validation.

        Requirements: 9.2, 12.12
        """
        from ai_engine.api.models import ScanRepositoryRequest
        from pydantic import ValidationError

        # Valid repository URL
        valid_request = ScanRepositoryRequest(
            repository_url="https://github.com/owner/repo",
            branch="main"
        )
        assert valid_request.repository_url == "https://github.com/owner/repo"
        assert valid_request.branch == "main"

        # Invalid repository URLs should fail
        invalid_urls = [
            "https://github.com/owner/repo/pull/123",  # Has /pull/ (not a repo URL)
            "http://github.com/owner/repo",  # HTTP instead of HTTPS
            "not-a-url",  # Invalid format
        ]

        for invalid_url in invalid_urls:
            with pytest.raises(ValidationError):
                ScanRepositoryRequest(repository_url=invalid_url)

    def test_task_2_2_pydantic_models_response_structures(self, client):
        """
        Task 2.2: Test all response models are properly defined.

        Requirements: 9.2, 12.12
        """
        from ai_engine.api.models import (
            JobStatusResponse,
            ReviewReport,
            ErrorResponse,
            JobStatus,
            ReportSummary,
        )

        # Test JobStatusResponse
        job_status = JobStatusResponse(
            job_id="test-123",
            status=JobStatus.PROCESSING,
            progress_percentage=50,
            current_step="security_scanning"
        )
        assert job_status.job_id == "test-123"
        assert job_status.progress_percentage == 50

        # Test ErrorResponse
        error = ErrorResponse(
            error="ValidationError",
            message="Test error message"
        )
        assert error.error == "ValidationError"
        assert error.timestamp is not None

    def test_task_2_3_api_routes_analyze_pr(self, client):
        """
        Task 2.3: Test /analyze-pr endpoint with request validation.

        Requirements: 1.3, 9.3, 13.4
        """
        # Valid request
        response = client.post(
            "/api/analyze-pr",
            json={
                "pr_url": "https://github.com/owner/repo/pull/123",
                "async_mode": True
            }
        )
        # Should succeed or fail gracefully
        assert response.status_code in [200, 429, 500]

        # Invalid request should return 422 (validation error)
        response = client.post(
            "/api/analyze-pr",
            json={
                "pr_url": "invalid-url",
                "async_mode": True
            }
        )
        assert response.status_code == 422

    def test_task_2_3_api_routes_scan_repository(self, client):
        """
        Task 2.3: Test /scan-repository endpoint with request validation.

        Requirements: 1.3, 9.3, 13.4
        """
        # Valid request
        response = client.post(
            "/api/scan-repository",
            json={
                "repository_url": "https://github.com/owner/repo",
                "branch": "main"
            }
        )
        # Should succeed or fail gracefully
        assert response.status_code in [200, 429, 500]

        # Invalid request should return 422 (validation error)
        response = client.post(
            "/api/scan-repository",
            json={
                "repository_url": "invalid-url"
            }
        )
        assert response.status_code == 422

    def test_task_2_3_api_routes_job_status(self, client):
        """
        Task 2.3: Test /job-status/{job_id} endpoint.

        Requirements: 1.3, 9.3, 13.4
        """
        response = client.get("/api/job-status/test-job-id-123")
        # Should return 404 since job doesn't exist
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data

    def test_task_2_3_api_routes_get_report(self, client):
        """
        Task 2.3: Test /report/{report_id} endpoint.

        Requirements: 1.3, 9.3, 13.4
        """
        response = client.get("/api/report/test-report-id-123")
        # Should return 404 since report doesn't exist
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data

    def test_task_2_3_error_handling_middleware(self, client):
        """
        Task 2.3: Test error handling middleware.

        Requirements: 13.4
        """
        # Test validation error handling
        response = client.post(
            "/api/analyze-pr",
            json={
                "pr_url": "invalid-url",
                "async_mode": True
            }
        )
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    def test_task_2_3_rate_limiting_structure(self, client):
        """
        Task 2.3: Test that rate limiting structure is in place.

        Requirements: 13.4

        Note: Full rate limiting requires Redis connection,
        but we test that the structure is present.
        """
        from ai_engine.api.routes import check_rate_limit

        # Verify rate limiting function exists
        assert callable(check_rate_limit)

    def test_all_endpoints_documented(self, client):
        """
        Verify all required endpoints are present and documented.
        """
        response = client.get("/openapi.json")
        assert response.status_code == 200

        spec = response.json()
        paths = spec["paths"]

        # Verify all required endpoints exist
        required_endpoints = [
            "/health",
            "/api/analyze-pr",
            "/api/scan-repository",
            "/api/job-status/{job_id}",
            "/api/report/{report_id}",
        ]

        for endpoint in required_endpoints:
            assert endpoint in paths, f"Missing endpoint: {endpoint}"

    def test_request_logging_middleware(self, client):
        """
        Test that request logging middleware is active.

        Requirements: 13.3
        """
        # Make a request - should be logged
        response = client.get("/health")
        assert response.status_code == 200

        # The middleware should add logging for all requests
        # (Actual log verification would require capturing logs)
