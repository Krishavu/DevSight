"""Property tests for job queue cleanup on completion.

Property 28 validates Requirement 11.6:
  - Verify that when a job completes, it is removed from the active jobs set and its status is updated to completed.
"""

from hypothesis import given, settings, strategies as st
from ai_engine.services.job_queue import JobQueue


class TestJobQueueCleanupProperty:
    """Property tests verifying cleanup behavior on job completion."""

    @given(
        pr_url=st.from_regex(r"^https://github\.com/[a-z]+/[a-z]+/pull/\d+$", fullmatch=True),
        report_id=st.from_regex(r"^[a-f0-9\-]{36}$", fullmatch=True),
    )
    @settings(max_examples=40, deadline=None)
    def test_property_job_queue_cleanup_on_completion(self, pr_url, report_id):
        """Property 28: Completed job is removed from active list and marked completed in Redis."""
        # 1. Setup job queue and flush Redis
        job_queue = JobQueue(redis_host="localhost", redis_port=6379, redis_db=0)
        job_queue.redis_client.flushdb()

        # 2. Enqueue job
        job_id = job_queue.enqueue(pr_url)
        assert job_queue.get_queue_length() == 1
        assert job_queue.get_active_job_count() == 0

        # 3. Dequeue job (moves to active, sets status to processing)
        dequeued_id = job_queue.dequeue()
        assert dequeued_id == job_id
        assert job_queue.get_queue_length() == 0
        assert job_queue.get_active_job_count() == 1

        # Check processing status
        status_before = job_queue.get_job_status(job_id)
        assert status_before["status"] == "processing"

        # 4. Mark job as completed
        job_queue.mark_job_completed(job_id, report_id)

        # 5. Assert cleanup and status changes
        assert job_queue.get_active_job_count() == 0
        
        status_after = job_queue.get_job_status(job_id)
        assert status_after is not None
        assert status_after["status"] == "completed"
        assert status_after["report_id"] == report_id
        assert status_after["progress_percentage"] == 100

        job_queue.redis_client.flushdb()
