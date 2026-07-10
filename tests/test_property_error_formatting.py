"""Property tests for API error response formatting.

Property 33 validates Requirement 13.4:
  - Return standardized error response format containing error code, message, details, and timestamp for all API errors.
"""

from datetime import datetime
from unittest.mock import MagicMock
from hypothesis import given, settings, strategies as st
from fastapi import Request
from ai_engine.api.routes import validation_exception_handler, general_exception_handler


class TestErrorFormattingProperty:
    """Property tests verifying correctness of API error response structures."""

    @given(
        path=st.from_regex(r"^/[a-z]{3,10}(/[a-z]{3,10})*$", fullmatch=True),
        error_msg=st.text(min_size=1, max_size=200),
    )
    @settings(max_examples=40, deadline=None)
    def test_property_validation_error_formatting(self, path, error_msg):
        """Property 33: Validation exceptions produce standardized HTTP 400 JSON responses."""
        # 1. Setup mock request
        request = MagicMock(spec=Request)
        request.url = MagicMock()
        request.url.path = path

        # 2. Setup mock ValueError
        exc = ValueError(error_msg)

        # 3. Run validation handler
        import anyio
        response = anyio.run(validation_exception_handler, request, exc)

        # 4. Assert response conforms to spec
        assert response.status_code == 400
        
        import json
        body = json.loads(response.body.decode())
        
        assert body["error"] == "ValidationError"
        assert body["message"] == error_msg
        assert body["details"] == {"path": path}
        assert "timestamp" in body

    @given(
        path=st.from_regex(r"^/[a-z]{3,10}(/[a-z]{3,10})*$", fullmatch=True),
        error_msg=st.text(min_size=1, max_size=200),
    )
    @settings(max_examples=40, deadline=None)
    def test_property_general_error_formatting(self, path, error_msg):
        """Property 33: Unexpected exceptions produce standardized HTTP 500 JSON responses."""
        # 1. Setup mock request
        request = MagicMock(spec=Request)
        request.url = MagicMock()
        request.url.path = path

        # 2. Setup mock RuntimeError
        exc = RuntimeError(error_msg)

        # 3. Run general handler
        import anyio
        response = anyio.run(general_exception_handler, request, exc)

        # 4. Assert response conforms to spec
        assert response.status_code == 500
        
        import json
        body = json.loads(response.body.decode())
        
        assert body["error"] == "InternalServerError"
        assert body["message"] == "An unexpected error occurred"
        assert body["details"] == {
            "path": path,
            "error_type": "RuntimeError"
        }
        assert "timestamp" in body
