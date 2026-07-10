"""Property tests for scheduled repository scanning workflow.

Property 22 validates Requirement 10.3:
  - Loop iterating through all monitored repositories.
Property 25 validates Requirement 10.6:
  - Immediate notification triggered when Critical or High severity issues are detected.
"""

import json
import os
import subprocess
from hypothesis import given, settings, strategies as st

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER_JS = os.path.join(BASE_DIR, "n8n_workflows", "scheduled_scanner_helper.js")


def run_js_helper(func_name, *args):
    """Call a helper function from scheduled_scanner_helper.js inside Node.js."""
    escaped_helper_path = HELPER_JS.replace("\\", "/")
    
    wrapper_js = f"""
    const helper = require('{escaped_helper_path}');
    try {{
        const result = helper.{func_name}(...{json.dumps(args)});
        console.log(JSON.stringify({{ success: true, data: result }}));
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


class TestScheduledScannerProperties:
    """Property tests validating repo iteration and severity routing rules in JS."""

    @given(
        repos=st.lists(
            st.from_regex(r"^https://github\.com/[a-z]+/[a-z]+$", fullmatch=True),
            min_size=0,
            max_size=15,
        )
    )
    @settings(max_examples=45, deadline=None)
    def test_property_repository_iteration(self, repos):
        """Property 22: Comma-separated environment configuration correctly parses all repository URLs."""
        env_string = ",".join(repos)
        result = run_js_helper("getMonitoredRepositories", env_string)
        
        assert result["success"] is True
        assert len(result["data"]) == len(repos)
        for i, url in enumerate(repos):
            assert result["data"][i] == url

    @given(
        critical_count=st.integers(min_value=0, max_value=10),
        high_count=st.integers(min_value=0, max_value=10),
        medium_count=st.integers(min_value=0, max_value=10),
    )
    @settings(max_examples=45, deadline=None)
    def test_property_high_severity_notification_triggering(
        self, critical_count, high_count, medium_count
    ):
        """Property 25: Notifications trigger if and only if Critical or High severity issues are present."""
        report = {
            "summary": {
                "critical_count": critical_count,
                "high_count": high_count,
                "medium_count": medium_count,
            }
        }
        
        result = run_js_helper("shouldTriggerNotification", report)
        assert result["success"] is True
        
        expected_trigger = (critical_count > 0) or (high_count > 0)
        assert result["data"] == expected_trigger
