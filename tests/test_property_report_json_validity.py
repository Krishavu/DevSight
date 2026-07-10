"""Property tests for review report JSON validity.

Property 10 validates Requirement 6.1:
  - When analysis completes, the report generator shall create a Review_Report in JSON format.
  - The report must be a valid JSON dictionary structure.
"""

import json
from hypothesis import given, settings, strategies as st
from ai_engine.services.report_generator import ReportGenerator

# Strategies to generate raw findings input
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


class TestReportJSONValidityProperty:
    """Property tests verifying JSON validity of generated reports."""

    @given(
        sec_findings=st.lists(security_finding_input(), min_size=0, max_size=10),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_report_json_validity(self, sec_findings):
        """Property 10: Output is always JSON-serializable and can be loaded back."""
        generator = ReportGenerator()
        findings_payload = {
            "security_findings": sec_findings,
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
        }

        report_dict = generator.create_report(findings_payload)

        # Ensure it is a dictionary
        assert isinstance(report_dict, dict)

        # Convert to JSON string (validates serialization)
        json_str = json.dumps(report_dict)
        assert json_str

        # Load it back (validates parsing)
        loaded = json.loads(json_str)
        assert isinstance(loaded, dict)
        assert loaded["report_id"] == report_dict["report_id"]
