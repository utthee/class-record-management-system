from flask import g

from .errors import ApiError

_semester_map: dict[str, str] = {
    "1st Semester": "1",
    "2nd Semester": "2",
    "Summer Term": "3"
}

def get_current_user_id() -> int:
    """
    Get the ID of the logged in user. It is set by require_login, which
    checks the login token before the route runs.
    """
    return g.user_id

def convert_semester_value(semester: str | int) -> str:
    """Convert a semester name to its number. Numbers are accepted as they are."""
    value = _semester_map.get(semester, str(semester))
    if value not in _semester_map.values():
        raise ApiError("Invalid semester.")
    return value
