"""Unit tests for the GitHub API client tool."""

import base64
import time
from unittest.mock import MagicMock

import pytest

from ai_engine.tools.github_tool import GitHubTool


class FakeResponse:
    """Small response double matching the parts of requests.Response we use."""

    def __init__(self, status_code=200, json_data=None, text="", headers=None):
        self.status_code = status_code
        self._json_data = json_data
        self.text = text
        self.headers = headers or {}

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    """URL-aware fake HTTP session."""

    def __init__(self, files=None):
        self.files = files or []
        self.requests = []

    def request(self, method, url, headers=None, params=None, timeout=None):
        self.requests.append(
            {
                "method": method,
                "url": url,
                "headers": headers,
                "params": params,
                "timeout": timeout,
            }
        )

        if url.endswith("/pulls/123") and headers["Accept"] == "application/vnd.github.v3.diff":
            return FakeResponse(text="diff --git a/app.py b/app.py")

        if url.endswith("/pulls/123"):
            return FakeResponse(
                json_data={
                    "number": 123,
                    "title": "Test PR",
                    "head": {"sha": "abc123"},
                }
            )

        if url.endswith("/pulls/123/files?per_page=100"):
            return FakeResponse(json_data=self.files)

        if "/contents/" in url:
            filename = url.rsplit("/contents/", 1)[1]
            return FakeResponse(
                json_data={
                    "encoding": "base64",
                    "content": base64.b64encode(
                        f"content for {filename}".encode()
                    ).decode(),
                }
            )

        raise AssertionError(f"Unexpected URL: {url}")


class SequenceSession:
    """Fake session that returns responses in order."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.request_count = 0

    def request(self, method, url, headers=None, params=None, timeout=None):
        self.request_count += 1
        return self.responses.pop(0)


def test_parse_pr_url_valid():
    """PR parser extracts owner, repo, and number."""
    tool = GitHubTool(github_token="token")

    assert tool._parse_pr_url("https://github.com/acme/api/pull/42") == (
        "acme",
        "api",
        42,
    )


def test_parse_pr_url_invalid():
    """PR parser rejects non-PR URLs."""
    tool = GitHubTool(github_token="token")

    with pytest.raises(ValueError):
        tool._parse_pr_url("https://github.com/acme/api/issues/42")


def test_auth_header_uses_github_token():
    """GitHub token is sent as bearer auth."""
    tool = GitHubTool(github_token="secret-token")

    assert tool.headers["Authorization"] == "Bearer secret-token"


def test_rate_limit_response_is_cached(monkeypatch):
    """Task 5.4: 429 responses are cached in Redis with a reset-based TTL."""
    reset_at = int(time.time()) + 120
    response = FakeResponse(
        status_code=429,
        text="rate limited",
        headers={"X-RateLimit-Reset": str(reset_at)},
    )
    redis_client = MagicMock()
    tool = GitHubTool(github_token="token", redis_client=redis_client)

    monkeypatch.setattr(time, "time", lambda: reset_at - 120)
    tool._handle_rate_limit(response, "https://api.github.com/repos/o/r/pulls/1")

    key, ttl, payload = redis_client.setex.call_args.args
    assert key.startswith("github:rate_limit:")
    assert ttl == 120
    assert "rate limited" in payload
    assert "429" in payload


def test_rate_limit_request_retries_with_backoff(monkeypatch):
    """Task 5.2: rate-limited requests retry after calculated backoff."""
    reset_at = int(time.time()) + 60
    session = SequenceSession(
        [
            FakeResponse(
                status_code=429,
                text="rate limited",
                headers={"X-RateLimit-Reset": str(reset_at)},
            ),
            FakeResponse(json_data={"ok": True}),
        ]
    )
    sleep_calls = []
    tool = GitHubTool(github_token="token", session=session)

    monkeypatch.setattr(time, "sleep", sleep_calls.append)

    response = tool._request("GET", "https://api.github.com/repos/o/r/pulls/1")

    assert response.json() == {"ok": True}
    assert session.request_count == 2
    assert sleep_calls == [1.0]
