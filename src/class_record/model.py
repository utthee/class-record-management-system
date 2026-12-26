from decimal import Decimal

from ..database import db_cursor, execute_query, FetchMode
from ..student.model import EMAIL_NOTICE
from ..utils.errors import ApiError
from ..utils.grades import average_result
from ..utils.grading_scale import describe_scale
from ..utils.targets import read_targets
from ..utils.validation import read_score
from ..utils.class_grades import IN_SECTION, describe, find_high_scores, lock_section, lock_student, read_grades, recalculate

def get_class_record(*section, user_id: int):
    with db_cursor(as_dict=True) as cursor:
        # The grades and the scale that is printed with them must be from the same moment
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute(
            f"SELECT title, weight, max_score FROM assessment WHERE {IN_SECTION} ORDER BY date_taken, title",
            section
        )
        asmts = cursor.fetchall()
        if not asmts:
            return {'class_records': None, 'assessments': None}

        cursor.execute(
            f"SELECT student_id, first_name, last_name, email, {EMAIL_NOTICE} FROM students st "
            f"JOIN enrolls USING (student_id) WHERE {IN_SECTION} "
            "ORDER BY last_name, first_name, student_id",
            (user_id, *section)
        )
        students = cursor.fetchall()
        grades = read_grades(cursor, section)
        grading_scale = describe_scale(cursor, section)

    # One row per student with one entry per assessment title. Titles are always
    # in title case, so they never clash with the lowercase keys.
    return {
        'class_records': [
            {**student, **grades[student['student_id']].scores, **describe(grades[student['student_id']])}
            for student in students if student['student_id'] in grades
        ] or None,
        'assessments': {
            a['title']: {'weight': a['weight'], 'max_score': a['max_score']}
            for a in asmts
        },
        'grading_scale': grading_scale
    }

def update_class_record(*section, asmt_title: str, data: dict, student_id: str) -> dict:
    """Save one score and the student's new percentage. Returns what was saved."""
    with db_cursor() as cursor:
        lock_section(cursor, section)
        lock_student(cursor, section, student_id)
        cursor.execute(f"SELECT max_score FROM assessment WHERE {IN_SECTION} AND title = %s", (*section, asmt_title))
        assessment = cursor.fetchone()
        if assessment is None:
            raise ApiError("Student or assessment not found in this section.", 404)

        score = read_score(data, max_score=assessment[0])
        # Undoing a change to an old zero puts it back in the review
        needs_review = score == 0 and data.get("needs_review") is True
        cursor.execute(
            f"UPDATE takes SET score = %s, needs_review = %s WHERE {IN_SECTION} AND student_id = %s AND title = %s",
            (score, needs_review, *section, student_id, asmt_title)
        )
        result = recalculate(cursor, section, student_id)[student_id]
    return {"score": result.scores[asmt_title], **describe(result)}

def review_zeros(*section, answer: str, items: list[dict]) -> int:
    """
    Record what the teacher decided about old zeros: "keep" makes them real zeros
    and "missing" empties them. Returns how many were still waiting for a review.
    """
    if answer not in ("keep", "missing"):
        raise ApiError("Choose to keep the zeros or mark them as missing.")
    if not isinstance(items, list) or not items or not all(
        isinstance(item, dict) and isinstance(item.get("student_id"), str) and isinstance(item.get("title"), str)
        for item in items
    ):
        raise ApiError("Choose at least one score.")

    students = sorted({item["student_id"] for item in items})
    reviewed = 0
    with db_cursor() as cursor:
        lock_section(cursor, section)
        for student_id in students:  # always in the same order, so two reviews can't block each other
            lock_student(cursor, section, student_id)
        for item in items:
            cursor.execute(
                f"UPDATE takes SET score = %s, needs_review = false WHERE {IN_SECTION} "
                "AND student_id = %s AND title = %s AND needs_review",
                (0 if answer == "keep" else None, *section, item["student_id"], item["title"])
            )
            reviewed += cursor.rowcount
        for student_id in students:
            recalculate(cursor, section, student_id)
    return reviewed

def get_clo(section_code, subject_code, academic_year, semester):
    return execute_query(
        "SELECT * FROM learning_outcome WHERE "
        "section_code = %s AND "
        "subject_code = %s AND "
        "academic_year = %s AND "
        "semester = %s",
        params=(section_code, subject_code, academic_year, semester),
        fetch=FetchMode.ALL,
        as_dict=True
    )

def read_outcome_results(cursor, section) -> dict[str, dict[int, Decimal | None]]:
    """The result of every student per learning outcome that has an assessment."""
    # A dictionary cursor and a plain one both work
    cursor.execute(
        f"SELECT learning_outcome_code, title, max_score FROM assessment_learning_outcome "
        f"JOIN assessment USING (title, section_code, subject_code, academic_year, semester) WHERE {IN_SECTION} "
        "ORDER BY learning_outcome_code, title",
        section
    )
    outcomes = {}
    for row in cursor.fetchall():
        code, title, max_score = row.values() if isinstance(row, dict) else row
        outcomes.setdefault(code, {})[title] = {'max_score': max_score}
    return {
        student: {code: average_result(result.scores, assessments) for code, assessments in outcomes.items()}
        for student, result in read_grades(cursor, section).items()
    }

def get_data_for_achievement(*section) -> dict:
    """The average result of each student per learning outcome, the targets, and scores that need a correction."""
    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            "SELECT student_id, first_name, last_name FROM students "
            f"JOIN enrolls USING (student_id) WHERE {IN_SECTION} ORDER BY last_name, first_name, student_id",
            section
        )
        students = cursor.fetchall()
        results = read_outcome_results(cursor, section)
        targets = read_targets(cursor, section)
        high_scores = find_high_scores(cursor, section)

    data = [
        {
            **student,
            'total_students': len(students),
            'clo_info': [
                {'learning_outcome_code': code, 'average_normalized': None if result is None else float(result)}
                for code, result in results[student['student_id']].items()
            ]
        }
        for student in students if student['student_id'] in results
    ]
    return {'data': data, **targets, 'high_scores': high_scores}
