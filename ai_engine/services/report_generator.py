"""Report generator service for structured review reports and multi-format delivery."""

import uuid
from datetime import datetime
from typing import Any, Dict, List

from ai_engine.api.models import (
    ReviewReport,
    ReportSummary,
    SecurityFinding,
    ComplexityFinding,
    BugPattern,
    CVEMatch,
    Recommendation,
)


class ReportGenerator:
    """Generate structured code review reports and format them for multiple delivery channels."""

    def create_report(
        self,
        findings: Dict[str, Any],
        analysis_time_seconds: float = 0.0,
    ) -> Dict[str, Any]:
        """Create a structured review report from a findings dictionary."""
        
        # 1. Extract and sanitize findings
        security_list = findings.get("security_findings", [])
        complexity_list = findings.get("complexity_findings", [])
        bug_list = findings.get("bug_patterns", [])
        cve_list = findings.get("cve_matches", [])

        # --- THE SANITIZER ---
        cleaned_security = []
        for f in security_list:
            if not isinstance(f, dict):
                continue
                
            # Fix incorrect ID keys
            if 'id' in f and 'finding_id' not in f:
                f['finding_id'] = str(f.pop('id'))
            elif 'finding_id' not in f:
                f['finding_id'] = f"SEC-{uuid.uuid4().hex[:6].upper()}"
            
            # Fix uppercase/lowercase severity issues
            if 'severity' in f:
                f['severity'] = str(f['severity']).capitalize()
            else:
                f['severity'] = "Medium"
                
            # Fill in missing required fields with safe fallbacks
            f.setdefault('category', 'General Security')
            f.setdefault('title', 'Potential Vulnerability Found')
            f.setdefault('file', 'unknown')
            f.setdefault('line', 1)
            f.setdefault('remediation', 'Manual review required.')
            
            # Now that it's clean, validate it through Pydantic!
            try:
                cleaned_security.append(SecurityFinding.model_validate(f))
            except Exception as e:
                print(f"Skipping hopelessly broken security finding: {e}")
        # ---------------------

        # 2. Sort security findings by severity (Critical, High, Medium, Low)
        severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        sorted_security = sorted(
            cleaned_security,
            key=lambda x: severity_order.get(x.severity.value, 4),
        )

        # Validate other lists with simple safety nets
        validated_complexity = []
        for c in complexity_list:
            try:
                validated_complexity.append(ComplexityFinding.model_validate(c))
            except Exception: pass
            
        validated_bugs = []
        for b in bug_list:
            try:
                validated_bugs.append(BugPattern.model_validate(b))
            except Exception: pass
            
        validated_cves = []
        for c in cve_list:
            try:
                validated_cves.append(CVEMatch.model_validate(c))
            except Exception: pass

        # 3. Generate summary counts
        summary_stats = self._generate_summary_counts(sorted_security)

        # 4. Calculate quality score
        overall_score = self._calculate_quality_score(
            sorted_security,
            validated_complexity,
            validated_bugs,
        )
        
        # 5. Build recommendations
        recommendations = []
        if hasattr(self, '_generate_recommendations'):
            recommendations = self._generate_recommendations(
                sorted_security,
                validated_complexity,
                validated_bugs,
            )

        # 6. Build the ReviewReport object
        report = ReviewReport(
            report_id=findings.get("report_id") or str(uuid.uuid4()),
            timestamp=datetime.utcnow(),
            summary=ReportSummary(
                overall_score=overall_score,
                total_findings=len(sorted_security) + len(validated_complexity) + len(validated_bugs),
                critical_count=summary_stats.get("Critical", 0),
                high_count=summary_stats.get("High", 0),
                medium_count=summary_stats.get("Medium", 0),
                low_count=summary_stats.get("Low", 0),
            ),
            security_findings=sorted_security,
            complexity_findings=validated_complexity,
            bug_patterns=validated_bugs,
            cve_matches=validated_cves,
            recommendations=recommendations,
            analysis_time_seconds=analysis_time_seconds,
        )

        return report.model_dump(mode="json")

    def _generate_summary_counts(self, security_findings: List[SecurityFinding]) -> Dict[str, int]:
        """Count findings by severity level."""
        counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
        for f in security_findings:
            severity = f.severity.value
            if severity in counts:
                counts[severity] += 1
        return counts

    def _calculate_quality_score(
        self,
        security_findings: List[SecurityFinding],
        complexity_findings: List[ComplexityFinding],
        bug_patterns: List[BugPattern],
    ) -> int:
        """Calculate quality score (100 - penalties)."""
        score = 100

        # Security penalties
        for f in security_findings:
            sev = f.severity.value
            if sev == "Critical":
                score -= 20
            elif sev == "High":
                score -= 15
            elif sev == "Medium":
                score -= 10
            elif sev == "Low":
                score -= 5

        # Complexity penalties: -5 for each flagged function
        for f in complexity_findings:
            if f.flags:
                score -= len(f.flags) * 3

        # Bug patterns: -5 each
        score -= len(bug_patterns) * 5

        # Enforce bounds [0, 100]
        return max(0, min(100, score))

    def _generate_recommendations(
        self,
        security_findings: List[SecurityFinding],
        complexity_findings: List[ComplexityFinding],
        bug_patterns: List[BugPattern],
    ) -> List[Recommendation]:
        """Derive actionable, prioritized recommendations from findings."""
        recs = []
        priority = 1

        # Priority 1: Security findings
        for f in security_findings:
            recs.append(
                Recommendation(
                    priority=priority,
                    category="Security",
                    action=f"Fix {f.category} vulnerability in '{f.file}:{f.line}': {f.remediation}",
                )
            )
            priority += 1

        # Priority 2: Bug patterns
        for b in bug_patterns:
            recs.append(
                Recommendation(
                    priority=priority,
                    category="Bug Prevention",
                    action=f"Address '{b.pattern}' in '{b.file}:{b.line}': {b.suggestion or b.description}",
                )
            )
            priority += 1

        # Priority 3: Complexity issues
        for c in complexity_findings:
            if c.flags:
                flags_str = ", ".join(c.flags)
                recs.append(
                    Recommendation(
                        priority=priority,
                        category="Code Health",
                        action=f"Refactor '{c.function_name}' in '{c.file}:{c.line}' to address: {flags_str}",
                    )
                )
                priority += 1

        return recs

    # Multi-format generators

    def format_github_comment(self, report_data: Dict[str, Any]) -> str:
        """Format the review report into a GitHub Markdown comment with emojis."""
        summary = report_data["summary"]
        score = summary["overall_score"]
        
        # Select appropriate status emoji
        score_emoji = "🔴" if score < 50 else ("🟡" if score < 80 else "🟢")

        md = f"## {score_emoji} DevSight Code Review Report\n\n"
        md += f"**Overall Quality Score:** `{score}/100`\n"
        md += f"**Total Issues Found:** {summary['total_findings']} "
        md += f"(🚨 Critical: {summary['critical_count']} | ⚠️ High: {summary['high_count']} | ⚡ Medium: {summary['medium_count']} | ℹ️ Low: {summary['low_count']})\n\n"

        # Recommendations summary
        recs = report_data.get("recommendations", [])
        if recs:
            md += "### 📋 Actionable Recommendations\n"
            for r in recs[:5]:  # Limit top 5 in summary
                md += f"{r['priority']}. **[{r['category']}]** {r['action']}\n"
            if len(recs) > 5:
                md += f"*...and {len(recs) - 5} more recommendations below.*\n"
            md += "\n"

        # Security Findings
        sec_findings = report_data.get("security_findings", [])
        if sec_findings:
            md += "### 🔒 Security Vulnerabilities\n"
            for s in sec_findings:
                md += f"#### [{s['severity']}] {s['title']} - `{s['file']}:L{s['line']}`\n"
                md += f"- **Category:** {s['category']}\n"
                md += f"- **Description:** {s['description']}\n"
                if s.get("code_snippet"):
                    md += f"```python\n{s['code_snippet']}\n```\n"
                md += f"- **Remediation:** {s['remediation']}\n\n"

        # Complexity Findings
        comp_findings = report_data.get("complexity_findings", [])
        flagged_comp = [c for c in comp_findings if c.get("flags")]
        if flagged_comp:
            md += "### 📈 Code Complexity Warnings\n"
            md += "| Function / Method | File | Complexity | Nesting | Lines | Flags |\n"
            md += "| :--- | :--- | :---: | :---: | :---: | :--- |\n"
            for c in flagged_comp:
                flags = ", ".join([f"`{f}`" for f in c.get("flags", [])])
                md += f"| `{c['function_name']}` | `{c['file']}:L{c['line']}` | {c['cyclomatic_complexity']} | {c['nesting_depth']} | {c['lines_of_code']} | {flags} |\n"
            md += "\n"

        md += "---\n"
        md += "*Report generated by **DevSight Bot**.*"
        return md

    def format_slack_blocks(self, report_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format the review report into Slack Block Kit JSON format."""
        summary = report_data["summary"]
        score = summary["overall_score"]
        score_emoji = "🔴" if score < 50 else ("🟡" if score < 80 else "🟢")

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "DevSight Review Report",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{score_emoji} *Quality Score:* `{score}/100`\n*Total Findings:* {summary['total_findings']}\n(Critical: {summary['critical_count']} | High: {summary['high_count']} | Medium: {summary['medium_count']} | Low: {summary['low_count']})",
                },
            },
            {"type": "divider"},
        ]

        # Add top recommendations
        recs = report_data.get("recommendations", [])
        if recs:
            recs_text = "*Top Recommendations:*\n"
            for r in recs[:3]:
                recs_text += f"• *[{r['category']}]* {r['action']}\n"
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": recs_text,
                },
            })

        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": "DevSight AI Code Review Bot",
                }
            ],
        })

        return {"blocks": blocks}

    def format_html_email(self, report_data: Dict[str, Any]) -> str:
        """Format the review report into an HTML email template with premium styling."""
        summary = report_data["summary"]
        score = summary["overall_score"]
        score_color = "#ef4444" if score < 50 else ("#f59e0b" if score < 80 else "#10b981")

        html = f"""<!DOCTYPE html>
<html>
<head>
  <style>
    body {{
      font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
      color: #1f2937;
      background-color: #f9fafb;
      margin: 0;
      padding: 20px;
    }}
    .container {{
      max-width: 600px;
      margin: 0 auto;
      background-color: #ffffff;
      border-radius: 8px;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
      padding: 30px;
    }}
    .header {{
      border-bottom: 2px solid #e5e7eb;
      padding-bottom: 20px;
      margin-bottom: 20px;
    }}
    .score {{
      display: inline-block;
      font-size: 24px;
      font-weight: bold;
      color: {score_color};
      border: 2px solid {score_color};
      border-radius: 4px;
      padding: 5px 10px;
      margin-top: 10px;
    }}
    .section-title {{
      font-size: 18px;
      font-weight: bold;
      margin-top: 30px;
      border-bottom: 1px solid #e5e7eb;
      padding-bottom: 8px;
    }}
    .recommendation-item {{
      margin: 10px 0;
      padding-left: 10px;
      border-left: 3px solid #6366f1;
    }}
    .footer {{
      font-size: 12px;
      color: #6b7280;
      text-align: center;
      margin-top: 40px;
      border-top: 1px solid #e5e7eb;
      padding-top: 20px;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h2 style="margin: 0;">DevSight AI Code Review</h2>
      <div class="score">Quality Score: {score}/100</div>
    </div>
    
    <div>
      <strong>Total Issues:</strong> {summary['total_findings']}<br>
      Critical: {summary['critical_count']} | High: {summary['high_count']} | Medium: {summary['medium_count']} | Low: {summary['low_count']}
    </div>
"""

        # Recommendations
        recs = report_data.get("recommendations", [])
        if recs:
            html += '<div class="section-title">Recommendations</div>'
            for r in recs[:5]:
                html += f'<div class="recommendation-item"><strong>[{r["category"]}]</strong> {r["action"]}</div>'

        # Footer
        html += """
    <div class="footer">
      This is an automated review report generated by DevSight.
    </div>
  </div>
</body>
</html>
"""
        return html
