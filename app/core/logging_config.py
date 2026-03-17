"""
Centralised logging configuration.

Call `setup_logging()` once at application startup (inside main.py) to
configure the root logger format and level.  Individual modules then
obtain a child logger via `logging.getLogger(__name__)`.
"""

import logging

from app.core.config import settings


def setup_logging() -> None:
    """Configure the root logger with a structured, human-readable format."""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # Quieten noisy third-party libraries that inherit the root logger.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
