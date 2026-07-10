"""Unit tests for GitHub webhook signature verification in n8n JavaScript code."""

import hashlib
import hmac
import json
import os
import subprocess
import pytest

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATOR_JS = os.path.join(BASE_DIR, "n8n_workflows", "webhook_validator.js")


def run_js_verification(headers, body, secret):
    """Run the verifyAndExtract function from webhook_validator.js inside Node.js."""
    # Ensure double backslashes are handled for Node.js require on Windows
    escaped_validator_path = VALIDATOR_JS.replace("\\", "/")
    
    wrapper_js = f"""
    const {{ verifyAndExtract }} = require('{escaped_validator_path}');
    try {{
        const headers = {json.dumps(headers)};
        const body = {json.dumps(body)};
        const secret = {json.dumps(secret)};
        const result = verifyAndExtract(headers, body, secret);
        console.log(JSON.stringify({{ success: true, data: result }}));
    }} catch (err) {{
        console.log(JSON.stringify({{ success: false, error: err.message }}));
    }}
    """
    
    proc = subprocess.run(
        ["node", "-e", wrapper_js],
        capture_output=True,
        text=True,
        check=True
    )
    return json.loads(proc.stdout.strip())


class TestWebhookSignatureUnit:
    """Unit tests validating HMAC-SHA256 signature verification behavior in JS."""

    def test_signature_verification_success(self):
        """Verify that a correctly signed payload is successfully verified."""
        secret = "super_secure_webhook_secret_key"
        body = {
            "pull_request": {
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {"sha": "abcdef1234567890"}
            },
            "repository": {
                "full_name": "owner/repo"
            }
        }
        
        # Calculate expected HMAC signature with JS-matching separators
        raw_body = json.dumps(body, separators=(",", ":"))
        signature = hmac.new(
            secret.encode("utf-8"),
            raw_body.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        
        headers = {
            "x-hub-signature-256": f"sha256={signature}"
        }
        
        result = run_js_verification(headers, body, secret)
        assert result["success"] is True
        assert result["data"]["pr_url"] == "https://github.com/owner/repo/pull/123"
        assert result["data"]["repository"] == "owner/repo"
        assert result["data"]["commit_sha"] == "abcdef1234567890"

    def test_signature_verification_invalid_signature(self):
        """Verify that an invalid signature header throws an signature error."""
        secret = "super_secure_webhook_secret_key"
        body = {
            "pull_request": {
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {"sha": "abcdef1234567890"}
            },
            "repository": {
                "full_name": "owner/repo"
            }
        }
        
        # Wrong signature
        headers = {
            "x-hub-signature-256": "sha256=invalidhashgoeshere"
        }
        
        result = run_js_verification(headers, body, secret)
        assert result["success"] is False
        assert "Invalid signature" in result["error"]

    def test_signature_verification_missing_signature(self):
        """Verify that missing signature header throws signature error."""
        secret = "super_secure_webhook_secret_key"
        body = {
            "pull_request": {
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {"sha": "abcdef1234567890"}
            },
            "repository": {
                "full_name": "owner/repo"
            }
        }
        
        headers = {}
        
        result = run_js_verification(headers, body, secret)
        assert result["success"] is False
        assert "Invalid signature" in result["error"]
