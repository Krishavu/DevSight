"""Complexity analysis tool for supported source languages."""

import ast
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ai_engine.api.models import ComplexityFinding
from ai_engine.tools.github_tool import BaseTool, _private_attr

logger = logging.getLogger(__name__)


class ComplexityReport(BaseModel):
    """Structured complexity analysis result."""

    functions: List[Dict[str, Any]] = Field(default_factory=list)
    unsupported: bool = False
    parse_error: bool = False
    message: Optional[str] = None


@dataclass
class FunctionBlock:
    """Simple representation of a language function block."""

    name: str
    line: int
    body: str


class ComplexityAnalyzer(BaseTool):
    """Calculate complexity metrics across supported languages."""

    name: str = "complexity_analyzer"
    description: str = (
        "Calculate cyclomatic complexity, nesting depth, and lines of code "
        "using AST parsing and language-aware heuristics."
    )

    _language_map: Dict[str, str] = _private_attr(
        default={
            ".py": "python",
            ".js": "javascript",
            ".jsx": "javascript",
            ".ts": "typescript",
            ".tsx": "typescript",
            ".java": "java",
            ".go": "go",
            ".rb": "ruby",
        }
    )
    _supported_languages: set[str] = _private_attr(
        default={"python", "javascript", "typescript", "java", "go", "ruby"}
    )

    def _run(self, code: str, filename: str = "unknown.py") -> List[Dict[str, Any]]:
        """Run complexity analysis for the detected language."""
        language = self._detect_language(filename)
        if language not in self._supported_languages:
            logger.warning("Language for %s is not supported for complexity analysis", filename)
            return ComplexityReport(
                functions=[],
                unsupported=True,
                message=f"Language {language} not supported",
            )

        try:
            if language == "python":
                return self._analyze_python(code, filename)
            return self._analyze_brace_or_indent_language(code, filename, language)
        except SyntaxError as exc:
            logger.warning("Syntax error in %s: %s", filename, exc)
            return ComplexityReport(functions=[], parse_error=True, message=str(exc))

    async def _arun(self, code: str, filename: str) -> ComplexityReport:
        """Async wrapper required by BaseTool."""
        return self._run(code, filename)

    def _detect_language(self, filename: str) -> str:
        """Infer language from extension."""
        lower_name = filename.lower()
        for extension, language in self._language_map.items():
            if lower_name.endswith(extension):
                return language
        return "generic"

    def _analyze_python(self, code: str, filename: str) -> ComplexityReport:
        """Analyze Python functions with the AST module."""
        tree = ast.parse(code)
        functions: List[Dict[str, Any]] = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                complexity = self._calculate_cyclomatic_complexity(node)
                nesting_depth = self._calculate_max_nesting(node)
                lines_of_code = self._calculate_python_loc(node)
                flags = self._generate_flags(complexity, nesting_depth, lines_of_code)
                functions.append(
                    self._build_finding(
                        function_name=node.name,
                        filename=filename,
                        line=node.lineno,
                        complexity=complexity,
                        nesting_depth=nesting_depth,
                        lines_of_code=lines_of_code,
                        flags=flags,
                    )
                )

        return ComplexityReport(functions=functions)

    def _analyze_brace_or_indent_language(
        self,
        code: str,
        filename: str,
        language: str,
    ) -> ComplexityReport:
        """Analyze non-Python languages with lightweight parsing heuristics."""
        functions: List[Dict[str, Any]] = []
        for block in self._extract_functions(code, language):
            complexity = self._calculate_text_complexity(block.body)
            nesting_depth = self._calculate_text_nesting(block.body, language)
            lines_of_code = self._calculate_text_loc(block.body)
            flags = self._generate_flags(complexity, nesting_depth, lines_of_code)
            functions.append(
                self._build_finding(
                    function_name=block.name,
                    filename=filename,
                    line=block.line,
                    complexity=complexity,
                    nesting_depth=nesting_depth,
                    lines_of_code=lines_of_code,
                    flags=flags,
                )
            )

        return ComplexityReport(functions=functions)

    def _calculate_cyclomatic_complexity(self, node: ast.AST) -> int:
        """Count decision points in a Python AST."""
        complexity = 1
        decision_nodes = (
            ast.If,
            ast.While,
            ast.For,
            ast.AsyncFor,
            ast.ExceptHandler,
            ast.IfExp,
        )
        for child in ast.walk(node):
            if isinstance(child, decision_nodes):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
            elif isinstance(child, ast.comprehension):
                complexity += len(child.ifs)
        return complexity

    def _calculate_max_nesting(self, node: ast.AST) -> int:
        """Measure maximum nested control-flow depth for a Python function."""
        control_nodes = (
            ast.If,
            ast.For,
            ast.AsyncFor,
            ast.While,
            ast.Try,
            ast.With,
            ast.AsyncWith,
            ast.Match,
        )

        def visit(current: ast.AST, depth: int) -> int:
            max_depth = depth
            for child in ast.iter_child_nodes(current):
                child_depth = depth + 1 if isinstance(child, control_nodes) else depth
                max_depth = max(max_depth, visit(child, child_depth))
            return max_depth

        return visit(node, 0)

    def _calculate_python_loc(self, node: ast.AST) -> int:
        """Calculate Python function LOC from AST line metadata."""
        start_line = getattr(node, "lineno", 1)
        end_line = getattr(node, "end_lineno", start_line)
        return max(1, end_line - start_line + 1)

    def _calculate_text_complexity(self, body: str) -> int:
        """Estimate cyclomatic complexity from common branching tokens."""
        complexity = 1
        patterns = [
            r"\bif\b",
            r"\belse\s+if\b",
            r"\belif\b",
            r"\bfor\b",
            r"\bwhile\b",
            r"\bcase\b",
            r"\bcatch\b",
            r"\brescue\b",
            r"\bwhen\b",
            r"\band\b",
            r"\bor\b",
            r"&&",
            r"\|\|",
        ]
        for pattern in patterns:
            complexity += len(re.findall(pattern, body))
        return complexity

    def _calculate_text_nesting(self, body: str, language: str) -> int:
        """Estimate maximum nesting depth from braces or indentation."""
        if language == "ruby":
            depth = 0
            max_depth = 0
            openers = re.compile(r"\b(if|unless|case|while|for|begin|do)\b")
            closers = re.compile(r"^\s*end\b")
            for line in body.splitlines():
                stripped = line.strip()
                if closers.search(stripped):
                    depth = max(0, depth - 1)
                if openers.search(stripped):
                    depth += 1
                    max_depth = max(max_depth, depth)
            return max_depth

        depth = 0
        max_depth = 0
        for char in body:
            if char == "{":
                depth += 1
                max_depth = max(max_depth, depth)
            elif char == "}":
                depth = max(0, depth - 1)
        return max_depth

    def _calculate_text_loc(self, body: str) -> int:
        """Count non-empty lines in a function body."""
        non_empty = [line for line in body.splitlines() if line.strip()]
        return max(1, len(non_empty))

    def _generate_flags(
        self,
        cyclomatic_complexity: int,
        nesting_depth: int,
        lines_of_code: int,
    ) -> List[str]:
        """Flag complexity threshold breaches."""
        flags: List[str] = []
        if cyclomatic_complexity > 10:
            flags.append("high_complexity")
        if nesting_depth > 4:
            flags.append("deeply_nested")
        if lines_of_code > 50:
            flags.append("too_long")
        return flags

    def _build_finding(
        self,
        function_name: str,
        filename: str,
        line: int,
        complexity: int,
        nesting_depth: int,
        lines_of_code: int,
        flags: List[str],
    ) -> Dict[str, Any]:
        """Create a normalized ComplexityFinding-compatible dictionary."""
        model = ComplexityFinding(
            finding_id=f"{function_name}-{line}",
            function_name=function_name,
            file=filename,
            line=line,
            cyclomatic_complexity=complexity,
            nesting_depth=nesting_depth,
            lines_of_code=lines_of_code,
            flags=flags,
        )
        return model.model_dump()

    def _extract_functions(self, code: str, language: str) -> List[FunctionBlock]:
        """Extract function blocks from non-Python languages."""
        if language in {"javascript", "typescript"}:
            patterns = [
                re.compile(
                    r"^\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*\{",
                    re.MULTILINE,
                ),
                re.compile(
                    r"^\s*(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\([^)]*\)\s*=>\s*\{",
                    re.MULTILINE,
                ),
            ]
            return self._extract_brace_blocks(code, patterns)
        if language == "java":
            patterns = [
                re.compile(
                    r"^\s*(?:public|private|protected)?\s*(?:static\s+)?[\w<>\[\]]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*\{",
                    re.MULTILINE,
                )
            ]
            return self._extract_brace_blocks(code, patterns)
        if language == "go":
            patterns = [
                re.compile(
                    r"^\s*func\s+(?:\([^)]+\)\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*(?:\([^)]+\)|[\w\*\[\]]+)?\s*\{",
                    re.MULTILINE,
                )
            ]
            return self._extract_brace_blocks(code, patterns)
        if language == "ruby":
            return self._extract_ruby_blocks(code)
        return []

    def _extract_brace_blocks(
        self,
        code: str,
        patterns: List[re.Pattern[str]],
    ) -> List[FunctionBlock]:
        """Extract brace-delimited function bodies."""
        functions: List[FunctionBlock] = []
        for pattern in patterns:
            for match in pattern.finditer(code):
                name = match.group(1)
                start_index = match.end() - 1
                end_index = self._find_matching_brace(code, start_index)
                if end_index is None:
                    continue
                line_number = code.count("\n", 0, match.start()) + 1
                body = code[match.start() : end_index + 1]
                functions.append(FunctionBlock(name=name, line=line_number, body=body))
        return self._dedupe_functions(functions)

    def _extract_ruby_blocks(self, code: str) -> List[FunctionBlock]:
        """Extract Ruby method bodies using def/end pairs."""
        functions: List[FunctionBlock] = []
        lines = code.splitlines()
        index = 0
        while index < len(lines):
            line = lines[index]
            match = re.match(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_!?=]*)", line)
            if not match:
                index += 1
                continue
            name = match.group(1)
            depth = 1
            body_lines = [line]
            index += 1
            while index < len(lines) and depth > 0:
                current_line = lines[index]
                body_lines.append(current_line)
                if re.match(r"^\s*def\b", current_line):
                    depth += 1
                elif re.match(r"^\s*end\b", current_line):
                    depth -= 1
                index += 1
            line_number = code.splitlines().index(line) + 1
            functions.append(
                FunctionBlock(name=name, line=line_number, body="\n".join(body_lines))
            )
        return functions

    def _find_matching_brace(self, code: str, open_brace_index: int) -> Optional[int]:
        """Find the closing brace for a function block."""
        depth = 0
        for index in range(open_brace_index, len(code)):
            char = code[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return index
        return None

    def _dedupe_functions(self, functions: List[FunctionBlock]) -> List[FunctionBlock]:
        """Remove duplicate extracted blocks by name and line."""
        unique: List[FunctionBlock] = []
        seen = set()
        for function in functions:
            key = (function.name, function.line)
            if key not in seen:
                seen.add(key)
                unique.append(function)
        return unique

