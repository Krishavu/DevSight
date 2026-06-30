"""API route definitions for DevSight AI Engine."""

import logging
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
)
from ai_engine.config import settings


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

    if pr_request.async_mode:
        # Async mode: enqueue job and return job_id
        job_id = str(uuid4())

        # TODO: Implement actual job enqueueing
        # For now, return mock response
        return AnalyzeAsyncResponse(
            job_id=job_id,
            status=JobStatus.QUEUED,
            estimated_time_seconds=30
        )
    else:
        # Sync mode: perform analysis immediately
        # TODO: Implement actual synchronous analysis
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Synchronous analysis not yet implemented"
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

    # Enqueue repository scan job
    job_id = str(uuid4())

    # TODO: Implement actual job enqueueing
    # For now, return mock response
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
        request: FastAPI request object
        job_id: Unique job identifier

    Returns:
        Current job status and progress

    Raises:
        HTTPException: If job not found
    """
    logger.info(f"Job status requested: {job_id}")

    # TODO: Implement actual job status retrieval from Redis
    # For now, return mock response
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Job {job_id} not found"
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

    # TODO: Implement actual report retrieval from MongoDB
    # For now, return 404
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Report {report_id} not found"
    )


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
        content=error_response.model_dump()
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
        content=error_response.model_dump()
    )
