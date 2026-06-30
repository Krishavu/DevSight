"""Tests for MongoDB storage service."""

import pytest
from datetime import datetime, timedelta
from ai_engine.services.storage import DataStore


@pytest.fixture
def data_store():
    """Create a DataStore instance for testing."""
    # Use test database
    store = DataStore(
        mongodb_uri="mongodb://localhost:27017",
        database_name="devsight_test"
    )
    yield store
    
    # Cleanup: drop test database after tests
    store.client.drop_database("devsight_test")
    store.close()


def test_save_and_get_report(data_store):
    """Test saving and retrieving a report."""
    # Create test report data
    report_data = {
        "type": "pr_analysis",
        "pr_url": "https://github.com/owner/repo/pull/123",
        "repository": "owner/repo",
        "branch": "feature-branch",
        "summary": {
            "overall_score": 85,
            "total_findings": 5
        },
        "security_findings": [],
        "complexity_findings": []
    }
    
    # Save report
    report_id = data_store.save_report(report_data)
    assert report_id is not None
    assert isinstance(report_id, str)
    
    # Retrieve report
    retrieved = data_store.get_report(report_id)
    assert retrieved is not None
    assert retrieved["report_id"] == report_id
    assert retrieved["pr_url"] == report_data["pr_url"]
    assert retrieved["repository"] == report_data["repository"]


def test_save_report_with_existing_id(data_store):
    """Test saving a report with a pre-existing report_id."""
    report_data = {
        "report_id": "custom-report-id-123",
        "type": "pr_analysis",
        "repository": "owner/repo"
    }
    
    report_id = data_store.save_report(report_data)
    assert report_id == "custom-report-id-123"
    
    retrieved = data_store.get_report("custom-report-id-123")
    assert retrieved is not None


def test_get_nonexistent_report(data_store):
    """Test retrieving a report that doesn't exist."""
    result = data_store.get_report("nonexistent-id")
    assert result is None


def test_query_by_repository(data_store):
    """Test querying reports by repository."""
    # Create multiple reports for different repositories
    for i in range(3):
        data_store.save_report({
            "repository": "owner/repo1",
            "pr_url": f"https://github.com/owner/repo1/pull/{i}"
        })
    
    for i in range(2):
        data_store.save_report({
            "repository": "owner/repo2",
            "pr_url": f"https://github.com/owner/repo2/pull/{i}"
        })
    
    # Query repo1
    repo1_reports = data_store.query_by_repository("owner/repo1")
    assert len(repo1_reports) == 3
    
    # Query repo2
    repo2_reports = data_store.query_by_repository("owner/repo2")
    assert len(repo2_reports) == 2


def test_query_by_date_range(data_store):
    """Test querying reports by date range."""
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)
    two_days_ago = now - timedelta(days=2)
    
    # Create reports with different timestamps
    data_store.save_report({
        "repository": "owner/repo",
        "timestamp": two_days_ago
    })
    
    data_store.save_report({
        "repository": "owner/repo",
        "timestamp": yesterday
    })
    
    data_store.save_report({
        "repository": "owner/repo",
        "timestamp": now
    })
    
    # Query for last 24 hours
    recent_reports = data_store.query_by_date_range(
        start_date=yesterday - timedelta(hours=1),
        end_date=now + timedelta(hours=1)
    )
    assert len(recent_reports) == 2


def test_query_by_pr_url(data_store):
    """Test querying a report by PR URL."""
    pr_url = "https://github.com/owner/repo/pull/456"
    
    # Save a report
    data_store.save_report({
        "pr_url": pr_url,
        "repository": "owner/repo"
    })
    
    # Query by PR URL
    report = data_store.query_by_pr_url(pr_url)
    assert report is not None
    assert report["pr_url"] == pr_url


def test_count_reports(data_store):
    """Test counting reports."""
    # Create reports
    for i in range(5):
        data_store.save_report({
            "repository": "owner/repo1"
        })
    
    for i in range(3):
        data_store.save_report({
            "repository": "owner/repo2"
        })
    
    # Count all reports
    total = data_store.count_reports()
    assert total == 8
    
    # Count repo1 reports
    repo1_count = data_store.count_reports(repository="owner/repo1")
    assert repo1_count == 5


def test_delete_report(data_store):
    """Test deleting a report."""
    # Save a report
    report_data = {"repository": "owner/repo"}
    report_id = data_store.save_report(report_data)
    
    # Verify it exists
    assert data_store.get_report(report_id) is not None
    
    # Delete it
    result = data_store.delete_report(report_id)
    assert result is True
    
    # Verify it's gone
    assert data_store.get_report(report_id) is None
    
    # Try to delete again
    result = data_store.delete_report(report_id)
    assert result is False


def test_unique_report_id_constraint(data_store):
    """Test that report_id must be unique."""
    report_id = "duplicate-id"
    
    # Save first report
    data_store.save_report({
        "report_id": report_id,
        "repository": "owner/repo1"
    })
    
    # Try to save second report with same ID
    with pytest.raises(Exception):  # Should raise duplicate key error
        data_store.save_report({
            "report_id": report_id,
            "repository": "owner/repo2"
        })
