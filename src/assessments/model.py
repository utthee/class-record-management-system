from psycopg2.errors import ForeignKeyViolation, UniqueViolation

from ..database import db_cursor
from ..grades.class_grades import fetch_dicts, lock_class, read_categories
from ..utils.errors import ApiError
from .categories import confirm_grades, log_place, read_all_grades, read_place, read_shares

# The database refuses a learning outcome of another class, see assessment_learning_outcomes


def get_assessments(class_id: int) -> dict:
    """The assessments of a class and its categories. share is how much of the final grade one is: 0.08 for about 8%."""
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT id, number AS code, description FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
        learning_outcomes = cursor.fetchall()
        cursor.execute(
            "SELECT id, title, description, type, date_given, max_score, category_id, is_counted, "
            "(SELECT array_agg(lo.id ORDER BY lo.number) FROM assessment_learning_outcomes l "
            "JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id WHERE l.assessment_id = a.id) AS learning_outcome_ids "
            "FROM assessments a WHERE class_id = %s ORDER BY date_given DESC, title",
            (class_id,)
        )
        assessments = cursor.fetchall()
        categories, shares = read_categories(cursor, class_id), read_shares(cursor, class_id)
    return {
        "assessments": [
            {**assessment, "date_given": assessment["date_given"].isoformat(), "share": shares.get(assessment["title"], 0)} for assessment in assessments
        ],
        "categories": categories,
        "learning_outcomes": learning_outcomes,
    }


def _link_learning_outcomes(cursor, class_id, assessment_id, learning_outcome_ids):
    try:
        cursor.executemany(
            "INSERT INTO assessment_learning_outcomes (assessment_id, learning_outcome_id, class_id) VALUES (%s, %s, %s)",
            [(assessment_id, learning_outcome_id, class_id) for learning_outcome_id in sorted(set(learning_outcome_ids))]
        )
    except ForeignKeyViolation:
        raise ApiError("Choose a learning outcome from the list.")


def _check_lower_max_score(cursor, class_id, assessment_id, max_score):
    """Lowering the highest score must not leave saved scores above it."""
    cursor.execute("SELECT max_score FROM assessments WHERE id = %s AND class_id = %s", (assessment_id, class_id))
    current = cursor.fetchone()
    if current is None:
        raise ApiError("Assessment not found", 404)
    if max_score >= current[0]:
        return
    cursor.execute("SELECT count(*), max(score) FROM scores WHERE assessment_id = %s AND score > %s", (assessment_id, max_score))
    count, highest = cursor.fetchone()
    if count:
        scores = "1 saved score is" if count == 1 else f"{count} saved scores are"
        raise ApiError(f"The highest score can't be {max_score}, because {scores} above it (up to {float(highest):g}). Change the scores first.", 409)


def _check_title(cursor, class_id, title, assessment_id=None):
    """"SQL quiz" and "SQL Quiz" would be hard to tell apart. The class is locked, so no other one can be added now."""
    cursor.execute("SELECT 1 FROM assessments WHERE class_id = %s AND lower(title) = lower(%s) AND id IS DISTINCT FROM %s", (class_id, title, assessment_id))
    if cursor.fetchone():
        raise ApiError("This assessment title already exists", 409)


def add_assessment(class_id: int, details: dict, learning_outcome_ids: list[int], data: dict):
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id, exclusive=True)
            _check_title(cursor, class_id, details["title"])
            cursor.execute(
                "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id, is_counted) "
                "VALUES (%(class_id)s, %(title)s, %(description)s, %(type)s, %(date_given)s, %(max_score)s, %(category_id)s, %(is_counted)s) RETURNING id",
                {**details, **read_place(cursor, class_id, data), "class_id": class_id}
            )
            _link_learning_outcomes(cursor, class_id, cursor.fetchone()[0], learning_outcome_ids)
    except UniqueViolation:
        raise ApiError("This assessment title already exists", 409)


def edit_assessment(class_id: int, assessment_id: int, details: dict, learning_outcome_ids: list[int], data: dict):
    """Moving it to another category needs the token of the old and new grades, see confirm_grades."""
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id, exclusive=True)
            _check_lower_max_score(cursor, class_id, assessment_id, details["max_score"])
            _check_title(cursor, class_id, details["title"], assessment_id)
            [old] = fetch_dicts(cursor, "SELECT category_id, is_counted FROM assessments WHERE id = %s", (assessment_id,))
            place, before = read_place(cursor, class_id, data), read_all_grades(cursor, class_id)
            cursor.execute(
                "UPDATE assessments SET title = %(title)s, description = %(description)s, type = %(type)s, "
                "date_given = %(date_given)s, max_score = %(max_score)s, category_id = %(category_id)s, is_counted = %(is_counted)s WHERE id = %(id)s",
                {**details, **place, "id": assessment_id}
            )
            cursor.execute("DELETE FROM assessment_learning_outcomes WHERE assessment_id = %s", (assessment_id,))
            _link_learning_outcomes(cursor, class_id, assessment_id, learning_outcome_ids)
            if place != old:
                confirm_grades(cursor, class_id, before, data.get("token"), always=place["category_id"] != old["category_id"])
                log_place(cursor, class_id, details["title"], old, place)
    except UniqueViolation:
        raise ApiError("This assessment title already exists", 409)


def delete_assessment(class_id: int, assessment_id: int):
    """The teacher confirmed that its scores go too. The database refuses to remove scores on its own."""
    with db_cursor() as cursor:
        lock_class(cursor, class_id, exclusive=True)
        cursor.execute("DELETE FROM scores WHERE assessment_id = %s AND class_id = %s", (assessment_id, class_id))
        cursor.execute("DELETE FROM assessments WHERE id = %s AND class_id = %s", (assessment_id, class_id))
        if cursor.rowcount == 0:
            raise ApiError("Assessment not found", 404)


def change_categories(class_id: int, change, data: dict):
    """change is save_categories or merge_categories."""
    with db_cursor() as cursor:
        lock_class(cursor, class_id, exclusive=True)
        change(cursor, class_id, data)
