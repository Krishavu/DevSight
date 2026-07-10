"""Unit tests for the security scanner tool."""

from ai_engine.tools.security_scanner import SecurityScanner


def test_detect_language_supports_expected_extensions():
    """Security scanner infers language from common source extensions."""
    scanner = SecurityScanner()

    assert scanner._detect_language("service.py") == "python"
    assert scanner._detect_language("view.tsx") == "typescript"
    assert scanner._detect_language("App.jsx") == "javascript"
    assert scanner._detect_language("pom.properties") == "properties"
    assert scanner._detect_language("unknown.txt") == "generic"


def test_run_detects_multiple_vulnerability_categories_in_one_file():
    """Scanner aggregates findings across multiple checks."""
    scanner = SecurityScanner()
    code = """
SECRET_KEY = "changeme"
DEBUG = True
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
data = pickle.loads(payload)
"""

    findings = scanner._run(code, "service.py")
    categories = {finding["category"] for finding in findings}

    assert "Insecure Authentication" in categories
    assert "Security Misconfiguration" in categories
    assert "SQL Injection" in categories
    assert "Insecure Deserialization" in categories

