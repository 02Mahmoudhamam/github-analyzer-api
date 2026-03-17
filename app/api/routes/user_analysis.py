"""
Route handler for GET /user/{username}/analysis.

Dependency injection is used for the HTTP client so that tests can
substitute a mock client without touching application internals.
The service is also injected, keeping the route thin and the business
logic fully isolated in the service layer.
"""

import logging
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Path, status

from app.schemas.analysis import UserAnalysisData
from app.schemas.common import APIResponse
from app.services.github_service import GitHubAnalyticsService, build_async_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/user", tags=["User Analysis"])


# ------------------------------------------------------------------ #
# Dependency providers
# ------------------------------------------------------------------ #


async def get_http_client() -> httpx.AsyncClient:
    """
    Provide a fresh async HTTP client for each request and guarantee
    it is properly closed afterward, even if an exception is raised.
    """
    async with build_async_client() as client:
        yield client


async def get_github_service(
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> GitHubAnalyticsService:
    """Construct the analytics service with its injected HTTP client."""
    return GitHubAnalyticsService(client=client)


# ------------------------------------------------------------------ #
# Route
# ------------------------------------------------------------------ #


@router.get(
    "/{username}/analysis",
    response_model=APIResponse[UserAnalysisData],
    status_code=status.HTTP_200_OK,
    summary="Analyse a GitHub user",
    description=(
        "Fetches the GitHub profile and public repositories for `username`, "
        "computes aggregate analytics (repositories, stars, primary language, "
        "account age), and returns a normalised response.  "
        "Forked repositories are excluded by default."
    ),
    responses={
        404: {
            "description": "GitHub user not found",
            "content": {
                "application/json": {
                    "example": {
                        "success": False,
                        "data": None,
                        "message": "Request failed",
                        "errors": [
                            {
                                "code": "USER_NOT_FOUND",
                                "message": "GitHub user 'unknown' was not found.",
                            }
                        ],
                    }
                }
            },
        },
        429: {
            "description": "GitHub API rate limit exceeded",
            "content": {
                "application/json": {
                    "example": {
                        "success": False,
                        "data": None,
                        "message": "Request failed",
                        "errors": [
                            {
                                "code": "RATE_LIMIT_EXCEEDED",
                                "message": (
                                    "GitHub API rate limit exceeded. "
                                    "Provide a GITHUB_TOKEN to increase the limit."
                                ),
                            }
                        ],
                    }
                }
            },
        },
        504: {
            "description": "Upstream GitHub API timed out",
        },
        500: {
            "description": "Unexpected internal server error",
        },
    },
)
async def analyze_user(
    username: Annotated[
        str,
        Path(
            min_length=1,
            max_length=39,
            description="GitHub username (1–39 characters, as per GitHub's constraints).",
            examples=["torvalds"],
        ),
    ],
    service: Annotated[GitHubAnalyticsService, Depends(get_github_service)],
) -> APIResponse[UserAnalysisData]:
    """
    Return aggregated analytics for the requested GitHub user.

    - Excludes forked repositories from all metrics.
    - `most_used_language` is null when no language data is available.
    - `account_age_years` counts full calendar years since account creation.
    """
    logger.info("Received analysis request for username=%s", username)
    analysis = await service.get_user_analysis(username=username)
    return APIResponse.ok(data=analysis, message="User analysis retrieved successfully.")
