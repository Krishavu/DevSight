"""Background worker for processing enqueued pull request analysis jobs."""

import json
import logging
import os
import time
import requests
from datetime import datetime
from typing import Optional

from ai_engine.config import settings
from ai_engine.agent.react_agent import CodeReviewAgent
from ai_engine.services.report_generator import ReportGenerator
from ai_engine.services.storage import DataStore
from ai_engine.services.job_queue import JobQueue

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("devsight.worker")


def _parse_repository_name(url: str) -> str:
    """Parse repository name (owner/repo) from a GitHub URL."""
    url = url.strip().rstrip("/")
    # e.g. https://github.com/owner/repo/pull/123 or https://github.com/owner/repo
    parts = url.split("github.com/")[-1].split("/")
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[1]}"
    return "unknown/unknown"



class BackgroundWorker:
    """Worker to poll and process pull request review jobs from the Redis queue."""

    def __init__(self):
        self.job_queue = JobQueue(
            redis_host=settings.redis_host,
            redis_port=settings.redis_port,
            redis_db=settings.redis_db,
        )
        self.data_store = DataStore(
            mongodb_uri=settings.mongodb_uri,
            database_name=settings.mongodb_database,
        )
        self.report_generator = ReportGenerator()

        # Initialize the CodeReviewAgent using config keys
        self.agent = CodeReviewAgent(
            groq_api_key=settings.groq_api_key,
            github_token=settings.github_token,
            tavily_api_key=settings.tavily_api_key,
            redis_client=self.job_queue.redis_client,
        )

    def process_active_job_timeouts(self) -> None:
        """Scan active jobs and re-queue any that have exceeded the 30-second timeout."""
        try:
            active_jobs = self.job_queue.redis_client.smembers("jobs:active")
            now = datetime.utcnow()

            for job_id in active_jobs:
                job_status = self.job_queue.get_job_status(job_id)
                if not job_status:
                    # Cleanup stale job id from active set
                    self.job_queue.redis_client.srem("jobs:active", job_id)
                    continue

                started_at_str = job_status.get("started_at")
                if started_at_str:
                    try:
                        started_at = datetime.fromisoformat(started_at_str)
                        elapsed = (now - started_at).total_seconds()
                        if elapsed > 200.0:
                            logger.warning(
                                "Job %s timed out after %s seconds. Re-queuing.",
                                job_id,
                                elapsed,
                            )
                            self.job_queue.requeue_job(job_id)
                    except ValueError:
                        pass
        except Exception as e:
            logger.error("Error processing active job timeouts: %s", e)

    def _send_slack_notification(self, report_data: dict) -> None:
        """Send a notification to Slack using Block Kit if a webhook is configured."""
        webhook_url = settings.slack_webhook_url
        if not webhook_url:
            return

        try:
            slack_payload = self.report_generator.format_slack_blocks(report_data)
            response = requests.post(webhook_url, json=slack_payload, timeout=10.0)
            response.raise_for_status()
            logger.info("Successfully sent Slack notification for report %s", report_data.get("report_id"))
        except Exception as e:
            logger.error("Failed to send Slack notification: %s", e)

    def process_one_job(self) -> bool:
        """Dequeue and process a single job from the queue if under concurrency limits.

        Returns:
            bool: True if a job was processed, False otherwise.
        """
        # 1. Handle timeouts of existing active jobs
        self.process_active_job_timeouts()

        # 2. Check concurrency limit (max 3 workers)
        active_count = self.job_queue.get_active_job_count()
        if active_count >= 3:
            logger.debug("Concurrency limit reached (%d active jobs). Skipping dequeue.", active_count)
            return False

        # 3. Dequeue next job ID
        job_id = self.job_queue.dequeue()
        if not job_id:
            return False

        job_status = self.job_queue.get_job_status(job_id)
        if not job_status:
            self.job_queue.redis_client.srem("jobs:active", job_id)
            return False

        pr_url = job_status.get("pr_url")
        if not pr_url:
            self.job_queue.mark_job_failed(job_id, "Missing PR URL in job metadata")
            return True

        logger.info("Processing job %s for PR: %s", job_id, pr_url)

        try:
            # Update status: analyzing
            self.job_queue.update_job_status(
                job_id,
                status="processing",
                progress_percentage=30,
                current_step="Analyzing PR code using agent",
            )

            # Measure analysis time
            start_time = time.time()
            raw_findings = self.agent.analyze_pr(pr_url)
            duration = time.time() - start_time

            # Update status: generating report
            self.job_queue.update_job_status(
                job_id,
                status="processing",
                progress_percentage=70,
                current_step="Generating structural report",
            )

            # Generate structured review report (conforming to schema)
            report_data = self.report_generator.create_report(
                findings=raw_findings,
                analysis_time_seconds=duration,
            )

            # Set extra metadata fields for storage indexing
            report_data["repository"] = _parse_repository_name(pr_url)
            if "/pull/" not in pr_url:
                report_data["type"] = "repository_scan"
                report_data["pr_url"] = None
                report_data["repository_url"] = pr_url
            else:
                report_data["type"] = "pr_analysis"
                report_data["pr_url"] = pr_url

            # Update status: saving to storage
            self.job_queue.update_job_status(
                job_id,
                status="processing",
                progress_percentage=85,
                current_step="Saving report to database",
            )

            # Save report to MongoDB
            report_id = self.data_store.save_report(report_data)

            # Cache report in Redis (TTL = 1 hour)
            self.job_queue.cache_report(pr_url, report_data)

            # Mark job completed
            self.job_queue.mark_job_completed(job_id, report_id)
            logger.info("Successfully completed job %s (Report ID: %s)", job_id, report_id)

            # Send Slack notification for successful completion
            self._send_slack_notification(report_data)

        except Exception as e:
            logger.error("Failed to process job %s: %s", job_id, e, exc_info=True)
            self.job_queue.mark_job_failed(job_id, str(e))

        return True


def process_queue(loop: bool = True) -> None:
    """Entry point for running the background queue processor."""
    try:
        worker = BackgroundWorker()
        logger.info("Background worker started. Polling queue...")
    except Exception as e:
        logger.error(f"Failed to initialize BackgroundWorker: {e}", exc_info=True)
        return

    if not loop:
        worker.process_one_job()
        return

    while True:
        try:
            processed = worker.process_one_job()
            if not processed:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Worker interrupted by user. Shutting down.")
            break
        except Exception as e:
            logger.error("Error in worker execution loop: %s", e)
            time.sleep(2)


if __name__ == "__main__":
    process_queue(loop=True)
