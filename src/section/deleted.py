"""
Deleted classes. A class is only marked as deleted, so nothing in it is lost and it can be
restored exactly as it was. get_owned_section and lock_section treat it as not found.
"""
from ..database import FetchMode, db_cursor, execute_query
from ..utils.change_log import add_to_log
from ..utils.class_grades import IN_SECTION, lock_section
from ..utils.errors import ApiError

SEMESTERS = {"1": "1st Semester", "2": "2nd Semester", "3": "Summer Term"}

# How much a class has. A missing score is not counted
CONTENTS = ", ".join(
    f"(SELECT count(*) FROM {table} t WHERE (t.section_code, t.subject_code, t.academic_year, t.semester) = "
    f"(section.section_code, section.subject_code, section.academic_year, section.semester){extra}) AS {name}"
    for table, name, extra in (
        ("enrolls", "student_count", ""), ("assessment", "assessment_count", ""), ("takes", "score_count", " AND t.score IS NOT NULL"),
    )
)


def label(section) -> str:
    section_code, subject_code, academic_year, semester = section
    return f"{subject_code} {section_code}, {SEMESTERS[str(semester)]} {academic_year}"


def get_contents(section) -> dict:
    """What the teacher is about to delete."""
    return execute_query(f"SELECT {CONTENTS} FROM section WHERE {IN_SECTION}", section, FetchMode.ONE, as_dict=True)


def get_deleted_sections(user_id: int) -> list[dict]:
    rows = execute_query(
        f"SELECT section_code, subject_code, academic_year, semester, subject_name, deleted_at, {CONTENTS} "
        "FROM section WHERE user_id = %s AND deleted_at IS NOT NULL ORDER BY deleted_at DESC, subject_code, section_code",
        (user_id,), FetchMode.ALL, as_dict=True
    )
    return [{**row, "semester": SEMESTERS[str(row["semester"])], "deleted_at": row["deleted_at"].isoformat()} for row in rows]


def delete_section(section, typed_code):
    """typed_code is what the teacher typed to confirm it."""
    if not isinstance(typed_code, str) or typed_code.strip() != section[0].strip():
        raise ApiError(f"Type the section code {section[0]} to delete this class.")
    with db_cursor() as cursor:
        # Waits for scores that are being saved. Later ones find no class
        lock_section(cursor, section, exclusive=True)
        cursor.execute(f"UPDATE section SET deleted_at = now() WHERE {IN_SECTION}", section)
        add_to_log(cursor, "delete_class", label(section), {"class_status": ["active", "deleted"]})


def restore_section(section, user_id: int):
    with db_cursor() as cursor:
        cursor.execute(
            f"UPDATE section SET deleted_at = NULL WHERE {IN_SECTION} AND user_id = %s AND deleted_at IS NOT NULL",
            (*section, user_id)
        )
        # The same answer for a class of someone else
        if cursor.rowcount == 0:
            raise ApiError("This class is not in your deleted classes.", 404)
        add_to_log(cursor, "restore_class", label(section), {"class_status": ["deleted", "active"]})


def already_exists(section, user_id: int, message: str) -> ApiError:
    """The error for a class with the same codes and term. A deleted one can be restored instead."""
    own_deleted = execute_query(
        f"SELECT 1 FROM section WHERE {IN_SECTION} AND user_id = %s AND deleted_at IS NOT NULL",
        (*section, user_id), FetchMode.ONE
    )
    if own_deleted:
        return ApiError(f"{label(section)} is in your deleted classes. Restore it, or change the section or the term.", 409, code="deleted_class")
    return ApiError(message, 409)
