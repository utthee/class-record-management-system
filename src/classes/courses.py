"""The course of a class: an existing one, or a new one that an admin reviews later."""
from psycopg2.errors import UniqueViolation

from ..database import FetchMode, execute_query
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from ..utils.validation import read_text

CODE_LENGTH, NAME_LENGTH = 10, 128


def get_courses() -> list[dict]:
    """Every course to choose from, with its default learning outcomes."""
    return execute_query(
        "SELECT c.id, c.code, c.name, c.is_ge, "
        "ARRAY(SELECT description FROM course_learning_outcomes lo WHERE lo.course_id = c.id ORDER BY number) AS learning_outcomes "
        "FROM courses c ORDER BY upper(c.code)",
        fetch=FetchMode.ALL, as_dict=True
    )


def read_course_code(value) -> str:
    return read_text(value, "Course code", CODE_LENGTH)


def _create(cursor, data, user_id: int) -> dict:
    if not isinstance(data, dict):
        raise ApiError("Choose a course, or add a new one.")
    code, name = read_course_code(data.get("code")), read_text(data.get("name"), "Course name", NAME_LENGTH)
    exists = ApiError(f"{code} is already in the list of courses. Choose it from the list.", 409, code="course_exists")
    if fetch_dicts(cursor, "SELECT 1 AS found FROM courses WHERE upper(code) = upper(%s)", (code,)):
        raise exists
    try:
        cursor.execute(
            "INSERT INTO courses (code, name, needs_review, created_by) VALUES (%s, %s, true, %s) RETURNING id", (code, name, user_id)
        )
    except UniqueViolation:  # another teacher added it at the same moment
        raise exists
    [course] = cursor.fetchall()
    add_to_log(cursor, "create_course", code, {"course_name": [None, name], "review": [None, "needs review"]})
    return {"id": course[0], "code": code, "name": name}


def read_course(cursor, data: dict, user_id: int) -> tuple[dict, str | None]:
    """
    The course that a class form chose or adds, and the own name of the class. It only has one if the
    teacher typed another name than the one of the course.
    """
    if data.get("new_course") is not None:
        return _create(cursor, data["new_course"], user_id), None
    if type(data.get("course_id")) is not int:
        raise ApiError("Choose a course, or add a new one.")
    # The lock keeps an admin from deleting it before the class is saved
    found = fetch_dicts(cursor, "SELECT id, code, name FROM courses WHERE id = %s FOR SHARE", (data["course_id"],))
    if not found:
        raise ApiError("This course was not found. Refresh the page and choose again.", 404)
    [course] = found
    name = data.get("course_name")
    name = read_text(name, "Course name", NAME_LENGTH) if name else None
    if course["name"] is None and name is None:
        raise ApiError("Enter the name of this course. An administrator still has to choose the official one.")
    return course, None if name == course["name"] else name


def copy_default_links(cursor, class_id: int, course_id: int):
    """Learning outcomes that are the same as a default one of the course get its links. Outcomes that are not active are left out."""
    cursor.execute(
        "INSERT INTO learning_outcome_links (learning_outcome_id, outcome_id) "
        "SELECT DISTINCT lo.id, l.outcome_id FROM learning_outcomes lo "
        "JOIN course_learning_outcomes d ON d.course_id = %s AND d.description = lo.description "
        "JOIN course_learning_outcome_links l ON l.course_learning_outcome_id = d.id "
        "JOIN outcomes o ON o.id = l.outcome_id AND o.is_active WHERE lo.class_id = %s ON CONFLICT DO NOTHING",
        (course_id, class_id)
    )
