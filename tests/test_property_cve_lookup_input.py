"""Property tests for CVE lookup input parameters.

Property 7 validates Requirement 4.2:
  - When searching for CVEs, the tool shall include the package name and version number in the search query.
"""

from unittest.mock import MagicMock
import requests
from hypothesis import given, settings, strategies as st
from ai_engine.tools.cve_lookup import CVELookupTool

# Safe package names and versions
SAFE_STRING = st.from_regex(r"^[a-zA-Z0-9_-]{1,20}$", fullmatch=True)


class TestCVELookupInputProperty:
    """Property tests for CVELookupTool inputs."""

    @given(
        package_name=SAFE_STRING,
        version=SAFE_STRING,
    )
    @settings(max_examples=50, deadline=None)
    def test_property_cve_lookup_includes_package_and_version(
        self, package_name: str, version: str
    ):
        """Property 7: Search query sent to Tavily must contain package name and version."""
        # Mock session to intercept the API post request
        mock_session = MagicMock(spec=requests.Session)
        mock_response = MagicMock(spec=requests.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": []}
        mock_session.post.return_value = mock_response

        # Instantiate tool with mock session and dummy Tavily API key
        tool = CVELookupTool(
            tavily_api_key="test_key",
            session=mock_session,
        )

        # Run lookup
        tool._run(package_name, version)

        # Assert that session.post was called with the JSON payload
        mock_session.post.assert_called_once()
        called_args, called_kwargs = mock_session.post.call_args
        
        # Verify endpoint URL
        assert called_args[0] == "https://api.tavily.com/search"
        
        # Verify payload contains the query string
        payload = called_kwargs.get("json", {})
        assert "query" in payload
        query_str = payload["query"]
        
        # The query must contain both package name and version number
        assert package_name in query_str
        assert version in query_str
