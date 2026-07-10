"""Property tests for dashboard URL validation.

Property 19 validates Requirement 9.2:
  - Add URL format validation using regex pattern.
  - Matches the python-side validation logic exactly.
"""

import json
import os
import re
import subprocess
from hypothesis import given, settings, strategies as st

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATION_JS = os.path.join(BASE_DIR, "dashboard", "utils", "validation.js")

# The exact regex used in the backend models.py
PYTHON_REGEX = re.compile(r"^https://github\.com/[\w\-]+/[\w\-\.]+/pull/\d+$")


def run_js_url_validation(url):
    """Run the validatePrUrl function from validation.js inside Node.js."""
    escaped_validation_path = VALIDATION_JS.replace("\\", "/")
    
    wrapper_js = f"""
    const {{ validatePrUrl }} = require('{escaped_validation_path}');
    try {{
        const url = {json.dumps(url)};
        const result = validatePrUrl(url);
        console.log(JSON.stringify({{ success: true, result: result }}));
    }} catch (err) {{
        console.log(JSON.stringify({{ success: false, error: err.message }}));
    }}
    """
    
    proc = subprocess.run(
        ["node", "-e", wrapper_js],
        capture_output=True,
        text=True,
        check=True
    )
    return json.loads(proc.stdout.strip())


class TestDashboardUrlValidationProperty:
    """Property tests verifying PR URL validation in JS against Python patterns."""

    @given(
        owner=st.from_regex(r"^[a-zA-Z0-9\-]+$", fullmatch=True),
        repo=st.from_regex(r"^[a-zA-Z0-9\-\._]+$", fullmatch=True),
        pr_number=st.integers(min_value=1, max_value=999999),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_valid_pr_urls(self, owner, repo, pr_number):
        """Property 19: All syntactically valid PR URLs are accepted by the JS validator."""
        url = f"https://github.com/{owner}/{repo}/pull/{pr_number}"
        
        # 1. Run Python check
        py_match = bool(PYTHON_REGEX.match(url))
        
        # 2. Run JS check
        js_result = run_js_url_validation(url)
        
        assert js_result["success"] is True
        assert js_result["result"] is True
        assert py_match is True

    @given(
        invalid_url=st.one_of(
            st.text(min_size=1, max_size=50),
            st.from_regex(r"^https://gitlab\.com/[\w\-]+/[\w\-]+/pull/\d+$", fullmatch=True),
            st.from_regex(r"^https://github\.com/[\w\-]+/[\w\-]+/pull/[a-zA-Z]+$", fullmatch=True),
            st.from_regex(r"^https://github\.com/[\w\-]+/[\w\-]+/\d+$", fullmatch=True),
            st.from_regex(r"^https://github\.com/[\w\-]+/pull/\d+$", fullmatch=True),
        )
    )
    @settings(max_examples=50, deadline=None)
    def test_property_invalid_pr_urls(self, invalid_url):
        """Property 19: All malformed or non-GitHub PR URLs are rejected by the JS validator."""
        # 1. Run Python check
        py_match = bool(PYTHON_REGEX.match(invalid_url))
        
        # 2. Run JS check
        js_result = run_js_url_validation(invalid_url)
        
        assert js_result["success"] is True
        # Verify both JS and Python validators reject the URL
        assert js_result["result"] is py_match
        assert js_result["result"] is False
