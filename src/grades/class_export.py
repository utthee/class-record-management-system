"""
What "Export to Excel" puts in the file, see class_workbook.py for how it looks. Everything is read at
one moment, and comes from the same functions as the pages of the app, so the numbers are the same.
"""
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal

from ..classes.class_fields import SEMESTERS
from ..database import db_cursor
from ..outcomes.class_outcomes import read_class_outcomes
from ..outcomes.targets import read_targets
from ..utils.errors import ApiError
from .class_grades import fetch_dicts, find_high_scores, get_class_info, read_categories, read_counted, read_grades
from .class_workbook import build_workbook
from .grade_rules import FAILING_GRADE, PASSING_GRADES, find_shares
from .grading_scale import plain
from .model import read_outcome_results


def export_class(class_id: int) -> tuple[str, bytes]:
    """The name and the content of the Excel file."""
    data = read_class(class_id)
    return file_name(data["class"]), build_workbook(data)


def file_name(info: dict) -> str:
    """Such as CSC181_CS3_2026-2027_1st-Semester.xlsx, with only characters that every computer allows."""
    parts = (info["course_code"], info["section_code"], info["academic_year"], info["semester"])
    plain_parts = (unicodedata.normalize("NFKD", part).encode("ascii", "ignore").decode() for part in parts)
    cleaned = (re.sub(r"[^A-Za-z0-9.]+", "-", part).strip("-.") for part in plain_parts)
    return "_".join(part for part in cleaned if part) + ".xlsx"


def read_class(class_id: int) -> dict:
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        info = get_class_info(cursor, class_id)
        [details] = fetch_dicts(
            cursor, "SELECT grading_scale, COALESCE(u.name, u.email) AS teacher FROM classes cl JOIN users u ON u.id = cl.teacher_id WHERE cl.id = %s", (class_id,)
        )
        assessments = fetch_dicts(
            cursor, "SELECT id, title, max_score, category_id, is_counted FROM assessments WHERE class_id = %s ORDER BY date_given, title", (class_id,)
        )
        students = fetch_dicts(
            cursor,
            "SELECT st.id, student_number, first_name, last_name, p.code AS program FROM students st JOIN enrollments e ON e.student_id = st.id "
            "LEFT JOIN programs p ON p.id = st.program_id WHERE e.class_id = %s", (class_id,)
        )
        if not assessments or not students:
            raise ApiError("This class has no grades to export yet.", 409)
        grades = read_grades(cursor, class_id)
        shares = find_shares(*read_counted(cursor, class_id))
        categories = [
            {**category, "assessments": [
                {**item, "share": shares.get(item["title"])} for item in assessments if item["category_id"] == category["id"]
            ]}
            for category in read_categories(cursor, class_id)
        ]
        high_scores = {(row["student_number"], row["title"]) for row in find_high_scores(cursor, class_id)}
        lo_results = read_outcome_results(cursor, class_id)
        learning_outcomes = read_targets(cursor, class_id)["learning_outcomes"]
        class_outcomes = read_class_outcomes(cursor, class_id)

    students = [{**student, "result": grades[student["id"]], "outcomes": lo_results[student["id"]]} for student in sorted(students, key=_by_name)]
    return {
        "class": {**info, "semester": SEMESTERS[info["semester"]], "teacher": details["teacher"]},
        "categories": categories,
        "students": students,
        "high_scores": high_scores,
        "scale": _count_grades(details["grading_scale"], students),
        "learning_outcomes": [_sum_up(outcome, students) for outcome in learning_outcomes],
        "class_outcomes": class_outcomes,
    }


def _by_name(student: dict) -> tuple:
    """The order of the Grades page, where capitals and accents only matter if everything else is the same."""
    names = (student["last_name"], student["first_name"])
    return *(unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().casefold() for name in names), *names, student["student_number"]


def _count_grades(scale, students: list[dict]) -> list[dict]:
    """Every final grade with its percentages, and how many students have it."""
    ranges = [f"{plain(scale[0])} and up"]
    for lowest, better in zip(scale[1:], scale):
        highest = better - Decimal("0.01")
        ranges.append(plain(lowest) if highest == lowest else f"{plain(lowest)} to {plain(highest)}")
    found = [student["result"].grade.final_grade for student in students]
    grades = zip((*PASSING_GRADES, FAILING_GRADE), (*ranges, f"Below {plain(scale[-1])}"), strict=True)
    return [{"final_grade": grade, "range": text, "students": found.count(grade)} for grade, text in grades]


def _sum_up(outcome: dict, students: list[dict]) -> dict:
    """The result of the class for one LO, calculated and rounded like the page does it, see learningOutcomes.js."""
    results = [float(student["outcomes"][outcome["code"]]) for student in students if student["outcomes"].get(outcome["code"]) is not None]
    if not results:
        return {**outcome, "average": None, "attainment": None, "reached": 0}
    reached = sum(result >= outcome["target"] for result in results)
    return {**outcome, "reached": reached, "average": _two_decimals(sum(results) / len(results)), "attainment": _two_decimals(reached / len(students) * 100)}


def _two_decimals(number: float) -> Decimal:
    return Decimal(number).quantize(Decimal("0.01"), ROUND_HALF_UP)
