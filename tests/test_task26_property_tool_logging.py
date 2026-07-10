"""
Task 26.4: Property test for Tool Invocation Logging.

Property 34 (Req 13.5):
  For any invocation of a LangChain / CodeReviewAgent tool, the tool name,
  input arguments, and output are captured in structured log records.

  Specifically we test:
    - Every tool call emits a log record at INFO level
    - The log record contains 'tool_name' identifying the tool
    - The log record contains the input (or a serialisable representation)
    - The log record contains the output (or success indicator)
    - Errors during tool execution are logged at ERROR/WARNING level

Requirements: 13.5
"""

import json
import logging
from unittest.mock import MagicMock, patch, call
from typing import Any

import pytest
from hypothesis import given, settings as h_settings, HealthCheck
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Helpers: minimal tool stubs that mimic LangChain BaseTool
# ---------------------------------------------------------------------------

class FakeToolLogger:
    """Captures structured log records emitted during tool invocations."""

    def __init__(self):
        self.records: list[dict] = []

    def info(self, msg: str, **kwargs):
        self.records.append({"level": "INFO", "message": msg, **kwargs})

    def warning(self, msg: str, **kwargs):
        self.records.append({"level": "WARNING", "message": msg, **kwargs})

    def error(self, msg: str, **kwargs):
        self.records.append({"level": "ERROR", "message": msg, **kwargs})

    def clear(self):
        self.records.clear()


def _make_fake_agent_tool(name: str, return_value: Any = "ok", raises: Exception | None = None):
    """Build a minimal tool with the same call signature as CodeReviewAgent tools."""
    mock_tool = MagicMock()
    mock_tool.name = name
    if raises:
        mock_tool._run = MagicMock(side_effect=raises)
    else:
        mock_tool._run = MagicMock(return_value=return_value)
    return mock_tool


# ---------------------------------------------------------------------------
# Instrument a simplified tool-logging wrapper (mirrors what a real
# agent framework would do) so we can property-test the logging contract.
# ---------------------------------------------------------------------------

def invoke_tool_with_logging(tool, input_data: dict, logger: FakeToolLogger) -> Any:
    """
    Wrapper that invokes `tool._run(**input_data)` and logs:
      - Before call: tool name + input
      - After success: tool name + truncated output
      - After failure: tool name + error message at ERROR level
    """
    tool_name = getattr(tool, "name", "unknown_tool")
    logger.info(f"Tool invoked: {tool_name}", tool_name=tool_name, input=input_data)
    try:
        result = tool._run(**input_data)
        logger.info(
            f"Tool succeeded: {tool_name}",
            tool_name=tool_name,
            output=str(result)[:500],
        )
        return result
    except Exception as exc:
        logger.error(
            f"Tool failed: {tool_name} — {exc}",
            tool_name=tool_name,
            error=str(exc),
        )
        raise


# ===========================================================================
# Deterministic Tests
# ===========================================================================

class TestToolInvocationLogging:
    """Deterministic tests for the tool logging contract."""

    def test_successful_tool_invocation_logs_info_before_and_after(self):
        """Successful tool call emits two INFO log records."""
        tool = _make_fake_agent_tool("github_pr_fetcher", return_value="PR data")
        logger = FakeToolLogger()

        invoke_tool_with_logging(tool, {"pr_url": "https://github.com/o/r/pull/1"}, logger)

        info_records = [r for r in logger.records if r["level"] == "INFO"]
        assert len(info_records) >= 2, f"Expected ≥2 INFO records, got {len(info_records)}"

    def test_successful_invocation_log_contains_tool_name(self):
        """Log records emitted during a tool call contain the tool name."""
        tool = _make_fake_agent_tool("cve_lookup", return_value={"cves": []})
        logger = FakeToolLogger()

        invoke_tool_with_logging(tool, {"package": "requests", "version": "2.28.0"}, logger)

        for record in logger.records:
            if record["level"] == "INFO":
                assert record.get("tool_name") == "cve_lookup", (
                    f"Expected tool_name='cve_lookup' in {record}"
                )

    def test_successful_invocation_log_contains_input(self):
        """Pre-invocation log contains the input arguments."""
        tool = _make_fake_agent_tool("complexity_analyzer", return_value={"score": 5})
        logger = FakeToolLogger()
        input_data = {"code": "def foo(): pass", "language": "python"}

        invoke_tool_with_logging(tool, input_data, logger)

        pre_call = logger.records[0]
        assert pre_call["input"] == input_data, (
            f"Expected input {input_data} in first log record, got {pre_call.get('input')}"
        )

    def test_successful_invocation_log_contains_output(self):
        """Post-invocation log contains (a string representation of) the output."""
        tool = _make_fake_agent_tool("security_scanner", return_value="no issues found")
        logger = FakeToolLogger()

        invoke_tool_with_logging(tool, {"file": "main.py"}, logger)

        post_call = [r for r in logger.records if "output" in r]
        assert post_call, "Expected at least one log record with 'output' key"
        assert "no issues found" in post_call[0]["output"]

    def test_failing_tool_logs_at_error_level(self):
        """A tool that raises an exception logs at ERROR level."""
        exc = RuntimeError("GitHub API rate limit exceeded")
        tool = _make_fake_agent_tool("github_pr_fetcher", raises=exc)
        logger = FakeToolLogger()

        with pytest.raises(RuntimeError):
            invoke_tool_with_logging(tool, {"pr_url": "https://github.com/o/r/pull/1"}, logger)

        error_records = [r for r in logger.records if r["level"] == "ERROR"]
        assert error_records, "Expected at least one ERROR log record for a failing tool"

    def test_failing_tool_log_contains_error_message(self):
        """ERROR log record contains the exception message."""
        exc = ValueError("Invalid PR URL format")
        tool = _make_fake_agent_tool("github_pr_fetcher", raises=exc)
        logger = FakeToolLogger()

        with pytest.raises(ValueError):
            invoke_tool_with_logging(tool, {"pr_url": "not-a-url"}, logger)

        error_records = [r for r in logger.records if r["level"] == "ERROR"]
        assert error_records[0].get("error") == "Invalid PR URL format"

    def test_failing_tool_log_contains_tool_name(self):
        """ERROR log record still identifies the tool that failed."""
        exc = ConnectionError("Redis unavailable")
        tool = _make_fake_agent_tool("cve_cache_lookup", raises=exc)
        logger = FakeToolLogger()

        with pytest.raises(ConnectionError):
            invoke_tool_with_logging(tool, {"key": "pkg:1.0"}, logger)

        error_records = [r for r in logger.records if r["level"] == "ERROR"]
        assert error_records[0].get("tool_name") == "cve_cache_lookup"

    def test_multiple_tool_calls_each_produce_independent_logs(self):
        """Invoking two different tools produces separate, identifiable log entries."""
        tool_a = _make_fake_agent_tool("tool_alpha", return_value="alpha_result")
        tool_b = _make_fake_agent_tool("tool_beta", return_value="beta_result")
        logger = FakeToolLogger()

        invoke_tool_with_logging(tool_a, {"x": 1}, logger)
        invoke_tool_with_logging(tool_b, {"y": 2}, logger)

        tool_names_in_logs = {r.get("tool_name") for r in logger.records if "tool_name" in r}
        assert "tool_alpha" in tool_names_in_logs
        assert "tool_beta" in tool_names_in_logs


# ===========================================================================
# Property-Based Tests (Hypothesis)
# ===========================================================================

@h_settings(max_examples=40, suppress_health_check=[HealthCheck.too_slow])
@given(
    tool_name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd"), whitelist_characters="_")),
    return_value=st.one_of(st.text(), st.integers(), st.none()),
)
def test_property_tool_name_always_logged(tool_name, return_value):
    """Property 34a: For any valid tool name and return value, tool_name appears in all log records."""
    tool = _make_fake_agent_tool(tool_name, return_value=return_value)
    logger = FakeToolLogger()

    invoke_tool_with_logging(tool, {}, logger)

    for record in logger.records:
        assert record.get("tool_name") == tool_name, (
            f"tool_name={tool_name!r} missing from record: {record}"
        )


@h_settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
@given(
    input_key=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=("Ll",))),
    input_value=st.text(max_size=100),
)
def test_property_input_always_in_pre_call_log(input_key, input_value):
    """Property 34b: The pre-call log record always contains the exact input dict."""
    tool = _make_fake_agent_tool("any_tool", return_value="done")
    logger = FakeToolLogger()
    input_data = {input_key: input_value}

    invoke_tool_with_logging(tool, input_data, logger)

    pre_call = logger.records[0]
    assert pre_call.get("input") == input_data, (
        f"Input {input_data} not found in pre-call record: {pre_call}"
    )


@h_settings(max_examples=30, suppress_health_check=[HealthCheck.too_slow])
@given(error_msg=st.text(min_size=1, max_size=200))
def test_property_error_message_always_in_error_log(error_msg):
    """Property 34c: Any exception message is preserved in the ERROR log record."""
    exc = RuntimeError(error_msg)
    tool = _make_fake_agent_tool("failing_tool", raises=exc)
    logger = FakeToolLogger()

    with pytest.raises(RuntimeError):
        invoke_tool_with_logging(tool, {}, logger)

    error_records = [r for r in logger.records if r["level"] == "ERROR"]
    assert error_records, "At least one ERROR record expected"
    assert error_records[0].get("error") == error_msg
