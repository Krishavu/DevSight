"""End-to-End Integration Test for Multi-Channel Notification Delivery (Task 25.2)."""

import json
import os
import subprocess
import pytest

from ai_engine.services.report_generator import ReportGenerator


# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_JS = os.path.join(BASE_DIR, "n8n_workflows", "report_delivery_helper.js")


def run_js_helper(func_name, *args):
    """Call a helper function from report_delivery_helper.js inside Node.js."""
    escaped_helper_path = HELPER_JS.replace("\\", "/")
    import tempfile
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as json_file:
        json.dump(args, json_file)
        args_file = json_file.name
        
    wrapper_js = f"""
    const fs = require('fs');
    const helper = require('{escaped_helper_path}');
    try {{
        const args = JSON.parse(fs.readFileSync('{args_file.replace(chr(92), "/")}', 'utf8'));
        const result = helper.{func_name}(...args);
        console.log(JSON.stringify({{ success: true, data: result }}));
    }} catch (err) {{
        console.log(JSON.stringify({{ success: false, error: err.message }}));
    }}
    """
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False, encoding='utf-8') as js_file:
        js_file.write(wrapper_js)
        js_file_name = js_file.name
        
    try:
        proc = subprocess.run(
            ["node", js_file_name],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Node execution failed with code {proc.returncode}. Stderr: {proc.stderr}")
        
        stdout_str = proc.stdout or ""
        if not stdout_str.strip():
            print(f"Wrapper JS:\n{wrapper_js}\n\nSTDOUT: '{stdout_str}'\nSTDERR: '{proc.stderr}'")
            raise RuntimeError(f"Node execution failed to capture stdout. Stderr: {proc.stderr}")
        return json.loads(stdout_str.strip())
    finally:
        if os.path.exists(js_file_name):
            os.remove(js_file_name)
        if os.path.exists(args_file):
            os.remove(args_file)


class TestE2ENotificationDelivery:
    """End-to-End tests simulating the N8N multi-channel delivery workflow."""

    def test_e2e_notification_delivery_workflow(self):
        """
        Task 25.2: Write multi-channel notification integration test.
        
        - Mock Slack, SendGrid, and Google Sheets APIs via JS helper config.
        - Trigger report delivery workflow (simulate N8N logic).
        - Verify all channels receive notifications and payloads are correct.
        - Test error isolation.
        """
        # 1. Generate a realistic mock payload matching GET /api/report/{report_id}
        generator = ReportGenerator()
        raw_findings = {
            "security_findings": [
                {
                    "finding_id": "SEC-123",
                    "severity": "Critical",
                    "category": "Authentication",
                    "title": "Hardcoded credentials",
                    "description": "Found a hardcoded API key.",
                    "file": "auth.py",
                    "line": 10,
                    "remediation": "Use environment variables."
                }
            ],
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": []
        }
        
        report_dict = generator.create_report(raw_findings, analysis_time_seconds=1.5)
        
        # Format the channels exactly as the API routes do
        slack_blocks = generator.format_slack_blocks(report_dict)
        html_email = generator.format_html_email(report_dict)
        github_comment = generator.format_github_comment(report_dict)
        
        api_payload = {
            "report": report_dict,
            "metadata": {
                "pr_url": "https://github.com/owner/repo/pull/1",
                "repository": "owner/repo",
                "created_at": "2026-07-09T10:00:00Z"
            },
            "slack_blocks": slack_blocks,
            "html_email": html_email,
            "github_comment": github_comment
        }

        # 2. Configure Mock APIs
        config = {
            "GITHUB_TOKEN": "mock_gh_token",
            "SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/mock",
            "SENDGRID_API_KEY": "SG.mock_key",
            "GOOGLE_SHEETS_ID": "mock_sheet_id",
        }

        # 3. Trigger delivery workflow logic
        res = run_js_helper("processReportDelivery", api_payload, config)
        assert res["success"] is True, f"JS Helper failed: {res.get('error')}"
        data = res["data"]
        
        # 4. Verify all channels received successful payloads
        assert len(data["errors"]) == 0
        
        # Slack Verification
        assert data["slack"]["success"] is True
        assert data["slack"]["payload"] == slack_blocks
        
        # SendGrid Verification
        assert data["email"]["success"] is True
        assert data["email"]["html"] == html_email
        
        # Google Sheets Verification
        assert data["google_sheets"]["success"] is True
        row_data = data["google_sheets"]["row"]
        assert row_data[0] == "owner/repo"  # Repository
        assert row_data[1] == report_dict["summary"]["overall_score"]  # Score
        assert row_data[2] == "2026-07-09T10:00:00Z"  # Date

        # GitHub Verification
        assert data["github"]["success"] is True
        assert "DevSight Bot" in data["github"]["comment"]

    def test_e2e_error_isolation(self):
        """
        Verify that a failure in one external API (e.g. Slack) does not
        block the delivery to other APIs (e.g. SendGrid, GitHub).
        """
        config = {
            "GITHUB_TOKEN": "mock_gh_token",
            "SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/mock",
            "SENDGRID_API_KEY": "SG.mock_key",
            "SLACK_FAIL": True  # Instruct the helper to simulate a Slack API failure
        }
        
        # Minimal payload
        payload = {
            "github_comment": "DevSight Bot review",
            "slack_blocks": {"blocks": []},
            "html_email": "<p>Review</p>"
        }
        
        res = run_js_helper("processReportDelivery", payload, config)
        assert res["success"] is True
        data = res["data"]
        
        # Verify Slack failed
        assert len(data["errors"]) == 1
        assert data["errors"][0]["channel"] == "slack"
        assert data["slack"] is None
        
        # Verify GitHub and SendGrid succeeded despite Slack failure
        assert data["github"]["success"] is True
        assert data["email"]["success"] is True
