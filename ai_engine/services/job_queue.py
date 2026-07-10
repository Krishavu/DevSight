"""Redis-based job queue and caching service."""

import json
import hashlib
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
import redis
from redis import Redis
import logging

logger = logging.getLogger(__name__)


class JobQueue:
    """Redis-based job queue with status tracking and caching capabilities."""
    
    def __init__(self, redis_host: str, redis_port: int, redis_db: int = 0):
        """Initialize Redis connection.
        
        Args:
            redis_host: Redis server hostname
            redis_port: Redis server port
            redis_db: Redis database number (default: 0)
        """
        self.redis_client: Redis = redis.Redis(
            host=redis_host,
            port=redis_port,
            db=redis_db,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        
        # Test connection
        try:
            self.redis_client.ping()
            logger.info(
                "JobQueue initialized with Redis at %s:%d (db=%d)",
                redis_host, redis_port, redis_db
            )
        except redis.ConnectionError as e:
            logger.error("Failed to connect to Redis: %s", e)
            raise
    
    # Job Queue Management
    
    def enqueue(self, pr_url: str, async_mode: bool = True) -> str:  # noqa: ARG002
        """Enqueue a new PR analysis job.
        
        Args:
            pr_url: GitHub Pull Request URL
            async_mode: Whether to process asynchronously (reserved for future use)
            
        Returns:
            str: Unique job_id for the enqueued job
        """
        try:
            job_id = str(uuid.uuid4())
            
            # Create job metadata
            job_data = {
                "status": "queued",
                "progress_percentage": "0",
                "current_step": "queued",
                "pr_url": pr_url,
                "started_at": datetime.utcnow().isoformat(),
                "report_id": ""
            }
            
            # Store job metadata in hash with 1 hour TTL
            job_key = f"job:{job_id}"
            self.redis_client.hset(job_key, mapping=job_data)
            self.redis_client.expire(job_key, 3600)  # 1 hour TTL
            
            # Add job_id to the queue (FIFO via LPUSH/RPOP)
            self.redis_client.lpush("jobs:queue", job_id)
            
            logger.info("Job enqueued: %s for PR: %s", job_id, pr_url)
            return job_id
            
        except Exception as e:
            logger.error("Error enqueuing job for PR %s: %s", pr_url, e)
            raise
    
    def dequeue(self) -> Optional[str]:
        """Dequeue the next job from the queue (FIFO order).
        
        Returns:
            str: job_id of the next job, or None if queue is empty
        """
        try:
            # RPOP gets the oldest item (FIFO with LPUSH)
            job_id = self.redis_client.rpop("jobs:queue")
            
            if job_id:
                # Mark job as active
                self.redis_client.sadd("jobs:active", job_id)
                
                # Update job status to processing
                self.update_job_status(
                    job_id,
                    status="processing",
                    progress_percentage=10,
                    current_step="initializing"
                )
                
                logger.info("Job dequeued: %s", job_id)
            
            return job_id
            
        except Exception as e:
            logger.error("Error dequeuing job: %s", e)
            raise
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve current status of a job.
        
        Args:
            job_id: Unique identifier for the job
            
        Returns:
            Dict containing job status information, or None if not found
        """
        try:
            job_key = f"job:{job_id}"
            job_data = self.redis_client.hgetall(job_key)
            
            if not job_data:
                logger.warning("Job not found: %s", job_id)
                return None
            
            # Convert progress_percentage to int for response
            if "progress_percentage" in job_data:
                job_data["progress_percentage"] = int(job_data["progress_percentage"])
            
            logger.debug("Job status retrieved: %s", job_id)
            return job_data
            
        except Exception as e:
            logger.error("Error retrieving job status for %s: %s", job_id, e)
            raise
    
    def update_job_status(
        self,
        job_id: str,
        status: Optional[str] = None,
        progress_percentage: Optional[int] = None,
        current_step: Optional[str] = None,
        report_id: Optional[str] = None
    ) -> bool:
        """Update job status fields.
        
        Args:
            job_id: Unique identifier for the job
            status: New status (queued|processing|completed|failed)
            progress_percentage: Progress from 0-100
            current_step: Description of current processing step
            report_id: Report ID when analysis is completed
            
        Returns:
            bool: True if update successful, False if job not found
        """
        try:
            job_key = f"job:{job_id}"
            
            # Check if job exists
            if not self.redis_client.exists(job_key):
                logger.warning("Cannot update non-existent job: %s", job_id)
                return False
            
            # Build update dictionary
            updates = {}
            if status is not None:
                updates["status"] = status
            if progress_percentage is not None:
                updates["progress_percentage"] = str(progress_percentage)
            if current_step is not None:
                updates["current_step"] = current_step
            if report_id is not None:
                updates["report_id"] = report_id
            
            # Apply updates
            if updates:
                self.redis_client.hset(job_key, mapping=updates)
                logger.info("Job status updated: %s - %s", job_id, updates)
            
            return True
            
        except Exception as e:
            logger.error("Error updating job status for %s: %s", job_id, e)
            raise
    
    def mark_job_completed(self, job_id: str, report_id: str) -> bool:
        """Mark a job as completed and remove from active set.
        
        Args:
            job_id: Unique identifier for the job
            report_id: ID of the generated report
            
        Returns:
            bool: True if successful
        """
        try:
            # Update job status
            self.update_job_status(
                job_id,
                status="completed",
                progress_percentage=100,
                current_step="completed",
                report_id=report_id
            )
            
            # Remove from active jobs
            self.redis_client.srem("jobs:active", job_id)
            
            logger.info("Job marked as completed: %s (report: %s)", job_id, report_id)
            return True
            
        except Exception as e:
            logger.error("Error marking job completed %s: %s", job_id, e)
            raise
    
    def mark_job_failed(self, job_id: str, error_message: str = "") -> bool:
        """Mark a job as failed and remove from active set.
        
        Args:
            job_id: Unique identifier for the job
            error_message: Optional error description
            
        Returns:
            bool: True if successful
        """
        try:
            # Update job status
            updates = {
                "status": "failed",
                "current_step": "failed"
            }
            if error_message:
                updates["error_message"] = error_message
            
            job_key = f"job:{job_id}"
            self.redis_client.hset(job_key, mapping=updates)
            
            # Remove from active jobs
            self.redis_client.srem("jobs:active", job_id)
            
            logger.warning("Job marked as failed: %s - %s", job_id, error_message)
            return True
            
        except Exception as e:
            logger.error("Error marking job failed %s: %s", job_id, e)
            raise
    
    def get_queue_length(self) -> int:
        """Get the current number of jobs in the queue.
        
        Returns:
            int: Number of jobs waiting in queue
        """
        try:
            length = self.redis_client.llen("jobs:queue")
            return length
        except Exception as e:
            logger.error("Error getting queue length: %s", e)
            raise
    
    def get_active_job_count(self) -> int:
        """Get the current number of active (processing) jobs.
        
        Returns:
            int: Number of jobs currently being processed
        """
        try:
            count = self.redis_client.scard("jobs:active")
            return count
        except Exception as e:
            logger.error("Error getting active job count: %s", e)
            raise
    
    def requeue_job(self, job_id: str) -> bool:
        """Re-queue a job that exceeded timeout.
        
        Args:
            job_id: Unique identifier for the job
            
        Returns:
            bool: True if successfully re-queued
        """
        try:
            # Remove from active set
            self.redis_client.srem("jobs:active", job_id)
            
            # Reset status to queued
            self.update_job_status(
                job_id,
                status="queued",
                progress_percentage=0,
                current_step="re-queued after timeout"
            )
            
            # Add back to queue
            self.redis_client.lpush("jobs:queue", job_id)
            
            logger.warning("Job re-queued after timeout: %s", job_id)
            return True
            
        except Exception as e:
            logger.error("Error re-queuing job %s: %s", job_id, e)
            raise
    
    # Report Caching
    
    def _generate_pr_cache_key(self, pr_url: str) -> str:
        """Generate cache key from PR URL using hash.
        
        Args:
            pr_url: GitHub Pull Request URL
            
        Returns:
            str: Cache key in format report:cache:{hash}
        """
        url_hash = hashlib.sha256(pr_url.encode()).hexdigest()[:16]
        return f"report:cache:{url_hash}"
    
    def cache_report(self, pr_url: str, report_data: Dict[str, Any]) -> bool:
        """Cache a report with 1-hour TTL.
        
        Args:
            pr_url: GitHub Pull Request URL
            report_data: Complete report dictionary
            
        Returns:
            bool: True if successfully cached
        """
        try:
            cache_key = self._generate_pr_cache_key(pr_url)
            
            # Convert datetime objects to ISO format strings for JSON serialization
            def convert_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
            
            report_data_copy = dict(report_data)
            report_data_copy.pop("_id", None)
            report_json = json.dumps(report_data_copy, default=convert_datetime)
            
            # Cache with 1 hour TTL (3600 seconds)
            self.redis_client.setex(cache_key, 3600, report_json)
            
            logger.info("Report cached for PR: %s (key: %s)", pr_url, cache_key)
            return True
            
        except Exception as e:
            logger.error("Error caching report for PR %s: %s", pr_url, e)
            raise
    
    def get_cached_report(self, pr_url: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached report for a PR URL.
        
        Args:
            pr_url: GitHub Pull Request URL
            
        Returns:
            Dict containing cached report, or None if not found/expired
        """
        try:
            cache_key = self._generate_pr_cache_key(pr_url)
            cached_json = self.redis_client.get(cache_key)
            
            if cached_json:
                report = json.loads(cached_json)
                logger.info("Cache hit for PR: %s", pr_url)
                return report
            else:
                logger.debug("Cache miss for PR: %s", pr_url)
                return None
                
        except Exception as e:
            logger.error("Error retrieving cached report for PR %s: %s", pr_url, e)
            return None  # Return None on error to allow fallback to full analysis
    
    # CVE Result Caching
    
    def cache_cve_results(
        self,
        package_name: str,
        version: str,
        cve_results: List[Dict[str, Any]]
    ) -> bool:
        """Cache CVE lookup results with 24-hour TTL.
        
        Args:
            package_name: Name of the package
            version: Package version
            cve_results: List of CVE result dictionaries
            
        Returns:
            bool: True if successfully cached
        """
        try:
            cache_key = f"cve:{package_name}:{version}"
            results_json = json.dumps(cve_results)
            
            # Cache with 24 hour TTL (86400 seconds)
            self.redis_client.setex(cache_key, 86400, results_json)
            
            logger.info(
                "CVE results cached for %s@%s (%d results)",
                package_name, version, len(cve_results)
            )
            return True
            
        except Exception as e:
            logger.error(
                "Error caching CVE results for %s@%s: %s",
                package_name, version, e
            )
            raise
    
    def get_cached_cve_results(
        self,
        package_name: str,
        version: str
    ) -> Optional[List[Dict[str, Any]]]:
        """Retrieve cached CVE results.
        
        Args:
            package_name: Name of the package
            version: Package version
            
        Returns:
            List of CVE result dictionaries, or None if not found/expired
        """
        try:
            cache_key = f"cve:{package_name}:{version}"
            cached_json = self.redis_client.get(cache_key)
            
            if cached_json:
                results = json.loads(cached_json)
                logger.info(
                    "CVE cache hit for %s@%s (%d results)",
                    package_name, version, len(results)
                )
                return results
            else:
                logger.debug("CVE cache miss for %s@%s", package_name, version)
                return None
                
        except Exception as e:
            logger.error(
                "Error retrieving cached CVE results for %s@%s: %s",
                package_name, version, e
            )
            return None  # Return None on error to allow fallback to API call
    
    # Utility Methods
    
    def clear_completed_jobs(self, max_age_seconds: int = 3600) -> int:  # noqa: ARG002
        """Clear completed/failed jobs older than specified age.
        
        Note: Jobs automatically expire due to TTL, but this can be used
        for manual cleanup if needed.
        
        Args:
            max_age_seconds: Maximum age of jobs to keep (default: 1 hour, reserved for future use)
            
        Returns:
            int: Number of jobs cleared
        """
        # This is handled automatically by Redis TTL on job keys
        # Included as a placeholder for potential manual cleanup needs
        logger.info("Job cleanup handled automatically via TTL")
        return 0
    
    def health_check(self) -> bool:
        """Check if Redis connection is healthy.
        
        Returns:
            bool: True if Redis is accessible
        """
        try:
            self.redis_client.ping()
            return True
        except redis.ConnectionError:
            logger.error("Redis health check failed")
            return False
    
    def close(self) -> None:
        """Close the Redis connection."""
        try:
            self.redis_client.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error("Error closing Redis connection: %s", e)
