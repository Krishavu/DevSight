"""Security scanner tool for OWASP-style pattern detection."""

import logging
import re
from typing import Any, Dict, List, Optional

from ai_engine.api.models import SecurityFinding
from ai_engine.tools.github_tool import BaseTool, _private_attr

logger = logging.getLogger(__name__)


class SecurityScanner(BaseTool):
    """Detect security issues using targeted pattern matching."""

    name: str = "security_scanner"
    description: str = (
        "Detect OWASP Top 10 vulnerabilities using pattern matching and "
        "lightweight language heuristics."
    )

    _language_map: Dict[str, str] = _private_attr(
        default={
            ".py": "python",
            ".js": "javascript",
            ".jsx": "javascript",
            ".ts": "typescript",
            ".tsx": "typescript",
            ".java": "java",
            ".xml": "xml",
            ".json": "json",
            ".yml": "yaml",
            ".yaml": "yaml",
            ".properties": "properties",
        }
    )

    def _run(self, code: str, filename: str = "unknown.py") -> List[Dict[str, Any]]:
        """Run all security checks against a source file."""
        language = self._detect_language(filename)
        findings: List[Dict[str, Any]] = []

        findings.extend(self._check_sql_injection(code, language, filename))
        findings.extend(self._check_xss(code, language, filename))
        findings.extend(self._check_auth_issues(code, language, filename))
        findings.extend(self._check_sensitive_data(code, filename))
        findings.extend(self._check_xxe(code, language, filename))
        findings.extend(self._check_access_control(code, language, filename))
        findings.extend(self._check_security_misconfiguration(code, language, filename))
        findings.extend(self._check_deserialization(code, language, filename))
        findings.extend(self._check_vulnerable_dependencies(code, language, filename))
        findings.extend(self._check_insufficient_logging(code, language, filename))

        return findings

    async def _arun(self, code: str, filename: str) -> List[Dict[str, Any]]:
        """Async wrapper required by BaseTool."""
        return self._run(code, filename)

    def _detect_language(self, filename: str) -> str:
        """Infer source language from file extension."""
        lower_name = filename.lower()
        for extension, language in self._language_map.items():
            if lower_name.endswith(extension):
                return language
        return "generic"

    def _check_sql_injection(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect obvious string-interpolated SQL execution."""
        patterns = {
            "python": [
                r"(execute|executemany)\s*\(\s*f[\"'].*\{.+\}.*[\"']",
                r"(execute|executemany)\s*\(\s*[\"'].*SELECT.*[\"']\s*\+",
                r"f[\"'].*(SELECT|UPDATE|INSERT|DELETE).*\{.+\}.*[\"']",
            ],
            "javascript": [
                r"(query|raw)\s*\(\s*`.*\$\{.+\}.*`",
                r"(query|raw)\s*\(\s*[\"'].*SELECT.*[\"']\s*\+",
            ],
            "typescript": [
                r"(query|raw)\s*\(\s*`.*\$\{.+\}.*`",
                r"(query|raw)\s*\(\s*[\"'].*SELECT.*[\"']\s*\+",
            ],
            "java": [
                r"execute(Query|Update)?\s*\(\s*[\"'].*SELECT.*[\"']\s*\+",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "SQL Injection",
            "Potential SQL query built from untrusted string interpolation.",
            "Use parameterized queries or prepared statements.",
            patterns.get(language, []),
            severity="High",
            title="Potential SQL injection",
        )

    def _check_xss(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect common reflected or DOM-based XSS patterns."""
        patterns = {
            "javascript": [
                r"\.innerHTML\s*=",
                r"dangerouslySetInnerHTML",
                r"document\.write\s*\(",
            ],
            "typescript": [
                r"\.innerHTML\s*=",
                r"dangerouslySetInnerHTML",
                r"document\.write\s*\(",
            ],
            "python": [
                r"render_template_string\s*\(",
            ],
            "java": [
                r"response\.getWriter\(\)\.print\s*\(",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Cross-Site Scripting",
            "Potential unescaped HTML or script injection sink detected.",
            "Sanitize or escape untrusted content before rendering it into HTML.",
            patterns.get(language, []),
            severity="High",
            title="Potential XSS sink",
        )

    def _check_auth_issues(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect insecure authentication and authorization setup."""
        patterns = {
            "python": [
                r"SECRET_KEY\s*=\s*[\"'].+[\"']",
                r"jwt\.encode\(.+[\"'](secret|changeme)[\"']",
                r"@app\.route\(.+\)\n\s*def\s+\w+\(",

            ],
            "javascript": [
                r"jwt\.sign\(.+[\"'](secret|changeme)[\"']",
                r"password\s*=\s*[\"'](admin|password|123456)[\"']",
                r"app\.(get|post|put|delete)\(.+\)\s*(?!.*auth)",
            ],
            "typescript": [
                r"jwt\.sign\(.+[\"'](secret|changeme)[\"']",
                r"password\s*=\s*[\"'](admin|password|123456)[\"']",
                r"app\.(get|post|put|delete)\(.+\)\s*(?!.*auth)",
            ],
            "java": [
                r"setPassword\s*\(\s*[\"'](admin|password|123456)[\"']\s*\)",
                r"signWith\s*\(.+[\"'](secret|changeme)[\"']",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Insecure Authentication",
            "Weak authentication secret or hardcoded credential detected.",
            "Move credentials to environment-backed secret storage and enforce authentication middleware.",
            patterns.get(language, []),
            severity="Critical",
            title="Insecure authentication configuration",
        )

    def _check_sensitive_data(
        self,
        code: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect hardcoded secrets and exposed sensitive data."""
        patterns = [
            r"AKIA[0-9A-Z]{16}",
            r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*[\"'][^\"'\n]{6,}[\"']",
            r"-----BEGIN (RSA|DSA|EC|OPENSSH) PRIVATE KEY-----",
        ]
        return self._scan_patterns(
            code,
            filename,
            "Sensitive Data Exposure",
            "Hardcoded secret or sensitive credential detected in source.",
            "Remove the secret from source control and load it from secure runtime configuration.",
            patterns,
            severity="Critical",
            title="Hardcoded sensitive credential",
        )

    def _check_xxe(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect XML parsing flows vulnerable to external entity expansion."""
        patterns = {
            "python": [
                r"xml\.etree\.ElementTree\.parse\s*\(",
                r"lxml\.etree\.parse\s*\(",
            ],
            "java": [
                r"DocumentBuilderFactory\.newInstance\s*\(",
                r"SAXParserFactory\.newInstance\s*\(",
            ],
            "xml": [
                r"<!DOCTYPE\s+\w+\s+\[",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "XML External Entity",
            "Potential XXE-capable XML parsing detected.",
            "Disable external entity resolution and use hardened XML parser settings.",
            patterns.get(language, []),
            severity="High",
            title="Potential XXE parser usage",
        )

    def _check_access_control(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect routes or handlers missing authorization checks."""
        patterns = {
            "python": [
                r"@app\.route\(.+\)\n(?!.*(login_required|requires_auth|authorize))",
                r"def\s+delete_\w+\(",
            ],
            "javascript": [
                r"app\.(delete|put)\(.+\)\s*(?!.*(auth|authorize|permit))",
                r"router\.(delete|put)\(.+\)\s*(?!.*(auth|authorize|permit))",
            ],
            "typescript": [
                r"app\.(delete|put)\(.+\)\s*(?!.*(auth|authorize|permit))",
                r"router\.(delete|put)\(.+\)\s*(?!.*(auth|authorize|permit))",
            ],
            "java": [
                r"@DeleteMapping\b",
                r"@PutMapping\b",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Broken Access Control",
            "Sensitive operation appears to lack an authorization check.",
            "Enforce authorization middleware or role checks before privileged actions.",
            patterns.get(language, []),
            severity="High",
            title="Possible missing authorization guard",
        )

    def _check_security_misconfiguration(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect broad or unsafe security-related defaults."""
        patterns = {
            "python": [
                r"DEBUG\s*=\s*True",
                r"allow_origins\s*=\s*\[[^\]]*\*[^\]]*\]",
            ],
            "javascript": [
                r"cors\s*\(\s*\{\s*origin\s*:\s*[\"']\*[\"']",
                r"app\.set\s*\(\s*[\"']trust proxy[\"']\s*,\s*true\s*\)",
            ],
            "typescript": [
                r"cors\s*\(\s*\{\s*origin\s*:\s*[\"']\*[\"']",
                r"app\.set\s*\(\s*[\"']trust proxy[\"']\s*,\s*true\s*\)",
            ],
            "java": [
                r"setAllowedOrigins\s*\(\s*Arrays\.asList\(\s*[\"']\*[\"']",
            ],
            "yaml": [
                r"privileged:\s*true",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Security Misconfiguration",
            "Unsafe security-related configuration detected.",
            "Harden the configuration by using least-privilege and environment-specific secure defaults.",
            patterns.get(language, []),
            severity="Medium",
            title="Unsafe security configuration",
        )

    def _check_deserialization(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect unsafe code execution or deserialization."""
        patterns = {
            "python": [
                r"pickle\.loads\s*\(",
                r"yaml\.load\s*\(",
                r"\beval\s*\(",
            ],
            "javascript": [
                r"eval\s*\(",
                r"JSON\.parse\s*\(\s*req\.",
            ],
            "typescript": [
                r"eval\s*\(",
                r"JSON\.parse\s*\(\s*req\.",
            ],
            "java": [
                r"ObjectInputStream\s*\(",
                r"readObject\s*\(",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Insecure Deserialization",
            "Potential unsafe deserialization or dynamic code execution detected.",
            "Avoid deserializing untrusted input and use safe parsers with explicit schemas.",
            patterns.get(language, []),
            severity="High",
            title="Unsafe deserialization flow",
        )

    def _check_vulnerable_dependencies(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Flag dependency declarations that likely need CVE follow-up."""
        patterns = {
            "json": [
                r"\"lodash\"\s*:\s*\"4\.17\.(1[0-9]|20)\"",
                r"\"log4j\"\s*:\s*\"2\.(0|1[0-4])",
            ],
            "yaml": [
                r"lodash\s*:\s*4\.17\.(1[0-9]|20)",
                r"log4j\s*:\s*2\.(0|1[0-4])",
            ],
            "properties": [
                r"log4j\.version\s*=\s*2\.(0|1[0-4])",
            ],
            "generic": [
                r"lodash[@:=\s]+4\.17\.(1[0-9]|20)",
                r"log4j[@:=\s]+2\.(0|1[0-4])",
            ],
        }
        active_patterns = patterns.get(language, []) or patterns["generic"]
        return self._scan_patterns(
            code,
            filename,
            "Vulnerable Dependency Usage",
            "Potentially vulnerable dependency version detected.",
            "Upgrade the dependency to a patched version and cross-check against CVE data.",
            active_patterns,
            severity="Medium",
            title="Known-risk dependency version",
        )

    def _check_insufficient_logging(
        self,
        code: str,
        language: str,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Detect exception handling that suppresses useful security telemetry."""
        patterns = {
            "python": [
                r"except\s+Exception\s*:\s*pass",
                r"except\s+.*:\s*return\s+None",
            ],
            "javascript": [
                r"catch\s*\([^)]*\)\s*\{\s*\}",
                r"catch\s*\([^)]*\)\s*\{\s*return\s+null;?\s*\}",
            ],
            "typescript": [
                r"catch\s*\([^)]*\)\s*\{\s*\}",
                r"catch\s*\([^)]*\)\s*\{\s*return\s+null;?\s*\}",
            ],
            "java": [
                r"catch\s*\([^)]*\)\s*\{\s*\}",
            ],
        }
        return self._scan_patterns(
            code,
            filename,
            "Insufficient Logging",
            "Exception handling path suppresses failures without recording security-relevant context.",
            "Log security-relevant exceptions with enough context for auditing and incident response.",
            patterns.get(language, []),
            severity="Low",
            title="Silent exception handling",
        )

    def _scan_patterns(
        self,
        code: str,
        filename: str,
        category: str,
        description: str,
        remediation: str,
        patterns: List[str],
        severity: str,
        title: str,
    ) -> List[Dict[str, Any]]:
        """Find all regex matches for a vulnerability category."""
        findings: List[Dict[str, Any]] = []
        for pattern in patterns:
            for match in re.finditer(pattern, code, re.MULTILINE | re.DOTALL):
                finding = self._build_finding(
                    code=code,
                    filename=filename,
                    category=category,
                    description=description,
                    remediation=remediation,
                    severity=severity,
                    title=title,
                    match_start=match.start(),
                )
                if not self._is_duplicate(findings, finding):
                    findings.append(finding)
        return findings

    def _build_finding(
        self,
        code: str,
        filename: str,
        category: str,
        description: str,
        remediation: str,
        severity: str,
        title: str,
        match_start: int,
    ) -> Dict[str, Any]:
        """Create a normalized SecurityFinding-compatible dictionary."""
        line_number = code.count("\n", 0, match_start) + 1
        line_text = self._get_line(code, line_number)
        model = SecurityFinding(
            finding_id=f"{category.lower().replace(' ', '-')}-{line_number}",
            severity=severity,
            category=category,
            title=title,
            description=description,
            file=filename,
            line=line_number,
            code_snippet=line_text,
            remediation=remediation,
            cve_references=[],
        )
        return model.model_dump()

    def _is_duplicate(
        self,
        existing_findings: List[Dict[str, Any]],
        candidate: Dict[str, Any],
    ) -> bool:
        """Avoid duplicate findings on the same category, file, and line."""
        return any(
            item["category"] == candidate["category"]
            and item["file"] == candidate["file"]
            and item["line"] == candidate["line"]
            for item in existing_findings
        )

    def _get_line(self, code: str, line_number: int) -> Optional[str]:
        """Return the source line for a finding when available."""
        lines = code.splitlines()
        if 1 <= line_number <= len(lines):
            return lines[line_number - 1].strip()
        return None

