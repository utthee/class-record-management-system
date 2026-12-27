from psycopg2.errors import ForeignKeyViolation, UniqueViolation

from ..database import db_cursor
from ..utils.class_grades import lock_class
from ..utils.errors import ApiError

# The database refuses a learning outcome of another class, see assessment_learning_outcomes


def get_assessments(class_id: int) -> dict:
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SELECT id, number AS code, description FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
        learning_outcomes = cursor.fetchall()
        cursor.execute(
            "SELECT id, title, description, type, date_given, max_score, weight, "
            "(SELECT array_agg(lo.id ORDER BY lo.number) FROM assessment_learning_outcomes l "
            "JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id WHERE l.assessment_id = a.id) AS learning_outcome_ids "
            "FROM assessments a WHERE class_id = %s ORDER BY date_given DESC, title",
            (class_id,)
        )
        assessments = cursor.fetchall()
    return {
        "assessments": [{**assessment, "date_given": assessment["date_given"].isoformat()} for assessment in assessments],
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


def add_assessment(class_id: int, details: dict, learning_outcome_ids: list[int]):
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id, exclusive=True)
            cursor.execute(
                "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, weight) "
                "VALUES (%(class_id)s, %(title)s, %(description)s, %(type)s, %(date_given)s, %(max_score)s, %(weight)s) RETURNING id",
                {**details, "class_id": class_id}
            )
            _link_learning_outcomes(cursor, class_id, cursor.fetchone()[0], learning_outcome_ids)
    except UniqueViolation:
        raise ApiError("This assessment title already exists", 409)


def edit_assessment(class_id: int, assessment_id: int, details: dict, learning_outcome_ids: list[int]):
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id, exclusive=True)
            _check_lower_max_score(cursor, class_id, assessment_id, details["max_score"])
            cursor.execute(
                "UPDATE assessments SET title = %(title)s, description = %(description)s, type = %(type)s, "
                "date_given = %(date_given)s, max_score = %(max_score)s, weight = %(weight)s WHERE id = %(id)s",
                {**details, "id": assessment_id}
            )
            cursor.execute("DELETE FROM assessment_learning_outcomes WHERE assessment_id = %s", (assessment_id,))
            _link_learning_outcomes(cursor, class_id, assessment_id, learning_outcome_ids)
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
