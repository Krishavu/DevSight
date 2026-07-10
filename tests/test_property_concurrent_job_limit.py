"""Property tests for concurrent job limits.

Property 27 validates Requirement 11.3:
  - Ensure the background worker does not process new jobs if there are already 3 active jobs.
"""

import uuid
from datetime import datetime
from unittest.mock import MagicMock, patch
from hypothesis import given, settings, strategies as st

from ai_engine.worker import BackgroundWorker
from ai_engine.services.job_queue import JobQueue


class TestConcurrentJobLimitProperty:
    """Property tests verifying worker concurrency limit rules."""

    @given(
        active_jobs_count=st.integers(min_value=0, max_value=6),
    )
    @settings(max_examples=40, deadline=None)
    def test_property_concurrent_job_limit(self, active_jobs_count):
        """Property 27: Worker does not dequeue if active jobs count >= 3."""
        # 1. Setup job queue and flush Redis
        job_queue = JobQueue(redis_host="localhost", redis_port=6379, redis_db=0)
        job_queue.redis_client.flushdb()

        # 2. Add fake active jobs to jobs:active set
        for _ in range(active_jobs_count):
            fake_active_id = str(uuid.uuid4())
            job_queue.redis_client.sadd("jobs:active", fake_active_id)
            # Create a simple job status hash using current time to avoid timeout
            job_queue.redis_client.hset(
                f"job:{fake_active_id}",
                mapping={
                    "status": "processing",
                    "started_at": datetime.utcnow().isoformat(),  # not timed out
                }
            )

        # 3. Enqueue a new test job
        test_pr = "https://github.com/owner/repo/pull/999"
        job_id = job_queue.enqueue(test_pr)

        # 4. Mock dependencies of BackgroundWorker to prevent real network calls
        with patch("ai_engine.worker.CodeReviewAgent") as mock_agent_class, \
             patch("ai_engine.worker.DataStore") as mock_datastore_class:
            
            # Configure agent mock
            mock_agent = MagicMock()
            mock_agent.analyze_pr.return_value = {
                "report_id": "rep-test-job-limit-12345",
                "security_findings": [],
                "complexity_findings": [],
                "bug_patterns": [],
                "cve_matches": [],
            }
            mock_agent_class.return_value = mock_agent

            # Configure datastore mock
            mock_ds = MagicMock()
            mock_ds.save_report.return_value = "rep-test-job-limit-12345"
            mock_datastore_class.return_value = mock_ds
            
            worker = BackgroundWorker()
            
            # Run one iteration of the worker
            result = worker.process_one_job()

            # 5. Check limit behavior
            if active_jobs_count >= 3:
                # Should not have dequeued
                assert result is False
                assert job_queue.get_queue_length() == 1
                assert not job_queue.redis_client.sismember("jobs:active", job_id)
            else:
                # Should have dequeued
                assert result is True
                assert job_queue.get_queue_length() == 0

        job_queue.redis_client.flushdb()
