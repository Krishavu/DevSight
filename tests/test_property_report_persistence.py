"""Property tests for report persistence.

Property 16 validates Requirements 8.1, 8.2, 8.3:
  - Persist Review_Report to MongoDB.
  - Store PR URL, repository name, branch name, and timestamp.
  - Store all findings with full details.
"""

from datetime import datetime
from hypothesis import given, settings, strategies as st
from ai_engine.services.storage import DataStore

# Strategies for generating mock report dictionaries
@st.composite
def persisted_report_gen(draw):
    report_id = f"rep-{draw(st.uuids())}"
    pr_url = f"https://github.com/{draw(st.from_regex(r'^[a-z]{3,8}$'))}/{draw(st.from_regex(r'^[a-z]{3,8}$'))}/pull/{draw(st.integers(min_value=1, max_value=999))}"
    repository = "/".join(pr_url.split("github.com/")[-1].split("/")[:2])
    branch = draw(st.from_regex(r"^[a-z_]{3,10}$"))
    overall_score = draw(st.integers(min_value=0, max_value=100))
    
    return {
        "report_id": report_id,
        "type": "pr_analysis",
        "pr_url": pr_url,
        "repository": repository,
        "branch": branch,
        "timestamp": datetime.utcnow(),
        "summary": {
            "overall_score": overall_score,
            "total_findings": 0,
            "critical_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
        },
        "security_findings": [
            {
                "finding_id": "sec-1",
                "severity": "High",
                "category": "SQL Injection",
                "title": "SQLi vulnerability",
                "description": "String concatenation in query",
                "file": "app.py",
                "line": 42,
                "remediation": "Use placeholders",
            }
        ],
        "complexity_findings": [],
        "bug_patterns": [],
        "cve_matches": [],
        "recommendations": [],
    }


class TestReportPersistenceProperty:
    """Property tests verifying correctness of report storage in MongoDB."""

    @given(
        report=persisted_report_gen(),
    )
    @settings(max_examples=45, deadline=None)
    def test_property_report_persistence(self, report):
        """Property 16: Retrieve report matches exactly what was written to MongoDB."""
        # 1. Initialize datastore using test db
        store = DataStore("mongodb://localhost:27017", "devsight_test")

        try:
            # 2. Save report
            report_id = store.save_report(report)
            assert report_id == report["report_id"]

            # 3. Retrieve report
            retrieved = store.get_report(report_id)
            assert retrieved is not None

            # 4. Assert all metadata and structured fields are preserved
            assert retrieved["report_id"] == report["report_id"]
            assert retrieved["pr_url"] == report["pr_url"]
            assert retrieved["repository"] == report["repository"]
            assert retrieved["branch"] == report["branch"]
            assert retrieved["summary"]["overall_score"] == report["summary"]["overall_score"]
            assert len(retrieved["security_findings"]) == len(report["security_findings"])
            assert retrieved["security_findings"][0]["title"] == report["security_findings"][0]["title"]
            assert retrieved["security_findings"][0]["line"] == report["security_findings"][0]["line"]
        finally:
            # Cleanup test database entry
            store.delete_report(report["report_id"])
            store.close()
