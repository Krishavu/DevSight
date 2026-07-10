"""Pydantic models for API requests and responses."""

import re
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field, field_validator, ConfigDict


class SeverityLevel(str, Enum):
    """Severity levels for findings."""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class JobStatus(str, Enum):
    """Job processing status."""
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# Request Models

class AnalyzePRRequest(BaseModel):
    """Request model for PR analysis."""
    pr_url: str = Field(..., description="GitHub Pull Request URL")
    async_mode: bool = Field(default=True, description="Process asynchronously")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "pr_url": "https://github.com/owner/repo/pull/123",
            "async_mode": True
        }
    })

    @field_validator("pr_url")
    @classmethod
    def validate_pr_url(cls, v: str) -> str:
        """Validate PR URL format using regex pattern matching."""
        pattern = r'^https://github\.com/[\w\-]+/[\w\-\.]+/pull/\d+$'
        if not re.match(pattern, v):
            raise ValueError(
                "Invalid GitHub PR URL format. "
                "Expected: https://github.com/{owner}/{repo}/pull/{number}"
            )
        return v


class ScanRepositoryRequest(BaseModel):
    """Request model for repository scanning."""
    repository_url: str = Field(..., description="GitHub repository URL")
    branch: Optional[str] = Field(default=None, description="Branch to scan (default: repo default branch)")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "repository_url": "https://github.com/owner/repo",
            "branch": "main"
        }
    })

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, v: str) -> str:
        """Validate repository URL format using regex pattern matching."""
        pattern = r'^https://github\.com/[\w\-]+/[\w\-\.]+$'
        if not re.match(pattern, v):
            raise ValueError(
                "Invalid GitHub repository URL format. "
                "Expected: https://github.com/{owner}/{repo}"
            )
        return v


# Response Models

class JobStatusResponse(BaseModel):
    """Response model for job status queries."""
    job_id: str = Field(..., description="Unique job identifier")
    status: JobStatus = Field(..., description="Current job status")
    progress_percentage: int = Field(default=0, ge=0, le=100, description="Progress percentage (0-100)")
    current_step: Optional[str] = Field(default=None, description="Current processing step")
    report_id: Optional[str] = Field(default=None, description="Report ID when completed")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    estimated_time_seconds: Optional[int] = Field(default=None, description="Estimated completion time")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "job_id": "550e8400-e29b-41d4-a716-446655440000",
            "status": "processing",
            "progress_percentage": 75,
            "current_step": "security_scanning",
            "report_id": None,
            "error_message": None,
            "estimated_time_seconds": 8
        }
    })


class SecurityFinding(BaseModel):
    """Security vulnerability finding."""
    finding_id: str = Field(..., description="Unique finding identifier")
    severity: SeverityLevel = Field(..., description="Severity level")
    category: str = Field(..., description="Vulnerability category")
    title: str = Field(..., description="Finding title")
    description: str = Field(..., description="Detailed description")
    file: str = Field(..., description="File path")
    line: int = Field(..., ge=1, description="Line number")
    code_snippet: Optional[str] = Field(default=None, description="Code snippet")
    remediation: str = Field(..., description="Remediation guidance")
    cve_references: List[str] = Field(default_factory=list, description="Related CVE identifiers")


class ComplexityFinding(BaseModel):
    """Code complexity finding."""
    finding_id: str = Field(..., description="Unique finding identifier")
    function_name: str = Field(..., description="Function or method name")
    file: str = Field(..., description="File path")
    line: int = Field(..., ge=1, description="Starting line number")
    cyclomatic_complexity: int = Field(..., ge=1, description="Cyclomatic complexity score")
    nesting_depth: int = Field(..., ge=0, description="Maximum nesting depth")
    lines_of_code: int = Field(..., ge=1, description="Lines of code")
    flags: List[str] = Field(default_factory=list, description="Complexity flags")


class BugPattern(BaseModel):
    """Bug pattern finding."""
    finding_id: str = Field(..., description="Unique finding identifier")
    pattern: str = Field(..., description="Bug pattern type")
    description: str = Field(..., description="Description")
    file: str = Field(..., description="File path")
    line: int = Field(..., ge=1, description="Line number")
    suggestion: Optional[str] = Field(default=None, description="Fix suggestion")


class CVEMatch(BaseModel):
    """CVE vulnerability match."""
    package: str = Field(..., description="Package name")
    version: str = Field(..., description="Package version")
    cve_id: str = Field(..., description="CVE identifier")
    cvss_score: float = Field(..., ge=0.0, le=10.0, description="CVSS score")
    description: str = Field(..., description="Vulnerability description")
    url: str = Field(..., description="Reference URL")


class Recommendation(BaseModel):
    """Actionable recommendation."""
    priority: int = Field(..., ge=1, description="Priority ranking")
    category: str = Field(..., description="Recommendation category")
    action: str = Field(..., description="Recommended action")


class ReportSummary(BaseModel):
    """Report summary statistics."""
    overall_score: int = Field(..., ge=0, le=100, description="Overall quality score (0-100)")
    total_findings: int = Field(..., ge=0, description="Total number of findings")
    critical_count: int = Field(default=0, ge=0, description="Critical findings count")
    high_count: int = Field(default=0, ge=0, description="High severity findings count")
    medium_count: int = Field(default=0, ge=0, description="Medium severity findings count")
    low_count: int = Field(default=0, ge=0, description="Low severity findings count")


class ReviewReport(BaseModel):
    """Complete review report."""
    report_id: str = Field(..., description="Unique report identifier")
    timestamp: datetime = Field(..., description="Report generation timestamp")
    summary: ReportSummary = Field(..., description="Report summary")
    security_findings: List[SecurityFinding] = Field(default_factory=list, description="Security findings")
    complexity_findings: List[ComplexityFinding] = Field(default_factory=list, description="Complexity findings")
    bug_patterns: List[BugPattern] = Field(default_factory=list, description="Bug patterns")
    cve_matches: List[CVEMatch] = Field(default_factory=list, description="CVE matches")
    recommendations: List[Recommendation] = Field(default_factory=list, description="Recommendations")
    analysis_time_seconds: Optional[float] = Field(default=None, description="Analysis duration")


class ReportMetadata(BaseModel):
    """Metadata about a stored report."""
    created_at: datetime = Field(..., description="Report creation timestamp")
    pr_url: Optional[str] = Field(default=None, description="Pull Request URL")
    repository: str = Field(..., description="Repository name (owner/repo)")
    branch: Optional[str] = Field(default=None, description="Branch name")
    commit_sha: Optional[str] = Field(default=None, description="Commit SHA")
    author: Optional[str] = Field(default=None, description="PR author")
    type: str = Field(default="pr_analysis", description="Analysis type")


class ReportResponse(BaseModel):
    """Response model for report retrieval."""
    report: ReviewReport = Field(..., description="Review report data")
    metadata: ReportMetadata = Field(..., description="Report metadata")
    github_comment: Optional[str] = Field(default=None, description="GitHub comment formatted in Markdown")
    slack_blocks: Optional[Dict[str, Any]] = Field(default=None, description="Slack message formatted in Block Kit JSON")
    html_email: Optional[str] = Field(default=None, description="HTML formatted email")


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(default=None, description="Additional error details")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Error timestamp")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "error": "ValidationError",
            "message": "Invalid PR URL format",
            "details": {"field": "pr_url"},
            "timestamp": "2024-01-15T14:30:00Z"
        }
    })


class AnalyzeAsyncResponse(BaseModel):
    """Response for asynchronous analysis requests."""
    job_id: str = Field(..., description="Job identifier for status tracking")
    status: JobStatus = Field(..., description="Initial job status")
    estimated_time_seconds: int = Field(..., description="Estimated completion time")


class AnalyzeSyncResponse(BaseModel):
    """Response for synchronous analysis requests."""
    report: ReviewReport = Field(..., description="Complete review report")
    analysis_time_seconds: float = Field(..., description="Actual analysis time")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Overall health status")
    services: Dict[str, str] = Field(..., description="Individual service statuses")
    timestamp: datetime = Field(..., description="Check timestamp")
