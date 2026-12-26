"""
The grade rules. This is the only place that computes a percentage or final grade.

- Missing scores (None) are left out, and the grade is marked incomplete. The
  rest is scaled up to the total weight of all assessments.
- Weights are added as they are, even when they do not total 100%.
- The percentage is rounded half up to two decimals before finding the final grade.

Fractions keep every step exact, so a true 62 can never become 61.999.
"""
from decimal import Decimal
from fractions import Fraction
from math import floor
from typing import Mapping, NamedTuple, Sequence

# The grades that a scale has a lowest percentage for, from best to worst. Everything lower is 5.00.
# They are fixed. Only the percentages can change, see grading_scale.py
PASSING_GRADES = tuple(Decimal(grade) for grade in ("1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00"))
FAILING_GRADE = Decimal("5.00")


class Grade(NamedTuple):
    percentage: Decimal | None
    final_grade: Decimal | None
    missing: tuple[str, ...]  # titles of the assessments without a score

    @property
    def is_incomplete(self) -> bool:
        return bool(self.missing)


def _exact(number) -> Fraction:
    # str() gives the number as it was typed. A float 0.07 is not exactly 0.07.
    return Fraction(str(number))


def exact_percentage(scores: Mapping, assessments: Mapping) -> Fraction | None:
    """The percentage before rounding, or None if nothing is scored yet."""
    earned = scored_weight = total_weight = Fraction(0)
    for title, assessment in assessments.items():
        weight = _exact(assessment["weight"])
        total_weight += weight
        score = scores.get(title)
        if score is not None:
            earned += _exact(score) / _exact(assessment["max_score"]) * 100 * weight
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


def compute_grade(scores: Mapping, assessments: Mapping, scale: Sequence[Decimal]) -> Grade:
    """
    Compute the grade of one student. `scores` has a score or None per title,
    `assessments` has a max_score and weight per title, and `scale` is the one of the class.
    """
    missing = tuple(title for title in assessments if scores.get(title) is None)
    exact = exact_percentage(scores, assessments)
    if exact is None:
        return Grade(None, None, missing)
    percentage = round_half_up(exact)
    return Grade(percentage, find_final_grade(percentage, scale), missing)
