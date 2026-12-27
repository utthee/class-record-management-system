"""Checks for values sent by the browser. Every error says what to fix."""
from datetime import date
from decimal import Decimal
from math import isfinite

from .errors import ApiError


def _is_number(value) -> bool:
    # In Python, True counts as a number, and JSON can contain NaN and Infinity
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def read_score(data, max_score: int) -> float | None:
    """Read a score. None is a missing score, which is not the same as 0."""
    if "score" not in data:
        raise ApiError("The score is missing from the request.")
    score = data["score"]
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


def read_weight(value, name: str, saved: Decimal | None) -> Decimal:
    """
    Read the weight of a category. The browser sends 25% as 0.25. The saved one can have more decimals, or be
    above 100%, because it can be from before categories. It may stay that way, or go down.
    """
    if saved is not None and value == float(saved):
        return saved
    if not _is_number(value) or not 0.0001 <= value <= max(1, saved or 0):
        raise ApiError(f"The weight of {name} must be a number from 0.01% to 100%.")
    weight = Decimal(str(value))
    if weight != round(weight, 4):
        raise ApiError(f"The weight of {name} can have up to two decimals.")
    return weight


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
