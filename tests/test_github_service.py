"""
Service-layer tests for GitHubAnalyticsService.

`respx` is used to intercept httpx requests at the transport level, so
the service code runs exactly as it does in production – no monkey-patching
or dependency overriding needed at this layer.
"""

import json

import httpx
import pytest
import respx

from app.exceptions.custom_exceptions import (
    GitHubRateLimitException,
    UpstreamTimeoutException,
    UserNotFoundException,
)
from app.services.github_service import GitHubAnalyticsService, build_async_client

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

# Minimal GitHub profile payload – only fields our service reads.
PROFILE_PAYLOAD = {
    "login": "octocat",
    "created_at": "2011-01-25T18:44:36Z",
}

# Two non-forked repos.
REPOS_PAYLOAD = [
    {"name": "Hello-World", "stargazers_count": 2000, "language": "Python", "fork": False},
    {"name": "Spoon-Knife", "stargazers_count": 1500, "language": "Python", "fork": False},
]


def _make_service(client: httpx.AsyncClient) -> GitHubAnalyticsService:
    return GitHubAnalyticsService(client=client)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_get_user_analysis_success():
    """Happy-path: profile + single page of repos → correct analytics."""
    respx.get("https://api.github.com/users/octocat").mock(
        return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
        return_value=httpx.Response(200, json=REPOS_PAYLOAD)
    )
    # Second page returns empty list → pagination stops.
    respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
        return_value=httpx.Response(200, json=[])
    )

    async with build_async_client() as client:
        service = _make_service(client)
        result = await service.get_user_analysis("octocat")

    assert result.username == "octocat"
    assert result.total_repositories == 2
    assert result.total_stars == 3500
    assert result.most_used_language == "Python"
    assert result.account_age_years >= 13


@pytest.mark.asyncio
@respx.mock
async def test_forked_repos_are_excluded():
    """Repos with fork=True must not count toward any metric."""
    repos_with_fork = [
        {"name": "forked-repo", "stargazers_count": 999, "language": "Java", "fork": True},
        {"name": "own-repo", "stargazers_count": 10, "language": "Go", "fork": False},
    ]
    respx.get("https://api.github.com/users/octocat").mock(
        return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
        return_value=httpx.Response(200, json=repos_with_fork)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
        return_value=httpx.Response(200, json=[])
    )

    async with build_async_client() as client:
        service = _make_service(client)
        result = await service.get_user_analysis("octocat")

    assert result.total_repositories == 1
    assert result.total_stars == 10
    assert result.most_used_language == "Go"


@pytest.mark.asyncio
@respx.mock
async def test_most_used_language_is_none_when_no_languages():
    """most_used_language must be None when all repos have language=null."""
    repos_no_lang = [
        {"name": "repo-a", "stargazers_count": 0, "language": None, "fork": False},
    ]
    respx.get("https://api.github.com/users/octocat").mock(
        return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
        return_value=httpx.Response(200, json=repos_no_lang)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
        return_value=httpx.Response(200, json=[])
    )

    async with build_async_client() as client:
        service = _make_service(client)
        result = await service.get_user_analysis("octocat")

    assert result.most_used_language is None


@pytest.mark.asyncio
@respx.mock
async def test_user_not_found_raises_exception():
    """A 404 from the profile endpoint must raise UserNotFoundException."""
    respx.get("https://api.github.com/users/ghost404").mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )

    async with build_async_client() as client:
        service = _make_service(client)
        with pytest.raises(UserNotFoundException):
            await service.get_user_analysis("ghost404")


@pytest.mark.asyncio
@respx.mock
async def test_rate_limit_raises_exception():
    """HTTP 403 with X-RateLimit-Remaining: 0 must raise GitHubRateLimitException."""
    respx.get("https://api.github.com/users/octocat").mock(
        return_value=httpx.Response(
            403,
            json={"message": "API rate limit exceeded"},
            headers={"X-RateLimit-Remaining": "0"},
        )
    )

    async with build_async_client() as client:
        service = _make_service(client)
        with pytest.raises(GitHubRateLimitException):
            await service.get_user_analysis("octocat")


@pytest.mark.asyncio
@respx.mock
async def test_timeout_raises_exception():
    """A network timeout must raise UpstreamTimeoutException."""
    respx.get("https://api.github.com/users/octocat").mock(
        side_effect=httpx.TimeoutException("timed out")
    )

    async with build_async_client() as client:
        service = _make_service(client)
        with pytest.raises(UpstreamTimeoutException):
            await service.get_user_analysis("octocat")


@pytest.mark.asyncio
@respx.mock
async def test_pagination_fetches_multiple_pages():
    """
    When page 1 returns a full page (100 repos), the service must fetch
    page 2 before stopping on the empty page 3.
    """
    full_page = [
        {"name": f"repo-{i}", "stargazers_count": 1, "language": "Ruby", "fork": False}
        for i in range(100)
    ]
    page2 = [
        {"name": "repo-extra", "stargazers_count": 5, "language": "Elixir", "fork": False}
    ]

    respx.get("https://api.github.com/users/octocat").mock(
        return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
        return_value=httpx.Response(200, json=full_page)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
        return_value=httpx.Response(200, json=page2)
    )
    respx.get(url__regex=r".*/users/octocat/repos.*page=3.*").mock(
        return_value=httpx.Response(200, json=[])
    )

    async with build_async_client() as client:
        service = _make_service(client)
        result = await service.get_user_analysis("octocat")

    assert result.total_repositories == 101
    assert result.total_stars == 105  # 100 * 1 + 5
