"""Unit tests for the complexity analyzer tool."""

import logging

from ai_engine.tools.complexity_analyzer import ComplexityAnalyzer


def test_analyze_javascript_function_returns_metrics():
    """JavaScript functions receive complexity metrics and flags."""
    analyzer = ComplexityAnalyzer()
    code = """
function process(items) {
  if (items.length > 0) {
    for (const item of items) {
      if (item.active) {
        return item;
      }
    }
  }
  return null;
}
"""

    report = analyzer._run(code, "processor.js")

    assert report.unsupported is False
    assert len(report.functions) == 1
    finding = report.functions[0]
    assert finding["function_name"] == "process"
    assert finding["cyclomatic_complexity"] >= 4
    assert finding["nesting_depth"] >= 3
    assert finding["lines_of_code"] >= 1


def test_unsupported_language_warning(caplog):
    """Unsupported language logs a warning and returns unsupported=True."""
    analyzer = ComplexityAnalyzer()

    with caplog.at_level(logging.WARNING):
        report = analyzer._run("IDENTIFICATION DIVISION.", "legacy.cobol")

    assert report.unsupported is True
    assert report.functions == []
    assert "not supported" in report.message.lower()
    assert "not supported" in caplog.text.lower()

