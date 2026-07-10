"""MongoDB storage service for code review reports."""

import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection
import logging

logger = logging.getLogger(__name__)


class DataStore:
    """MongoDB storage service for managing code review reports."""
    
    def __init__(self, mongodb_uri: str, database_name: str):
        """Initialize MongoDB connection and create indexes.
        
        Args:
            mongodb_uri: MongoDB connection string
            database_name: Name of the database to use
        """
        self.client: MongoClient = MongoClient(mongodb_uri)
        self.db: Database = self.client[database_name]
        self.reports: Collection = self.db["reports"]
        self.config: Collection = self.db["config"]
        
        # Create indexes on initialization
        self._create_indexes()
        logger.info("DataStore initialized with database: %s", database_name)
    
    def _create_indexes(self) -> None:
        """Create MongoDB indexes for optimal query performance."""
        try:
            from pymongo.errors import OperationFailure
            
            indexes_to_create = [
                (self.reports, [("repository", ASCENDING), ("timestamp", DESCENDING)], "repository_timestamp_idx", False),
                (self.reports, "report_id", "report_id_idx", True),
                (self.reports, "pr_url", "pr_url_idx", False),
                (self.reports, [("timestamp", DESCENDING)], "timestamp_idx", False)
            ]

            for collection, keys, name, unique in indexes_to_create:
                try:
                    collection.create_index(keys, name=name, unique=unique)
                except OperationFailure as e:
                    logger.warning(f"Could not create index {name}: {e}")
            
            logger.info("MongoDB indexes created successfully")
        except Exception as e:
            logger.error("Error creating indexes: %s", e)
            raise
    
    def save_report(self, report_data: Dict[str, Any]) -> str:
        """Save a code review report to MongoDB.
        
        Args:
            report_data: Dictionary containing report data
            
        Returns:
            str: Unique report_id for the saved report
            
        Raises:
            ValueError: If report data is invalid
            Exception: If database operation fails
        """
        try:
            # Generate unique report_id if not present
            if "report_id" not in report_data:
                report_id = str(uuid.uuid4())
                report_data["report_id"] = report_id
            else:
                report_id = report_data["report_id"]
            
            # Ensure timestamp is a datetime object
            if "timestamp" not in report_data:
                report_data["timestamp"] = datetime.utcnow()
            elif isinstance(report_data["timestamp"], str):
                try:
                    report_data["timestamp"] = datetime.fromisoformat(report_data["timestamp"].replace("Z", "+00:00"))
                except ValueError:
                    report_data["timestamp"] = datetime.utcnow()
            
            # Add indexed_at timestamp
            report_data["indexed_at"] = datetime.utcnow()
            
            # Insert the report
            self.reports.insert_one(report_data)
            
            logger.info("Report saved successfully with report_id: %s", report_id)
            return report_id
            
        except Exception as e:
            logger.error("Error saving report: %s", e)
            raise
    
    def get_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a report by its unique report_id.
        
        Args:
            report_id: Unique identifier for the report
            
        Returns:
            Dict containing report data, or None if not found
        """
        try:
            report = self.reports.find_one(
                {"report_id": report_id},
                {"_id": 0}  # Exclude MongoDB internal _id
            )
            
            if report:
                logger.info("Report retrieved: %s", report_id)
            else:
                logger.warning("Report not found: %s", report_id)
            
            return report
            
        except Exception as e:
            logger.error("Error retrieving report %s: %s", report_id, e)
            raise

    def query_by_repository(
        self,
        repository: str,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Query reports by repository name.
        
        Args:
            repository: Repository name in format "owner/repo"
            limit: Maximum number of reports to return
            skip: Number of reports to skip (for pagination)
            
        Returns:
            List of report dictionaries sorted by timestamp (newest first)
        """
        try:
            reports = list(
                self.reports.find(
                    {"repository": repository},
                    {"_id": 0}
                )
                .sort("timestamp", DESCENDING)
                .limit(limit)
                .skip(skip)
            )
            
            logger.info("Retrieved %d reports for repository: %s", len(reports), repository)
            return reports
            
        except Exception as e:
            logger.error("Error querying reports for repository %s: %s", repository, e)
            raise
    
    def query_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
        repository: Optional[str] = None,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Query reports by date range with optional repository filter.
        
        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            repository: Optional repository filter
            limit: Maximum number of reports to return
            skip: Number of reports to skip (for pagination)
            
        Returns:
            List of report dictionaries sorted by timestamp (newest first)
        """
        try:
            # Build query filter
            query_filter = {
                "timestamp": {
                    "$gte": start_date,
                    "$lte": end_date
                }
            }
            
            # Add repository filter if provided
            if repository:
                query_filter["repository"] = repository
            
            reports = list(
                self.reports.find(query_filter, {"_id": 0})
                .sort("timestamp", DESCENDING)
                .limit(limit)
                .skip(skip)
            )
            
            logger.info(
                "Retrieved %d reports for date range %s to %s",
                len(reports), start_date, end_date
            )
            return reports
            
        except Exception as e:
            logger.error("Error querying reports by date range: %s", e)
            raise
    
    def query_by_pr_url(self, pr_url: str) -> Optional[Dict[str, Any]]:
        """Query report by PR URL.
        
        Args:
            pr_url: GitHub Pull Request URL
            
        Returns:
            Most recent report for the PR, or None if not found
        """
        try:
            report = self.reports.find_one(
                {"pr_url": pr_url},
                {"_id": 0},
                sort=[("timestamp", DESCENDING)]
            )
            
            if report:
                logger.info("Report found for PR: %s", pr_url)
            else:
                logger.warning("No report found for PR: %s", pr_url)
            
            return report
            
        except Exception as e:
            logger.error("Error querying report by PR URL %s: %s", pr_url, e)
            raise
    
    def get_all_reports(
        self,
        limit: int = 100,
        skip: int = 0,
        sort_by: str = "timestamp",
        sort_order: int = DESCENDING
    ) -> List[Dict[str, Any]]:
        """Get all reports with pagination and sorting.
        
        Args:
            limit: Maximum number of reports to return
            skip: Number of reports to skip (for pagination)
            sort_by: Field to sort by
            sort_order: Sort order (ASCENDING or DESCENDING)
            
        Returns:
            List of report dictionaries
        """
        try:
            reports = list(
                self.reports.find({}, {"_id": 0})
                .sort(sort_by, sort_order)
                .limit(limit)
                .skip(skip)
            )
            
            logger.info("Retrieved %d reports", len(reports))
            return reports
            
        except Exception as e:
            logger.error("Error retrieving all reports: %s", e)
            raise
    
    def count_reports(self, repository: Optional[str] = None) -> int:
        """Count total reports, optionally filtered by repository.
        
        Args:
            repository: Optional repository filter
            
        Returns:
            Total count of reports
        """
        try:
            query_filter = {"repository": repository} if repository else {}
            count = self.reports.count_documents(query_filter)
            
            logger.info("Report count: %d", count)
            return count
            
        except Exception as e:
            logger.error("Error counting reports: %s", e)
            raise
    
    def delete_report(self, report_id: str) -> bool:
        """Delete a report by its report_id.
        
        Args:
            report_id: Unique identifier for the report
            
        Returns:
            True if report was deleted, False if not found
        """
        try:
            result = self.reports.delete_one({"report_id": report_id})
            
            if result.deleted_count > 0:
                logger.info("Report deleted: %s", report_id)
                return True
            else:
                logger.warning("Report not found for deletion: %s", report_id)
                return False
                
        except Exception as e:
            logger.error("Error deleting report %s: %s", report_id, e)
            raise
    
    def close(self) -> None:
        """Close the MongoDB connection."""
        self.client.close()
        logger.info("MongoDB connection closed")
