"""
Targets of learning outcomes (LOs): the percentage a student needs to reach one.

The class has one target. An LO without its own target uses it, so changing the target of the
class never touches an LO with its own. Targets are only compared with results. They never
change a score, percentage or final grade, and program outcomes have their own target.
"""
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts, lock_class
from ..utils.errors import ApiError
from ..utils.validation import read_target


def read_targets(cursor, class_id: int) -> dict:
    """The target of the class, and every LO with the one it uses. is_own is True for its own target."""
    [found] = fetch_dicts(cursor, "SELECT outcome_target FROM classes WHERE id = %s", (class_id,))
    class_target = found["outcome_target"]
    rows = fetch_dicts(cursor, "SELECT id, number AS code, description, target FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
    return {
        "class_target": class_target,
        "learning_outcomes": [
            {**row, "target": class_target if row["target"] is None else row["target"], "is_own": row["target"] is not None} for row in rows
        ],
    }


def set_class_target(class_id: int, target):
    target = read_target(target)
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        cursor.execute("UPDATE classes SET outcome_target = %s WHERE id = %s", (target, class_id))


def set_outcome_target(class_id: int, learning_outcome_id: int, target):
    """Give an LO its own target, or None to use the one of the class."""
    if target is not None:
        target = read_target(target)
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        cursor.execute("UPDATE learning_outcomes SET target = %s WHERE id = %s AND class_id = %s", (target, learning_outcome_id, class_id))
        if cursor.rowcount == 0:
            raise ApiError("This learning outcome was not found. Refresh the page and try again.", 404)
