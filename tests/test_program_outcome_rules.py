"""The rules for program outcomes. These tests need no database."""
from decimal import Decimal as D

import pytest

from src.outcomes.program_outcome_rules import (
    SMALLEST_GROUP, ClassResults, Summary, clean_program, next_outcome_code, student_result, summarize, summarize_for_admins,
)


@pytest.fixture(autouse=True)
def clean_database():
    """Replaces the fixture in conftest.py."""


def test_result_is_the_average_of_the_linked_outcomes():
    results = {1: D("80"), 2: D("65.5"), 3: D("10")}
    assert student_result(results, [1, 2]) == D("72.75")
    assert student_result(results, [3]) == 10


def test_outcomes_without_scores_are_left_out_but_zero_counts():
    assert student_result({1: D(80), 2: None}, [1, 2, 9]) == 80
    assert student_result({1: D(80), 2: D(0)}, [1, 2]) == 40


@pytest.mark.parametrize("results,linked", [({}, [1]), ({1: None}, [1]), ({1: D(80)}, [])])
def test_not_enough_data_is_not_zero(results, linked):
    assert student_result(results, linked) is None
    assert summarize([student_result(results, linked)]) is None


def test_results_are_rounded_half_up():
    assert student_result({1: D("59.99"), 2: D("60.00")}, [1, 2]) == D("60.00")


def test_summary_counts_only_students_with_a_result():
    assert summarize([D(60), D("59.99"), None, D(90)]) == Summary(students=3, reached=2, average=D("70.00"))
    assert summarize([None, None]) is None


def test_programs_match_without_capitals_or_spaces():
    assert clean_program(" bscs ") == "BSCS"
    assert clean_program("") is clean_program(None) is clean_program("  ") is None


# ---- What admins see

BIG = [D(50)] * SMALLEST_GROUP


def for_admins(*classes, terms=None):
    return summarize_for_admins([ClassResults(term, results) for term, results in zip(terms or [1] * len(classes), classes)])


def test_admins_do_not_see_small_classes():
    rows, total, is_partial = for_admins(BIG, [D(100)], [])
    assert rows == [Summary(5, 0, D(50)), "hidden", None]
    # The one student is not in the total either, or it could be found by subtracting
    assert (total, is_partial) == (Summary(5, 0, D(50)), True)


def test_small_classes_count_when_they_are_enough_together():
    rows, total, is_partial = for_admins(BIG, [D(100)] * 3, [D(100)] * 2)
    assert rows[1:] == ["hidden", "hidden"]
    assert (total, is_partial) == (Summary(10, 5, D(75)), False)


def test_one_small_class_shows_nothing_at_all():
    assert for_admins([D(100)] * (SMALLEST_GROUP - 1)) == (["hidden"], None, True)
    assert for_admins() == ([], None, False)


def test_small_classes_cannot_be_found_by_comparing_terms():
    small, two = [D(100)] * 3, [D(0)] * 2
    all_terms = for_admins(small, small, two, terms=[1, 2, 2])
    assert all_terms[1:] == (for_admins(small, two, terms=[2, 2])[1], True)  # term 1 adds nothing


@pytest.mark.parametrize("codes,deleted,expected", [
    ([], [], "PO1"), (["PO1", "PO2"], [], "PO3"), (["PO9"], [], "PO10"),
    (["PO1"], ["PO2", "PO3"], "PO4"),  # deleted codes are not used again
    (["PO3", "PO1"], [], "PO4"),  # the order does not matter
    (["PO1", "SO-01"], ["SO-02"], "SO-03"), (["po1"], [], "po2"),
    (["Ethics"], [], "PO1"), (["ABCDEFGH99"], [], "PO1"),  # the next one would be too long
])
def test_codes_of_new_outcomes(codes, deleted, expected):
    assert next_outcome_code(codes, deleted) == expected
