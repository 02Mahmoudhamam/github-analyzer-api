"""
Shared response envelope used by every endpoint.

All API responses follow the same structure:
  {
    "success": true | false,
    "data":    <payload> | null,
    "message": "<human-readable summary>",
    "errors":  [{"code": "...", "message": "..."}] | null
  }

Using a Generic[T] payload keeps the envelope reusable while still
letting FastAPI generate accurate per-endpoint JSON schemas.
"""

from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

# The type variable representing the endpoint-specific payload.
T = TypeVar("T")


class ErrorDetail(BaseModel):
    """A single structured error entry returned in the `errors` list."""

    code: str = Field(
        ...,
        description="Machine-readable error code (e.g. USER_NOT_FOUND).",
        examples=["USER_NOT_FOUND"],
    )
    message: str = Field(
        ...,
        description="Human-readable description of the error.",
        examples=["The requested GitHub username does not exist."],
    )


class APIResponse(BaseModel, Generic[T]):
    """
    Generic response envelope for all endpoints.

    Pydantic v2 supports Generic models directly via BaseModel[Generic[T]].
    FastAPI resolves the concrete type at route registration time, so the
    generated OpenAPI schema will show the exact shape of `data`.
    """

    success: bool = Field(..., description="True on success, False on any error.")
    data: Optional[T] = Field(default=None, description="Response payload on success.")
    message: str = Field(..., description="Human-readable summary of the outcome.")
    errors: Optional[List[ErrorDetail]] = Field(
        default=None,
        description="List of structured errors on failure, null on success.",
    )

    # ------------------------------------------------------------------ #
    # Convenience constructors
    # ------------------------------------------------------------------ #

    @classmethod
    def ok(cls, data: T, message: str = "Request completed successfully.") -> "APIResponse[T]":
        """Build a successful response envelope."""
        return cls(success=True, data=data, message=message, errors=None)

    @classmethod
    def fail(
        cls,
        message: str,
        errors: List[ErrorDetail],
        data: Optional[T] = None,
    ) -> "APIResponse[T]":
        """Build a failure response envelope."""
        return cls(success=False, data=data, message=message, errors=errors)
