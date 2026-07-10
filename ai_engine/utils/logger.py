"""Structured JSON logger utility with daily file rotation retention configuration."""

import os
import json
import logging
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler
from typing import Any, Dict

# Define log directory and file path
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "devsight.log")


class StructuredJSONFormatter(logging.Formatter):
    """Formatter to output structured JSON logs with timestamp, component, level, message, and traceback."""

    def format(self, record: logging.LogRecord) -> str:
        """Format the log record as a structured JSON string."""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
        }

        # Include traceback/exception fields if present (Req 13.3)
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        elif record.exc_text:
            log_data["exception"] = record.exc_text

        # Include custom request ID or extra parameters if attached (Req 13.1)
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id

        # Merge any other dict fields passed via extra
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)

        return json.dumps(log_data)


def get_logger(name: str) -> logging.Logger:
    """Get or configure a structured logger by name.

    Args:
        name: The component/module name.

    Returns:
        logging.Logger configured with structured JSON formatters and file rotation.
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False  # Avoid duplicate logs in parent handlers

    # Clear existing handlers
    if logger.hasHandlers():
        logger.handlers.clear()

    # 1. Console Stream Handler
    stream_handler = logging.StreamHandler()
    stream_formatter = StructuredJSONFormatter()
    stream_handler.setFormatter(stream_formatter)
    logger.addHandler(stream_handler)

    # 2. Daily Timed Rotating File Handler - 30 days retention (Req 13.8)
    try:
        file_handler = TimedRotatingFileHandler(
            filename=LOG_FILE,
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
        )
        file_handler.setFormatter(stream_formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        # Fallback if file handler initialization fails (e.g., read-only env)
        logger.warning(f"Could not initialize TimedRotatingFileHandler: {e}")

    return logger
