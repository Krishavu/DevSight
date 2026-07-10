"""Property test for GitHub Tool file retrieval completeness.

This test validates Requirement 1.6:
"WHEN fetching PR files, THE GitHub_Tool SHALL retrieve all modified files
with full content"

Property 2: GitHub Tool File Retrieval Completeness
For any GitHub files response, the tool returns every modified file up to the
50-file limit and hydrates each returned entry with full content.
"""

import base64
from urllib.parse import unquote

from hypothesis import given, settings, strategies as st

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


class PropertySession:
    """Fake GitHub session that returns generated files and content."""

    def __init__(self, files):
        self.files = files
        self.content_requests = []

    def request(self, method, url, headers=None, params=None, timeout=None):
        if url.endswith("/pulls/123") and headers["Accept"] == "application/vnd.github.v3.diff":
            return FakeResponse(text="diff --git")

        if url.endswith("/pulls/123"):
            return FakeResponse(json_data={"head": {"sha": "sha-for-test"}})

        if url.endswith("/pulls/123/files?per_page=100"):
            return FakeResponse(json_data=self.files)

        if "/contents/" in url:
            filename = unquote(url.rsplit("/contents/", 1)[1])
            self.content_requests.append((filename, params))
            content = f"full content for {filename}"
            return FakeResponse(
                json_data={
                    "encoding": "base64",
                    "content": base64.b64encode(content.encode()).decode(),
                }
            )

        raise AssertionError(f"Unexpected URL: {url}")


filename_strategy = st.text(
    alphabet=st.characters(
        whitelist_categories=("Lu", "Ll", "Nd"),
        whitelist_characters="-_./",
    ),
    min_size=1,
    max_size=40,
).filter(lambda value: not value.startswith("/") and "//" not in value)


@st.composite
def github_file_strategy(draw):
    """Generate a GitHub pull files API item."""
    filename = draw(filename_strategy)
    return {
        "filename": filename,
        "status": draw(st.sampled_from(["added", "modified", "removed", "renamed"])),
        "additions": draw(st.integers(min_value=0, max_value=500)),
        "deletions": draw(st.integers(min_value=0, max_value=500)),
        "changes": draw(st.integers(min_value=0, max_value=1000)),
        "patch": draw(st.text(max_size=200)),
        "raw_url": f"https://raw.githubusercontent.com/owner/repo/main/{filename}",
    }


class TestGitHubToolFileRetrievalCompleteness:
    """Property-based tests for modified-file retrieval."""

    @given(st.lists(github_file_strategy(), min_size=0, max_size=75))
    @settings(max_examples=50, deadline=None)
    def test_property_file_retrieval_completeness(self, files):
        """Property 2: every returned file has content and preserves metadata."""
        session = PropertySession(files)
        tool = GitHubTool(github_token="token", session=session)

        result = tool._run("https://github.com/owner/repo/pull/123")
        modified_files = result["modified_files"]
        expected_files = files[:50]

        assert len(modified_files) == len(expected_files)
        assert len(session.content_requests) == len(expected_files)

        for actual, expected in zip(modified_files, expected_files):
            assert actual["filename"] == expected["filename"]
            assert actual["status"] == expected["status"]
            assert actual["additions"] == expected["additions"]
            assert actual["deletions"] == expected["deletions"]
            assert actual["changes"] == expected["changes"]
            assert actual["patch"] == expected["patch"]
            assert actual["raw_url"] == expected["raw_url"]
            assert actual["content"] == f"full content for {expected['filename']}"

        for filename, params in session.content_requests:
            assert filename in {file_info["filename"] for file_info in expected_files}
            assert params == {"ref": "sha-for-test"}
