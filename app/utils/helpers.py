"""
Reusable pure-function helpers shared across the application.

All functions in this module are stateless and free of side effects,
making them straightforward to unit-test in isolation.
"""

from collections import Counter
from datetime import date, datetime, timezone
from typing import List, Optional


def compute_account_age_years(created_at: str) -> int:
    """
    Return the number of full calendar years elapsed since `created_at`.

    Parameters
    ----------
    created_at:
        ISO-8601 timestamp string as returned by the GitHub API,
        e.g. "2011-09-04T18:39:23Z".

    Returns
    -------
    int
        Full years elapsed.  Returns 0 if the date is in the future or
        the timestamp cannot be parsed.
    """
    try:
        # GitHub timestamps are UTC; strip the trailing 'Z' for fromisoformat
        # compatibility on Python < 3.11.
        normalized = created_at.replace("Z", "+00:00")
        creation_date: date = datetime.fromisoformat(normalized).date()
    except (ValueError, AttributeError):
        return 0

    today = datetime.now(tz=timezone.utc).date()

    # Full years: subtract one year if the anniversary hasn't occurred yet
    # this calendar year.
    years = today.year - creation_date.year
    anniversary_passed = (today.month, today.day) >= (creation_date.month, creation_date.day)
    if not anniversary_passed:
        years -= 1

    return max(years, 0)


def compute_most_used_language(languages: List[Optional[str]]) -> Optional[str]:
    """
    Return the most frequently occurring non-null language string.

    Parameters
    ----------
    languages:
        Flat list of language values from repository objects.
        None / empty strings are ignored.

    Returns
    -------
    str or None
        The most common language, or None when the list is empty or
        contains only null values.
    """
    # Filter out null and empty values before counting.
    valid = [lang for lang in languages if lang]
    if not valid:
        return None

    most_common, _ = Counter(valid).most_common(1)[0]
    return most_common


def compute_total_stars(star_counts: List[int]) -> int:
    """
    Sum a list of star counts.

    Parameters
    ----------
    star_counts:
        List of integer star counts from repository objects.

    Returns
    -------
    int
        Total aggregate star count.
    """
    return sum(star_counts)
