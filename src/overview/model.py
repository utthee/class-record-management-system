"""
How a class is doing, and what needs the attention of the teacher. This only counts and averages the results
that the other pages show. The rules for them are in grade_rules.py and attendance_rules.py.
"""
from collections import Counter
from collections.abc import Iterable
from datetime import date
from fractions import Fraction

from ..attendance.model import read_settings, read_students
from ..database import db_cursor
from ..grades.class_grades import StudentScores, fetch_dicts, find_high_scores, read_categories, read_grades
from ..grades.grade_rules import FAILING_GRADE, PASSING_GRADES, round_half_up
from ..grades.model import add_class_results, read_outcome_results
from ..outcomes.targets import read_targets

WARNINGS = ("over", "at", "near")  # the most absences first


def get_overview(class_id: int, today: date | None = None) -> dict:
    with db_cursor() as cursor:
        # Every number must be from the same moment
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        assessments = fetch_dicts(cursor, "SELECT id, title, date_given FROM assessments WHERE class_id = %s AND is_counted ORDER BY date_given, title", (class_id,))
        [totals] = fetch_dicts(
            cursor,
            "SELECT (SELECT count(*) FROM assessments WHERE class_id = %(id)s) AS assessments, "
            "EXISTS (SELECT 1 FROM scores WHERE class_id = %(id)s AND score IS NOT NULL) AS has_scores", {"id": class_id}
        )
        linked = fetch_dicts(
            cursor,
            "SELECT learning_outcome_id, count(*) AS number FROM assessment_learning_outcomes l JOIN assessments a ON a.id = l.assessment_id "
            "WHERE a.class_id = %s AND a.is_counted GROUP BY 1", (class_id,)
        )
        categories = read_categories(cursor, class_id)
        grades = read_grades(cursor, class_id)
        lo_results = read_outcome_results(cursor, class_id, grades)
        targets = read_targets(cursor, class_id)
        high_scores = find_high_scores(cursor, class_id)
        students, settings = read_students(cursor, class_id), read_settings(cursor, class_id)

    results = list(grades.values())
    numbers = {row["learning_outcome_id"]: row["number"] for row in linked}
    past = [item for item in assessments if item["date_given"] <= (today or date.today())]
    return {
        "students": len(students),
        **totals,
        "categories": [{**category, "average": _average(result.category_results[category["id"]] for result in results)} for category in categories],
        "results": {**_count(results), "attendance_rate": _average(Fraction(student["rate"]) / 100 for student in students if student["rate"] is not None)},
        "grades": _count_grades(results),
        "class_target": targets["class_target"],
        "learning_outcomes": [
            {**outcome, "assessments": numbers.get(outcome["id"], 0)} for outcome in add_class_results(targets["learning_outcomes"], list(lo_results.values()))
        ],
        # Work with a date after today is not late, but it still keeps grades incomplete
        "upcoming": len(assessments) - len(past),
        "waiting": sorted({name for result in results for name in result.grade.waiting}),
        "attention": {
            "missing": _find_missing(past, results),
            "absences": {"limit": settings["absence_limit"], "students": _find_absences(students)},
            "high_scores": _find_high_scores(high_scores, students),
            "old_zeros": sum(len(result.needs_review) for result in results),
        },
    }


def _average(values: Iterable[Fraction | None]) -> str | None:
    """The average as a percentage, where 1 is 100%. A student without a result is left out, and never counts as 0."""
    found = [value for value in values if value is not None]
    return str(round_half_up(sum(found) / len(found) * 100)) if found else None


def _count(results: list[StudentScores]) -> dict:
    """
    Incomplete students count in the average, passing and failing with their grade so far. The page calls these numbers
    "so far" while there is anybody incomplete. A student without any result is only in incomplete.
    """
    current = [result.grade.final_grade for result in results if result.grade.final_grade is not None]
    failing = current.count(FAILING_GRADE)
    return {
        "average": _average(None if result.grade.percentage is None else Fraction(result.grade.percentage) / 100 for result in results),
        "passing": len(current) - failing,
        "failing": failing,
        "incomplete": sum(result.grade.is_incomplete for result in results),
    }


def _count_grades(results: list[StudentScores]) -> list[dict]:
    """How many students have each final grade, and how many incomplete ones have it only so far."""
    found = Counter((result.grade.final_grade, result.grade.is_incomplete) for result in results)
    return [{"final_grade": grade, "students": found[grade, False], "so_far": found[grade, True]} for grade in (*PASSING_GRADES, FAILING_GRADE)]


def _find_missing(assessments: list[dict], results: list[StudentScores]) -> list[dict]:
    found = [{"id": item["id"], "title": item["title"], "students": sum(result.scores.get(item["title"]) is None for result in results)} for item in assessments]
    return [item for item in found if item["students"]]


def _find_absences(students: list[dict]) -> list[dict]:
    found = [
        {"name": f"{student['first_name']} {student['last_name']}", "absent": student["absent"], "warning": student["warning"]}
        for student in students if student["warning"]
    ]
    return sorted(found, key=lambda student: WARNINGS.index(student["warning"]))


def _find_high_scores(scores: list[dict], students: list[dict]) -> list[dict]:
    by_number = {student["student_number"]: student for student in students}
    return [
        {
            "enrollment_id": (student := by_number[row["student_number"]])["enrollment_id"], "name": f"{student['first_name']} {student['last_name']}",
            "title": row["title"], "score": row["score"], "max_score": row["max_score"],
        } for row in scores
    ]
