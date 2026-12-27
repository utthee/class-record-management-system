from decimal import Decimal

from ..database import db_cursor
from ..student.model import EMAIL_NOTICE
from ..utils.class_grades import describe, fetch_dicts, find_high_scores, lock_class, lock_enrollment, read_grades
from ..utils.errors import ApiError
from ..utils.grades import average_result
from ..utils.grading_scale import describe_scale
from ..utils.targets import read_targets
from ..utils.validation import read_score


def get_class_record(class_id: int, user_id: int) -> dict:
    with db_cursor(as_dict=True) as cursor:
        # The grades and the scale that is printed with them must be from the same moment
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT id, title, weight, max_score FROM assessments WHERE class_id = %s ORDER BY date_given, title", (class_id,))
        assessments = cursor.fetchall()
        if not assessments:
            return {"class_records": None, "assessments": None}
        cursor.execute(
            f"SELECT st.id, e.id AS enrollment_id, student_number, first_name, last_name, email, {EMAIL_NOTICE} "
            "FROM students st JOIN enrollments e ON e.student_id = st.id WHERE e.class_id = %s "
            "ORDER BY last_name, first_name, student_number",
            (user_id, class_id)
        )
        students = cursor.fetchall()
        grades = read_grades(cursor, class_id)
        grading_scale = describe_scale(cursor, class_id)

    # One row per student with one entry per assessment title. Titles are always
    # in title case, so they never clash with the lowercase keys.
    return {
        "class_records": [
            {**student, **grades[student["id"]].scores, **describe(grades[student["id"]])}
            for student in students if student["id"] in grades
        ] or None,
        "assessments": {
            assessment["title"]: {"id": assessment["id"], "weight": assessment["weight"], "max_score": assessment["max_score"]}
            for assessment in assessments
        },
        "grading_scale": grading_scale,
    }


def save_score(class_id: int, data: dict) -> dict:
    """Save one score. Returns it with the new grade of the student."""
    enrollment_id, assessment_id = data.get("enrollment_id"), data.get("assessment_id")
    if type(enrollment_id) is not int or type(assessment_id) is not int:
        raise ApiError("Choose a student and an assessment.")
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        lock_enrollment(cursor, class_id, enrollment_id)
        cursor.execute("SELECT title, max_score FROM assessments WHERE id = %s AND class_id = %s", (assessment_id, class_id))
        assessment = cursor.fetchone()
        if assessment is None:
            raise ApiError("Student or assessment not found in this class.", 404)

        title, max_score = assessment
        score = read_score(data, max_score)
        # Undoing a change to an old zero puts it back in the review
        needs_review = score == 0 and data.get("needs_review") is True
        cursor.execute(
            "UPDATE scores SET score = %s, needs_review = %s WHERE enrollment_id = %s AND assessment_id = %s",
            (score, needs_review, enrollment_id, assessment_id)
        )
        [result] = read_grades(cursor, class_id, enrollment_id).values()
    return {"score": result.scores[title], **describe(result)}


def review_zeros(class_id: int, answer, items) -> int:
    """
    Record what the teacher decided about old zeros: "keep" makes them real zeros
    and "missing" empties them. Returns how many were still waiting for a review.
    """
    if answer not in ("keep", "missing"):
        raise ApiError("Choose to keep the zeros or mark them as missing.")
    if not isinstance(items, list) or not items or not all(
        isinstance(item, dict) and type(item.get("enrollment_id")) is int and type(item.get("assessment_id")) is int for item in items
    ):
        raise ApiError("Choose at least one score.")

    reviewed = 0
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        for enrollment_id in sorted({item["enrollment_id"] for item in items}):  # always in the same order, so two reviews can't block each other
            lock_enrollment(cursor, class_id, enrollment_id)
        for item in items:
            cursor.execute(
                "UPDATE scores SET score = %s, needs_review = false WHERE enrollment_id = %s AND assessment_id = %s AND needs_review",
                (0 if answer == "keep" else None, item["enrollment_id"], item["assessment_id"])
            )
            reviewed += cursor.rowcount
    return reviewed


def read_outcome_results(cursor, class_id: int) -> dict[int, dict[int, Decimal | None]]:
    """The result of every student, by ID, per number of a learning outcome that has an assessment."""
    outcomes = {}
    for row in fetch_dicts(
        cursor,
        "SELECT lo.number, a.title, a.max_score FROM assessment_learning_outcomes l "
        "JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN assessments a ON a.id = l.assessment_id "
        "WHERE lo.class_id = %s ORDER BY lo.number, a.title",
        (class_id,)
    ):
        outcomes.setdefault(row["number"], {})[row["title"]] = {"max_score": row["max_score"]}
    return {
        student: {number: average_result(result.scores, assessments) for number, assessments in outcomes.items()}
        for student, result in read_grades(cursor, class_id).items()
    }


def get_outcome_results(class_id: int) -> dict:
    """The average result of each student per learning outcome, the targets, and scores that need a correction."""
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute(
            "SELECT st.id, student_number, first_name, last_name FROM students st JOIN enrollments e ON e.student_id = st.id "
            "WHERE e.class_id = %s ORDER BY last_name, first_name, student_number",
            (class_id,)
        )
        students = cursor.fetchall()
        results = read_outcome_results(cursor, class_id)
        targets = read_targets(cursor, class_id)
        high_scores = find_high_scores(cursor, class_id)

    data = [
        {
            **student,
            "total_students": len(students),
            "clo_info": [
                {"learning_outcome_code": number, "average_normalized": None if result is None else float(result)}
                for number, result in results[student["id"]].items()
            ],
        }
        for student in students if student["id"] in results
    ]
    return {"data": data, **targets, "high_scores": high_scores}
