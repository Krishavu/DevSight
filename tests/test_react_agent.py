"""Unit tests for LangChain ReAct Agent and CodeReviewAgent."""

import json
import logging
from unittest.mock import MagicMock, patch
import pytest
from groq import RateLimitError
from langchain.agents import AgentExecutor
from ai_engine.agent.react_agent import CodeReviewAgent, _wrap_tool_for_logging


def test_wrap_tool_logs_invocation(caplog):
    """Wrapper should log tool start, parameters, execution time and status in JSON."""
    mock_tool = MagicMock()
    mock_tool.name = "test_tool"
    mock_tool._run.return_value = "tool result"

    wrapped = _wrap_tool_for_logging(mock_tool)

    with caplog.at_level(logging.INFO):
        res = wrapped._run("param1", key="value")

    assert res == "tool result"
    
    # Assert logs contain structured JSON
    log_messages = [json.loads(record.message) for record in caplog.records if "test_tool" in record.message]
    assert len(log_messages) == 2
    
    # First log: tool invocation start
    assert log_messages[0]["event"] == "tool_invocation_start"
    assert log_messages[0]["tool_name"] == "test_tool"
    assert log_messages[0]["parameters"]["args"] == ["param1"]
    assert log_messages[0]["parameters"]["kwargs"] == {"key": "value"}

    # Second log: tool invocation end
    assert log_messages[1]["event"] == "tool_invocation_end"
    assert log_messages[1]["tool_name"] == "test_tool"
    assert log_messages[1]["status"] == "success"
    assert "execution_time_seconds" in log_messages[1]


def test_agent_retry_logic_rate_limit():
    """Agent execution should retry on RateLimitError with exponential backoff."""
    mock_executor = MagicMock(spec=AgentExecutor)
    
    # Side effect: raise RateLimitError 2 times, then succeed
    mock_error = RateLimitError(
        message="Rate limit exceeded",
        response=MagicMock(),
        body={}
    )
    mock_executor.invoke.side_effect = [mock_error, mock_error, {"output": "success result"}]

    agent = CodeReviewAgent(groq_api_key="test_key")

    with patch("time.sleep") as mock_sleep:
        res = agent._execute_with_retry(mock_executor, {"input": "test-url"})
        
        # Verify it retried twice
        assert res == {"output": "success result"}
        assert mock_sleep.call_count == 2
        # Backoff timing checks: 2^0 = 1, 2^1 = 2
        mock_sleep.assert_any_call(1)
        mock_sleep.assert_any_call(2)


def test_agent_retry_logic_exhaustion():
    """Agent execution should raise error after exhausting all retries."""
    mock_executor = MagicMock(spec=AgentExecutor)
    mock_error = RateLimitError(
        message="Rate limit exceeded",
        response=MagicMock(),
        body={}
    )
    mock_executor.invoke.side_effect = mock_error

    agent = CodeReviewAgent(groq_api_key="test_key")

    with patch("time.sleep") as mock_sleep:
        with pytest.raises(RateLimitError):
            agent._execute_with_retry(mock_executor, {"input": "test-url"})
        
        assert mock_sleep.call_count == 3  # 1st, 2nd, 3rd retry sleeps
