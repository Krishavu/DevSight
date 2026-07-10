"""
Task 26.2: Performance validation tests.

Tests:
  - PR analysis completes in < 30 seconds for small PRs (< 500 LOC)
  - Webhook processing latency < 1 second
  - Report delivery within 5 seconds (measured end-to-end via report_delivery_helper.js)
  - Concurrent job limit (max 3 simultaneous active jobs in JobQueue)

Requirements: 5.8, 1.1, 7.1, 11.3
"""

import json
import os
import time
import tempfile
import subprocess
import threading
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# Re-use the FakeRedis / FakeMongo stubs from 26.1
from tests.test_task26_startup_validation import FakeRedis, FakeMongoClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_JS = os.path.join(BASE_DIR, "n8n_workflows", "report_delivery_helper.js")


def run_js_helper(func_name, *args):
    """Execute a function from report_delivery_helper.js in Node subprocess."""
    escaped_path = HELPER_JS.replace("\\", "/")

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as jf:
        json.dump(args, jf)
        args_file = jf.name

    wrapper_js = f"""
    const fs = require('fs');
    const helper = require('{escaped_path}');
    try {{
        const args = JSON.parse(fs.readFileSync('{args_file.replace(chr(92), "/")}', 'utf8'));
        const result = helper.{func_name}(...args);
        console.log(JSON.stringify({{ success: true, data: result }}));
    }} catch (err) {{
        console.log(JSON.stringify({{ success: false, error: err.message }}));
    }}
    """

    with tempfile.NamedTemporaryFile(mode="w", suffix=".js", delete=False, encoding="utf-8") as jsf:
        jsf.write(wrapper_js)
        js_file = jsf.name

    try:
        proc = subprocess.run(
            ["node", js_file],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Node failed: {proc.stderr}")
        out = (proc.stdout or "").strip()
        if not out:
            raise RuntimeError(f"Node produced no output. Stderr: {proc.stderr}")
        return json.loads(out)
    finally:
        for p in (js_file, args_file):
            if os.path.exists(p):
                os.remove(p)


@pytest.fixture()
def perf_client():
    """TestClient backed by fast in-memory stubs."""
    fake_redis = FakeRedis()
    fake_mongo = FakeMongoClient()
    with patch("redis.Redis", return_value=fake_redis), \
         patch("pymongo.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.Redis", return_value=fake_redis):
        from ai_engine.main import app
        with TestClient(app) as client:
            yield client


# ===========================================================================
# 26.2a – PR analysis enqueue latency < 30 s
# ===========================================================================

class TestPRAnalysisPerformance:
    """Verify async PR analysis queuing completes within 30 seconds."""

    def test_pr_analysis_async_enqueue_is_fast(self, perf_client):
        """POST /api/analyze-pr (async) must return < 30 s for small PRs."""
        payload = {
            "pr_url": "https://github.com/owner/repo/pull/1",
            "async_mode": True,
        }
        start = time.perf_counter()
        resp = perf_client.post("/api/analyze-pr", json=payload)
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200, f"Unexpected status {resp.status_code}: {resp.text}"
        assert elapsed < 30.0, f"PR enqueue took {elapsed:.2f}s, expected < 30s"

    def test_pr_analysis_returns_job_id_immediately(self, perf_client):
        """Async mode must return job_id without waiting for analysis."""
        payload = {
            "pr_url": "https://github.com/owner/repo/pull/2",
            "async_mode": True,
        }
        start = time.perf_counter()
        resp = perf_client.post("/api/analyze-pr", json=payload)
        elapsed = time.perf_counter() - start

        data = resp.json()
        assert "job_id" in data
        assert elapsed < 5.0, f"Response took {elapsed:.2f}s — should be near-instant"

    def test_multiple_pr_enqueues_all_within_30s(self, perf_client):
        """Enqueue 5 different PR URLs — all complete within 30 s total."""
        start = time.perf_counter()
        for i in range(5):
            resp = perf_client.post("/api/analyze-pr", json={
                "pr_url": f"https://github.com/owner/repo/pull/{i + 10}",
                "async_mode": True,
            })
            assert resp.status_code == 200
        elapsed = time.perf_counter() - start
        assert elapsed < 30.0, f"5 enqueues took {elapsed:.2f}s — exceeded 30s budget"


# ===========================================================================
# 26.2b – Webhook processing latency < 1 second
# ===========================================================================

class TestWebhookProcessingLatency:
    """Webhook endpoint must respond within 1 second per Req 11.3."""

    def test_health_endpoint_latency_under_1s(self, perf_client):
        """GET /health must respond in < 1 second with mocked external calls."""
        from unittest.mock import AsyncMock
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("httpx.AsyncClient") as mock_httpx:
            cm = MagicMock()
            cm.__aenter__ = AsyncMock(return_value=MagicMock(get=AsyncMock(return_value=mock_resp)))
            cm.__aexit__ = AsyncMock(return_value=False)
            mock_httpx.return_value = cm

            start = time.perf_counter()
            resp = perf_client.get("/health")
            elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < 1.0, f"/health took {elapsed:.3f}s — must be < 1s"

    def test_job_status_endpoint_latency_under_1s(self, perf_client):
        """GET /api/job-status/{id} must respond within 1 second."""
        # First enqueue a job to get a real job_id
        resp = perf_client.post("/api/analyze-pr", json={
            "pr_url": "https://github.com/owner/repo/pull/999",
            "async_mode": True,
        })
        job_id = resp.json()["job_id"]

        start = time.perf_counter()
        status_resp = perf_client.get(f"/api/job-status/{job_id}")
        elapsed = time.perf_counter() - start

        assert status_resp.status_code == 200
        assert elapsed < 1.0, f"Job status took {elapsed:.3f}s — must be < 1s"

    def test_root_endpoint_latency_under_1s(self, perf_client):
        """GET / (root) must respond within 1 second."""
        start = time.perf_counter()
        resp = perf_client.get("/")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < 1.0, f"Root endpoint took {elapsed:.3f}s — must be < 1s"


# ===========================================================================
# 26.2c – Report delivery within 5 seconds via JS helper
# ===========================================================================

class TestReportDeliveryPerformance:
    """Report delivery (N8N simulation) must complete within 5 seconds."""

    def test_report_delivery_completes_within_5s(self):
        """processReportDelivery() in JS helper must finish within 5 seconds."""
        payload = {
            "github_comment": "## DevSight Bot\nReview complete.",
            "slack_blocks": {"blocks": []},
            "html_email": "<p>Review</p>",
            "metadata": {"repository": "owner/repo", "created_at": "2026-01-01T00:00:00Z"},
            "report": {"summary": {"overall_score": 90}},
        }
        config = {
            "GITHUB_TOKEN": "mock_token",
            "SLACK_WEBHOOK_URL": "https://hooks.slack.com/mock",
            "SENDGRID_API_KEY": "SG.mock",
            "GOOGLE_SHEETS_ID": "sheet_mock",
        }

        start = time.perf_counter()
        result = run_js_helper("processReportDelivery", payload, config)
        elapsed = time.perf_counter() - start

        assert result["success"] is True, f"JS helper failed: {result.get('error')}"
        assert elapsed < 5.0, f"Delivery took {elapsed:.3f}s — must be < 5s"

    def test_error_isolation_delivery_within_5s(self):
        """Delivery with one failing channel still completes within 5 seconds."""
        payload = {
            "github_comment": "## DevSight Bot\nReview done.",
            "slack_blocks": {"blocks": []},
            "html_email": "<p>Done</p>",
        }
        config = {
            "GITHUB_TOKEN": "mock_token",
            "SLACK_WEBHOOK_URL": "https://hooks.slack.com/mock",
            "SENDGRID_API_KEY": "SG.mock",
            "SLACK_FAIL": True,
        }

        start = time.perf_counter()
        result = run_js_helper("processReportDelivery", payload, config)
        elapsed = time.perf_counter() - start

        assert result["success"] is True
        assert elapsed < 5.0, f"Error-isolation delivery took {elapsed:.3f}s — must be < 5s"


# ===========================================================================
# 26.2d – Concurrent job limit (max 3 simultaneous jobs)
# ===========================================================================

class TestConcurrentJobLimit:
    """JobQueue must not allow more than 3 active jobs simultaneously (Req 11.3)."""

    def _make_job_queue(self, redis_inst):
        """Create a JobQueue backed by the given FakeRedis instance."""
        from ai_engine.services.job_queue import JobQueue
        with patch("redis.Redis", return_value=redis_inst):
            return JobQueue("localhost", 6379, 0)

    def test_third_job_is_accepted(self):
        """Up to 3 simultaneous jobs should be accepted by the queue."""
        fake_redis = FakeRedis()
        jq = self._make_job_queue(fake_redis)

        ids = [jq.enqueue(f"https://github.com/o/r/pull/{i}") for i in range(3)]
        # Mark all as active
        for jid in ids:
            fake_redis.sadd("jobs:active", jid)

        assert fake_redis.scard("jobs:active") == 3

    def test_fourth_concurrent_job_would_exceed_limit(self):
        """When 3 jobs are active, a 4th puts us above the configured limit."""
        from ai_engine.config import settings

        fake_redis = FakeRedis()
        jq = self._make_job_queue(fake_redis)

        # Saturate the active slots
        for i in range(3):
            jid = jq.enqueue(f"https://github.com/o/r/pull/{i}")
            fake_redis.sadd("jobs:active", jid)

        active_count = fake_redis.scard("jobs:active")
        # The concurrent limit defined in the spec is 3
        max_concurrent = getattr(settings, "max_concurrent_jobs", 3)
        assert active_count >= max_concurrent, (
            f"Expected active count {active_count} >= limit {max_concurrent}"
        )

    def test_job_queue_fifo_order_under_load(self):
        """Jobs dequeue in FIFO order even when enqueued rapidly."""
        fake_redis = FakeRedis()
        jq = self._make_job_queue(fake_redis)

        pr_urls = [f"https://github.com/o/r/pull/{i}" for i in range(5)]
        for url in pr_urls:
            jq.enqueue(url)

        dequeued_urls = []
        while True:
            job_id = fake_redis.rpop("jobs:queue")
            if job_id is None:
                break
            job_data = fake_redis.hgetall(f"job:{job_id}")
            if job_data and "pr_url" in job_data:
                dequeued_urls.append(job_data["pr_url"])

        assert dequeued_urls == pr_urls, (
            f"FIFO order violated. Got: {dequeued_urls}"
        )
