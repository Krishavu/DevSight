"""Integration tests for JobQueue with DataStore."""

import pytest
from datetime import datetime
from ai_engine.services.job_queue import JobQueue
from ai_engine.services.storage import DataStore


@pytest.fixture
def job_queue_integration(redis_client):
    """Create JobQueue instance for integration testing."""
    redis_client.flushdb()
    
    queue = JobQueue(
        redis_host="localhost",
        redis_port=6379,
        redis_db=0
    )
    
    yield queue
    
    redis_client.flushdb()
    queue.close()


@pytest.fixture
def data_store_integration(mongodb_uri, test_db_name):
    """Create DataStore instance for integration testing."""
    store = DataStore(mongodb_uri, test_db_name)
    
    yield store
    
    # Cleanup
    store.db.client.drop_database(test_db_name)
    store.close()


class TestJobQueueDataStoreIntegration:
    """Test integration between JobQueue and DataStore."""
    
    def test_complete_analysis_workflow(
        self,
        job_queue_integration,
        data_store_integration
    ):
        """Test complete workflow: enqueue → process → store report → cache."""
        pr_url = "https://github.com/owner/repo/pull/123"
        
        # Step 1: Enqueue job
        job_id = job_queue_integration.enqueue(pr_url)
        assert job_queue_integration.get_queue_length() == 1
        
        # Step 2: Dequeue and process
        dequeued_id = job_queue_integration.dequeue()
        assert dequeued_id == job_id
        assert job_queue_integration.get_active_job_count() == 1
        
        # Step 3: Simulate analysis and create report
        report_data = {
            "type": "pr_analysis",
            "pr_url": pr_url,
            "repository": "owner/repo",
            "timestamp": datetime.utcnow(),
            "summary": {"overall_score": 85},
            "security_findings": [],
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
            "recommendations": []
        }
        
        # Step 4: Store report in MongoDB
        report_id = data_store_integration.save_report(report_data)
        assert report_id is not None
        
        # Step 5: Mark job as completed
        job_queue_integration.mark_job_completed(job_id, report_id)
        
        # Step 6: Verify job status
        job_status = job_queue_integration.get_job_status(job_id)
        assert job_status["status"] == "completed"
        assert job_status["report_id"] == report_id
        assert job_queue_integration.get_active_job_count() == 0
        
        # Step 7: Cache report for future lookups
        cached_report = data_store_integration.get_report(report_id)
        job_queue_integration.cache_report(pr_url, cached_report)
        
        # Step 8: Verify cache hit
        cached = job_queue_integration.get_cached_report(pr_url)
        assert cached is not None
        assert cached["report_id"] == report_id
        assert cached["summary"]["overall_score"] == 85
    
    def test_concurrent_jobs_tracking(self, job_queue_integration):
        """Test tracking multiple concurrent jobs."""
        # Enqueue 5 jobs
        job_ids = []
        for i in range(5):
            pr_url = f"https://github.com/owner/repo/pull/{i}"
            job_id = job_queue_integration.enqueue(pr_url)
            job_ids.append(job_id)
        
        assert job_queue_integration.get_queue_length() == 5
        
        # Dequeue 3 jobs (simulating concurrent limit)
        active_jobs = []
        for _ in range(3):
            job_id = job_queue_integration.dequeue()
            active_jobs.append(job_id)
        
        # Verify state
        assert job_queue_integration.get_queue_length() == 2
        assert job_queue_integration.get_active_job_count() == 3
        
        # Complete first job
        job_queue_integration.mark_job_completed(active_jobs[0], "report-1")
        assert job_queue_integration.get_active_job_count() == 2
        
        # Dequeue next job (now under limit)
        job_queue_integration.dequeue()
        assert job_queue_integration.get_active_job_count() == 3
    
    def test_cache_prevents_duplicate_analysis(
        self,
        job_queue_integration,
        data_store_integration
    ):
        """Test that cached reports prevent duplicate analysis."""
        pr_url = "https://github.com/owner/repo/pull/123"
        
        # First analysis
        job_id_1 = job_queue_integration.enqueue(pr_url)
        job_queue_integration.dequeue()
        
        report_data = {
            "type": "pr_analysis",
            "pr_url": pr_url,
            "repository": "owner/repo",
            "timestamp": datetime.utcnow(),
            "summary": {"overall_score": 85},
            "security_findings": [],
            "complexity_findings": [],
            "bug_patterns": [],
            "cve_matches": [],
            "recommendations": []
        }
        
        report_id = data_store_integration.save_report(report_data)
        job_queue_integration.mark_job_completed(job_id_1, report_id)
        
        # Cache the report
        cached_report = data_store_integration.get_report(report_id)
        job_queue_integration.cache_report(pr_url, cached_report)
        
        # Second request for same PR (should hit cache)
        cached = job_queue_integration.get_cached_report(pr_url)
        assert cached is not None
        assert cached["report_id"] == report_id
        
        # No need to enqueue new job since cache hit
        assert job_queue_integration.get_queue_length() == 0
