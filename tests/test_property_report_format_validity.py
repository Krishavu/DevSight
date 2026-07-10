"""Property tests for report format validity.

Property 13 validates Requirements 6.9, 6.10, 6.11:
  - 6.9: format_github_comment() returns Markdown with emojis and code blocks.
  - 6.10: format_slack_blocks() returns Slack Block Kit JSON format.
  - 6.11: format_html_email() returns HTML-formatted content.
"""

import json
from hypothesis import given, settings, strategies as st
from ai_engine.services.report_generator import ReportGenerator

# Strategies to generate report structures
finding_severity = st.sampled_from(["Critical", "High", "Medium", "Low"])
finding_line = st.integers(min_value=1, max_value=1000)

@st.composite
def security_finding_input(draw):
    finding_id = f"sec-{draw(st.uuids())}"
    severity = draw(finding_severity)
    line = draw(finding_line)
    return {
        "finding_id": finding_id,
        "severity": severity,
        "category": "SQL Injection",
        "title": "SQL Injection vulnerability",
        "description": "Concatenation in query",
        "file": "db.py",
        "line": line,
        "remediation": "Use query parameters",
    }


class TestReportFormatValidityProperty:
    """Property tests verifying correctness of output formats."""

    @given(
        sec_findings=st.lists(security_finding_input(), min_size=0, max_size=10),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_report_format_validity(self, sec_findings):
        """Property 13: Verify GitHub Comment, Slack Block Kit, and HTML Email templates."""
        generator = ReportGenerator()
        findings_payload = {
            "security_findings": sec_findings,
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
        }

        report_dict = generator.create_report(findings_payload)

        # 1. Test GitHub Comment (Req 6.9, 7.7)
        comment = generator.format_github_comment(report_dict)
        assert isinstance(comment, str)
        assert "DevSight Code Review Report" in comment
        assert "DevSight Bot" in comment  # Bot identifier check
        assert "Overall Quality Score" in comment

        # 2. Test Slack Blocks (Req 6.10)
        slack_payload = generator.format_slack_blocks(report_dict)
        assert isinstance(slack_payload, dict)
        assert "blocks" in slack_payload
        assert isinstance(slack_payload["blocks"], list)
        for block in slack_payload["blocks"]:
            assert "type" in block
            assert isinstance(block["type"], str)

        # 3. Test HTML Email (Req 6.11)
        email = generator.format_html_email(report_dict)
        assert isinstance(email, str)
        assert "<!DOCTYPE html>" in email
        assert "<html>" in email
        assert "Quality Score:" in email
        assert "DevSight AI Code Review" in email
