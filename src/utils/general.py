from flask import g

from .errors import ApiError

SEMESTERS = {1: "1st Semester", 2: "2nd Semester", 3: "Summer Term"}

# A class with its course and term. A class only has its own name if it is different from the one of
# the course, and a course has no name while an admin still has to choose one
CLASSES = "classes cl JOIN courses c ON c.id = cl.course_id JOIN terms t ON t.id = cl.term_id"
COURSE_NAME = "COALESCE(cl.custom_name, c.name, c.code)"
CLASS_FIELDS = f"cl.id, c.id AS course_id, c.code AS course_code, {COURSE_NAME} AS course_name, cl.section_code, t.academic_year, t.semester"


def with_semester_name(row) -> dict:
    """The browser gets the name of the semester."""
    return {**row, "semester": SEMESTERS[row["semester"]]}


def class_label(row) -> str:
    """The name of a class in messages and the change log. row has the fields of CLASS_FIELDS."""
    return f"{row['course_code']} {row['section_code']}, {SEMESTERS[int(row['semester'])]} {row['academic_year']}"


def get_current_user_id() -> int:
    """The ID of the logged in user. It is set by check_access, which runs before the route."""
    return g.user["id"]


def read_semester(value) -> int:
    """A semester as a number. Its name or number is accepted."""
    for number, name in SEMESTERS.items():
        if value in (number, str(number), name) and not isinstance(value, bool):
            return number
    raise ApiError("Invalid semester.")
