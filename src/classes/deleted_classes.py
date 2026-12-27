"""
Deleted classes. A class is only marked as deleted, so nothing in it is lost and it can be
restored exactly as it was. The access check and lock_class treat it as not found.
"""
from ..database import FetchMode, db_cursor, execute_query
from ..grades.class_grades import get_class_info, lock_class
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .class_fields import CLASS_FIELDS, CLASSES, class_label, with_semester_name

# How much a class has. A missing score is not counted
CONTENTS = (
    "(SELECT count(*) FROM enrollments e WHERE e.class_id = cl.id) AS student_count, "
    "(SELECT count(*) FROM assessments a WHERE a.class_id = cl.id) AS assessment_count, "
    "(SELECT count(s.score) FROM assessments a JOIN scores s ON s.assessment_id = a.id WHERE a.class_id = cl.id) AS score_count, "
    "(SELECT count(*) FROM attendance_sessions s WHERE s.class_id = cl.id) AS session_count"
)


def get_contents(class_id: int) -> dict:
    """What the teacher is about to delete."""
    return execute_query(f"SELECT {CONTENTS} FROM classes cl WHERE id = %s", (class_id,), FetchMode.ONE, as_dict=True)


def get_deleted_classes(user_id: int) -> list[dict]:
    rows = execute_query(
        f"SELECT {CLASS_FIELDS}, cl.deleted_at, {CONTENTS} FROM {CLASSES} "
        "WHERE cl.teacher_id = %s AND cl.deleted_at IS NOT NULL ORDER BY cl.deleted_at DESC, c.code, cl.section_code",
        (user_id,), FetchMode.ALL, as_dict=True
    )
    return [{**with_semester_name(row), "deleted_at": row["deleted_at"].isoformat()} for row in rows]


def delete_class(class_id: int, typed_code):
    """typed_code is what the teacher typed to confirm it."""
    with db_cursor() as cursor:
        # Waits for scores that are being saved. Later ones find no class
        lock_class(cursor, class_id, exclusive=True)
        info = get_class_info(cursor, class_id)
        if not isinstance(typed_code, str) or typed_code.strip() != info["section_code"].strip():
            raise ApiError(f"Type the section code {info['section_code']} to delete this class.")
        cursor.execute("UPDATE classes SET deleted_at = now() WHERE id = %s", (class_id,))
        add_to_log(cursor, "delete_class", class_label(info), {"class_status": ["active", "deleted"]})


def restore_class(class_id: int):
    with db_cursor() as cursor:
        cursor.execute("UPDATE classes SET deleted_at = NULL WHERE id = %s AND deleted_at IS NOT NULL", (class_id,))
        if cursor.rowcount == 0:  # restored in another tab just now
            raise ApiError("This class is not in your deleted classes.", 404)
        add_to_log(cursor, "restore_class", class_label(get_class_info(cursor, class_id)), {"class_status": ["deleted", "active"]})
