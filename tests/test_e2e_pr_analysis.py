"""End-to-End Integration Test for PR Analysis Pipeline (Task 25.1)."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from datetime import datetime

from ai_engine.main import app
from ai_engine.worker import BackgroundWorker
from ai_engine.services.job_queue import JobQueue
class FakeRedis:
    def __init__(self, *args, **kwargs):
        self.data = {}
        self.hashes = {}
        self.lists = {}
        self.sets = {}

    def ping(self): return True
    
    def get(self, key): return self.data.get(key)
    def set(self, key, value): self.data[key] = value
    def setex(self, key, time, value): self.data[key] = value
    def exists(self, key): return key in self.data or key in self.hashes
    def expire(self, key, time): pass
    
    def hset(self, name, key=None, value=None, mapping=None):
        if name not in self.hashes: self.hashes[name] = {}
        if mapping: self.hashes[name].update(mapping)
        elif key and value: self.hashes[name][key] = value
    
    def hgetall(self, name): return self.hashes.get(name, {})
    
    def lpush(self, name, *values):
        if name not in self.lists: self.lists[name] = []
        for v in values: self.lists[name].insert(0, v)
        
    def rpop(self, name):
        if name in self.lists and self.lists[name]:
            return self.lists[name].pop()
        return None
        
    def llen(self, name): return len(self.lists.get(name, []))
    
    def sadd(self, name, *values):
        if name not in self.sets: self.sets[name] = set()
        for v in values: self.sets[name].add(v)
        
    def srem(self, name, *values):
        if name in self.sets:
            for v in values: self.sets[name].discard(v)
            
    def smembers(self, name): return self.sets.get(name, set())
    def scard(self, name): return len(self.sets.get(name, set()))
    def close(self): pass

class FakeCollection:
    def __init__(self):
        self.docs = {}
    def insert_one(self, doc):
        if "_id" not in doc: doc["_id"] = "fake_id"
        self.docs[doc["_id"]] = doc
        class Result:
            inserted_id = doc["_id"]
        return Result()
    def find_one(self, filter, projection=None, *args, **kwargs):
        if "report_id" in filter:
            for doc in self.docs.values():
                if doc.get("report_id") == filter["report_id"]: return doc
        return None
    def create_index(self, *args, **kwargs):
        pass

class FakeMongoDB:
    def __init__(self):
        self.collections = {}
    def __getitem__(self, name):
        if name not in self.collections: self.collections[name] = FakeCollection()
        return self.collections[name]

class FakeMongoClient:
    def __init__(self, *args, **kwargs):
        self.db = FakeMongoDB()
    def __getitem__(self, name): return self.db
    def close(self): pass

@pytest.fixture(autouse=True)
def mock_db_clients():
    """Mock Redis and MongoDB clients for the entire test module."""
    fake_redis = FakeRedis()
    fake_mongo = FakeMongoClient()
    with patch("redis.Redis", return_value=fake_redis), \
         patch("ai_engine.main.Redis", return_value=fake_redis), \
         patch("pymongo.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.services.storage.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.threading.Thread"):
        yield

@pytest.fixture
def client():
    """Create test client and trigger startup events."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def mock_findings():
    """Mock raw findings returned by the CodeReviewAgent."""
    return {
        "security_findings": [
            {
                "finding_id": "SEC-TEST-001",
                "severity": "High",
                "category": "SQL Injection",
                "title": "Unsanitized input in query",
                "description": "User input concatenated directly into SQL.",
                "file": "db.py",
                "line": 42,
                "remediation": "Use parameterized queries."
            }
        ],
        "complexity_findings": [],
        "bug_patterns": [],
        "cve_matches": [],
        "recommendations": []
    }


class TestE2EPRAnalysis:
    """End-to-End tests simulating the full PR analysis workflow."""

    @patch("ai_engine.worker.CodeReviewAgent.analyze_pr")
    def test_e2e_pr_analysis_workflow(self, mock_analyze_pr, client, mock_findings):
        """
        Task 25.1: Write end-to-end PR analysis integration test.
        
        - Mock GitHub API / Agent responses
        - Submit PR analysis request and poll for completion
        - Verify report structure and MongoDB persistence
        """
        # 1. Setup the mock
        mock_analyze_pr.return_value = mock_findings
        pr_url = "https://github.com/test-owner/test-repo/pull/999"
        
        # 2. Submit PR analysis request via API
        response = client.post(
            "/api/analyze-pr",
            json={
                "pr_url": pr_url,
                "async_mode": True
            }
        )
        assert response.status_code == 200, f"API error: {response.text}"
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "queued"
        
        job_id = data["job_id"]
        print(f"\n[DEBUG] Job ID queued: {job_id}")
        
        # 3. Process Job Synchronously using the BackgroundWorker
        print("[DEBUG] Initializing BackgroundWorker...")
        worker = BackgroundWorker()
        
        # Ensure the job is indeed queued and get processed
        print("[DEBUG] Calling worker.process_one_job()...")
        processed = worker.process_one_job()
        print(f"[DEBUG] process_one_job returned: {processed}")
        assert processed is True, "Worker failed to dequeue and process the job."
        
        # Ensure it actually called our mocked agent
        mock_analyze_pr.assert_called_once_with(pr_url)
        
        # 4. Poll API for Job Completion Status
        status_response = client.get(f"/api/job-status/{job_id}")
        assert status_response.status_code == 200
        status_data = status_response.json()
        
        assert status_data["status"] == "completed"
        assert status_data["progress_percentage"] == 100
        assert "report_id" in status_data
        
        report_id = status_data["report_id"]
        assert report_id is not None
        
        # 5. Verify Report Structure and Persistence in MongoDB
        report_response = client.get(f"/api/report/{report_id}")
        assert report_response.status_code == 200, "Report could not be retrieved."
        
        report_data = report_response.json()
        
        # Validate Metadata
        metadata = report_data.get("metadata", {})
        assert metadata["pr_url"] == pr_url
        assert metadata["repository"] == "test-owner/test-repo"
        
        # Validate Report Fields
        report_body = report_data.get("report", {})
        assert "security_findings" in report_body
        assert len(report_body["security_findings"]) == 1
        
        finding = report_body["security_findings"][0]
        assert finding["severity"] == "High"
        assert finding["category"] == "SQL Injection"
        
        # Ensure score is calculated correctly
        summary = report_body.get("summary", {})
        assert summary.get("high_count") == 1
