"""GitHub API client tool for Pull Request analysis."""

import base64
import hashlib
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests
try:
    from langchain.tools import BaseTool
    from pydantic import PrivateAttr

    def _private_attr(default: Any = None) -> Any:
        return PrivateAttr(default=default)

except ModuleNotFoundError:
    class BaseTool:
        """Minimal fallback for environments without LangChain installed."""

        def __init__(self, **kwargs: Any):
            for key, value in kwargs.items():
                setattr(self, key, value)

    def _private_attr(default: Any = None) -> Any:
        return default

logger = logging.getLogger(__name__)


class GitHubTool(BaseTool):
    """Fetch Pull Request metadata, diffs, and changed file contents."""

    name: str = "github_pr_fetcher"
    description: str = "Fetch GitHub Pull Request metadata, diff, and changed files."

    _github_token: Optional[str] = _private_attr(default=None)
    _session: requests.Session = _private_attr()
    _redis_client: Any = _private_attr(default=None)
    _api_base_url: str = _private_attr(default="https://api.github.com")
    _max_files: int = _private_attr(default=50)
    _max_retries: int = _private_attr(default=3)

    def __init__(
        self,
        github_token: Optional[str] = None,
        session: Optional[requests.Session] = None,
        redis_client: Any = None,
        api_base_url: str = "https://api.github.com",
        max_files: int = 50,
        max_retries: int = 3,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        object.__setattr__(self, "_github_token", github_token or os.getenv("GITHUB_TOKEN"))
        object.__setattr__(self, "_session", session or requests.Session())
        object.__setattr__(self, "_redis_client", redis_client)
        object.__setattr__(self, "_api_base_url", api_base_url.rstrip("/"))
        object.__setattr__(self, "_max_files", max_files)
        object.__setattr__(self, "_max_retries", max_retries)

    @property
    def headers(self) -> Dict[str, str]:
        """Build GitHub API headers with optional token authentication."""
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DevSight-AI-Code-Review",
        }
        if self._github_token:
            headers["Authorization"] = f"Bearer {self._github_token}"
        return headers

    def _parse_pr_url(self, pr_url: str) -> Tuple[str, str, int]:
        """Extract owner, repo, and PR number from a GitHub Pull Request URL."""
        pattern = r"^https://github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)/?$"
        match = re.match(pattern, pr_url.strip())
        if not match:
            raise ValueError(f"Invalid GitHub Pull Request URL: {pr_url}")

        owner, repo, pr_number = match.groups()
        return owner, repo, int(pr_number)

    def _parse_repo_url(self, repo_url: str) -> Tuple[str, str]:
        """Extract owner and repo from a GitHub repository URL."""
        pattern = r"^https://github\.com/([^/\s]+)/([^/\s\.]+)/?$"
        match = re.match(pattern, repo_url.strip())
        if not match:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        owner, repo = match.groups()
        return owner, repo

    def _run_repository_scan(self, repo_url: str) -> Dict[str, Any]:
        """Fetch files from the default branch of a repository for scanning."""
        owner, repo = self._parse_repo_url(repo_url)
        
        # 1. Fetch repo details to get default branch
        repo_api_url = f"{self._api_base_url}/repos/{owner}/{repo}"
        repo_info = self._request_json("GET", repo_api_url)
        default_branch = repo_info.get("default_branch", "main")
        
        # 2. Fetch git tree recursively
        tree_url = f"{self._api_base_url}/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1"
        tree_payload = self._request_json("GET", tree_url)
        tree = tree_payload.get("tree", [])
        
        # 3. Filter for supported code files
        supported_exts = {".py", ".js", ".ts", ".go", ".java", ".rb"}
        code_files = [
            item for item in tree
            if item.get("type") == "blob" and os.path.splitext(item.get("path", ""))[1] in supported_exts
        ]
        
        # Fetch contents for up to 10 files to keep it manageable
        changed_files = []
        for item in code_files[:10]:
            filename = item["path"]
            content = self._fetch_file_content(owner, repo, filename, default_branch)
            if len(content) > 2000:
                content = content[:2000] + "\n...[CONTENT TRUNCATED FOR TOKEN LIMIT]"
            changed_files.append({
                "filename": filename,
                "status": "added",
                "additions": 0,
                "deletions": 0,
                "changes": 0,
                "patch": "",
                "raw_url": f"https://github.com/{owner}/{repo}/blob/{default_branch}/{filename}",
                "content": content,
            })
            
        clean_metadata = {
            "title": f"Repository scan of {owner}/{repo}",
            "body": f"Analysis of repository {owner}/{repo} default branch: {default_branch}",
            "user": "system",
            "state": "active"
        }
        
        return {
            "owner": owner,
            "repo": repo,
            "repository": f"{owner}/{repo}",
            "pr_number": None,
            "pr_url": None,
            "repository_url": repo_url,
            "metadata": clean_metadata,
            "diff": "",
            "modified_files": changed_files,
        }

    def _run(self, pr_url: str) -> Dict[str, Any]:
        """Fetch PR metadata, unified diff, or repository files for scanning."""
        if "/pull/" not in pr_url:
            return self._run_repository_scan(pr_url)

        owner, repo, pr_number = self._parse_pr_url(pr_url)
        pr_api_url = f"{self._api_base_url}/repos/{owner}/{repo}/pulls/{pr_number}"

        # 1. Fetch raw data
        metadata = self._request_json("GET", pr_api_url)
        changed_files = self._fetch_modified_files(owner, repo, pr_number, metadata)

        # Build an optimized diff from patches
        optimized_diff = ""
        for cf in changed_files:
            if cf.get("patch"):
                optimized_diff += f"\n--- a/{cf['filename']}\n+++ b/{cf['filename']}\n{cf['patch']}\n"
        
        # Safe truncation for the entire diff
        if len(optimized_diff) > 12000:
            optimized_diff = optimized_diff[:12000] + "\n...[DIFF TRUNCATED FOR TOKEN LIMIT]"

        # 2. TOKEN OPTIMIZATION HACK
        clean_metadata = {
            "title": metadata.get("title"),
            "body": metadata.get("body")[:1000] if metadata.get("body") else None,
            "user": metadata.get("user", {}).get("login"),
            "state": metadata.get("state")
        }

        return {
            "owner": owner,
            "repo": repo,
            "repository": f"{owner}/{repo}",
            "pr_number": pr_number,
            "pr_url": pr_url,
            "metadata": clean_metadata,
            "diff": optimized_diff,
            "modified_files": changed_files,
        }

    async def _arun(self, pr_url: str) -> Dict[str, Any]:
        """Async wrapper required by BaseTool."""
        return self._run(pr_url)

    def _fetch_modified_files(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        metadata: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Fetch changed file records and hydrate each with file content."""
        files_url = (
            f"{self._api_base_url}/repos/{owner}/{repo}/pulls/"
            f"{pr_number}/files?per_page=100"
        )
        files_payload = self._request_json("GET", files_url)
        if not isinstance(files_payload, list):
            raise ValueError("GitHub files endpoint returned an unexpected payload")

        head_sha = metadata.get("head", {}).get("sha")
        modified_files = []
        
        ignore_files = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock", "Gemfile.lock", "poetry.lock"}
        ignore_exts = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf", ".map", ".min.js", ".min.css"}

        for file_info in files_payload[: self._max_files]:
            filename = file_info.get("filename", "")
            
            # Filter out lockfiles and binaries
            if filename.split("/")[-1] in ignore_files or any(filename.endswith(ext) for ext in ignore_exts):
                continue

            patch = file_info.get("patch", "")
            if len(patch) > 4000:
                patch = patch[:4000] + "\n...[PATCH TRUNCATED]"

            modified_files.append(
                {
                    "filename": filename,
                    "status": file_info.get("status"),
                    "additions": file_info.get("additions", 0),
                    "deletions": file_info.get("deletions", 0),
                    "changes": file_info.get("changes", 0),
                    "patch": patch,
                    "raw_url": file_info.get("raw_url"),
                    "content": "", # Omit full file content to prevent token explosion
                }
            )

        return modified_files

    def _fetch_file_content(
        self,
        owner: str,
        repo: str,
        filename: str,
        ref: Optional[str],
    ) -> str:
        """Fetch and decode file content from the GitHub contents API."""
        if not filename:
            return ""

        encoded_filename = quote(filename, safe="/")
        contents_url = (
            f"{self._api_base_url}/repos/{owner}/{repo}/contents/{encoded_filename}"
        )
        params = {"ref": ref} if ref else None
        payload = self._request_json("GET", contents_url, params=params)

        if isinstance(payload, dict) and payload.get("encoding") == "base64":
            encoded_content = payload.get("content", "")
            compact_content = "".join(encoded_content.split())
            return base64.b64decode(compact_content).decode("utf-8", errors="replace")

        if isinstance(payload, dict) and isinstance(payload.get("content"), str):
            return payload["content"]

        return ""

    def _request_json(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, str]] = None,
    ) -> Any:
        response = self._request(method, url, headers=headers, params=params)
        return response.json()

    def _request_text(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, str]] = None,
    ) -> str:
        response = self._request(method, url, headers=headers, params=params)
        return response.text

    def _request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, str]] = None,
    ) -> requests.Response:
        """Execute an HTTP request with rate-limit retry handling."""
        request_headers = self.headers
        if headers:
            request_headers.update(headers)

        for attempt in range(self._max_retries + 1):
            response = self._session.request(
                method,
                url,
                headers=request_headers,
                params=params,
                timeout=10,
            )

            if not self._is_rate_limited(response):
                response.raise_for_status()
                return response

            self._handle_rate_limit(response, url)
            if attempt == self._max_retries:
                response.raise_for_status()

            sleep_seconds = self._rate_limit_sleep_seconds(response, attempt)
            logger.warning(
                "GitHub rate limit hit for %s; retrying in %.2fs",
                url,
                sleep_seconds,
            )
            time.sleep(sleep_seconds)

        raise RuntimeError("GitHub request retry loop exited unexpectedly")

    def _is_rate_limited(self, response: requests.Response) -> bool:
        """Detect GitHub rate-limit responses."""
        if response.status_code == 429:
            return True
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining")
            return remaining == "0"
        return False

    def _handle_rate_limit(self, response: requests.Response, url: str) -> None:
        """Cache a rate-limited response for observability and retry coordination."""
        if not self._redis_client:
            return

        reset_at = response.headers.get("X-RateLimit-Reset", "")
        payload = {
            "status_code": response.status_code,
            "url": url,
            "reset_at": reset_at,
            "body": response.text,
        }
        cache_key = self._rate_limit_cache_key(url)
        ttl = max(1, min(self._rate_limit_ttl(response), 3600))
        self._redis_client.setex(cache_key, ttl, str(payload))

    def _rate_limit_cache_key(self, url: str) -> str:
        """Build a stable Redis key for a rate-limited GitHub URL."""
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        return f"github:rate_limit:{url_hash}"

    def _rate_limit_ttl(self, response: requests.Response) -> int:
        """Calculate cache TTL from X-RateLimit-Reset when available."""
        reset_header = response.headers.get("X-RateLimit-Reset")
        if not reset_header:
            return 60

        try:
            return max(1, int(reset_header) - int(time.time()))
        except ValueError:
            return 60

    def _rate_limit_sleep_seconds(
        self,
        response: requests.Response,
        attempt: int,
    ) -> float:
        """Calculate retry delay using reset headers and exponential backoff."""
        reset_delay = self._rate_limit_ttl(response)
        backoff_delay = 2**attempt
        return float(max(1, min(reset_delay, backoff_delay, 30)))
