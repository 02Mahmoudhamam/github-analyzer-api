"""
Domain-specific exceptions raised by the service layer.

Each exception carries:
  - code        – machine-readable error code (used in the API response)
  - message     – human-readable description surfaced to the caller
  - status_code – HTTP status code the handler should return

Using typed exceptions lets the centralised handler map each error to
the correct HTTP response without sprinkling status-code logic across
the codebase.
"""


class AppException(Exception):
    """Base class for all application-level exceptions."""

    def __init__(self, code: str, message: str, status_code: int) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class UserNotFoundException(AppException):
    """Raised when the requested GitHub username does not exist (HTTP 404)."""

    def __init__(
        self,
        username: str = "",
        code: str = "USER_NOT_FOUND",
        message: str = "",
    ) -> None:
        resolved_message = message or (
            f"GitHub user '{username}' was not found." if username else "GitHub user was not found."
        )
        super().__init__(code=code, message=resolved_message, status_code=404)


class GitHubRateLimitException(AppException):
    """
    Raised when the GitHub API returns HTTP 403/429 due to rate limiting.

    We return HTTP 429 (Too Many Requests) because the cause is a
    downstream rate limit, not a problem with the client's request.
    Returning 429 lets upstream callers (API gateways, retry middleware)
    recognise the condition and back off appropriately.
    """

    def __init__(
        self,
        code: str = "RATE_LIMIT_EXCEEDED",
        message: str = (
            "GitHub API rate limit exceeded. "
            "Provide a GITHUB_TOKEN to increase the limit to 5 000 req/hour."
        ),
    ) -> None:
        super().__init__(code=code, message=message, status_code=429)


class UpstreamTimeoutException(AppException):
    """
    Raised when the HTTP request to GitHub times out.

    We return HTTP 504 (Gateway Timeout) because this service acts as a
    gateway to GitHub; a 504 signals to the caller that the upstream
    dependency, not this service, is responsible for the delay.
    """

    def __init__(
        self,
        code: str = "UPSTREAM_TIMEOUT",
        message: str = "The request to the GitHub API timed out. Please try again later.",
    ) -> None:
        super().__init__(code=code, message=message, status_code=504)


class ExternalServiceException(AppException):
    """Raised for unexpected non-2xx responses from the GitHub API (HTTP 502)."""

    def __init__(
        self,
        code: str = "EXTERNAL_SERVICE_ERROR",
        message: str = "An unexpected error was returned by the GitHub API.",
        status_code: int = 502,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code)
