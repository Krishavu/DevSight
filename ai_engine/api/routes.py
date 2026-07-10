"""API route definitions for DevSight AI Engine."""

import logging
import time
from datetime import datetime
from typing import Union
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse

from ai_engine.api.models import (
    AnalyzePRRequest,
    ScanRepositoryRequest,
    JobStatusResponse,
    ReportResponse,
    ErrorResponse,
    AnalyzeAsyncResponse,
    AnalyzeSyncResponse,
    JobStatus,
    ReviewReport,
)
from ai_engine.config import settings
from ai_engine.services.job_queue import JobQueue
from ai_engine.services.storage import DataStore


logger = logging.getLogger("devsight.api")
router = APIRouter()


# Rate limiting using Redis
async def check_rate_limit(request: Request, redis_client) -> bool:
    """
    Check if client has exceeded rate limit.

    Args:
        request: FastAPI request object
        redis_client: Redis client instance

    Returns:
        True if within rate limit, False if exceeded
    """
    if not redis_client:
        logger.warning("Redis not available, skipping rate limiting")
        return True

    # Use client IP as identifier
    client_id = request.client.host if request.client else "unknown"
    rate_limit_key = f"ratelimit:{client_id}"

    try:
        # Get current request count
        current_count = redis_client.get(rate_limit_key)

        if current_count is None:
            # First request in window
            redis_client.setex(
                rate_limit_key,
                settings.rate_limit_window,
                1
            )
            return True

        current_count = int(current_count)

        if current_count >= settings.rate_limit_requests:
            return False

        # Increment counter
        redis_client.incr(rate_limit_key)
        return True

    except Exception as e:
        logger.error(f"Rate limiting error: {e}", exc_info=True)
        # Allow request if rate limiting fails
        return True


@router.post(
    "/analyze-pr",
    response_model=Union[AnalyzeAsyncResponse, AnalyzeSyncResponse],
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def analyze_pr(
    request: Request,
    pr_request: AnalyzePRRequest
) -> Union[AnalyzeAsyncResponse, AnalyzeSyncResponse]:
    """
    Analyze a GitHub Pull Request for security issues and code quality.

    Args:
        request: FastAPI request object
        pr_request: PR analysis request with URL and async mode

    Returns:
        Job details for async mode, or complete report for sync mode

    Raises:
        HTTPException: For validation errors or rate limiting
    """
    # Get Redis client from app state
    redis_client = getattr(request.app.state, "redis_client", None)

    # Check rate limit
    if not await check_rate_limit(request, redis_client):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Maximum {settings.rate_limit_requests} requests per {settings.rate_limit_window} seconds."
        )

    logger.info(f"PR analysis requested: {pr_request.pr_url}, async={pr_request.async_mode}")

    # Initialize JobQueue
    job_queue = JobQueue(settings.redis_host, settings.redis_port, settings.redis_db)

    # Requirement 8.7 & 8.8: Check cache hit behavior
    cached_report = job_queue.get_cached_report(pr_request.pr_url)
    if cached_report:
        logger.info("Serving cached report for URL: %s", pr_request.pr_url)
        return AnalyzeSyncResponse(
            report=ReviewReport.model_validate(cached_report),
            analysis_time_seconds=0.0
        )

    if pr_request.async_mode:
        # Enqueue job
        job_id = job_queue.enqueue(pr_request.pr_url)
        return AnalyzeAsyncResponse(
            job_id=job_id,
            status=JobStatus.QUEUED,
            estimated_time_seconds=30
        )
    else:
        # Sync mode: perform analysis immediately
        from ai_engine.agent.react_agent import CodeReviewAgent
        from ai_engine.services.report_generator import ReportGenerator

        start_time = time.time()
        agent = CodeReviewAgent(
            groq_api_key=settings.groq_api_key,
            github_token=settings.github_token,
            tavily_api_key=settings.tavily_api_key,
            redis_client=redis_client
        )
        raw_findings = agent.analyze_pr(pr_request.pr_url)
        duration = time.time() - start_time

        generator = ReportGenerator()
        report_data = generator.create_report(raw_findings, analysis_time_seconds=duration)

        # Save to MongoDB
        mongodb_client = getattr(request.app.state, "mongodb_client", None)
        db_name = settings.mongodb_database
        if mongodb_client:
            store = DataStore(settings.mongodb_uri, db_name)
            store.client = mongodb_client
            store.db = mongodb_client[db_name]
            store.reports = store.db["reports"]
            store.config = store.db["config"]
            store.save_report(report_data)
        else:
            store = DataStore(settings.mongodb_uri, db_name)
            store.save_report(report_data)
            store.close()

        # Cache in Redis
        job_queue.cache_report(pr_request.pr_url, report_data)

        return AnalyzeSyncResponse(
            report=ReviewReport.model_validate(report_data),
            analysis_time_seconds=duration
        )


@router.post(
    "/scan-repository",
    response_model=AnalyzeAsyncResponse,
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def scan_repository(
    request: Request,
    scan_request: ScanRepositoryRequest
) -> AnalyzeAsyncResponse:
    """
    Scan an entire GitHub repository for security issues and code quality.

    Args:
        request: FastAPI request object
        scan_request: Repository scan request with URL and optional branch

    Returns:
        Job details for async processing

    Raises:
        HTTPException: For validation errors or rate limiting
    """
    # Get Redis client from app state
    redis_client = getattr(request.app.state, "redis_client", None)

    # Check rate limit
    if not await check_rate_limit(request, redis_client):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Maximum {settings.rate_limit_requests} requests per {settings.rate_limit_window} seconds."
        )

    logger.info(f"Repository scan requested: {scan_request.repository_url}, branch={scan_request.branch}")

    job_queue = JobQueue(settings.redis_host, settings.redis_port, settings.redis_db)
    job_id = job_queue.enqueue(scan_request.repository_url)

    return AnalyzeAsyncResponse(
        job_id=job_id,
        status=JobStatus.QUEUED,
        estimated_time_seconds=60
    )


@router.get(
    "/job-status/{job_id}",
    response_model=JobStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": ErrorResponse, "description": "Job not found"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def get_job_status(
    job_id: str
) -> JobStatusResponse:
    """
    Get the status of an analysis job.

    Args:
        job_id: Unique job identifier

    Returns:
        Current job status and progress

    Raises:
        HTTPException: If job not found
    """
    logger.info(f"Job status requested: {job_id}")

    job_queue = JobQueue(settings.redis_host, settings.redis_port, settings.redis_db)
    status_data = job_queue.get_job_status(job_id)

    if not status_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found"
        )

    # Construct JobStatusResponse
    return JobStatusResponse(
        job_id=job_id,
        status=JobStatus(status_data["status"]),
        progress_percentage=int(status_data.get("progress_percentage", 0)),
        current_step=status_data.get("current_step"),
        report_id=status_data.get("report_id") or None,
        error_message=status_data.get("error_message") or None,
        estimated_time_seconds=int(status_data.get("estimated_time_seconds", 30)) if status_data.get("estimated_time_seconds") else None
    )


@router.get(
    "/report/{report_id}",
    response_model=ReportResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": ErrorResponse, "description": "Report not found"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def get_report(
    request: Request,
    report_id: str
) -> ReportResponse:
    """
    Retrieve a completed analysis report.

    Args:
        request: FastAPI request object
        report_id: Unique report identifier

    Returns:
        Complete review report with metadata

    Raises:
        HTTPException: If report not found
    """
    logger.info(f"Report requested: {report_id}")

    mongodb_client = getattr(request.app.state, "mongodb_client", None)
    db_name = settings.mongodb_database

    if mongodb_client:
        store = DataStore(settings.mongodb_uri, db_name)
        store.client = mongodb_client
        store.db = mongodb_client[db_name]
        store.reports = store.db["reports"]
        store.config = store.db["config"]
    else:
        store = DataStore(settings.mongodb_uri, db_name)

    try:
        report_data = store.get_report(report_id)
        if not report_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Report {report_id} not found"
            )

        from ai_engine.api.models import ReportMetadata

        ts = report_data.get("timestamp")
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        elif not isinstance(ts, datetime):
            ts = datetime.utcnow()

        metadata = ReportMetadata(
            created_at=ts,
            pr_url=report_data.get("pr_url"),
            repository=report_data.get("repository") or "unknown/unknown",
            branch=report_data.get("branch"),
            commit_sha=report_data.get("commit_sha"),
            author=report_data.get("author"),
            type=report_data.get("type", "pr_analysis")
        )

        from ai_engine.services.report_generator import ReportGenerator

        generator = ReportGenerator()
        github_comment = generator.format_github_comment(report_data)
        slack_blocks = generator.format_slack_blocks(report_data)
        html_email = generator.format_html_email(report_data)

        return ReportResponse(
            report=ReviewReport.model_validate(report_data),
            metadata=metadata,
            github_comment=github_comment,
            slack_blocks=slack_blocks,
            html_email=html_email
        )
    finally:
        if not mongodb_client:
            store.close()


# Error handling middleware
async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handle validation errors with structured error responses.

    Args:
        request: FastAPI request object
        exc: Exception that was raised

    Returns:
        JSON error response
    """
    error_response = ErrorResponse(
        error="ValidationError",
        message=str(exc),
        details={"path": request.url.path}
    )

    logger.warning(f"Validation error on {request.url.path}: {exc}")

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.model_dump(mode="json")
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handle general exceptions with structured error responses.

    Args:
        request: FastAPI request object
        exc: Exception that was raised

    Returns:
        JSON error response
    """
    error_response = ErrorResponse(
        error="InternalServerError",
        message="An unexpected error occurred",
        details={
            "path": request.url.path,
            "error_type": type(exc).__name__
        }
    )

    logger.error(f"Unexpected error on {request.url.path}: {exc}", exc_info=True)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump(mode="json")
    )
