"""Property tests for repository scan completeness.

Property 23 validates Requirement 10.4:
  - When scanning a repository, the system shall analyze files in the default branch.
"""

from unittest.mock import MagicMock, patch
from hypothesis import given, settings, strategies as st
from ai_engine.tools.github_tool import GitHubTool


class TestRepoScanCompletenessProperty:
    """Property tests verifying file fetching logic for repository scans."""

    @given(
        repo_url=st.from_regex(r"^https://github\.com/[a-z]+/[a-z]+$", fullmatch=True),
        default_branch=st.from_regex(r"^[a-z_]{3,8}$", fullmatch=True),
        files_count=st.integers(min_value=1, max_value=8),
    )
    @settings(max_examples=40, deadline=None)
    @patch("ai_engine.tools.github_tool.requests.Session")
    def test_property_repository_scan_completeness(
        self, mock_session_class, repo_url, default_branch, files_count
    ):
        """Property 23: Default branch repository details and file tree are queried correctly."""
        # 1. Setup mock HTTP responses
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session

        owner = repo_url.split("github.com/")[-1].split("/")[0]
        repo = repo_url.split("github.com/")[-1].split("/")[1]

        # Mock GET /repos/owner/repo
        repo_info_resp = MagicMock()
        repo_info_resp.status_code = 200
        repo_info_resp.json.return_value = {"default_branch": default_branch}

        # Mock GET /repos/owner/repo/git/trees/branch
        tree_resp = MagicMock()
        tree_resp.status_code = 200
        mock_tree = []
        for i in range(files_count):
            mock_tree.append({
                "path": f"src/module_{i}.py",
                "type": "blob",
            })
        tree_resp.json.return_value = {"tree": mock_tree}

        # Mock GET /repos/owner/repo/contents/...
        file_content_resp = MagicMock()
        file_content_resp.status_code = 200
        file_content_resp.json.return_value = {
            "content": "cHJpbnQoJ2hlbGxvJyk=",  # "print('hello')" base64
            "encoding": "base64"
        }

        # Configure session request mock
        def side_effect(method, url, **kwargs):
            if f"/repos/{owner}/{repo}/git/trees/" in url:
                return tree_resp
            elif f"/repos/{owner}/{repo}/contents/" in url:
                return file_content_resp
            else:
                return repo_info_resp

        mock_session.request.side_effect = side_effect

        # 2. Instantiate and run GitHubTool
        tool = GitHubTool(github_token="fake-token", session=mock_session)
        result = tool._run(repo_url)

        # 3. Assert results
        assert result["owner"] == owner
        assert result["repo"] == repo
        assert len(result["modified_files"]) == files_count
        assert result["modified_files"][0]["filename"] == "src/module_0.py"
        assert result["modified_files"][0]["content"] == "print('hello')"
