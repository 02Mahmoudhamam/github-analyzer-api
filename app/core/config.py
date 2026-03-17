"""
Application configuration loaded from environment variables.

Pydantic BaseSettings automatically reads values from the environment
(or a .env file when python-dotenv is installed). Every field can be
overridden by setting the corresponding env var (case-insensitive).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ------------------------------------------------------------------ #
    # Application
    # ------------------------------------------------------------------ #
    APP_NAME: str = "GitHub Analyzer API"
    APP_VERSION: str = "1.0.0"
    LOG_LEVEL: str = "INFO"

    # ------------------------------------------------------------------ #
    # GitHub API
    # ------------------------------------------------------------------ #
    # Optional personal access token – raises the unauthenticated rate
    # limit from 60 to 5 000 requests/hour. Leave empty to skip auth.
    GITHUB_TOKEN: str = ""

    # Base URL kept configurable so tests can point at a mock server.
    GITHUB_BASE_URL: str = "https://api.github.com"

    # Maximum repos fetched per page (GitHub hard cap: 100).
    GITHUB_REPOS_PER_PAGE: int = 100

    # ------------------------------------------------------------------ #
    # HTTP client
    # ------------------------------------------------------------------ #
    # Seconds to wait for a response from GitHub before raising a timeout.
    HTTP_TIMEOUT: float = 10.0

    # When True, forked repositories are excluded from analytics.
    IGNORE_FORKED_REPOS: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # Silently ignore extra fields present in .env
        extra="ignore",
    )


# Module-level singleton – import `settings` everywhere instead of
# instantiating Settings() repeatedly.
settings = Settings()
