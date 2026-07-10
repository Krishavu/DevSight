"""Property tests for cache hit behavior.

Property 18 validates Requirements 8.7, 8.8:
  - Check Redis report cache before enqueuing analysis job.
  - Return cached report if found (TTL < 1 hour).
  - Skip tool/agent invocations when serving cached results.
"""

from unittest.mock import MagicMock, patch
from hypothesis import given, settings, strategies as st
from fastapi.testclient import TestClient

from ai_engine.main import app
from ai_engine.services.job_queue import JobQueue


@st.composite
def cached_report_gen(draw):
    """Generate a mock report matching the ReviewReport schema structure."""
    report_id = f"rep-{draw(st.uuids())}"
    overall_score = draw(st.integers(min_value=0, max_value=100))
    return {
        "report_id": report_id,
        "timestamp": "2023-12-31T23:59:59Z",
        "summary": {
            "overall_score": overall_score,
            "total_findings": 0,
            "critical_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
        },
        "security_findings": [],
        "complexity_findings": [],
        "bug_patterns": [],
        "cve_matches": [],
        "recommendations": [],
    }


class TestCacheHitBehaviorProperty:
    """Property tests verifying report caching and cache-hit short-circuiting."""

    @given(
        pr_url=st.from_regex(r"^https://github\.com/[a-z]+/[a-z]+/pull/\d+$", fullmatch=True),
        report=cached_report_gen(),
    )
    @settings(max_examples=40, deadline=None)
    @patch("ai_engine.api.routes.check_rate_limit", return_value=True)
    def test_property_cache_hit_behavior(self, mock_rate_limit, pr_url, report):
        """Property 18: Endpoint short-circuits to return cached report, skipping agent execution."""
        # 1. Initialize client and flush Redis test db
        client = TestClient(app)
        job_queue = JobQueue(redis_host="localhost", redis_port=6379, redis_db=0)
        job_queue.redis_client.flushdb()

        # 2. Cache the report
        job_queue.cache_report(pr_url, report)

        # 3. Request analysis (with mock agent patched to ensure it is not called)
        with patch("ai_engine.agent.react_agent.CodeReviewAgent") as mock_agent_class:
            response = client.post(
                "/api/analyze-pr",
                json={
                    "pr_url": pr_url,
                    "async_mode": False
                }
            )

            # 4. Assert responses match and agent is not invoked
            assert response.status_code == 200
            data = response.json()
            assert "report" in data
            assert data["report"]["report_id"] == report["report_id"]
            assert data["report"]["summary"]["overall_score"] == report["summary"]["overall_score"]
            assert data["analysis_time_seconds"] == 0.0

            mock_agent_class.assert_not_called()

        job_queue.redis_client.flushdb()
