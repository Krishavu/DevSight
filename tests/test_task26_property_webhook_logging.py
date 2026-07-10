"""
Task 26.5: Property test for Webhook Event Logging.

Property 35 (Req 13.7):
  For any valid GitHub webhook payload that passes HMAC-SHA256 signature
  validation, the key event fields (repository, pr_url, commit_sha, event_type)
  are captured and logged in structured log records.

  Specifically we test:
    - Valid webhook events are logged with required fields
    - Rejected events (invalid signature) are also logged (at WARNING level)
    - The structured log output is JSON-serialisable
    - Log records contain the repository name from the payload
    - Log records contain a timestamp
    - Event type (e.g. pull_request) is recorded

Requirements: 13.7
"""

import hashlib
import hmac
import json
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Any

import pytest
from hypothesis import given, settings as h_settings, HealthCheck, assume
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Minimal webhook event log model
# ---------------------------------------------------------------------------

@dataclass
class WebhookEventLog:
    """Structured log record emitted when a webhook event is received."""
    timestamp: str
    level: str                  # "INFO" | "WARNING" | "ERROR"
    event_type: str             # e.g. "pull_request"
    repository: str             # e.g. "owner/repo"
    pr_url: str | None
    commit_sha: str | None
    signature_valid: bool
    raw_payload_size: int


# ---------------------------------------------------------------------------
# Minimal webhook event processor that emits structured logs
# ---------------------------------------------------------------------------

class FakeWebhookLogger:
    """Captures structured WebhookEventLog records."""

    def __init__(self):
        self.records: list[WebhookEventLog] = []

    def log(self, record: WebhookEventLog):
        self.records.append(record)


def _verify_hmac(body: dict, signature_header: str, secret: str) -> bool:
    """Return True if the HMAC-SHA256 signature matches the body + secret."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    raw = json.dumps(body, separators=(",", ":"))
    expected = hmac.new(
        secret.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    provided = signature_header.removeprefix("sha256=")
    return hmac.compare_digest(expected, provided)


def process_webhook_event(
    headers: dict,
    body: dict,
    secret: str,
    webhook_logger: FakeWebhookLogger,
) -> bool:
    """
    Process a GitHub webhook event:
    1. Validate HMAC signature
    2. Emit a structured WebhookEventLog

    Returns True if the event is valid and accepted.
    """
    sig = headers.get("x-hub-signature-256", "")
    event_type = headers.get("x-github-event", "unknown")
    valid = _verify_hmac(body, sig, secret)

    pr_data = body.get("pull_request") or {}
    repo_data = body.get("repository") or {}

    record = WebhookEventLog(
        timestamp=datetime.now(timezone.utc).isoformat(),
        level="INFO" if valid else "WARNING",
        event_type=event_type,
        repository=repo_data.get("full_name", "unknown/unknown"),
        pr_url=pr_data.get("html_url"),
        commit_sha=(pr_data.get("head") or {}).get("sha"),
        signature_valid=valid,
        raw_payload_size=len(json.dumps(body)),
    )
    webhook_logger.log(record)
    return valid


# ---------------------------------------------------------------------------
# Test data helpers
# ---------------------------------------------------------------------------

def _build_pr_body(repo: str = "owner/repo", pr_num: int = 1, sha: str = "abc123") -> dict:
    return {
        "pull_request": {
            "html_url": f"https://github.com/{repo}/pull/{pr_num}",
            "head": {"sha": sha},
        },
        "repository": {"full_name": repo},
    }


def _sign(body: dict, secret: str) -> str:
    raw = json.dumps(body, separators=(",", ":"))
    digest = hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"sha256={digest}"


# ===========================================================================
# Deterministic Tests
# ===========================================================================

class TestWebhookEventLogging:
    """Deterministic tests for the webhook event logging contract."""

    def test_valid_event_produces_info_log(self):
        """Valid webhook event → level=INFO in the log record."""
        body = _build_pr_body()
        secret = "wh_secret_26_5"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        result = process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body,
            secret,
            wl,
        )

        assert result is True
        assert wl.records, "Expected at least one log record"
        assert wl.records[0].level == "INFO"

    def test_invalid_signature_produces_warning_log(self):
        """Webhook with invalid signature → level=WARNING in the log record."""
        body = _build_pr_body()
        wl = FakeWebhookLogger()

        result = process_webhook_event(
            {"x-hub-signature-256": "sha256=BADHASH", "x-github-event": "pull_request"},
            body,
            "correct_secret",
            wl,
        )

        assert result is False
        assert wl.records[0].level == "WARNING"

    def test_log_contains_repository_name(self):
        """Webhook log captures the repository (owner/repo) from the payload."""
        body = _build_pr_body(repo="myorg/myrepo")
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        assert wl.records[0].repository == "myorg/myrepo"

    def test_log_contains_pr_url(self):
        """Webhook log captures the pull request URL."""
        body = _build_pr_body(repo="org/repo", pr_num=42)
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        assert wl.records[0].pr_url == "https://github.com/org/repo/pull/42"

    def test_log_contains_commit_sha(self):
        """Webhook log captures the head commit SHA."""
        body = _build_pr_body(sha="deadbeefcafe1234")
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        assert wl.records[0].commit_sha == "deadbeefcafe1234"

    def test_log_contains_event_type(self):
        """Webhook log captures the GitHub event type header."""
        body = _build_pr_body()
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        assert wl.records[0].event_type == "pull_request"

    def test_log_has_timestamp(self):
        """Webhook log record contains a valid ISO timestamp."""
        body = _build_pr_body()
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        ts = wl.records[0].timestamp
        # Should not raise
        datetime.fromisoformat(ts)

    def test_log_is_json_serialisable(self):
        """Webhook log record can be serialised to JSON without error."""
        body = _build_pr_body()
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        record_dict = asdict(wl.records[0])
        serialised = json.dumps(record_dict)  # must not raise
        reloaded = json.loads(serialised)
        assert reloaded["repository"] == "owner/repo"

    def test_log_records_raw_payload_size(self):
        """Webhook log includes the raw payload byte size."""
        body = _build_pr_body()
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
            body, secret, wl,
        )

        assert wl.records[0].raw_payload_size > 0

    def test_every_event_produces_exactly_one_log_record(self):
        """Each call to process_webhook_event emits exactly one log record."""
        body = _build_pr_body()
        secret = "sec"
        sig = _sign(body, secret)

        for _ in range(5):
            wl = FakeWebhookLogger()
            process_webhook_event(
                {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
                body, secret, wl,
            )
            assert len(wl.records) == 1, "Expected exactly 1 log record per event"

    def test_missing_pr_url_logs_none(self):
        """Events without a pull_request key still produce a valid log with pr_url=None."""
        body = {"repository": {"full_name": "org/repo"}}
        secret = "sec"
        sig = _sign(body, secret)
        wl = FakeWebhookLogger()

        process_webhook_event(
            {"x-hub-signature-256": sig, "x-github-event": "push"},
            body, secret, wl,
        )

        assert wl.records[0].pr_url is None
        assert wl.records[0].event_type == "push"


# ===========================================================================
# Property-Based Tests (Hypothesis)
# ===========================================================================

_REPO_STRATEGY = st.from_regex(r"[a-z][a-z0-9-]{0,15}/[a-z][a-z0-9-]{0,15}", fullmatch=True)
_SHA_STRATEGY = st.from_regex(r"[0-9a-f]{7,40}", fullmatch=True)
_SECRET_STRATEGY = st.text(min_size=8, max_size=64, alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="_-"))


@h_settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow])
@given(repo=_REPO_STRATEGY, sha=_SHA_STRATEGY, secret=_SECRET_STRATEGY)
def test_property_valid_webhook_always_produces_info_log(repo, sha, secret):
    """Property 35a: Any correctly signed webhook produces exactly one INFO log record."""
    body = _build_pr_body(repo=repo, sha=sha)
    sig = _sign(body, secret)
    wl = FakeWebhookLogger()

    result = process_webhook_event(
        {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
        body, secret, wl,
    )

    assert result is True
    assert len(wl.records) == 1
    assert wl.records[0].level == "INFO"
    assert wl.records[0].signature_valid is True


@h_settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow])
@given(repo=_REPO_STRATEGY, sha=_SHA_STRATEGY, secret=_SECRET_STRATEGY)
def test_property_invalid_webhook_always_produces_warning_log(repo, sha, secret):
    """Property 35b: Any webhook with wrong signature produces exactly one WARNING log."""
    body = _build_pr_body(repo=repo, sha=sha)
    # Deliberately wrong signature
    sig = "sha256=WRONG_HASH_THAT_WONT_MATCH_ANYTHING"
    wl = FakeWebhookLogger()

    result = process_webhook_event(
        {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
        body, secret, wl,
    )

    assert result is False
    assert len(wl.records) == 1
    assert wl.records[0].level == "WARNING"
    assert wl.records[0].signature_valid is False


@h_settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow])
@given(repo=_REPO_STRATEGY, sha=_SHA_STRATEGY, secret=_SECRET_STRATEGY)
def test_property_repository_always_in_log(repo, sha, secret):
    """Property 35c: The repository field in the log always matches the payload."""
    body = _build_pr_body(repo=repo, sha=sha)
    sig = _sign(body, secret)
    wl = FakeWebhookLogger()

    process_webhook_event(
        {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
        body, secret, wl,
    )

    assert wl.records[0].repository == repo


@h_settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow])
@given(repo=_REPO_STRATEGY, sha=_SHA_STRATEGY, secret=_SECRET_STRATEGY)
def test_property_log_is_always_json_serialisable(repo, sha, secret):
    """Property 35d: Every webhook log record is JSON-serialisable."""
    body = _build_pr_body(repo=repo, sha=sha)
    sig = _sign(body, secret)
    wl = FakeWebhookLogger()

    process_webhook_event(
        {"x-hub-signature-256": sig, "x-github-event": "pull_request"},
        body, secret, wl,
    )

    record_dict = asdict(wl.records[0])
    serialised = json.dumps(record_dict)   # must not raise
    assert json.loads(serialised)["repository"] == repo
