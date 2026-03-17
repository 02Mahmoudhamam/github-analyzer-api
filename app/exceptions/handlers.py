"""
Centralised FastAPI exception handlers.

`register_exception_handlers` is called once during application startup
in main.py.  It attaches two handlers:

1. AppException handler  – converts our typed domain exceptions into the
   standard APIResponse error envelope with the correct HTTP status code.

2. Catch-all handler     – converts any unexpected exception into a
   generic HTTP 500 response, preventing raw tracebacks from leaking to
   callers while still logging the full error server-side.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions.custom_exceptions import AppException

logger = logging.getLogger(__name__)


def _error_body(code: str, message: str, summary: str = "Request failed") -> dict:
    """Build the standard error response body (avoids duplication between handlers)."""
    return {
        "success": False,
        "data": None,
        "message": summary,
        "errors": [{"code": code, "message": message}],
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the FastAPI application instance."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        """
        Handle known domain exceptions raised by the service layer.

        Logs at WARNING level since these are expected operational errors
        (user not found, rate limited, etc.) rather than bugs.
        """
        logger.warning(
            "Handled application exception: code=%s status=%s path=%s message=%s",
            exc.code,
            exc.status_code,
            request.url.path,
            exc.message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """
        Catch-all handler for any unhandled exception.

        Logs at ERROR level with the full traceback so engineers can
        investigate. The response deliberately omits internal details to
        avoid leaking implementation information.
        """
        logger.exception(
            "Unhandled exception on path=%s: %s",
            request.url.path,
            exc,
        )
        return JSONResponse(
            status_code=500,
            content=_error_body(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected error occurred. Please try again later.",
                summary="Internal server error",
            ),
        )
