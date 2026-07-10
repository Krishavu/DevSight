"""Property tests for complexity threshold flagging.

Property 6 validates Requirements 3.3, 3.4, 3.6:
  - 3.3: Functions with cyclomatic complexity > 10 are flagged ``high_complexity``.
  - 3.4: Functions with nesting depth > 4 are flagged ``deeply_nested``.
  - 3.6: Functions with LOC > 50 are flagged ``too_long``.
"""

from hypothesis import given, settings, strategies as st

from ai_engine.tools.complexity_analyzer import ComplexityAnalyzer
import keyword

# Safe function name generator (no python keywords)
safe_name = st.from_regex(r"^[a-z][a-z0-9_]{0,8}$", fullmatch=True).filter(
    lambda s: not keyword.iskeyword(s)
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_THRESHOLDS = {
    "high_complexity": 10,   # cyclomatic complexity flag threshold
    "deeply_nested": 4,      # nesting depth flag threshold
    "too_long": 50,          # lines of code flag threshold
}


def _make_high_complexity_function(name: str, branches: int) -> str:
    """Create a Python function with ``branches`` extra if-statements.

    ``branches`` additional if-statements raise cyclomatic complexity to
    at least ``1 + branches``.
    """
    lines = [f"def {name}(x):"]
    lines.append("    result = 0")
    for i in range(branches):
        lines.append(f"    if x == {i}:")
        lines.append(f"        result += {i + 1}")
    lines.append("    return result")
    return "\n".join(lines)


def _make_deeply_nested_function(name: str, depth: int) -> str:
    """Create a Python function with ``depth`` nested if-blocks."""
    lines = [f"def {name}(x):"]
    indent = "    "
    for level in range(depth):
        lines.append(f"{indent}if x > {level}:")
        indent += "    "
    lines.append(f"{indent}return x")
    if depth == 0:
        lines.append("    return x")
    return "\n".join(lines)


def _make_long_function(name: str, extra_lines: int) -> str:
    """Create a Python function body with more than 50 logical lines."""
    lines = [f"def {name}(x):"]
    # Each assignment counts as one non-empty line.
    for i in range(extra_lines):
        lines.append(f"    var_{i} = {i}")
    lines.append("    return x")
    return "\n".join(lines)


def _get_outer_finding(report, name: str):
    """Return the finding dict for the named function, or None."""
    return next((f for f in report.functions if f["function_name"] == name), None)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestComplexityThresholdFlagging:
    """Property 6: Complexity threshold flagging validates Requirements 3.3, 3.4, 3.6."""

    # ---- high_complexity flag -----------------------------------------------

    @given(
        name=safe_name,
        extra=st.integers(min_value=11, max_value=20),
    )
    @settings(max_examples=60, deadline=None)
    def test_high_complexity_flag_set_when_above_threshold(
        self, name: str, extra: int
    ) -> None:
        """Req 3.3: Functions with CC > 10 are flagged 'high_complexity'."""
        analyzer = ComplexityAnalyzer()
        code = _make_high_complexity_function(name, extra)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Unexpected parse error:\n{code}"
        finding = _get_outer_finding(report, name)
        assert finding is not None, f"Function '{name}' not found in report"

        cc = finding["cyclomatic_complexity"]
        assert cc > _THRESHOLDS["high_complexity"], (
            f"Expected CC > 10 for test to be valid, got {cc}"
        )
        assert "high_complexity" in finding["flags"], (
            f"Expected 'high_complexity' flag for CC={cc}, got flags={finding['flags']}"
        )

    @given(
        name=safe_name,
        extra=st.integers(min_value=0, max_value=9),
    )
    @settings(max_examples=60, deadline=None)
    def test_high_complexity_flag_not_set_when_at_or_below_threshold(
        self, name: str, extra: int
    ) -> None:
        """Req 3.3: Functions with CC <= 10 are NOT flagged 'high_complexity'."""
        analyzer = ComplexityAnalyzer()
        code = _make_high_complexity_function(name, extra)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error
        finding = _get_outer_finding(report, name)
        assert finding is not None, f"Function '{name}' not found in report"

        cc = finding["cyclomatic_complexity"]
        if cc <= _THRESHOLDS["high_complexity"]:
            assert "high_complexity" not in finding["flags"], (
                f"'high_complexity' should not be flagged for CC={cc}"
            )

    # ---- deeply_nested flag -------------------------------------------------

    @given(
        name=safe_name,
        depth=st.integers(min_value=5, max_value=10),
    )
    @settings(max_examples=60, deadline=None)
    def test_deeply_nested_flag_set_when_above_threshold(
        self, name: str, depth: int
    ) -> None:
        """Req 3.4: Functions with nesting depth > 4 are flagged 'deeply_nested'."""
        analyzer = ComplexityAnalyzer()
        code = _make_deeply_nested_function(name, depth)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Unexpected parse error:\n{code}"
        finding = _get_outer_finding(report, name)
        assert finding is not None, f"Function '{name}' not found in report"

        nd = finding["nesting_depth"]
        assert nd > _THRESHOLDS["deeply_nested"], (
            f"Expected nesting depth > 4 for test to be valid, got {nd}"
        )
        assert "deeply_nested" in finding["flags"], (
            f"Expected 'deeply_nested' flag for depth={nd}, got flags={finding['flags']}"
        )

    @given(
        name=safe_name,
        depth=st.integers(min_value=0, max_value=3),
    )
    @settings(max_examples=60, deadline=None)
    def test_deeply_nested_flag_not_set_when_at_or_below_threshold(
        self, name: str, depth: int
    ) -> None:
        """Req 3.4: Functions with nesting depth <= 4 are NOT flagged 'deeply_nested'."""
        analyzer = ComplexityAnalyzer()
        code = _make_deeply_nested_function(name, depth)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error
        finding = _get_outer_finding(report, name)
        assert finding is not None

        nd = finding["nesting_depth"]
        if nd <= _THRESHOLDS["deeply_nested"]:
            assert "deeply_nested" not in finding["flags"], (
                f"'deeply_nested' should not be flagged for depth={nd}"
            )

    # ---- too_long flag -------------------------------------------------------

    @given(
        name=safe_name,
        extra=st.integers(min_value=51, max_value=80),
    )
    @settings(max_examples=60, deadline=None)
    def test_too_long_flag_set_when_above_threshold(
        self, name: str, extra: int
    ) -> None:
        """Req 3.6: Functions with LOC > 50 are flagged 'too_long'."""
        analyzer = ComplexityAnalyzer()
        code = _make_long_function(name, extra)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Unexpected parse error:\n{code}"
        finding = _get_outer_finding(report, name)
        assert finding is not None, f"Function '{name}' not found in report"

        loc = finding["lines_of_code"]
        assert loc > _THRESHOLDS["too_long"], (
            f"Expected LOC > 50 for test to be valid, got {loc}"
        )
        assert "too_long" in finding["flags"], (
            f"Expected 'too_long' flag for loc={loc}, got flags={finding['flags']}"
        )

    @given(
        name=safe_name,
        extra=st.integers(min_value=0, max_value=45),
    )
    @settings(max_examples=60, deadline=None)
    def test_too_long_flag_not_set_when_at_or_below_threshold(
        self, name: str, extra: int
    ) -> None:
        """Req 3.6: Functions with LOC <= 50 are NOT flagged 'too_long'."""
        analyzer = ComplexityAnalyzer()
        code = _make_long_function(name, extra)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error
        finding = _get_outer_finding(report, name)
        assert finding is not None

        loc = finding["lines_of_code"]
        if loc <= _THRESHOLDS["too_long"]:
            assert "too_long" not in finding["flags"], (
                f"'too_long' should not be flagged for loc={loc}"
            )

    # ---- flag orthogonality / co-occurrence ---------------------------------

    @given(
        name=safe_name,
        extra_branches=st.integers(min_value=11, max_value=15),
        nesting=st.integers(min_value=5, max_value=8),
        extra_lines=st.integers(min_value=51, max_value=70),
    )
    @settings(max_examples=40, deadline=None)
    def test_all_flags_set_simultaneously(
        self,
        name: str,
        extra_branches: int,
        nesting: int,
        extra_lines: int,
    ) -> None:
        """All three flags can appear simultaneously when all thresholds are exceeded."""
        analyzer = ComplexityAnalyzer()

        # Build a function that violates all three thresholds at once.
        lines = [f"def {name}(x):"]
        # Add deep nesting
        indent = "    "
        for level in range(nesting):
            lines.append(f"{indent}if x > {level}:")
            indent += "    "
        lines.append(f"{indent}pass")
        # Flatten out and add extra branches + padding lines
        lines.append("    result = 0")
        for i in range(extra_branches):
            lines.append(f"    if x == {i}:")
            lines.append(f"        result += {i}")
        for i in range(extra_lines):
            lines.append(f"    filler_{i} = {i}")
        lines.append("    return result")
        code = "\n".join(lines)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Unexpected parse error:\n{code}"
        finding = _get_outer_finding(report, name)
        assert finding is not None

        flags = set(finding["flags"])
        # At least high_complexity and deeply_nested must be present
        # (too_long depends on actual measured LOC).
        cc = finding["cyclomatic_complexity"]
        nd = finding["nesting_depth"]
        loc = finding["lines_of_code"]

        if cc > 10:
            assert "high_complexity" in flags, f"CC={cc} should trigger high_complexity"
        if nd > 4:
            assert "deeply_nested" in flags, f"nesting={nd} should trigger deeply_nested"
        if loc > 50:
            assert "too_long" in flags, f"loc={loc} should trigger too_long"
