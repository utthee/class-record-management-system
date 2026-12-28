"""
The grade rules. This is the only place that computes a percentage or final grade.

- A class has categories with a weight, and every assessment is in one of them. The result of a
  category comes from its scored assessments, by points or equally.
- Missing scores (None) are left out. So is a category without any score. The rest is scaled up to the
  total weight of all categories.
- Until every score is there, the grade is incomplete: people see INC as the final grade, and what is
  computed here only as the grade so far. See describe_grade in class_grades.py.
- Weights are added as they are, even when they do not total 100%.
- Attendance is one more category, if the teacher turned it on. Its result comes from attendance_rules.py.
  It is missing without any mark, and left out if a student was only excused.
- An assessment that is not counted never gets here, see read_counted in class_grades.py.
- The percentage is rounded half up to two decimals before finding the final grade.

Fractions keep every step exact, so a true 62 can never become 61.999.
"""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import floor, fsum
from typing import Mapping, NamedTuple, Sequence

from ..attendance.attendance_rules import Attendance

# The grades that a scale has a lowest percentage for, from best to worst. Everything lower is 5.00.
# They are fixed. Only the percentages can change, see grading_scale.py
PASSING_GRADES = tuple(Decimal(grade) for grade in ("1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00"))
FAILING_GRADE = Decimal("5.00")
INCOMPLETE = "INC"  # shown as the final grade while counted work is missing

# How the assessments of a category count
BY_POINTS = "points"  # all points earned, divided by all points possible
EQUALLY = "equal"  # the average of the percentages


class Grade(NamedTuple):
    percentage: Decimal | None
    final_grade: Decimal | None  # only the grade so far if it is incomplete
    missing: tuple[str, ...]  # titles of the assessments without a score
    waiting: tuple[str, ...]  # names of the categories without any assessment that counts, or without a mark for attendance

    @property
    def is_incomplete(self) -> bool:
        return bool(self.missing or self.waiting) or self.percentage is None


def _exact(number) -> Fraction:
    # str() gives the number as it was typed. A float 0.07 is not exactly 0.07.
    return Fraction(str(number))


def _in_category(assessments: Mapping, category_id) -> dict:
    return {title: item for title, item in assessments.items() if item["category_id"] == category_id}


def _find_result(scores: Mapping, assessments: Mapping, counting: str) -> Fraction | None:
    """The result of one student in one category, where 1 is 100%. None if nothing in it is scored."""
    scored = [(_exact(scores[title]), _exact(item["max_score"])) for title, item in assessments.items() if scores.get(title) is not None]
    if not scored:
        return None
    if counting == EQUALLY:
        return sum(score / highest for score, highest in scored) / len(scored)
    return sum(score for score, _ in scored) / sum(highest for _, highest in scored)


def find_category_results(scores: Mapping, assessments: Mapping, categories: Mapping, attendance: Attendance | None = None) -> dict[int, Fraction | None]:
    """The result of one student in every category, by the ID of the category. It is None for a category without a result yet."""
    return {
        key: attendance and attendance.result if category.get("is_attendance") else _find_result(scores, _in_category(assessments, key), category["counting"])
        for key, category in categories.items()
    }


def exact_percentage(scores: Mapping, assessments: Mapping, categories: Mapping, attendance: Attendance | None = None) -> Fraction | None:
    """The percentage before rounding, or None if nothing is scored yet."""
    earned = scored_weight = total_weight = Fraction(0)
    results = find_category_results(scores, assessments, categories, attendance)
    for key, category in categories.items():
        weight, result = _exact(category["weight"]), results[key]
        total_weight += weight
        if result is not None:
            earned += result * 100 * weight
            scored_weight += weight

    if scored_weight == 0:
        return None
    return earned * total_weight / scored_weight


def round_half_up(value: Fraction) -> Decimal:
    """Round to two decimals. 49.995 becomes 50.00."""
    return Decimal(floor(value * 100 + Fraction(1, 2))).scaleb(-2)


def find_final_grade(percentage: Decimal, scale: Sequence[Decimal]) -> Decimal:
    """
    Find the final grade of a percentage that is already rounded. `scale` has the lowest
    percentage of each passing grade.
    """
    for lowest, final_grade in zip(scale, PASSING_GRADES, strict=True):
        if percentage >= lowest:
            return final_grade
    return FAILING_GRADE


def average_result(scores: Mapping, assessments: Mapping) -> Decimal | None:
    """
    The average result of one student in some assessments, as used for learning
    outcomes. Every assessment counts the same, and missing scores are left out.
    """
    results = [
        _exact(scores[title]) / _exact(assessment["max_score"]) * 100
        for title, assessment in assessments.items()
        if scores.get(title) is not None
    ]
    return round_half_up(sum(results) / len(results)) if results else None


def summarize_results(results: Sequence[Decimal], target: int) -> dict | None:
    """
    The result of a class for one learning outcome. `results` are only the ones of students who have a
    result, so nobody else counts, like for program outcomes. None if nobody has one.
    """
    if not results:
        return None
    reached = sum(result >= target for result in results)
    # fsum, so the average never depends on the order of the students
    average = Decimal(fsum(map(float, results)) / len(results)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {"students": len(results), "reached": reached, "attainment": str(round_half_up(Fraction(reached * 100, len(results)))), "average": str(average)}


def find_shares(assessments: Mapping, categories: Mapping) -> dict[str, Fraction]:
    """How much of the final grade each assessment is, where 1 is 100%, once everything is scored."""
    shares = {}
    for key, category in categories.items():
        items = _in_category(assessments, key)
        sizes = {title: Fraction(1) if category["counting"] == EQUALLY else _exact(item["max_score"]) for title, item in items.items()}
        shares |= {title: _exact(category["weight"]) * size / sum(sizes.values()) for title, size in sizes.items()}
    return shares


def compute_grade(
    scores: Mapping, assessments: Mapping, scale: Sequence[Decimal], categories: Mapping, attendance: Attendance | None = None
) -> Grade:
    """
    Compute the grade of one student. `scores` has a score or None per title, `assessments` has a max_score
    and category_id per title, `scale` is the one of the class, and `categories` has a name, weight and
    counting per ID. `attendance` is only needed if one of them is for attendance.
    """
    missing = tuple(title for title in assessments if scores.get(title) is None)
    waiting = tuple(
        category["name"] for key, category in categories.items()
        if not (attendance and attendance.is_marked if category.get("is_attendance") else _in_category(assessments, key))
    )
    exact = exact_percentage(scores, assessments, categories, attendance)
    if exact is None:
        return Grade(None, None, missing, waiting)
    percentage = round_half_up(exact)
    return Grade(percentage, find_final_grade(percentage, scale), missing, waiting)
