"""Tests for Redis job queue and caching service."""

import pytest
from ai_engine.services.job_queue import JobQueue


@pytest.fixture
def job_queue(redis_client):
    """Create JobQueue instance for testing."""
    # Clear any existing test data
    redis_client.flushdb()
    
    queue = JobQueue(
        redis_host="localhost",
        redis_port=6379,
        redis_db=0
    )
    
    yield queue
    
    # Cleanup
    redis_client.flushdb()
    queue.close()


class TestJobQueueManagement:
    """Test job queue operations."""
    
    def test_enqueue_creates_job(self, job_queue):
        """Test that enqueuing creates a job with metadata."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        
        assert job_id is not None
        assert len(job_id) == 36  # UUID length
        
        # Verify job status
        status = job_queue.get_job_status(job_id)
        assert status is not None
        assert status["status"] == "queued"
        assert status["pr_url"] == pr_url
        assert status["progress_percentage"] == 0
    
    def test_dequeue_fifo_order(self, job_queue):
        """Test that jobs are dequeued in FIFO order."""
        pr_url_1 = "https://github.com/owner/repo/pull/1"
        pr_url_2 = "https://github.com/owner/repo/pull/2"
        pr_url_3 = "https://github.com/owner/repo/pull/3"
        
        job_id_1 = job_queue.enqueue(pr_url_1)
        job_id_2 = job_queue.enqueue(pr_url_2)
        job_id_3 = job_queue.enqueue(pr_url_3)
        
        # Dequeue should return in FIFO order
        dequeued_1 = job_queue.dequeue()
        dequeued_2 = job_queue.dequeue()
        dequeued_3 = job_queue.dequeue()
        
        assert dequeued_1 == job_id_1
        assert dequeued_2 == job_id_2
        assert dequeued_3 == job_id_3
    
    def test_dequeue_updates_status(self, job_queue):
        """Test that dequeue updates job status to processing."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        
        job_queue.dequeue()
        
        status = job_queue.get_job_status(job_id)
        assert status["status"] == "processing"
        assert status["current_step"] == "initializing"
    
    def test_dequeue_empty_queue_returns_none(self, job_queue):
        """Test that dequeuing from empty queue returns None."""
        result = job_queue.dequeue()
        assert result is None
    
    def test_update_job_status(self, job_queue):
        """Test updating various job status fields."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        
        job_queue.update_job_status(
            job_id,
            status="processing",
            progress_percentage=50,
            current_step="security_scanning"
        )
        
        status = job_queue.get_job_status(job_id)
        assert status["status"] == "processing"
        assert status["progress_percentage"] == 50
        assert status["current_step"] == "security_scanning"
    
    def test_mark_job_completed(self, job_queue):
        """Test marking a job as completed."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        job_queue.dequeue()
        
        report_id = "test-report-123"
        job_queue.mark_job_completed(job_id, report_id)
        
        status = job_queue.get_job_status(job_id)
        assert status["status"] == "completed"
        assert status["progress_percentage"] == 100
        assert status["report_id"] == report_id
        
        # Should be removed from active set
        assert job_queue.get_active_job_count() == 0
    
    def test_mark_job_failed(self, job_queue):
        """Test marking a job as failed."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        job_queue.dequeue()
        
        error_msg = "Analysis timeout"
        job_queue.mark_job_failed(job_id, error_msg)
        
        status = job_queue.get_job_status(job_id)
        assert status["status"] == "failed"
        assert status["error_message"] == error_msg
        
        # Should be removed from active set
        assert job_queue.get_active_job_count() == 0
    
    def test_get_queue_length(self, job_queue):
        """Test getting queue length."""
        assert job_queue.get_queue_length() == 0
        
        job_queue.enqueue("https://github.com/owner/repo/pull/1")
        job_queue.enqueue("https://github.com/owner/repo/pull/2")
        
        assert job_queue.get_queue_length() == 2
        
        job_queue.dequeue()
        assert job_queue.get_queue_length() == 1
    
    def test_get_active_job_count(self, job_queue):
        """Test tracking active jobs."""
        assert job_queue.get_active_job_count() == 0
        
        job_id_1 = job_queue.enqueue("https://github.com/owner/repo/pull/1")
        job_id_2 = job_queue.enqueue("https://github.com/owner/repo/pull/2")
        
        job_queue.dequeue()
        assert job_queue.get_active_job_count() == 1
        
        job_queue.dequeue()
        assert job_queue.get_active_job_count() == 2
        
        job_queue.mark_job_completed(job_id_1, "report-1")
        assert job_queue.get_active_job_count() == 1
    
    def test_requeue_job(self, job_queue):
        """Test re-queuing a job after timeout."""
        pr_url = "https://github.com/owner/repo/pull/123"
        job_id = job_queue.enqueue(pr_url)
        job_queue.dequeue()
        
        assert job_queue.get_active_job_count() == 1
        
        job_queue.requeue_job(job_id)
        
        # Should be back in queue
        assert job_queue.get_queue_length() == 1
        assert job_queue.get_active_job_count() == 0
        
        status = job_queue.get_job_status(job_id)
        assert status["status"] == "queued"


class TestReportCaching:
    """Test report caching functionality."""
    
    def test_cache_and_retrieve_report(self, job_queue):
        """Test caching and retrieving a report."""
        pr_url = "https://github.com/owner/repo/pull/123"
        report_data = {
            "report_id": "test-123",
            "summary": {"score": 85},
            "findings": []
        }
        
        job_queue.cache_report(pr_url, report_data)
        
        cached = job_queue.get_cached_report(pr_url)
        assert cached is not None
        assert cached["report_id"] == "test-123"
        assert cached["summary"]["score"] == 85
    
    def test_cache_miss_returns_none(self, job_queue):
        """Test that cache miss returns None."""
        pr_url = "https://github.com/owner/repo/pull/999"
        cached = job_queue.get_cached_report(pr_url)
        assert cached is None
    
    def test_cache_different_urls(self, job_queue):
        """Test that different PR URLs have separate cache entries."""
        pr_url_1 = "https://github.com/owner/repo/pull/1"
        pr_url_2 = "https://github.com/owner/repo/pull/2"
        
        report_1 = {"report_id": "report-1"}
        report_2 = {"report_id": "report-2"}
        
        job_queue.cache_report(pr_url_1, report_1)
        job_queue.cache_report(pr_url_2, report_2)
        
        cached_1 = job_queue.get_cached_report(pr_url_1)
        cached_2 = job_queue.get_cached_report(pr_url_2)
        
        assert cached_1["report_id"] == "report-1"
        assert cached_2["report_id"] == "report-2"


class TestCVECaching:
    """Test CVE result caching functionality."""
    
    def test_cache_and_retrieve_cve_results(self, job_queue):
        """Test caching and retrieving CVE results."""
        package_name = "lodash"
        version = "4.17.15"
        cve_results = [
            {
                "cve_id": "CVE-2020-8203",
                "cvss_score": 7.4,
                "description": "Prototype pollution"
            }
        ]
        
        job_queue.cache_cve_results(package_name, version, cve_results)
        
        cached = job_queue.get_cached_cve_results(package_name, version)
        assert cached is not None
        assert len(cached) == 1
        assert cached[0]["cve_id"] == "CVE-2020-8203"
    
    def test_cve_cache_miss_returns_none(self, job_queue):
        """Test that CVE cache miss returns None."""
        cached = job_queue.get_cached_cve_results("unknown-package", "1.0.0")
        assert cached is None
    
    def test_cve_cache_different_versions(self, job_queue):
        """Test that different versions have separate cache entries."""
        package_name = "lodash"
        
        results_v1 = [{"cve_id": "CVE-2020-8203"}]
        results_v2 = [{"cve_id": "CVE-2021-1234"}]
        
        job_queue.cache_cve_results(package_name, "4.17.15", results_v1)
        job_queue.cache_cve_results(package_name, "4.17.21", results_v2)
        
        cached_v1 = job_queue.get_cached_cve_results(package_name, "4.17.15")
        cached_v2 = job_queue.get_cached_cve_results(package_name, "4.17.21")
        
        assert cached_v1[0]["cve_id"] == "CVE-2020-8203"
        assert cached_v2[0]["cve_id"] == "CVE-2021-1234"


class TestHealthCheck:
    """Test health check functionality."""
    
    def test_health_check_success(self, job_queue):
        """Test health check returns True when Redis is available."""
        assert job_queue.health_check() is True
