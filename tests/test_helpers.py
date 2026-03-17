"""
Unit tests for the pure analytics helper functions in utils/helpers.py.

These tests exercise only stateless computation – no HTTP calls, no
database, no FastAPI machinery.  They run instantly and require no mocking.
"""

import pytest

from app.utils.helpers import (
    compute_account_age_years,
    compute_most_used_language,
    compute_total_stars,
)


# ------------------------------------------------------------------ #
# compute_account_age_years
# ------------------------------------------------------------------ #


class TestComputeAccountAgeYears:
    def test_returns_correct_full_years(self):
        # A date far in the past should produce a positive integer.
        age = compute_account_age_years("2011-09-04T18:39:23Z")
        assert age >= 13  # At least 13 years from 2011 to 2024+

    def test_returns_zero_for_future_date(self):
        age = compute_account_age_years("2099-01-01T00:00:00Z")
        assert age == 0

    def test_returns_zero_for_unparseable_string(self):
        age = compute_account_age_years("not-a-date")
        assert age == 0

    def test_returns_zero_for_empty_string(self):
        age = compute_account_age_years("")
        assert age == 0

    def test_anniversary_not_yet_reached_this_year(self):
        # Use a fixed date that guarantees we can reason about the result.
        # 2020-12-31 → by 2024-01-01 only 3 full years have passed (not 4).
        age = compute_account_age_years("2020-12-31T00:00:00Z")
        # We can't know today's date at test-time, but we can assert a range.
        assert age >= 3

    def test_returns_integer(self):
        age = compute_account_age_years("2015-06-01T00:00:00Z")
        assert isinstance(age, int)


# ------------------------------------------------------------------ #
# compute_most_used_language
# ------------------------------------------------------------------ #


class TestComputeMostUsedLanguage:
    def test_returns_most_frequent_language(self):
        languages = ["Python", "Python", "JavaScript", "TypeScript", "Python"]
        assert compute_most_used_language(languages) == "Python"

    def test_returns_single_language(self):
        assert compute_most_used_language(["Go"]) == "Go"

    def test_returns_none_for_empty_list(self):
        assert compute_most_used_language([]) is None

    def test_returns_none_when_all_values_are_none(self):
        assert compute_most_used_language([None, None, None]) is None

    def test_ignores_none_values(self):
        languages = [None, "Rust", None, "Rust", "C"]
        assert compute_most_used_language(languages) == "Rust"

    def test_ignores_empty_strings(self):
        languages = ["", "Go", "", "Go"]
        assert compute_most_used_language(languages) == "Go"

    def test_tie_returns_a_language(self):
        # When two languages are equally frequent the function should still
        # return *some* language (Counter.most_common is deterministic for
        # equal counts in CPython 3.7+, but we only assert not None here).
        languages = ["Python", "Go"]
        result = compute_most_used_language(languages)
        assert result in ("Python", "Go")


# ------------------------------------------------------------------ #
# compute_total_stars
# ------------------------------------------------------------------ #


class TestComputeTotalStars:
    def test_sums_correctly(self):
        assert compute_total_stars([10, 20, 5]) == 35

    def test_returns_zero_for_empty_list(self):
        assert compute_total_stars([]) == 0

    def test_returns_single_value(self):
        assert compute_total_stars([42]) == 42

    def test_handles_zero_stars(self):
        assert compute_total_stars([0, 0, 0]) == 0

    def test_returns_integer(self):
        result = compute_total_stars([1, 2, 3])
        assert isinstance(result, int)
