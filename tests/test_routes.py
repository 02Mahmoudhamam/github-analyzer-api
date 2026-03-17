"""
Integration tests for GET /user/{username}/analysis and GET /.

Uses FastAPI's synchronous TestClient together with dependency_overrides to
inject a pre-configured respx-mocked httpx client.  The full request/response
cycle (routing → dependency injection → service → response model) is exercised
without making real network calls.
"""

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes.user_analysis import get_http_client

# ---------------------------------------------------------------------------
# Shared test fixtures
# ---------------------------------------------------------------------------

PROFILE_PAYLOAD = {
    "login": "octocat",
    "created_at": "2011-01-25T18:44:36Z",
}

REPOS_PAYLOAD = [
    {"name": "Hello-World", "stargazers_count": 2000, "language": "Python", "fork": False},
    {"name": "Spoon-Knife", "stargazers_count": 500, "language": "JavaScript", "fork": False},
    {"name": "forked-project", "stargazers_count": 999, "language": "Java", "fork": True},
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _override_client(mocked_client: httpx.AsyncClient):
    """
    Return a FastAPI dependency override that yields the provided mock client.
    Used to swap the real async HTTP client inside test scope.
    """

    async def _dep():
        yield mocked_client

    return _dep


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestHealthEndpoint:
    def test_health_returns_200(self):
        with TestClient(app) as client:
            response = client.get("/")
        assert response.status_code == 200

    def test_health_response_shape(self):
        with TestClient(app) as client:
            body = client.get("/").json()
        assert body["success"] is True
        assert body["data"]["service"] is not None
        assert body["errors"] is None


class TestUserAnalysisEndpoint:
    @respx.mock
    def test_success_response_shape(self):
        respx.get("https://api.github.com/users/octocat").mock(
            return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
        )
        respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
            return_value=httpx.Response(200, json=REPOS_PAYLOAD)
        )
        respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
            return_value=httpx.Response(200, json=[])
        )

        with TestClient(app) as client:
            response = client.get("/user/octocat/analysis")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["errors"] is None
        data = body["data"]
        assert data["username"] == "octocat"
        assert isinstance(data["total_repositories"], int)
        assert isinstance(data["total_stars"], int)
        assert isinstance(data["account_age_years"], int)

    @respx.mock
    def test_forks_excluded_from_count(self):
        """The forked repo in REPOS_PAYLOAD must not be counted."""
        respx.get("https://api.github.com/users/octocat").mock(
            return_value=httpx.Response(200, json=PROFILE_PAYLOAD)
        )
        respx.get(url__regex=r".*/users/octocat/repos.*page=1.*").mock(
            return_value=httpx.Response(200, json=REPOS_PAYLOAD)
        )
        respx.get(url__regex=r".*/users/octocat/repos.*page=2.*").mock(
            return_value=httpx.Response(200, json=[])
        )

        with TestClient(app) as client:
            data = client.get("/user/octocat/analysis").json()["data"]

        # Only 2 non-forked repos in REPOS_PAYLOAD
        assert data["total_repositories"] == 2
        # Stars only from non-forked repos: 2000 + 500 = 2500
        assert data["total_stars"] == 2500

    @respx.mock
    def test_user_not_found_returns_404(self):
        respx.get("https://api.github.com/users/no-such-user").mock(
            return_value=httpx.Response(404, json={"message": "Not Found"})
        )

        with TestClient(app) as client:
            response = client.get("/user/no-such-user/analysis")

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False
        assert body["errors"][0]["code"] == "USER_NOT_FOUND"

    @respx.mock
    def test_rate_limit_returns_429(self):
        respx.get("https://api.github.com/users/octocat").mock(
            return_value=httpx.Response(
                403,
                json={"message": "rate limit exceeded"},
                headers={"X-RateLimit-Remaining": "0"},
            )
        )

        with TestClient(app) as client:
            response = client.get("/user/octocat/analysis")

        assert response.status_code == 429
        body = response.json()
        assert body["success"] is False
        assert body["errors"][0]["code"] == "RATE_LIMIT_EXCEEDED"

    def test_empty_username_returns_422(self):
        """FastAPI path validation rejects usernames that violate constraints."""
        with TestClient(app) as client:
            # A single space is technically 1 char but invalid; an empty path
            # segment would return 404 from the router before validation.
            # We test the validation by trying a 40-char string (> max 39).
            response = client.get("/user/" + "a" * 40 + "/analysis")
        assert response.status_code == 422

    @respx.mock
    def test_most_used_language_is_null_when_no_languages(self):
        repos_no_lang = [
            {"name": "bare-repo", "stargazers_count": 0, "language": None, "fork": False}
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

        with TestClient(app) as client:
            data = client.get("/user/octocat/analysis").json()["data"]

        assert data["most_used_language"] is None
