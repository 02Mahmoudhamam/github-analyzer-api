"""
Application entry point.

Creates and configures the FastAPI instance:
  - Attaches the OpenAPI metadata (title, version, description, docs URLs).
  - Sets up structured logging before any other code runs.
  - Registers centralised exception handlers.
  - Mounts all API routers.
  - Exposes a root health-check endpoint.
"""

import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api.routes.user_analysis import router as user_analysis_router
from app.core.config import settings
from app.core.logging_config import setup_logging
from app.exceptions.handlers import register_exception_handlers
from app.schemas.common import APIResponse

# Configure logging first so every subsequent log call is formatted.
setup_logging()

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
# FastAPI application
# ------------------------------------------------------------------ #

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "A production-style service that consumes the GitHub public REST API "
        "and returns aggregated analytics (repositories, stars, primary language, "
        "account age) for any GitHub user.  "
        "Forked repositories are excluded from all metrics by default.\n\n"
        "**Rate limits**: unauthenticated requests are capped at 60/hour by GitHub. "
        "Set the `GITHUB_TOKEN` environment variable to raise this to 5 000/hour."
    ),
    contact={
        "name": "GitHub Analyzer API",
    },
    license_info={
        "name": "MIT",
    },
    # Keep the interactive docs at the default paths.
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ------------------------------------------------------------------ #
# Exception handlers – must be registered before including routers
# ------------------------------------------------------------------ #

register_exception_handlers(app)

# ------------------------------------------------------------------ #
# Routers
# ------------------------------------------------------------------ #

app.include_router(user_analysis_router)

# ------------------------------------------------------------------ #
# Health-check endpoint
# ------------------------------------------------------------------ #


@app.get(
    "/",
    tags=["Health"],
    summary="Service health check",
    description="Returns a simple liveness signal.  Does not check downstream dependencies.",
    response_class=JSONResponse,
)
async def health_check() -> dict:
    """Confirm the service is running and return basic metadata."""
    logger.debug("Health check requested")
    return APIResponse.ok(
        data={"service": settings.APP_NAME, "version": settings.APP_VERSION},
        message="Service is running.",
    ).model_dump()
