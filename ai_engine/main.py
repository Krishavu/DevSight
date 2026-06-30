"""FastAPI application entry point for DevSight AI Engine."""

import json
import logging
from datetime import datetime
from typing import Dict, Any

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from ai_engine.config import settings
from ai_engine.api.routes import router, validation_exception_handler, general_exception_handler


# Configure structured JSON logging
class JSONFormatter(logging.Formatter):
    """Custom formatter for structured JSON logs."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id

        return json.dumps(log_data)


# Setup logging
handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
logger = logging.getLogger("devsight")
logger.addHandler(handler)
logger.setLevel(logging.INFO)


# Initialize FastAPI app
app = FastAPI(
    title="DevSight AI Engine",
    description="Autonomous code review and security audit system",
    version="0.1.0"
)

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api", tags=["analysis"])

# Register exception handlers
app.add_exception_handler(ValueError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)


# Global clients
mongodb_client = None
redis_client = None


@app.on_event("startup")
async def startup_event():
    """Validate configuration and initialize connections on startup."""
    global mongodb_client, redis_client

    try:
        settings.validate_required_credentials()
        logger.info("All required credentials validated")

        # Initialize MongoDB client
        mongodb_client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)

        # Initialize Redis client
        redis_client = Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True,
            socket_connect_timeout=5
        )

        # Store in app state for route access
        app.state.mongodb_client = mongodb_client
        app.state.redis_client = redis_client

        logger.info("Database clients initialized")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        raise
    except Exception as e:
        logger.error(f"Startup error: {e}", exc_info=True)
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up connections on shutdown."""
    global mongodb_client, redis_client

    if mongodb_client:
        mongodb_client.close()
        logger.info("MongoDB connection closed")

    if redis_client:
        redis_client.close()
        logger.info("Redis connection closed")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all API requests with structured logging."""
    start_time = datetime.utcnow()

    # Process request
    response = await call_next(request)

    # Calculate response time
    end_time = datetime.utcnow()
    response_time_ms = (end_time - start_time).total_seconds() * 1000

    # Log request details
    log_data = {
        "timestamp": start_time.isoformat(),
        "component": "api",
        "method": request.method,
        "endpoint": request.url.path,
        "status_code": response.status_code,
        "response_time_ms": round(response_time_ms, 2),
        "client_host": request.client.host if request.client else "unknown"
    }
    logger.info(json.dumps(log_data))

    return response


@app.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint with MongoDB, Redis, and Groq API connectivity status.

    Returns:
        Dictionary with overall status and individual service statuses
    """
    services = {}
    overall_healthy = True

    # Check MongoDB
    try:
        if mongodb_client:
            mongodb_client.admin.command("ping")
            services["mongodb"] = "connected"
        else:
            services["mongodb"] = "not_initialized"
            overall_healthy = False
    except ConnectionFailure:
        services["mongodb"] = "disconnected"
        overall_healthy = False
    except Exception as e:
        services["mongodb"] = f"error: {str(e)}"
        overall_healthy = False

    # Check Redis
    try:
        if redis_client:
            redis_client.ping()
            services["redis"] = "connected"
        else:
            services["redis"] = "not_initialized"
            overall_healthy = False
    except RedisConnectionError:
        services["redis"] = "disconnected"
        overall_healthy = False
    except Exception as e:
        services["redis"] = f"error: {str(e)}"
        overall_healthy = False

    # Check Groq API
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                timeout=5.0
            )
            if response.status_code == 200:
                services["groq_api"] = "available"
            else:
                services["groq_api"] = f"error: HTTP {response.status_code}"
                overall_healthy = False
    except httpx.TimeoutException:
        services["groq_api"] = "timeout"
        overall_healthy = False
    except Exception as e:
        services["groq_api"] = f"error: {str(e)}"
        overall_healthy = False

    status = "healthy" if overall_healthy else "degraded"

    return {
        "status": status,
        "services": services,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/")
async def root() -> Dict[str, str]:
    """Root endpoint."""
    return {
        "service": "DevSight AI Engine",
        "version": "0.1.0",
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        log_config=None  # Use our custom logging
    )
