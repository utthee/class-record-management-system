from flask import g

from .errors import ApiError

_semester_map: dict[str, str] = {
    "1st Semester": "1",
    "2nd Semester": "2",
    "Summer Term": "3"
}

SEMESTER_NAMES: dict[str, str] = {number: name for name, number in _semester_map.items()}

def class_label(section) -> str:
    """The name of a class in messages and the change log."""
    section_code, subject_code, academic_year, semester = section
    return f"{subject_code} {section_code}, {SEMESTER_NAMES[str(semester)]} {academic_year}"

def get_current_user_id() -> int:
    """
    Get the ID of the logged in user. It is set by check_access, which
    runs before the route.
    """
    return g.user["id"]

def convert_semester_value(semester: str | int) -> str:
    """Convert a semester name to its number. Numbers are accepted as they are."""
    value = _semester_map.get(semester, str(semester))
    if value not in _semester_map.values():
        raise ApiError("Invalid semester.")
    return value
