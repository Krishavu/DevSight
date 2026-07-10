"""Property tests for repository scan report generation.

Property 24 validates Requirement 10.5:
  - When repository scanning completes, the Report_Generator shall create a repository-level Review_Report (with type="repository_scan").
"""

import uuid
from unittest.mock import MagicMock, patch
from hypothesis import given, settings, strategies as st
from ai_engine.worker import BackgroundWorker
from ai_engine.services.job_queue import JobQueue
from ai_engine.services.storage import DataStore


class TestRepoScanReportGenerationProperty:
    """Property tests verifying report generation and categorization for repository scans."""

    @given(
        repo_url=st.from_regex(r"^https://github\.com/[a-z]+/[a-z]+$", fullmatch=True),
    )
    @settings(max_examples=40, deadline=None)
    def test_property_repository_scan_report_generation(self, repo_url):
        """Property 24: Background worker correctly assigns 'repository_scan' type to repository scan jobs."""
        # 1. Setup Redis and Mongo
        job_queue = JobQueue(redis_host="localhost", redis_port=6379, redis_db=0)
        job_queue.redis_client.flushdb()

        store = DataStore("mongodb://localhost:27017", "devsight_test")

        # 2. Enqueue repository scan job
        job_id = job_queue.enqueue(repo_url)

        # 3. Mock agent & data store to run worker synchronously
        with patch("ai_engine.worker.CodeReviewAgent") as mock_agent_class, \
             patch("ai_engine.worker.DataStore") as mock_datastore_class:

            # Mock agent to return simple mock findings with unique report_id
            mock_agent = MagicMock()
            mock_agent.analyze_pr.return_value = {
                "report_id": f"rep-repo-scan-{uuid.uuid4()}",
                "security_findings": [],
                "complexity_findings": [],
                "bug_patterns": [],
                "cve_matches": [],
            }
            mock_agent_class.return_value = mock_agent

            # Mock DataStore instance
            mock_ds = MagicMock()
            mock_ds.save_report.side_effect = store.save_report
            mock_datastore_class.return_value = mock_ds

            worker = BackgroundWorker()
            
            # Use real DataStore for database insertion
            worker.data_store = store

            # Run worker
            result = worker.process_one_job()
            assert result is True

            # 4. Assert job is completed
            job_status = job_queue.get_job_status(job_id)
            assert job_status is not None
            assert job_status["status"] == "completed"
            report_id = job_status["report_id"]

            # 5. Retrieve saved report from MongoDB and verify type
            saved_report = store.get_report(report_id)
            assert saved_report is not None
            assert saved_report["type"] == "repository_scan"
            assert saved_report["repository_url"] == repo_url
            assert saved_report["pr_url"] is None

            # Cleanup
            store.delete_report(report_id)

        job_queue.redis_client.flushdb()
        store.close()
