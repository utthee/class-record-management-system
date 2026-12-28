"""The grade rules. These tests need no database."""
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from src.grades.grade_rules import average_result, compute_grade, exact_percentage, find_category_results, find_final_grade
from tests.conftest import SCALE, one_each


@pytest.fixture(autouse=True)
def clean_database():
    """Replaces the fixture in conftest.py."""


def setup(quiz, final):
    return {"Quiz": {"max_score": 50, "weight": quiz}, "Final": {"max_score": 100, "weight": final}}


NORMAL, UNDER, OVER = setup(0.4, 0.6), setup(0.4, 0.4), setup(0.7, 0.6)


def compute(scores, assessments):
    items, categories = one_each(assessments)
    return compute_grade(scores, items, SCALE, categories)


def grade(scores, assessments=NORMAL, scale=SCALE):
    items, categories = one_each(assessments)
    result = compute_grade(scores, items, scale, categories)
    return str(result.percentage), str(result.final_grade)


# The same cases as grades.test.js, recorded from the original code
@pytest.mark.parametrize("quiz,final,assessments,percentage,final_grade", [
    (43, 77.5, NORMAL, "80.90", "1.75"),
    (0, 0, NORMAL, "0.00", "5.00"),
    (50, 100, NORMAL, "100.00", "1.00"),
    (50, 100, UNDER, "80.00", "1.75"),
    (50, 100, OVER, "130.00", "1.00"),
    (60, 100, NORMAL, "108.00", "1.00"),
    (-5, 50, NORMAL, "26.00", "5.00"),
    (25, 50, NORMAL, "50.00", "3.00"),
])
def test_same_results_as_the_baseline(quiz, final, assessments, percentage, final_grade):
    assert grade({"Quiz": quiz, "Final": final}, assessments) == (percentage, final_grade)


def test_approved_change_round_before_finding_the_final_grade():
    # The original code showed 50.00 with a final grade of 5.00
    assert grade({"Quiz": 25, "Final": 49.9934}) == ("50.00", "3.00")


def test_approved_change_missing_scores_are_left_out():
    # The original code counted the missing quiz as 0: 48.00 and 5.00
    result = compute({"Quiz": None, "Final": 80}, NORMAL)
    assert (str(result.percentage), str(result.final_grade)) == ("80.00", "1.75")
    assert bool(result.missing) and result.missing == ("Quiz",)


def test_a_real_zero_is_not_missing():
    result = compute({"Quiz": 0, "Final": 80}, NORMAL)
    assert (str(result.percentage), str(result.final_grade)) == ("48.00", "5.00")
    assert not bool(result.missing)


@pytest.mark.parametrize("assessments,percentage", [(NORMAL, "50.00"), (UNDER, "40.00"), (OVER, "65.00")])
def test_missing_scores_keep_the_total_weight(assessments, percentage):
    # Half of the final only: 50% x the total weight of 100%, 80% and 130%
    assert grade({"Final": 50}, assessments)[0] == percentage


@pytest.mark.parametrize("scores,assessments", [({}, NORMAL), ({"Quiz": None, "Final": None}, NORMAL), ({}, {})])
def test_no_grade_when_nothing_is_scored(scores, assessments):
    result = compute(scores, assessments)
    assert result.percentage is None and result.final_grade is None
    assert bool(result.missing) == bool(assessments)


ONE = {"Exam": {"max_score": 100, "weight": 1}}
CUTOFFS = [
    ("98", "1.00", "1.25"), ("92", "1.25", "1.50"), ("86", "1.50", "1.75"),
    ("80", "1.75", "2.00"), ("74", "2.00", "2.25"), ("68", "2.25", "2.50"),
    ("62", "2.50", "2.75"), ("56", "2.75", "3.00"), ("50", "3.00", "5.00"),
]


@pytest.mark.parametrize("cutoff,final_grade,grade_below", CUTOFFS)
def test_just_below_at_and_above_every_cutoff(cutoff, final_grade, grade_below):
    def at(difference):
        return grade({"Exam": Decimal(cutoff) + Decimal(difference)}, ONE)

    below = str(Decimal(cutoff) - Decimal("0.01"))
    assert at("-0.01") == (below, grade_below)
    assert at("-0.0051") == (below, grade_below)
    assert at("-0.005") == (f"{cutoff}.00", final_grade)  # exactly half rounds up
    assert at("-0.0049") == (f"{cutoff}.00", final_grade)
    assert at("0") == (f"{cutoff}.00", final_grade)
    assert at("0.0049") == (f"{cutoff}.00", final_grade)
    assert at("0.01") == (f"{cutoff}.01", final_grade)


CUSTOM = [Decimal(lowest) for lowest in ("100", "95.5", "90", "85.25", "79.99", "75", "70.01", "65", "60")]
GRADES = ("1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00", "5.00")


@pytest.mark.parametrize("position", range(9), ids=GRADES[:9])
def test_just_below_at_and_above_every_cutoff_of_a_custom_scale(position):
    cutoff = CUSTOM[position]
    for difference, moved in (("-0.01", 1), ("-0.0051", 1), ("-0.005", 0), ("0", 0), ("0.0049", 0), ("0.01", 0)):
        percentage, final_grade = grade({"Exam": cutoff + Decimal(difference)}, ONE, CUSTOM)
        assert final_grade == GRADES[position + moved], (cutoff, difference, percentage)


def test_the_scale_never_changes_the_percentage():
    for score in (0, 33.3, 49.995, 77.5, 100):
        assert grade({"Exam": score}, ONE)[0] == grade({"Exam": score}, ONE, CUSTOM)[0]


def test_every_percentage_has_exactly_one_grade():
    """No gap and no overlap: better percentages never have a worse grade, and every grade is used."""
    for scale in ([Decimal(lowest) for lowest in SCALE], CUSTOM):
        found = [find_final_grade(Decimal(number).scaleb(-2), scale) for number in range(0, 10_001)]
        assert found == sorted(found, reverse=True)
        assert [str(value) for value in dict.fromkeys(reversed(found))] == list(GRADES)


def test_a_true_62_is_not_lost_to_calculation_errors():
    # The original code gave this 62.00 with a final grade of 2.75
    rows = [(7.5, 15, 0.17), (6, 10, 0.24), (8.5, 15, 0.03), (12.5, 20, 0.16), (14.5, 25, 0.05), (7, 10, 0.35)]
    scores = {str(i): score for i, (score, _, _) in enumerate(rows)}
    assessments = {str(i): {"max_score": maximum, "weight": weight} for i, (_, maximum, weight) in enumerate(rows)}
    assert exact_percentage(scores, *one_each(assessments)) == 62
    assert grade(scores, assessments) == ("62.00", "2.50")


def test_unrounded_result_matches_the_original_formula():
    """With no missing scores, only the tiny errors of the original may differ."""
    random.seed(1)
    for _ in range(5000):
        rows = [(random.randint(1, 100), random.randint(1, 60) / 100) for _ in range(random.randint(1, 8))]
        assessments = {str(i): {"max_score": maximum, "weight": weight} for i, (maximum, weight) in enumerate(rows)}
        scores = {title: random.randint(0, a["max_score"] * 4) / 4 for title, a in assessments.items()}
        original = sum(scores[t] / a["max_score"] * 100 * a["weight"] for t, a in assessments.items())
        assert float(exact_percentage(scores, *one_each(assessments))) == pytest.approx(original, abs=1e-9)


def test_learning_outcome_average_leaves_out_missing_scores():
    assessments = {"A": {"max_score": 7}, "B": {"max_score": 50}, "C": {"max_score": 10}}
    assert average_result({"A": 4.2, "B": None, "C": None}, assessments) == 60  # not 59.999
    assert average_result({"A": 4.2, "B": 50, "C": 0}, assessments) == Decimal("53.33")
    assert average_result({"A": None}, assessments) is None


def test_category_results_are_what_the_percentage_is_made_of():
    assessments = {"Q1": {"max_score": 20, "category_id": 1}, "Q2": {"max_score": 50, "category_id": 1}, "Exam": {"max_score": 100, "category_id": 2}, "Lab": {"max_score": 10, "category_id": 3}}
    categories = {1: {"weight": 0.25, "counting": "points"}, 2: {"weight": 0.6, "counting": "points"}, 3: {"weight": 0.15, "counting": "equal"}, 4: {"weight": 0.2, "counting": "points"}}
    scores = {"Q1": 7, "Q2": 44, "Exam": 81, "Lab": None}
    results = find_category_results(scores, assessments, categories)
    assert results == {1: Fraction(51, 70), 2: Fraction(81, 100), 3: None, 4: None}
    total = sum(results[key] * Fraction(str(categories[key]["weight"])) for key in (1, 2)) / Fraction(85, 100) * Fraction(120, 100) * 100
    assert exact_percentage(scores, assessments, categories) == total
