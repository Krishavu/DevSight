"""Property tests for structured logging.

Property 30 validates Requirement 13.1:
  - Error log structure contains required metadata.
Property 32 validates Requirement 13.3:
  - Structured logging is formatted in JSON containing standard keys and traceback/exception when applicable.
"""

import json
import logging
import sys
from hypothesis import given, settings, strategies as st
from ai_engine.utils.logger import StructuredJSONFormatter


class TestStructuredLoggingProperties:
    """Property tests verifying JSON log formatting behavior."""

    @given(
        component=st.from_regex(r"^[a-zA-Z_0-9\.\-]+$", fullmatch=True),
        level_name=st.sampled_from(["INFO", "WARNING", "ERROR", "CRITICAL"]),
        message=st.text(min_size=1, max_size=200),
        has_exception=st.booleans(),
    )
    @settings(max_examples=45, deadline=None)
    def test_property_structured_logging_format(
        self, component, level_name, message, has_exception
    ):
        """Property 30 & 32: Structured logs output valid JSON containing standard fields."""
        formatter = StructuredJSONFormatter()

        # Build exc_info if has_exception is True
        exc_info = None
        if has_exception:
            try:
                raise ValueError("Simulated error message for traceback testing")
            except ValueError:
                exc_info = sys.exc_info()

        # Create standard Python LogRecord
        level_num = getattr(logging, level_name)
        record = logging.LogRecord(
            name=component,
            level=level_num,
            pathname="logger_test.py",
            lineno=42,
            msg=message,
            args=(),
            exc_info=exc_info,
        )

        # Format record using our JSON formatter
        formatted = formatter.format(record)

        # 1. Assert valid JSON (Requirement 13.3)
        log_data = json.loads(formatted)

        # 2. Assert standard fields exist and have correct values (Requirement 13.1, 13.3)
        assert "timestamp" in log_data
        assert log_data["timestamp"].endswith("Z")
        assert "level" in log_data
        assert log_data["level"] == level_name
        assert "component" in log_data
        assert log_data["component"] == component
        assert "message" in log_data
        assert log_data["message"] == message

        # 3. Assert exception trace exists in JSON output when applicable
        if has_exception:
            assert "exception" in log_data
            assert "Simulated error message" in log_data["exception"]
            assert "Traceback" in log_data["exception"]
        else:
            assert "exception" not in log_data
