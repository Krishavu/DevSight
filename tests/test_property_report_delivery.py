"""Property tests for multi-channel report delivery workflow.

Property 14 validates Requirement 7.5:
  - Simultaneous delivery to all configured channels with error isolation.
Property 15 validates Requirement 7.7:
  - GitHub comment contains the DevSight bot identifier.
"""

import json
import os
import subprocess
from hypothesis import given, settings, strategies as st
from ai_engine.services.report_generator import ReportGenerator

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_JS = os.path.join(BASE_DIR, "n8n_workflows", "report_delivery_helper.js")


def run_js_helper(func_name, *args):
    """Call a helper function from report_delivery_helper.js inside Node.js."""
    escaped_helper_path = HELPER_JS.replace("\\", "/")
    
    wrapper_js = f"""
    const helper = require('{escaped_helper_path}');
    try {{
        const result = helper.{func_name}(...{json.dumps(args)});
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


class TestReportDeliveryProperties:
    """Property tests validating report delivery completeness and bot identifier rules in JS."""

    @given(
        github_token=st.one_of(st.none(), st.text(min_size=10, max_size=30)),
        slack_webhook=st.one_of(st.none(), st.text(min_size=10, max_size=30)),
        sendgrid_key=st.one_of(st.none(), st.text(min_size=10, max_size=30)),
        sheets_id=st.one_of(st.none(), st.text(min_size=10, max_size=30)),
        github_fail=st.booleans(),
        slack_fail=st.booleans(),
        email_fail=st.booleans(),
        sheets_fail=st.booleans(),
    )
    @settings(max_examples=45, deadline=None)
    def test_property_report_delivery_completeness(
        self, github_token, slack_webhook, sendgrid_key, sheets_id,
        github_fail, slack_fail, email_fail, sheets_fail
    ):
        """Property 14: Simulates multi-channel delivery and validates simultaneous execution and error isolation."""
        config = {}
        if github_token:
            config["GITHUB_TOKEN"] = github_token
        if slack_webhook:
            config["SLACK_WEBHOOK_URL"] = slack_webhook
        if sendgrid_key:
            config["SENDGRID_API_KEY"] = sendgrid_key
        if sheets_id:
            config["GOOGLE_SHEETS_ID"] = sheets_id

        # Set up failure simulation flags
        config["GITHUB_FAIL"] = github_fail
        config["SLACK_FAIL"] = slack_fail
        config["EMAIL_FAIL"] = email_fail
        config["SHEETS_FAIL"] = sheets_fail

        # Simulated report
        report = {
            "github_comment": "### DevSight Bot Code Review Report\n\nSome details...",
            "slack_blocks": {"blocks": []},
            "html_email": "<html><body>DevSight AI Code Review</body></html>",
            "metadata": {
                "repository": "owner/repo",
                "created_at": "2026-07-07T12:00:00Z"
            },
            "summary": {
                "overall_score": 90
            }
        }

        # Check getActiveChannels behavior
        channels_res = run_js_helper("getActiveChannels", config)
        assert channels_res["success"] is True
        active_channels = channels_res["data"]

        expected_channels = []
        if github_token:
            expected_channels.append("github")
        if slack_webhook:
            expected_channels.append("slack")
        if sendgrid_key:
            expected_channels.append("email")
        if sheets_id:
            expected_channels.append("google_sheets")

        assert set(active_channels) == set(expected_channels)

        # Run simulated processReportDelivery
        delivery_res = run_js_helper("processReportDelivery", report, config)
        assert delivery_res["success"] is True
        delivery_data = delivery_res["data"]

        errors = delivery_data["errors"]
        failed_channels = [e["channel"] for e in errors]

        # Verify that error in one channel does not crash/stop delivery for other channels
        for channel in active_channels:
            # Determine if this channel was simulated to fail
            should_fail = False
            if channel == "github" and github_fail:
                should_fail = True
            elif channel == "slack" and slack_fail:
                should_fail = True
            elif channel == "email" and email_fail:
                should_fail = True
            elif channel == "google_sheets" and sheets_fail:
                should_fail = True

            if should_fail:
                assert channel in failed_channels
                assert delivery_data[channel] is None
            else:
                assert channel not in failed_channels
                assert delivery_data[channel] is not None
                if channel == "github":
                    assert delivery_data[channel]["success"] is True

        # Total processed (success + fail) must equal total active
        success_count = sum(1 for c in active_channels if delivery_data[c] is not None)
        assert success_count + len(errors) == len(active_channels)

    @given(
        comment_text=st.text(min_size=5, max_size=100),
        has_identifier=st.booleans()
    )
    @settings(max_examples=45, deadline=None)
    def test_property_github_bot_identifier(self, comment_text, has_identifier):
        """Property 15: Verifies bot identifier is detected and that format_github_comment includes it."""
        if has_identifier:
            comment = f"{comment_text}\n\n*Report generated by **DevSight Bot**.*"
        else:
            # Ensure "DevSight Bot" is not present by replacing it if generated
            comment = comment_text.replace("DevSight Bot", "Other Bot")

        result = run_js_helper("hasBotIdentifier", comment)
        assert result["success"] is True
        
        # Verify the JS helper output matches the presence of the bot identifier
        expected = ("DevSight Bot" in comment) or ("DevSight AI Code Review Bot" in comment)
        assert result["data"] == expected

    def test_generator_output_contains_bot_identifier(self):
        """Ensure the actual output from ReportGenerator contains the expected identifier."""
        generator = ReportGenerator()
        findings_payload = {
            "security_findings": [],
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
        }
        report_dict = generator.create_report(findings_payload)
        comment = generator.format_github_comment(report_dict)

        # The Python formatted comment must have the bot identifier
        assert "DevSight Bot" in comment

        # The JS helper must also successfully identify it
        js_check = run_js_helper("hasBotIdentifier", comment)
        assert js_check["success"] is True
        assert js_check["data"] is True
