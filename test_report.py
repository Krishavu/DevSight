import json
from ai_engine.services.report_generator import ReportGenerator

# 1. Initialize the Service
generator = ReportGenerator()

# 2. Strict, Schema-Compliant Mock Findings
mock_agent_output = {
    "security_findings": [
        {
            "finding_id": "SEC-1", "severity": "Low", "category": "Info", 
            "title": "Minor leak", "description": "Minor leak", 
            "file": "app.py", "line": 10, "remediation": "Fix it", "code_snippet": ""
        },
        {
            "finding_id": "SEC-2", "severity": "Critical", "category": "Injection", 
            "title": "Bad SQL", "description": "Bad SQL", 
            "file": "db.py", "line": 42, "remediation": "Use parameters", "code_snippet": ""
        },
        {
            "finding_id": "SEC-3", "severity": "Medium", "category": "XSS", 
            "title": "Reflected XSS", "description": "Reflected XSS", 
            "file": "view.html", "line": 5, "remediation": "Sanitize", "code_snippet": ""
        }
    ],
    "complexity_findings": [
        {
            "finding_id": "COM-1", "severity": "High", "category": "Complexity", 
            "title": "Spaghetti Code", "description": "Nesting depth 10", 
            "file": "utils.py", "line": 100, "remediation": "Refactor", "code_snippet": "",
            "function_name": "do_everything_in_one_pass",
            "cyclomatic_complexity": 15,
            "nesting_depth": 6,
            "lines_of_code": 150
        }
    ],
    "bug_patterns": [],
    "cve_matches": [],
    "recommendations": []
}

try:
    print("--- ⚙️ Generating Base JSON Report ---")
    report = generator.create_report(mock_agent_output)
    
    report_dict = report.model_dump() if hasattr(report, 'model_dump') else report
    print(f"✅ Quality Score Calculated: {report_dict.get('summary', {}).get('overall_score')}/100")
    
    top_severity = report_dict['security_findings'][0]['severity']
    if top_severity == "Critical":
        print("✅ SUCCESS: Findings correctly sorted by severity (Critical is first).")
    else:
        print(f"❌ FAIL: Sorting is broken. First item is {top_severity}")

    print("\n--- 📝 GitHub Markdown Format ---")
    github_md = generator.format_github_comment(report)
    print(github_md[:350] + "\n... [TRUNCATED]\n")

    print("--- 💬 Slack Block Kit Format ---")
    slack_blocks = generator.format_slack_blocks(report)
    # FIX: Convert to string first, then truncate!
    slack_json = json.dumps(slack_blocks, indent=2)
    print(slack_json[:350] + "\n... [TRUNCATED]\n")

    print("--- 📧 HTML Email Format ---")
    html_email = generator.format_html_email(report)
    print(html_email[:350] + "\n... [TRUNCATED]")

except Exception as e:
    print(f"❌ Error during Report Generation: {e}")