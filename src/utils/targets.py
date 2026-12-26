"""
Targets of learning outcomes (LOs): the percentage a student needs to reach one.

The class has one target. An LO without its own target uses it, so changing the target of the
class never touches an LO with its own. Targets are only compared with results. They never
change a score, percentage or final grade, and program outcomes have their own target.
"""
from ..database import db_cursor
from .class_grades import IN_SECTION, lock_section
from .errors import ApiError
from .validation import read_target


def read_targets(cursor, section) -> dict:
    """The target of the class, and every LO with the one it uses. is_own is True for its own target."""
    cursor.execute(
        "SELECT s.outcome_target, l.code, l.description, l.target FROM section s "
        "LEFT JOIN learning_outcome l USING (section_code, subject_code, academic_year, semester) "
        f"WHERE {IN_SECTION} ORDER BY l.code",
        section
    )
    rows = [tuple(row.values()) if isinstance(row, dict) else row for row in cursor.fetchall()]
    if not rows:
        raise ApiError("Section not found.", 404)
    return {
        "class_target": rows[0][0],
        "learning_outcomes": [
            {"code": code, "description": description, "target": class_target if own is None else own, "is_own": own is not None}
            for class_target, code, description, own in rows if code is not None
        ],
    }


def set_class_target(section, target):
    target = read_target(target)
    with db_cursor() as cursor:
        lock_section(cursor, section)
        cursor.execute(f"UPDATE section SET outcome_target = %s WHERE {IN_SECTION}", (target, *section))


def set_outcome_target(section, code, description, target):
    """
    Give an LO its own target, or None to use the one of the class. description is what the
    teacher saw, in case the numbers changed in the meantime.
    """
    if type(code) is not int:
        raise ApiError("Choose a learning outcome.")
    if target is not None:
        target = read_target(target)
    with db_cursor() as cursor:
        lock_section(cursor, section)
        cursor.execute(
            f"UPDATE learning_outcome SET target = %s WHERE {IN_SECTION} AND code = %s AND description = %s",
            (target, *section, code, description)
        )
        if cursor.rowcount == 0:
            raise ApiError("The learning outcomes have changed. Refresh the page and try again.", 409)
