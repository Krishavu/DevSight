"""Property tests for API request logging.

Property 31 validates Requirement 13.2:
  - API request logging is complete and contains method, endpoint, status code, response time, and client host.
"""

import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch
from hypothesis import given, settings, strategies as st
from fastapi import Request
from ai_engine.main import log_requests


class TestRequestLoggingProperty:
    """Property tests verifying completeness of HTTP request logs."""

    @given(
        method=st.sampled_from(["GET", "POST", "PUT", "DELETE"]),
        path=st.from_regex(r"^/[a-z]{3,10}(/[a-z]{3,10})*$", fullmatch=True),
        status_code=st.integers(min_value=200, max_value=599),
        client_host=st.from_regex(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", fullmatch=True),
    )
    @settings(max_examples=40, deadline=None)
    @patch("ai_engine.main.logger")
    def test_property_api_request_logging_completeness(
        self, mock_logger, method, path, status_code, client_host
    ):
        """Property 31: HTTP request logging captures and records complete request details."""
        # 1. Build a mock FastAPI Request object
        mock_request = MagicMock(spec=Request)
        mock_request.method = method
        mock_request.url = MagicMock()
        mock_request.url.path = path
        mock_request.client = MagicMock()
        mock_request.client.host = client_host

        # 2. Build mock response & call_next hook
        mock_response = MagicMock()
        mock_response.status_code = status_code
        call_next = AsyncMock(return_value=mock_response)

        # 3. Invoke request logging middleware
        import anyio
        anyio.run(log_requests, mock_request, call_next)

        # 4. Verify log call exists and contains complete dictionary fields in extra
        assert mock_logger.info.called
        log_args, log_kwargs = mock_logger.info.call_args
        
        extra_fields = log_kwargs.get("extra", {}).get("extra_fields", {})
        assert extra_fields["method"] == method
        assert extra_fields["endpoint"] == path
        assert extra_fields["status_code"] == status_code
        assert extra_fields["client_host"] == client_host
        assert "response_time_ms" in extra_fields
        assert isinstance(extra_fields["response_time_ms"], float)
