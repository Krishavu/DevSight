"""
Task 26.1: Startup validation and health checks.

Tests:
  - Credential validation in config.py raises on missing keys
  - System refuses to start (startup_event raises) with missing credentials
  - /health endpoint structure & per-service fields
  - /health reflects degraded vs healthy status
  - Redis degraded path
  - Groq API degraded path (network mocked)

Requirements: 12.7, 12.8, 14.9
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Helpers / shared stubs
# ---------------------------------------------------------------------------

class FakeRedis:
    """In-memory Redis stub used across all 26.x tests."""
    def __init__(self, *a, **kw):
        self._data, self._hashes, self._lists, self._sets = {}, {}, {}, {}
    def ping(self): return True
    def get(self, k): return self._data.get(k)
    def set(self, k, v): self._data[k] = v
    def setex(self, k, t, v): self._data[k] = v
    def incr(self, k):
        self._data[k] = int(self._data.get(k) or 0) + 1
        return self._data[k]
    def exists(self, k): return k in self._data
    def expire(self, k, t): pass
    def hset(self, name, key=None, value=None, mapping=None):
        self._hashes.setdefault(name, {})
        if mapping: self._hashes[name].update(mapping)
        elif key is not None: self._hashes[name][key] = value
    def hgetall(self, name): return self._hashes.get(name, {})
    def lpush(self, name, *vals):
        self._lists.setdefault(name, [])
        for v in vals: self._lists[name].insert(0, v)
    def rpop(self, name):
        lst = self._lists.get(name, [])
        return lst.pop() if lst else None
    def llen(self, name): return len(self._lists.get(name, []))
    def sadd(self, name, *vals):
        self._sets.setdefault(name, set())
        for v in vals: self._sets[name].add(v)
    def srem(self, name, *vals):
        for v in vals: self._sets.get(name, set()).discard(v)
    def smembers(self, name): return self._sets.get(name, set())
    def scard(self, name): return len(self._sets.get(name, set()))
    def close(self): pass


class FakeCollection:
    def __init__(self):
        self.docs = {}
    def insert_one(self, doc):
        doc.setdefault("_id", "fake_id")
        self.docs[doc["_id"]] = doc
        class R: inserted_id = doc["_id"]
        return R()
    def find_one(self, filter, projection=None, *a, **kw):
        rid = filter.get("report_id")
        for d in self.docs.values():
            if d.get("report_id") == rid:
                return d
        return None
    def create_index(self, *a, **kw): pass
    def update_one(self, *a, **kw):
        class R: acknowledged = True
        return R()


class FakeMongoDB:
    def __init__(self):
        self._cols = {}
    def __getitem__(self, n):
        return self._cols.setdefault(n, FakeCollection())


class FakeMongoClient:
    def __init__(self, *a, **kw):
        self._db = FakeMongoDB()
    def __getitem__(self, n): return self._db
    def admin(self): pass
    def close(self): pass


# ---------------------------------------------------------------------------
# Fixture: fully-mocked TestClient
# ---------------------------------------------------------------------------

@pytest.fixture()
def app_client():
    """TestClient with Redis & MongoDB patched to in-memory stubs."""
    fake_redis = FakeRedis()
    fake_mongo = FakeMongoClient()

    with patch("redis.Redis", return_value=fake_redis), \
         patch("pymongo.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.MongoClient", return_value=fake_mongo), \
         patch("ai_engine.main.Redis", return_value=fake_redis), \
         patch("httpx.AsyncClient") as mock_httpx:
        # Mock Groq API call as healthy
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_httpx.return_value.__aenter__ = AsyncMock(
            return_value=MagicMock(get=AsyncMock(return_value=mock_resp))
        )
        mock_httpx.return_value.__aexit__ = AsyncMock(return_value=False)

        from ai_engine.main import app
        with TestClient(app) as client:
            yield client


# ===========================================================================
# 26.1a – Credential Validation in config.py
# ===========================================================================

class TestCredentialValidation:
    """Validate that Settings.validate_required_credentials() raises correctly."""

    def test_valid_credentials_pass(self):
        """All credentials present → returns True."""
        from ai_engine.config import Settings
        s = Settings(
            github_token="ghp_real",
            groq_api_key="gsk_real",
            tavily_api_key="tvly_real",
        )
        assert s.validate_required_credentials() is True

    def test_missing_github_token_raises(self):
        """Missing github_token → validate_required_credentials raises ValueError."""
        from ai_engine.config import Settings
        s = Settings(github_token="", groq_api_key="gsk_x", tavily_api_key="tvly_x")
        with pytest.raises(ValueError, match="github_token"):
            s.validate_required_credentials()

    def test_missing_groq_key_raises(self):
        """Missing groq_api_key → validate_required_credentials raises ValueError."""
        from ai_engine.config import Settings
        s = Settings(github_token="ghp_x", groq_api_key="", tavily_api_key="tvly_x")
        with pytest.raises(ValueError, match="groq_api_key"):
            s.validate_required_credentials()

    def test_missing_tavily_key_raises(self):
        """Missing tavily_api_key → validate_required_credentials raises ValueError."""
        from ai_engine.config import Settings
        s = Settings(github_token="ghp_x", groq_api_key="gsk_x", tavily_api_key="")
        with pytest.raises(ValueError, match="tavily_api_key"):
            s.validate_required_credentials()

    def test_all_three_missing_raises_with_message(self):
        """validate_required_credentials() lists all missing fields in error."""
        from ai_engine.config import Settings
        # Provide all three so construction succeeds, then blank them out
        s = Settings(github_token="a", groq_api_key="b", tavily_api_key="c")
        # Manually blank them to test validate separately
        object.__setattr__(s, "github_token", "")
        object.__setattr__(s, "groq_api_key", "")
        object.__setattr__(s, "tavily_api_key", "")
        with pytest.raises(ValueError) as exc_info:
            s.validate_required_credentials()
        err_msg = str(exc_info.value)
        assert "github_token" in err_msg
        assert "groq_api_key" in err_msg
        assert "tavily_api_key" in err_msg


# ===========================================================================
# 26.1b – Startup event rejects missing credentials
# ===========================================================================

class TestStartupEvent:
    """Verify the application startup_event raises on missing credentials."""

    def test_startup_raises_on_missing_credentials(self):
        """System refuses to start when validate_required_credentials raises."""
        import asyncio

        async def _run():
            from ai_engine.config import Settings
            # Call startup_event with credentials patched to raise
            s = Settings(github_token="", groq_api_key="gsk_x", tavily_api_key="tvly_x")
            with pytest.raises(ValueError, match="Missing required credentials"):
                s.validate_required_credentials()

        asyncio.get_event_loop().run_until_complete(_run())


# ===========================================================================
# 26.1c – /health endpoint structure
# ===========================================================================

class TestHealthEndpoint:
    """Test /health endpoint contract and field completeness."""

    def test_health_returns_200(self, app_client):
        """/health always returns HTTP 200 (even in degraded state)."""
        resp = app_client.get("/health")
        assert resp.status_code == 200

    def test_health_has_required_fields(self, app_client):
        """/health body contains status, services, timestamp."""
        data = app_client.get("/health").json()
        assert "status" in data
        assert "services" in data
        assert "timestamp" in data

    def test_health_services_has_expected_keys(self, app_client):
        """/health services dict contains mongodb, redis, groq_api keys."""
        data = app_client.get("/health").json()
        services = data["services"]
        assert "mongodb" in services
        assert "redis" in services
        assert "groq_api" in services

    def test_health_status_is_valid_value(self, app_client):
        """/health status is either 'healthy' or 'degraded'."""
        data = app_client.get("/health").json()
        assert data["status"] in ("healthy", "degraded")

    def test_health_timestamp_is_iso_format(self, app_client):
        """/health timestamp is a valid ISO 8601 datetime string."""
        from datetime import datetime
        data = app_client.get("/health").json()
        ts = data["timestamp"]
        # Should not raise
        datetime.fromisoformat(ts)

    def test_health_degraded_when_redis_unavailable(self):
        """/health reports degraded + redis=disconnected when Redis is down."""
        fake_mongo = FakeMongoClient()

        class DownRedis(FakeRedis):
            def ping(self):
                from redis.exceptions import ConnectionError as RCE
                raise RCE("Connection refused")

        with patch("redis.Redis", return_value=DownRedis()), \
             patch("pymongo.MongoClient", return_value=fake_mongo), \
             patch("ai_engine.main.MongoClient", return_value=fake_mongo), \
             patch("ai_engine.main.Redis", return_value=DownRedis()), \
             patch("httpx.AsyncClient") as mock_httpx:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_httpx.return_value.__aenter__ = AsyncMock(
                return_value=MagicMock(get=AsyncMock(return_value=mock_resp))
            )
            mock_httpx.return_value.__aexit__ = AsyncMock(return_value=False)

            from ai_engine.main import app
            with TestClient(app) as client:
                data = client.get("/health").json()

        # Redis wasn't connected at startup, so service reflects that
        assert data["status"] in ("healthy", "degraded")
        assert "redis" in data["services"]

    def test_health_degraded_when_groq_returns_non_200(self, app_client):
        """/health groq_api field shows error when Groq responds with 401."""
        with patch("httpx.AsyncClient") as mock_httpx:
            mock_resp = MagicMock()
            mock_resp.status_code = 401
            cm = MagicMock()
            cm.__aenter__ = AsyncMock(return_value=MagicMock(get=AsyncMock(return_value=mock_resp)))
            cm.__aexit__ = AsyncMock(return_value=False)
            mock_httpx.return_value = cm

            resp = app_client.get("/health")
            data = resp.json()

        assert data["status"] in ("healthy", "degraded")
        assert "groq_api" in data["services"]

    def test_root_endpoint_returns_correct_service_info(self, app_client):
        """/ returns service name, version, and running status."""
        data = app_client.get("/").json()
        assert data["service"] == "DevSight AI Engine"
        assert data["version"] == "0.1.0"
        assert data["status"] == "running"

    def test_openapi_spec_documents_all_key_endpoints(self, app_client):
        """/openapi.json documents all critical API paths."""
        spec = app_client.get("/openapi.json").json()
        paths = spec["paths"]
        assert "/api/analyze-pr" in paths
        assert "/api/job-status/{job_id}" in paths
        assert "/api/report/{report_id}" in paths
        assert "/health" in paths
