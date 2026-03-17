"""
Pydantic models specific to the /user/{username}/analysis endpoint.

Only the fields that our service computes are exposed here – the raw
GitHub API payloads are never returned to the caller.
"""

from typing import Optional

from pydantic import BaseModel, Field


class UserAnalysisData(BaseModel):
    """
    Computed analytics for a single GitHub user.

    All values are derived from GitHub profile + repository data;
    no raw GitHub fields are forwarded.
    """

    username: str = Field(
        ...,
        description="The GitHub username that was analysed.",
        examples=["torvalds"],
    )
    total_repositories: int = Field(
        ...,
        description="Number of non-forked public repositories.",
        examples=[6],
    )
    total_stars: int = Field(
        ...,
        description="Aggregate star count across all non-forked repositories.",
        examples=[123],
    )
    most_used_language: Optional[str] = Field(
        default=None,
        description=(
            "The programming language that appears most often as the "
            "primary language across non-forked repositories. "
            "Null when no language information is available."
        ),
        examples=["C"],
    )
    account_age_years: int = Field(
        ...,
        description="Full years elapsed since the GitHub account was created.",
        examples=[14],
    )
