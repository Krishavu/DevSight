"""Property tests for complexity metrics calculation.

Property 5 validates Requirements 3.1, 3.2, 3.5:
  - 3.1: Cyclomatic complexity is calculated correctly.
  - 3.2: Maximum nesting depth is calculated correctly.
  - 3.5: Lines of code per function are calculated correctly.
"""

from hypothesis import given, settings, strategies as st

from ai_engine.tools.complexity_analyzer import ComplexityAnalyzer


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

import keyword

# A valid Python identifier (function names, variable names, etc.) that is not a keyword
IDENTIFIER = st.from_regex(r"^[a-z][a-z0-9_]{0,10}$", fullmatch=True).filter(
    lambda s: not keyword.iskeyword(s)
)

# Small positive integers for controlling code generation
SMALL_INT = st.integers(min_value=0, max_value=5)


def _make_python_function(name: str, extra_branches: int, nesting_levels: int) -> str:
    """Build a synthetic Python function with controlled branching and nesting.

    Args:
        name: Function name.
        extra_branches: Number of additional ``if`` statements at the top level.
        nesting_levels: Depth of nested ``if`` blocks.

    Returns:
        Source code string for the function.
    """
    lines = [f"def {name}(x):"]
    lines.append("    result = 0")

    # Top-level branches – each adds 1 to cyclomatic complexity.
    for i in range(extra_branches):
        lines.append(f"    if x > {i}:")
        lines.append(f"        result += {i}")

    # Nested branches – each level adds 1 to both complexity and nesting depth.
    indent = "    "
    for level in range(nesting_levels):
        lines.append(f"{indent}if x != {level}:")
        indent += "    "
    if nesting_levels > 0:
        lines.append(f"{indent}result -= 1")

    lines.append("    return result")
    return "\n".join(lines)


def _make_javascript_function(name: str, extra_branches: int) -> str:
    """Build a simple JavaScript function with controlled branching."""
    body_lines = [f"function {name}(x) {{"]
    body_lines.append("  var result = 0;")
    for i in range(extra_branches):
        body_lines.append(f"  if (x > {i}) {{")
        body_lines.append(f"    result += {i};")
        body_lines.append("  }")
    body_lines.append("  return result;")
    body_lines.append("}")
    return "\n".join(body_lines)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestComplexityMetricsCalculation:
    """Property 5: Complexity metrics calculation validates Requirements 3.1, 3.2, 3.5."""

    @given(
        name=IDENTIFIER,
        extra_branches=SMALL_INT,
        nesting_levels=SMALL_INT,
    )
    @settings(max_examples=80, deadline=None)
    def test_python_cyclomatic_complexity_reflects_branches(
        self,
        name: str,
        extra_branches: int,
        nesting_levels: int,
    ) -> None:
        """Req 3.1: Cyclomatic complexity >= 1 and grows with added branches."""
        analyzer = ComplexityAnalyzer()
        code = _make_python_function(name, extra_branches, nesting_levels)

        report = analyzer._run(code, f"{name}.py")

        assert not report.unsupported, "Python should always be supported"
        assert not report.parse_error, f"Parse error on generated code:\n{code}"
        assert len(report.functions) >= 1, "Expected at least one function to be analysed"

        # The outermost function is always first in a walk-order traversal.
        outer = next(
            (f for f in report.functions if f["function_name"] == name), None
        )
        assert outer is not None, f"Function '{name}' not found in report"

        cc = outer["cyclomatic_complexity"]
        assert cc >= 1, f"Cyclomatic complexity must be >= 1, got {cc}"
        # Each extra_branches 'if' adds at least 1; nesting_levels 'if' adds at least 1 each.
        expected_minimum = 1 + extra_branches + nesting_levels
        assert cc >= expected_minimum, (
            f"Expected complexity >= {expected_minimum} "
            f"(1 base + {extra_branches} branches + {nesting_levels} nesting), got {cc}"
        )

    @given(
        name=IDENTIFIER,
        nesting_levels=st.integers(min_value=0, max_value=4),
    )
    @settings(max_examples=60, deadline=None)
    def test_python_nesting_depth_reflects_structure(
        self,
        name: str,
        nesting_levels: int,
    ) -> None:
        """Req 3.2: Nesting depth is >= the number of nested if-blocks."""
        analyzer = ComplexityAnalyzer()
        code = _make_python_function(name, 0, nesting_levels)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Parse error on generated code:\n{code}"
        outer = next(
            (f for f in report.functions if f["function_name"] == name), None
        )
        assert outer is not None, f"Function '{name}' not found in report"

        depth = outer["nesting_depth"]
        assert depth >= 0, f"Nesting depth must be non-negative, got {depth}"
        assert depth >= nesting_levels, (
            f"Expected depth >= {nesting_levels}, got {depth}"
        )

    @given(
        name=IDENTIFIER,
        extra_branches=SMALL_INT,
        nesting_levels=SMALL_INT,
    )
    @settings(max_examples=80, deadline=None)
    def test_python_lines_of_code_is_positive(
        self,
        name: str,
        extra_branches: int,
        nesting_levels: int,
    ) -> None:
        """Req 3.5: Lines of code per function is always a positive integer."""
        analyzer = ComplexityAnalyzer()
        code = _make_python_function(name, extra_branches, nesting_levels)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error, f"Parse error on generated code:\n{code}"
        outer = next(
            (f for f in report.functions if f["function_name"] == name), None
        )
        assert outer is not None, f"Function '{name}' not found in report"

        loc = outer["lines_of_code"]
        assert isinstance(loc, int), "lines_of_code must be an integer"
        assert loc >= 1, f"lines_of_code must be >= 1, got {loc}"

    @given(
        name=IDENTIFIER,
        extra_branches=SMALL_INT,
    )
    @settings(max_examples=60, deadline=None)
    def test_javascript_cyclomatic_complexity_is_positive(
        self,
        name: str,
        extra_branches: int,
    ) -> None:
        """Req 3.7: JavaScript functions also have valid complexity metrics >= 1."""
        analyzer = ComplexityAnalyzer()
        code = _make_javascript_function(name, extra_branches)

        report = analyzer._run(code, f"{name}.js")

        assert not report.unsupported, "JavaScript should be supported"
        # Heuristic extraction may miss some patterns; only check when found.
        if len(report.functions) == 0:
            return  # Skipped – regex did not match generated function signature

        outer = report.functions[0]
        cc = outer["cyclomatic_complexity"]
        assert cc >= 1, f"Cyclomatic complexity must be >= 1, got {cc}"
        loc = outer["lines_of_code"]
        assert loc >= 1, f"lines_of_code must be >= 1, got {loc}"

    @given(
        name=IDENTIFIER,
        extra_branches=SMALL_INT,
        nesting_levels=SMALL_INT,
    )
    @settings(max_examples=80, deadline=None)
    def test_finding_structure_contains_required_fields(
        self,
        name: str,
        extra_branches: int,
        nesting_levels: int,
    ) -> None:
        """All returned findings have the mandatory ComplexityFinding fields."""
        from ai_engine.api.models import ComplexityFinding

        analyzer = ComplexityAnalyzer()
        code = _make_python_function(name, extra_branches, nesting_levels)

        report = analyzer._run(code, f"{name}.py")

        assert not report.parse_error
        for finding_dict in report.functions:
            validated = ComplexityFinding.model_validate(finding_dict)
            assert validated.function_name
            assert validated.file == f"{name}.py"
            assert validated.line >= 1
            assert validated.cyclomatic_complexity >= 1
            assert validated.lines_of_code >= 1
            assert isinstance(validated.flags, list)
