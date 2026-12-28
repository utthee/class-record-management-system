"""The Overview of a class. Its numbers are counted here again from the Grades, Attendance and Outcomes pages."""
from datetime import date

import pytest

from src.database import execute_query
from src.overview.model import get_overview
from tests.conftest import CS101, one, rows, url


def overview(client):
    return client.get(url(CS101, "overview")).json


@pytest.fixture
def busy():
    """12 students with every kind of result. Quiz 3 and the exam are after December 1."""
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email)
            SELECT '2098-' || lpad(n::text, 4, '0'), 'First' || n, 'Last' || n, 1, 1, 'n' || n || '@example.com' FROM generate_series(1, 11) n;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2098%%';
        INSERT INTO learning_outcomes (class_id, number, description, target) VALUES (1, 2, 'Test programs', 90), (1, 3, 'Explain programs', NULL);
        UPDATE classes SET absence_limit = 3 WHERE id = 1;
        INSERT INTO grade_categories (class_id, name, weight, display_order, counting) VALUES (1, 'Quizzes', 0.4, 1, 'equal'), (1, 'Exams', 0.5, 2, 'points');
        INSERT INTO grade_categories (class_id, name, weight, display_order, is_attendance) VALUES (1, 'Attendance', 0.1, 3, true);
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id, is_counted) VALUES
            (1, 'Quiz 1', 'x', 'Quiz', '2026-10-01', 10, 1, true), (1, 'Quiz 2', 'x', 'Quiz', '2026-10-08', 20, 1, true),
            (1, 'Practice', 'x', 'Quiz', '2026-10-09', 5, 1, false), (1, 'Quiz 3', 'x', 'Quiz', '2026-12-10', 20, 1, true), (1, 'Exam', 'x', 'Exam', '2026-12-15', 60, 2, true);
        INSERT INTO assessment_learning_outcomes (class_id, assessment_id, learning_outcome_id) VALUES (1, 1, 1), (1, 2, 1), (1, 5, 2), (1, 3, 3);
        UPDATE scores s SET score = round((a.max_score * (0.3 + 0.05 * s.enrollment_id))::numeric, 1) FROM assessments a WHERE a.id = s.assessment_id;
        UPDATE scores SET score = NULL WHERE (enrollment_id, assessment_id) IN ((2, 2), (3, 2), (4, 4), (5, 5), (2, 3));
        UPDATE scores SET score = 0, needs_review = true WHERE (enrollment_id, assessment_id) IN ((6, 1), (7, 1), (6, 2));
        INSERT INTO attendance_sessions (class_id, held_on) SELECT 1, date '2026-09-01' + n FROM generate_series(1, 5) n;
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status)
            SELECT s.id, e.id, 1, CASE WHEN s.id <= e.id - 8 THEN 'absent' WHEN s.id = 5 AND e.id = 2 THEN 'late' ELSE 'present' END FROM attendance_sessions s, enrollments e WHERE e.class_id = 1;
        ALTER TABLE scores DISABLE TRIGGER USER;
        UPDATE scores SET score = 11 WHERE (enrollment_id, assessment_id) = (9, 1);
        ALTER TABLE scores ENABLE TRIGGER USER
    """)


def mean(values):
    found = [float(value) for value in values if value is not None]
    return pytest.approx(sum(found) / len(found), abs=0.006)


def test_it_shows_the_numbers_of_the_other_pages(teacher, busy):
    found = overview(teacher)
    grades = teacher.get(url(CS101, "grades")).json["class_records"]
    attendance = teacher.get(url(CS101, "attendance")).json["students"]
    outcomes = teacher.get(url(CS101, "outcome_results")).json["learning_outcomes"]

    current = [student["grade_so_far"] or student["final_grade"] for student in grades]
    results = found["results"]
    assert found["students"] == 12 and found["assessments"] == 5 and found["has_scores"]
    assert (results["passing"], results["failing"]) == (sum(float(grade) <= 3 for grade in current), current.count("5.00")) and results["failing"] > 0
    assert results["incomplete"] == sum(student["is_incomplete"] for student in grades) == 4
    assert float(results["average"]) == mean(student["percentage"] for student in grades)
    assert float(results["attendance_rate"]) == mean(student["rate"] for student in attendance)
    for row in found["grades"]:
        grade = f"{row['final_grade']:.2f}"
        assert row["students"] == sum(student["final_grade"] == grade for student in grades) and row["so_far"] == sum(student["grade_so_far"] == grade for student in grades)
    assert sum(row["students"] + row["so_far"] for row in found["grades"]) == 12 and len(found["grades"]) == 10
    for category in found["categories"]:
        assert float(category["average"]) == mean(student["category_results"][str(category["id"])] for student in grades)
    # Practice does not count, so the third LO has no assessment
    assert found["learning_outcomes"] == [{**outcome, "assessments": number} for outcome, number in zip(outcomes, (2, 1, 0))]
    assert found["class_target"] == 60 and found["learning_outcomes"][1]["is_own"]


def test_what_needs_attention(teacher, busy):
    found = get_overview(CS101, date(2026, 12, 1))
    attention = found["attention"]
    # Work that is still ahead is not missing yet, and work that does not count never is
    assert attention["missing"] == [{"id": 2, "title": "Quiz 2", "students": 2}] and found["upcoming"] == 2
    assert [item["title"] for item in get_overview(CS101, date(2026, 12, 10))["attention"]["missing"]] == ["Quiz 2", "Quiz 3"]
    assert attention["absences"] == {"limit": 3, "over": 1, "at": 1, "near": 1}
    assert attention["high_scores"] == [{"enrollment_id": 9, "title": "Quiz 1"}]
    assert attention["old_zeros"] == 3 and found["waiting"] == []


def test_no_student_is_named(teacher, busy):
    """A teacher may show the Overview on a projector."""
    text = teacher.get(url(CS101, "overview")).text
    for (value,) in rows("SELECT unnest(ARRAY[first_name, last_name, student_number, email]) FROM students"):
        assert value not in text, value


def test_a_new_class(teacher):
    execute_query("DELETE FROM enrollments")
    found = overview(teacher)
    assert (found["students"], found["assessments"], found["has_scores"], found["upcoming"]) == (0, 0, False, 0)
    assert found["results"] == {"average": None, "passing": 0, "failing": 0, "incomplete": 0, "attendance_rate": None}
    assert found["attention"] == {"missing": [], "absences": {"limit": None, "over": 0, "at": 0, "near": 0}, "high_scores": [], "old_zeros": 0}


def test_students_without_a_score_are_only_incomplete(teacher, busy):
    execute_query("UPDATE scores SET score = NULL, needs_review = false; DELETE FROM attendance_marks")
    found = overview(teacher)
    assert not found["has_scores"] and found["waiting"] == ["Attendance"]
    assert found["results"] == {"average": None, "passing": 0, "failing": 0, "incomplete": 12, "attendance_rate": None}


def test_a_zero_is_a_score(teacher, busy):
    execute_query("UPDATE scores SET score = NULL, needs_review = false; UPDATE scores SET score = 0 WHERE (enrollment_id, assessment_id) = (1, 1)")
    assert overview(teacher)["has_scores"]


# ---- All targets at once

def save(client, target, *outcomes):
    return client.put(url(CS101, "targets"), json={"target": target, "learning_outcomes": [{"id": key, "target": value} for key, value in outcomes]})


def saved():
    return one("SELECT outcome_target, (SELECT array_agg(target ORDER BY number) FROM learning_outcomes WHERE class_id = 1) FROM classes WHERE id = 1")


def test_targets_are_saved_together(teacher, busy):
    before = teacher.get(url(CS101, "grades")).json
    assert save(teacher, 70, (1, 85), (2, None)).status_code == 200
    assert saved() == (70, [85, None, None])
    assert teacher.get(url(CS101, "grades")).json == before


@pytest.mark.parametrize("target,outcomes,status", [
    (0, [(1, 80)], 400), (101, [], 400), ("70", [], 400), (70, [(1, 0)], 400), (70, [(1, 80), (2, 65.5)], 400), (70, [("1", 80)], 400), (70, [(1, 80), (99, 70)], 404)
])
def test_all_targets_are_saved_or_none(teacher, busy, target, outcomes, status):
    assert save(teacher, target, *outcomes).status_code == status
    assert saved() == (60, [None, 90, None])


@pytest.mark.parametrize("body", [{}, {"target": 70}, {"target": 70, "learning_outcomes": {}}, {"target": 70, "learning_outcomes": [{"id": 1}]}, {"target": 70, "learning_outcomes": [1]}])
def test_incomplete_requests_change_nothing(teacher, busy, body):
    assert teacher.put(url(CS101, "targets"), json=body).status_code == 400
    assert saved() == (60, [None, 90, None])
