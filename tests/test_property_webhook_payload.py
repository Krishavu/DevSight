"""Property tests for webhook payload extraction completeness.

Property 1 validates Requirement 1.2:
  - Extract the PR URL, repository name, and commit SHA from the webhook payload.
"""

import hashlib
import hmac
import json
import os
import subprocess
from hypothesis import given, settings, strategies as st
from tests.test_unit_webhook_signature import run_js_verification


class TestWebhookPayloadExtractionProperty:
    """Property tests verifying payload extraction from GitHub webhooks."""

    @given(
        owner=st.from_regex(r"^[a-zA-Z0-9\-]{3,15}$", fullmatch=True),
        repo=st.from_regex(r"^[a-zA-Z0-9\-_]{3,15}$", fullmatch=True),
        pr_number=st.integers(min_value=1, max_value=99999),
        commit_sha=st.from_regex(r"^[a-f0-9]{40}$", fullmatch=True),
        secret=st.text(min_size=5, max_size=30),
    )
    @settings(max_examples=45, deadline=None)
    def test_property_webhook_payload_extraction(
        self, owner, repo, pr_number, commit_sha, secret
    ):
        """Property 1: Extracted webhook payload always contains exactly the generated PR metadata."""
        pr_url = f"https://github.com/{owner}/{repo}/pull/{pr_number}"
        repo_name = f"{owner}/{repo}"
        
        # Build mock GitHub Pull Request Webhook event payload
        body = {
            "pull_request": {
                "html_url": pr_url,
                "head": {"sha": commit_sha}
            },
            "repository": {
                "full_name": repo_name
            }
        }
        
        # Calculate HMAC signature with JS-matching separators
        raw_body = json.dumps(body, separators=(",", ":"))
        signature = hmac.new(
            secret.encode("utf-8"),
            raw_body.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        
        headers = {
            "x-hub-signature-256": f"sha256={signature}"
        }
        
        # Call JS verification/extraction code
        result = run_js_verification(headers, body, secret)
        
        # Assert extraction succeeded and fields are complete and exact
        assert result["success"] is True
        data = result["data"]
        assert data["pr_url"] == pr_url
        assert data["repository"] == repo_name
        assert data["commit_sha"] == commit_sha
