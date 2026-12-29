"""Applies the grade rules in grade_rules.py to the scores of one class in the database."""
from fractions import Fraction
from typing import NamedTuple

from ..attendance.attendance_rules import Attendance
from ..classes.class_fields import CLASS_FIELDS, CLASSES, class_label
from ..utils.errors import ApiError
from .grade_rules import INCOMPLETE, Grade, compute_grade, find_category_results, round_half_up


class StudentScores(NamedTuple):
    scores: dict[str, float | None]  # by the title of the assessment
    needs_review: list[str]  # titles of old zeros that may be missing scores
    grade: Grade
    category_results: dict[int, Fraction | None]  # by the ID of the category, where 1 is 100%
    attendance: Attendance | None = None  # only if it counts in the grade


def fetch_dicts(cursor, query, params=()) -> list[dict]:
    """A plain cursor returns tuples and a dictionary cursor returns dictionaries. This always returns dictionaries."""
    cursor.execute(query, params)
    names = [column.name for column in cursor.description]
    return [dict(row) if isinstance(row, dict) else dict(zip(names, row)) for row in cursor.fetchall()]


def lock_class(cursor, class_id: int, exclusive: bool = False):
    """
    Lock a class until the transaction ends. Saving scores shares the lock, so many
    can be saved at once. Changing assessments needs the class for itself.
    """
    cursor.execute(
        # If the class is deleted while this waits, it is not found anymore
        f"SELECT 1 AS found FROM classes WHERE id = %s AND deleted_at IS NULL FOR {'UPDATE' if exclusive else 'SHARE'}",
        (class_id,)
    )
    if cursor.fetchone() is None:
        raise ApiError("Class not found.", 404)


def lock_enrollment(cursor, class_id: int, enrollment_id):
    """Make a second save for the same student wait until the first one is finished."""
    cursor.execute("SELECT 1 FROM enrollments WHERE id = %s AND class_id = %s FOR UPDATE", (enrollment_id, class_id))
    if cursor.fetchone() is None:
        raise ApiError("Student or assessment not found in this class.", 404)


def get_class_info(cursor, class_id: int) -> dict:
    [found] = fetch_dicts(cursor, f"SELECT {CLASS_FIELDS} FROM {CLASSES} WHERE cl.id = %s", (class_id,))
    return found


def get_class_label(cursor, class_id: int) -> str:
    return class_label(get_class_info(cursor, class_id))


def read_categories(cursor, class_id: int) -> list[dict]:
    return fetch_dicts(cursor, "SELECT id, name, weight, counting, is_attendance FROM grade_categories WHERE class_id = %s ORDER BY display_order, id", (class_id,))


def read_counted(cursor, class_id: int) -> tuple[dict[str, dict], dict[int, dict]]:
    """What a grade is computed from: the assessments that count, by title, and the categories, by ID."""
    assessments = fetch_dicts(
        cursor, "SELECT title, max_score, category_id FROM assessments WHERE class_id = %s AND is_counted ORDER BY date_given, title", (class_id,)
    )
    return {row["title"]: row for row in assessments}, {row["id"]: row for row in read_categories(cursor, class_id)}


def read_attendance(cursor, class_id: int) -> dict[int, Attendance]:
    """How often every student has each status, by the ID of the student."""
    return {
        row.pop("student_id"): Attendance(**row) for row in fetch_dicts(
            cursor,
            "SELECT e.student_id, cl.late_percent, count(*) FILTER (WHERE status = 'present') AS present, count(*) FILTER (WHERE status = 'late') AS late, "
            "count(*) FILTER (WHERE status = 'absent') AS absent, count(*) FILTER (WHERE status = 'excused') AS excused "
            "FROM classes cl JOIN enrollments e ON e.class_id = cl.id LEFT JOIN attendance_marks m ON m.enrollment_id = e.id WHERE cl.id = %s GROUP BY 1, 2", (class_id,)
        )
    }


def read_scores(cursor, class_id: int, enrollment_id: int | None = None) -> dict[int, tuple[dict, list[str]]]:
    """The scores of every student by title, and the titles of old zeros to review, by the ID of the student."""
    students = {}
    for row in fetch_dicts(
        cursor,
        "SELECT e.student_id, a.title, s.score, s.needs_review FROM enrollments e "
        "LEFT JOIN scores s ON s.enrollment_id = e.id LEFT JOIN assessments a ON a.id = s.assessment_id "
        "WHERE e.class_id = %s AND e.id = COALESCE(%s, e.id) ORDER BY a.title",
        (class_id, enrollment_id)
    ):
        scores, needs_review = students.setdefault(row["student_id"], ({}, []))
        if row["title"] is not None:
            scores[row["title"]] = row["score"]
        if row["needs_review"]:
            needs_review.append(row["title"])
    return students


def read_grades(cursor, class_id: int, enrollment_id: int | None = None) -> dict[int, StudentScores]:
    """
    Compute the grade of every student in a class, or of one enrollment. The result is by the ID of the
    student. Percentages and final grades are never stored. They always follow from the scores and the
    grading scale of the class.
    """
    found = fetch_dicts(cursor, "SELECT grading_scale FROM classes WHERE id = %s", (class_id,))
    if not found:
        return {}
    scale = found[0]["grading_scale"]
    assessments, categories = read_counted(cursor, class_id)
    attendance = read_attendance(cursor, class_id) if any(category["is_attendance"] for category in categories.values()) else {}
    return {
        student: StudentScores(
            scores, needs_review, compute_grade(scores, assessments, scale, categories, attendance.get(student)),
            find_category_results(scores, assessments, categories, attendance.get(student)), attendance.get(student)
        )
        for student, (scores, needs_review) in read_scores(cursor, class_id, enrollment_id).items()
    }


def find_high_scores(cursor, class_id: int) -> list[dict]:
    """
    Saved scores above the highest score of their assessment. New ones are refused, but the first
    versions of the app did not check this. They still count, so results can be above 100%.
    They are never lowered here, because only the teacher knows the right score.
    """
    return fetch_dicts(
        cursor,
        "SELECT st.student_number, a.title, s.score, a.max_score, "
        "ARRAY(SELECT lo.number FROM assessment_learning_outcomes l JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id "
        "WHERE l.assessment_id = a.id AND a.is_counted ORDER BY 1) AS learning_outcomes "
        "FROM assessments a JOIN scores s ON s.assessment_id = a.id JOIN enrollments e ON e.id = s.enrollment_id "
        "JOIN students st ON st.id = e.student_id "
        "WHERE a.class_id = %s AND s.score > a.max_score ORDER BY a.date_given, a.title, st.student_number",
        (class_id,)
    )


def describe_grade(grade: Grade) -> dict:
    """
    The grade as people see it. While counted work is missing, the final grade is INC, and the current one
    is only the grade so far. Everything is text, so 80.00 keeps its zeros.
    """
    percentage, current = (None if value is None else str(value) for value in (grade.percentage, grade.final_grade))
    return {
        "percentage": percentage,  # also only so far, if it is incomplete
        "final_grade": INCOMPLETE if grade.is_incomplete else current,
        "grade_so_far": current if grade.is_incomplete else None,
        "is_incomplete": grade.is_incomplete,
    }


def describe(result: StudentScores) -> dict:
    """The grade as it is sent to the browser."""
    return {
        **describe_grade(result.grade), "missing": list(result.grade.missing), "waiting": list(result.grade.waiting), "needs_review": result.needs_review,
        "category_results": {key: None if value is None else str(round_half_up(value * 100)) for key, value in result.category_results.items()},
        "attendance": result.attendance and describe_attendance(result.attendance),
    }


def describe_attendance(attendance: Attendance) -> dict:
    """The result in the attendance category. It is empty without a mark, and if the student was only excused."""
    return {"percentage": None if attendance.result is None else str(round_half_up(attendance.result * 100)), "is_marked": attendance.is_marked}


# ---- For the commands

def all_classes(cursor) -> list[dict]:
    """Without deleted classes."""
    return fetch_dicts(
        cursor,
        f"SELECT {CLASS_FIELDS} FROM {CLASSES} WHERE cl.deleted_at IS NULL ORDER BY t.academic_year DESC, t.semester DESC, c.code, cl.section_code"
    )
