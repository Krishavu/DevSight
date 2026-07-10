"""Unit tests for CVE lookup tool.

Validates Requirement 4.6 (returns empty list without exceptions when no CVEs found)
and general functionality of CVELookupTool.
"""

import json
from unittest.mock import MagicMock
import pytest
import requests
from ai_engine.tools.cve_lookup import CVELookupTool


def test_no_cve_results_returns_empty_list():
    """Requirement 4.6: If no CVE is found, return an empty result list without error."""
    mock_session = MagicMock(spec=requests.Session)
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 200
    mock_response.json.return_value = {"results": []}
    mock_session.post.return_value = mock_response

    tool = CVELookupTool(
        tavily_api_key="test_key",
        session=mock_session,
    )

    results = tool._run("safe-package", "1.0.0")
    assert results == []


def test_missing_tavily_key_returns_empty_list():
    """Tool should return empty list gracefully if Tavily API key is missing."""
    tool = CVELookupTool(tavily_api_key="")
    results = tool._run("test-package", "1.0.0")
    assert results == []


def test_tavily_api_failure_returns_empty_list():
    """Tool should return empty list gracefully if Tavily API fails with non-200 status."""
    mock_session = MagicMock(spec=requests.Session)
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"
    mock_session.post.return_value = mock_response

    tool = CVELookupTool(
        tavily_api_key="test_key",
        session=mock_session,
    )

    results = tool._run("test-package", "1.0.0")
    assert results == []


def test_cve_lookup_cache_hit():
    """Tool should return cached results from Redis if available and skip API call."""
    mock_redis = MagicMock()
    cached_payload = [
        {
            "package": "test-package",
            "version": "1.0.0",
            "cve_id": "CVE-2023-1234",
            "cvss_score": 9.8,
            "description": "Cached vulnerability",
            "url": "https://nvd.nist.gov/vuln/detail/CVE-2023-1234",
        }
    ]
    mock_redis.get.return_value = json.dumps(cached_payload)

    mock_session = MagicMock(spec=requests.Session)

    tool = CVELookupTool(
        tavily_api_key="test_key",
        redis_client=mock_redis,
        session=mock_session,
    )

    results = tool._run("test-package", "1.0.0")
    
    # Verify cache lookup was made
    mock_redis.get.assert_called_once_with("cve:test-package:1.0.0")
    
    # Verify mock session was NOT called (skipped API call)
    mock_session.post.assert_not_called()
    
    # Verify cached data returned
    assert len(results) == 1
    assert results[0]["cve_id"] == "CVE-2023-1234"


def test_cve_lookup_cache_miss_and_write():
    """Tool should query API on cache miss and write results back to Redis."""
    mock_redis = MagicMock()
    mock_redis.get.return_value = None  # Cache miss

    mock_session = MagicMock(spec=requests.Session)
    mock_response = MagicMock(spec=requests.Response)
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "results": [
            {
                "title": "CVE-2023-5678 found",
                "content": "Vulnerability CVE-2023-5678. CVSS Score: 8.5",
                "url": "https://nvd.nist.gov/vuln/detail/CVE-2023-5678",
            }
        ]
    }
    mock_session.post.return_value = mock_response

    tool = CVELookupTool(
        tavily_api_key="test_key",
        redis_client=mock_redis,
        session=mock_session,
    )

    results = tool._run("test-package", "1.0.0")

    # Verify cache check
    mock_redis.get.assert_called_once_with("cve:test-package:1.0.0")
    # Verify API request
    mock_session.post.assert_called_once()
    # Verify cache write with 24h (86400s) TTL
    mock_redis.setex.assert_called_once_with(
        "cve:test-package:1.0.0",
        86400,
        json.dumps(results),
    )
    # Verify results content
    assert len(results) == 1
    assert results[0]["cve_id"] == "CVE-2023-5678"
    assert results[0]["cvss_score"] == 8.5
