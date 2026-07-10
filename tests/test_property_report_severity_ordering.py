"""Property tests for finding severity ordering.

Property 12 validates Requirement 6.8:
  - The report generator shall sort findings by severity with Critical issues first.
"""

from hypothesis import given, settings, strategies as st
from ai_engine.services.report_generator import ReportGenerator

# Strategies to generate security findings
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


class TestReportSeverityOrderingProperty:
    """Property tests verifying correct sorting of findings by severity."""

    @given(
        sec_findings=st.lists(security_finding_input(), min_size=0, max_size=15),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_report_severity_ordering(self, sec_findings):
        """Property 12: Security findings are always sorted: Critical -> High -> Medium -> Low."""
        generator = ReportGenerator()
        findings_payload = {
            "security_findings": sec_findings,
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
        }

        report_dict = generator.create_report(findings_payload)
        sorted_findings = report_dict["security_findings"]

        # Validate ordering
        severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        order_indices = [severity_order[f["severity"]] for f in sorted_findings]

        # Assert that the list of severity indices is sorted in ascending order
        assert order_indices == sorted(order_indices)
