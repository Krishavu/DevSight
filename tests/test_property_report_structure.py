"""Property tests for report structure completeness.

Property 11 validates Requirements 6.2, 6.3, 6.4, 6.5, 6.6:
  - 6.2: Summary section with overall quality score from 0 to 100.
  - 6.3: Security findings section.
  - 6.4: Complexity findings section.
  - 6.5: Bugs and anti-patterns section.
  - 6.6: Recommendations section with prioritized action items.
"""

from hypothesis import given, settings, strategies as st
from ai_engine.services.report_generator import ReportGenerator
from ai_engine.api.models import ReviewReport

# Strategies to generate structured findings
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

@st.composite
def complexity_finding_input(draw):
    finding_id = f"comp-{draw(st.uuids())}"
    line = draw(finding_line)
    return {
        "finding_id": finding_id,
        "function_name": "process_data",
        "file": "utils.py",
        "line": line,
        "cyclomatic_complexity": draw(st.integers(min_value=1, max_value=25)),
        "nesting_depth": draw(st.integers(min_value=0, max_value=8)),
        "lines_of_code": draw(st.integers(min_value=1, max_value=150)),
        "flags": draw(st.lists(st.sampled_from(["high_complexity", "deeply_nested", "too_long"]), min_size=0, max_size=3)),
    }

@st.composite
def bug_finding_input(draw):
    finding_id = f"bug-{draw(st.uuids())}"
    line = draw(finding_line)
    return {
        "finding_id": finding_id,
        "pattern": "EmptyExceptBlock",
        "description": "Silent catch block ignores exceptions",
        "file": "main.py",
        "line": line,
        "suggestion": "Log the exception using logging module",
    }


class TestReportStructureProperty:
    """Property tests verifying report structure completeness."""

    @given(
        sec_findings=st.lists(security_finding_input(), min_size=0, max_size=8),
        comp_findings=st.lists(complexity_finding_input(), min_size=0, max_size=8),
        bug_findings=st.lists(bug_finding_input(), min_size=0, max_size=8),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_report_structure_completeness(
        self, sec_findings, comp_findings, bug_findings
    ):
        """Property 11: Validate completeness of report sections and quality score range."""
        generator = ReportGenerator()
        findings_payload = {
            "security_findings": sec_findings,
            "complexity_findings": comp_findings,
            "bug_patterns": bug_findings,
            "cve_matches": [],
        }

        report_dict = generator.create_report(findings_payload)

        # 1. Pydantic validation (validates complete ReviewReport schema)
        report = ReviewReport.model_validate(report_dict)

        # 2. Req 6.2: summary exists and score is between 0 and 100
        assert report.summary is not None
        assert 0 <= report.summary.overall_score <= 100
        assert report.summary.total_findings == len(sec_findings) + len(comp_findings) + len(bug_findings)

        # 3. Req 6.3, 6.4, 6.5: findings sections exist and contain correct sizes
        assert len(report.security_findings) == len(sec_findings)
        assert len(report.complexity_findings) == len(comp_findings)
        assert len(report.bug_patterns) == len(bug_findings)

        # 4. Req 6.6: recommendations section exists and is populated
        assert isinstance(report.recommendations, list)
        expected_recs_count = len(sec_findings) + len(bug_findings) + len([c for c in comp_findings if c["flags"]])
        assert len(report.recommendations) == expected_recs_count

        # Verify priority is 1-based sequential
        priorities = [r.priority for r in report.recommendations]
        assert priorities == list(range(1, len(report.recommendations) + 1))
