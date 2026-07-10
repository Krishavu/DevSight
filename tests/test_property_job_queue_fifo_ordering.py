"""Property test for Redis job queue FIFO ordering.

This test validates Requirements 11.1 and 11.2:
"WHEN the AI_Engine receives multiple PR_Analysis requests, THE Cache_Layer
SHALL enqueue jobs in Redis"
"THE AI_Engine SHALL process jobs from the Redis queue in FIFO order"

Property 26: Job Queue FIFO Ordering
For any sequence of enqueued jobs, dequeue must return job IDs in the same
order they were enqueued.
"""

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ai_engine.services.job_queue import JobQueue


@pytest.fixture
def job_queue(redis_client):
    """Create an isolated JobQueue instance for property tests."""
    redis_client.flushdb()

    queue = JobQueue(
        redis_host="localhost",
        redis_port=6379,
        redis_db=0,
    )

    yield queue

    redis_client.flushdb()
    queue.close()


class TestJobQueueFIFOOrdering:
    """Property-based tests for queue ordering."""

    @given(st.lists(st.integers(min_value=1, max_value=999999), min_size=1, max_size=30))
    @settings(
        max_examples=50,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    def test_property_job_queue_fifo_ordering(self, job_queue: JobQueue, pr_numbers):
        """Property 26: Dequeued job IDs match enqueue order for any PR sequence."""
        job_queue.redis_client.flushdb()

        expected_job_ids = []
        for index, pr_number in enumerate(pr_numbers):
            pr_url = f"https://github.com/owner/repo/pull/{pr_number}-{index}"
            expected_job_ids.append(job_queue.enqueue(pr_url))

        actual_job_ids = [job_queue.dequeue() for _ in expected_job_ids]

        assert actual_job_ids == expected_job_ids
        assert job_queue.dequeue() is None
        assert job_queue.get_queue_length() == 0

