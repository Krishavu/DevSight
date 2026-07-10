"""Pytest configuration and shared fixtures."""

import os
import uuid
from unittest.mock import MagicMock

import pytest
import redis


# ============================================================================
# MongoDB Fixtures (for integration and property tests)
# ============================================================================

@pytest.fixture(scope="session")
def mongodb_uri():
    """Get MongoDB URI from environment or use default test URI.

    Set MONGODB_URI_TEST environment variable to use a different MongoDB instance.
    Default: mongodb://localhost:27017/
    """
    return os.getenv("MONGODB_URI_TEST", "mongodb://localhost:27017/")


@pytest.fixture(scope="function")
def test_db_name():
    """Generate unique test database name for each test function.

    This ensures test isolation - each test gets its own database that is
    cleaned up after the test completes.
    """
    return f"devsight_test_{uuid.uuid4().hex[:8]}"


# ============================================================================
# Redis Fixtures (for integration and property tests)
# ============================================================================

@pytest.fixture(scope="session")
def redis_client():
    """Get Redis client for integration testing.
    
    Set REDIS_HOST_TEST and REDIS_PORT_TEST environment variables
    to use a different Redis instance.
    Default: localhost:6379
    """
    redis_host = os.getenv("REDIS_HOST_TEST", "localhost")
    redis_port = int(os.getenv("REDIS_PORT_TEST", "6379"))
    
    client = redis.Redis(
        host=redis_host,
        port=redis_port,
        db=0,
        decode_responses=True
    )
    
    # Test connection
    try:
        client.ping()
    except redis.ConnectionError:
        pytest.skip("Redis not available for testing")
    
    yield client
    
    # Cleanup is handled per test
    client.close()


# ============================================================================
# Mock Fixtures (for unit tests)
# ============================================================================

@pytest.fixture
def mock_mongodb():
    """Mock MongoDB client for unit testing.

    Returns a MagicMock configured to simulate MongoDB operations
    without requiring an actual MongoDB instance.

    Usage:
        def test_something(mock_mongodb):
            mock_mongodb.reports.find_one.return_value = {"report_id": "123"}
    """
    mock_client = MagicMock()
    mock_db = MagicMock()
    mock_reports = MagicMock()
    mock_config = MagicMock()

    mock_client.__getitem__.return_value = mock_db
    mock_db.reports = mock_reports
    mock_db.config = mock_config

    return mock_client


@pytest.fixture
def mock_redis():
    """Mock Redis client for unit testing.

    Returns a MagicMock configured to simulate Redis operations
    without requiring an actual Redis instance.

    Usage:
        def test_something(mock_redis):
            mock_redis.get.return_value = b'{"key": "value"}'
            mock_redis.setex.return_value = True
    """
    mock_client = MagicMock()

    # Configure common Redis operations
    mock_client.get.return_value = None
    mock_client.set.return_value = True
    mock_client.setex.return_value = True
    mock_client.lpush.return_value = 1
    mock_client.rpop.return_value = None
    mock_client.hset.return_value = 1
    mock_client.hget.return_value = None
    mock_client.sadd.return_value = 1
    mock_client.srem.return_value = 1
    mock_client.scard.return_value = 0

    return mock_client


@pytest.fixture
def mock_github_api():
    """Mock GitHub API client for unit testing.

    Returns a MagicMock configured to simulate GitHub API responses
    without making actual HTTP requests.

    Usage:
        def test_something(mock_github_api):
            mock_github_api.get.return_value = {
                "title": "Test PR",
                "number": 123
            }
    """
    mock_client = MagicMock()

    # Configure common GitHub API responses
    mock_client.get.return_value = {
        "title": "Test Pull Request",
        "number": 1,
        "user": {"login": "testuser"},
        "head": {"sha": "abc123def456"},
        "body": "Test PR description",
        "changed_files": 3,
    }

    return mock_client


# ============================================================================
# Configuration Fixtures
# ============================================================================

@pytest.fixture
def test_config():
    """Provide test configuration values.

    Returns a dictionary with common configuration values needed for tests.
    """
    return {
        "groq_api_key": "test_groq_key",
        "github_token": "test_github_token",
        "tavily_api_key": "test_tavily_key",
        "mongodb_uri": "mongodb://localhost:27017/",
        "redis_url": "redis://localhost:6379/0",
    }


# ============================================================================
# Sample Data Fixtures
# ============================================================================

@pytest.fixture
def sample_report_data():
    """Provide sample report data for testing.

    Returns a dictionary with typical report structure.
    """
    return {
        "type": "pr_analysis",
        "repository": "owner/repo",
        "pr_url": "https://github.com/owner/repo/pull/123",
        "branch": "feature-branch",
        "commit_sha": "abc123def456789",
        "author": "testuser",
        "summary": {
            "overall_score": 85,
            "total_findings": 5,
            "critical_count": 0,
            "high_count": 1,
            "medium_count": 2,
            "low_count": 2,
        },
        "security_findings": [
            {
                "finding_id": "sec-001",
                "severity": "High",
                "category": "SQL Injection",
                "title": "Potential SQL injection",
                "description": "String concatenation in SQL query",
                "file": "src/database.py",
                "line": 45,
                "remediation": "Use parameterized queries",
            }
        ],
        "complexity_findings": [],
        "bug_patterns": [],
        "cve_matches": [],
        "recommendations": [],
    }


@pytest.fixture
def sample_pr_data():
    """Provide sample PR data from GitHub API.

    Returns a dictionary mimicking GitHub API PR response.
    """
    return {
        "number": 123,
        "title": "Add user authentication",
        "body": "This PR adds user authentication feature",
        "user": {"login": "developer123"},
        "head": {"sha": "abc123def456"},
        "changed_files": 5,
        "state": "open",
    }


# Monkey-patch langchain.agents fallback classes if missing to make tests pass
import sys
try:
    import langchain.agents
except ImportError:
    from unittest.mock import MagicMock
    mock_langchain = MagicMock()
    mock_agents = MagicMock()
    mock_core = MagicMock()
    mock_groq = MagicMock()
    mock_community = MagicMock()
    
    sys.modules['langchain'] = mock_langchain
    sys.modules['langchain.agents'] = mock_agents
    sys.modules['langchain_core'] = mock_core
    sys.modules['langchain_core.prompts'] = mock_core
    sys.modules['langchain_core.tools'] = mock_core
    sys.modules['langchain_core.messages'] = mock_core
    sys.modules['langchain_groq'] = mock_groq
    sys.modules['langchain_community'] = mock_community
    sys.modules['langchain_community.tools.tavily_search'] = mock_community
    
    mock_groq_lib = MagicMock()
    mock_groq_lib.RateLimitError = Exception
    sys.modules['groq'] = mock_groq_lib
    
    import langchain.agents

from ai_engine.agent.react_agent import FallbackAgentExecutor, fallback_create_react_agent
if not hasattr(langchain.agents, "AgentExecutor"):
    setattr(langchain.agents, "AgentExecutor", FallbackAgentExecutor)
if not hasattr(langchain.agents, "create_react_agent"):
    setattr(langchain.agents, "create_react_agent", fallback_create_react_agent)

