"""Checks for values sent by the browser. Every error says what to fix."""
from datetime import date
from math import isfinite

from .errors import ApiError


def _is_number(value) -> bool:
    # In Python, True counts as a number, and JSON can contain NaN and Infinity
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def read_score(data, max_score: int) -> float | None:
    """Read a score. None is a missing score, which is not the same as 0."""
    if "asmtScore" not in data:
        raise ApiError("The score is missing from the request.")
    score = data["asmtScore"]
    if score is None:
        return None
    if not _is_number(score):
        raise ApiError("Enter a number")
    if score < 0:
        raise ApiError("Scores can't be negative")
    if score > max_score:
        raise ApiError(f"Highest score is {max_score}")
    return score


def read_text(value, label: str, max_length: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f"{label} cannot be empty.")
    if len(value.strip()) > max_length:
        raise ApiError(f"{label} can't be longer than {max_length} characters.")
    return value.strip()


def read_max_score(value) -> int:
    if not _is_number(value) or value != int(value) or not 1 <= value <= 999_999:
        raise ApiError("The highest score must be a whole number from 1 to 999999.")
    return int(value)


def read_share(value, label: str) -> float:
    """Read a weight or benchmark. The browser sends 25% as 0.25."""
    # The database keeps about 7 digits, so anything smaller would become 0
    if not _is_number(value) or not 0.0001 <= value <= 1:
        raise ApiError(f"{label} must be a number from 0.01% to 100%.")
    return value


def read_target(value) -> int:
    """Read the target of a class or a learning outcome, in percent."""
    if not _is_number(value) or value != int(value) or not 1 <= value <= 100:
        raise ApiError("The target must be a whole number from 1 to 100.")
    return int(value)


def read_date(value) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ApiError("Enter a valid date.")
