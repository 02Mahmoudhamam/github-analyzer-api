"""
GitHub analytics service.

Responsibilities
----------------
1. Fetch a GitHub user's profile via the REST API.
2. Fetch all of the user's public repositories with automatic pagination
   (handles users with more than 100 repos).
3. Compute analytics (stars, language, account age) using pure helpers
   from utils.helpers so the analytics logic remains testable in isolation.
4. Return a normalised UserAnalysisData model – no raw GitHub fields leak
   through to the caller.

The service accepts an injected `httpx.AsyncClient` so tests can supply a
mock client without monkey-patching module globals.
"""

import logging
from typing import List

import httpx

from app.core.config import settings
from app.exceptions.custom_exceptions import (
    ExternalServiceException,
    GitHubRateLimitException,
    UpstreamTimeoutException,
    UserNotFoundException,
)
from app.schemas.analysis import UserAnalysisData
from app.utils.helpers import (
    compute_account_age_years,
    compute_most_used_language,
    compute_total_stars,
)

logger = logging.getLogger(__name__)


def _build_headers() -> dict:
    """
    Build the headers for every GitHub API request.

    The `Accept` header opts into the stable v3 GitHub response format.
    When a personal access token is configured it is sent as a Bearer
    token, raising the rate limit from 60 to 5 000 requests/hour.
    """
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"
    return headers


def build_async_client() -> httpx.AsyncClient:
    """
    Factory that creates a pre-configured async HTTP client.

    Extracted into a top-level function so FastAPI's dependency injection
    system can provide it to route handlers, enabling easy substitution
    in tests.
    """
    timeout = httpx.Timeout(settings.HTTP_TIMEOUT)
    return httpx.AsyncClient(
        headers=_build_headers(),
        timeout=timeout,
        follow_redirects=True,
    )


class GitHubAnalyticsService:
    """
    Service class that orchestrates GitHub API calls and analytics computation.

    Parameters
    ----------
    client:
        An `httpx.AsyncClient` instance.  Injected via FastAPI's
        `Depends()` mechanism so it can be swapped in tests.
    """

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    # ------------------------------------------------------------------ #
    # Public interface
    # ------------------------------------------------------------------ #

    async def get_user_analysis(self, username: str) -> UserAnalysisData:
        """
        Fetch and compute analytics for a GitHub user.

        Steps
        -----
        1. Fetch the user profile to get `created_at`.
        2. Fetch all repositories (paginated) and optionally filter forks.
        3. Compute the analytics fields using pure helpers.
        4. Return a typed model – no raw GitHub data is exposed.
        """
        logger.info("Starting analysis for username=%s", username)

        profile = await self._fetch_user_profile(username)
        repos = await self._fetch_all_repositories(username)

        # Business rule: ignore forked repositories.
        if settings.IGNORE_FORKED_REPOS:
            repos = [r for r in repos if not r.get("fork", False)]
            logger.debug(
                "After fork filter: %d repositories remain for username=%s",
                len(repos),
                username,
            )

        # Delegate pure computation to helpers (easier to unit-test).
        languages = [r.get("language") for r in repos]
        star_counts = [r.get("stargazers_count", 0) for r in repos]

        analysis = UserAnalysisData(
            username=username,
            total_repositories=len(repos),
            total_stars=compute_total_stars(star_counts),
            most_used_language=compute_most_used_language(languages),
            account_age_years=compute_account_age_years(profile["created_at"]),
        )

        logger.info(
            "Analysis complete for username=%s repos=%d stars=%d language=%s age=%d",
            username,
            analysis.total_repositories,
            analysis.total_stars,
            analysis.most_used_language,
            analysis.account_age_years,
        )
        return analysis

    # ------------------------------------------------------------------ #
    # Private helpers
    # ------------------------------------------------------------------ #

    async def _fetch_user_profile(self, username: str) -> dict:
        """Retrieve the GitHub user profile object."""
        url = f"{settings.GITHUB_BASE_URL}/users/{username}"
        logger.debug("Fetching profile url=%s", url)
        return await self._get(url, username=username)

    async def _fetch_all_repositories(self, username: str) -> List[dict]:
        """
        Retrieve all public repositories for the user across all pages.

        GitHub limits results to 100 per page.  We keep requesting the
        next page until an empty list is returned, ensuring we capture
        the full repository set even for users with hundreds of repos.
        """
        repos: List[dict] = []
        page = 1

        while True:
            url = (
                f"{settings.GITHUB_BASE_URL}/users/{username}/repos"
                f"?per_page={settings.GITHUB_REPOS_PER_PAGE}&page={page}&type=owner"
            )
            logger.debug("Fetching repositories page=%d url=%s", page, url)
            page_data: List[dict] = await self._get(url, username=username)

            if not page_data:
                # Empty page means we've exhausted all repositories.
                break

            repos.extend(page_data)

            if len(page_data) < settings.GITHUB_REPOS_PER_PAGE:
                # Partial page means this is the last page.
                break

            page += 1

        logger.debug("Fetched %d total repositories for username=%s", len(repos), username)
        return repos

    async def _get(self, url: str, *, username: str) -> any:
        """
        Execute a GET request and handle common GitHub error conditions.

        Raises
        ------
        UserNotFoundException     – HTTP 404
        GitHubRateLimitException  – HTTP 403/429 with rate-limit headers
        UpstreamTimeoutException  – httpx.TimeoutException
        ExternalServiceException  – any other non-2xx response or network error
        """
        try:
            response = await self._client.get(url)
        except httpx.TimeoutException as exc:
            logger.error("Timeout fetching url=%s for username=%s", url, username)
            raise UpstreamTimeoutException() from exc
        except httpx.RequestError as exc:
            logger.error(
                "Network error fetching url=%s for username=%s: %s",
                url,
                username,
                exc,
            )
            raise ExternalServiceException(
                code="NETWORK_ERROR",
                message="Failed to connect to the GitHub API. Please try again later.",
            ) from exc

        self._raise_for_github_errors(response, username)
        return response.json()

    @staticmethod
    def _raise_for_github_errors(response: httpx.Response, username: str) -> None:
        """
        Inspect a GitHub response and raise the appropriate domain exception.

        GitHub signals rate-limit exhaustion via:
          - HTTP 403 with `X-RateLimit-Remaining: 0`
          - HTTP 429 (newer behaviour in some scopes)
        Both are mapped to GitHubRateLimitException.
        """
        if response.status_code == 404:
            logger.warning("User not found on GitHub: username=%s", username)
            raise UserNotFoundException(username=username)

        remaining = response.headers.get("X-RateLimit-Remaining", "1")
        if response.status_code in (403, 429) and remaining == "0":
            reset_ts = response.headers.get("X-RateLimit-Reset", "unknown")
            logger.warning(
                "GitHub rate limit exceeded for username=%s reset_at=%s",
                username,
                reset_ts,
            )
            raise GitHubRateLimitException()

        if response.is_error:
            logger.error(
                "GitHub API error status=%d for username=%s body=%s",
                response.status_code,
                username,
                response.text[:200],
            )
            raise ExternalServiceException(
                code="GITHUB_API_ERROR",
                message=f"GitHub API returned an unexpected error (HTTP {response.status_code}).",
            )
