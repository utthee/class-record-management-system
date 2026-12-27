"""Targets of learning outcomes, and scores above the highest score."""
from decimal import Decimal

import psycopg2
import pytest

from src.database import execute_query
from src.grades.grade_rules import average_result
from tests.conftest import ANA, BEN, CS101, CS102, add_student, assessment, class_form, enroll, one, rows, save_score, score_ids, url

BAD_TARGETS = [0, 101, -5, 60.5, "60", True, float("nan"), float("inf"), [60], {}]


@pytest.fixture(autouse=True)
def three_outcomes(clean_database, teacher):
    """LO1 has the Midterm Exam out of 50, LO2 has a Quiz out of 10, LO3 has nothing."""
    execute_query("""
        INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 2, 'Read programs'), (1, 3, 'Test programs');
        INSERT INTO enrollments (class_id, student_id) VALUES (1, 2)
    """)
    teacher.post(url(CS101, "assessments"), json=assessment())
    teacher.post(url(CS101, "assessments"), json=assessment("Quiz", max_score=10, weight=0.7, learning_outcome_ids=[2]))
    for student, title, score in ((ANA, "Midterm Exam", 40), (ANA, "Quiz", 5), (BEN, "Quiz", 8)):
        assert save(teacher, student, title, score).status_code == 200


def save(client, student, title, score):
    return save_score(client, CS101, title, score, student)


def set_class(client, target):
    return client.put(url(CS101, "target"), json={"target": target})


def set_one(client, learning_outcome_id, target):
    return client.put(url(CS101, f"learning_outcomes/{learning_outcome_id}/target"), json={"target": target})


def results(client):
    return client.get(url(CS101, "outcome_results")).json


def targets(client):
    return [(item["target"], item["is_own"]) for item in results(client)["learning_outcomes"]]


# ---- Targets

def test_every_class_starts_at_60(teacher):
    assert results(teacher)["class_target"] == 60
    assert targets(teacher) == [(60, False)] * 3  # also LO3, which has no assessment yet


def test_the_class_target_only_changes_outcomes_without_their_own(teacher):
    assert set_one(teacher, 2, 75).status_code == 200
    assert set_one(teacher, 3, 60).status_code == 200  # the same number, but its own
    assert set_class(teacher, 70).status_code == 200
    assert targets(teacher) == [(70, False), (75, True), (60, True)]
    details = teacher.get(url(CS101)).json
    assert (details["outcome_target"], [o["target"] for o in details["learning_outcomes"]]) == (70, [None, 75, 60])
    assert set_one(teacher, 2, None).status_code == 200  # back to the class target
    assert targets(teacher) == [(70, False), (70, False), (60, True)]


@pytest.mark.parametrize("target", BAD_TARGETS)
def test_only_whole_numbers_from_1_to_100(teacher, target):
    for response in (set_class(teacher, target), set_one(teacher, 1, target)):
        assert (response.status_code, response.json["message"]) == (400, "The target must be a whole number from 1 to 100.")
    assert set_class(teacher, None).status_code == 400  # a class always has a target
    assert teacher.put(url(CS101, "learning_outcomes/1/target"), json={}).status_code == 400
    assert targets(teacher) == [(60, False)] * 3


@pytest.mark.parametrize("target", [1, 100])
def test_the_limits_are_allowed(teacher, target):
    assert set_class(teacher, target).status_code == set_one(teacher, 1, target).status_code == 200


@pytest.mark.parametrize("sql", ["UPDATE classes SET outcome_target = 0", "UPDATE learning_outcomes SET target = 101"])
def test_the_database_refuses_other_targets_too(sql):
    with pytest.raises(psycopg2.errors.CheckViolation):
        execute_query(sql)


def test_an_old_page_does_not_change_another_outcome(teacher):
    assert teacher.delete(url(CS101, "learning_outcomes/2")).status_code == 409  # the Quiz uses it
    assert teacher.delete(url(CS101, "learning_outcomes/3")).status_code == 200
    assert set_one(teacher, 3, 80).status_code == 404
    assert teacher.delete(url(CS101, "learning_outcomes/3")).status_code == 404


def test_targets_follow_their_outcome(teacher):
    """Deleting an outcome renumbers the later ones, and editing the text keeps the target."""
    set_one(teacher, 3, 85)
    execute_query("INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 4, 'Last')")
    set_one(teacher, 4, 90)
    teacher.delete(url(CS101, "learning_outcomes/3"))
    assert targets(teacher) == [(60, False), (60, False), (90, True)]
    form = class_form(section_code="CS3", learning_outcomes=["Write programs", "Read programs", "New text"])
    assert teacher.put(url(CS101), json=form).status_code == 200
    assert targets(teacher) == [(60, False), (60, False), (90, True)]
    assert rows("SELECT id, number, description FROM learning_outcomes ORDER BY number") == [(1, 1, "Write programs"), (2, 2, "Read programs"), (4, 3, "New text")]


def test_duplicating_copies_the_targets(teacher):
    set_class(teacher, 72)
    set_one(teacher, 2, 85)
    copy = {"academic_year": "2026-2027", "semester": "2", "section_code": "CS9", "include_assessments": False}
    new_id = teacher.post(url(CS101, "duplicate"), json=copy).json["id"]
    assert one("SELECT outcome_target FROM classes WHERE id = %s", (new_id,)) == (72,)
    assert one("SELECT array_agg(target ORDER BY number) FROM learning_outcomes WHERE class_id = %s", (new_id,)) == ([None, 85, None],)


def test_targets_change_no_score_grade_or_program_outcome(teacher):
    execute_query("""
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'One', 1);
        INSERT INTO learning_outcome_links VALUES (2, 1)
    """)

    def everything():
        return (
            teacher.get(url(CS101, "grades")).json, results(teacher)["data"],
            teacher.get(url(CS101, "outcomes")).json,
            rows("SELECT * FROM scores ORDER BY 1, 2"), rows("SELECT * FROM enrollments ORDER BY 1"),
        )
    before = everything()
    assert before[2]["target"] == 60 and before[2]["programs"][0]["outcomes"][0]["result"]["reached"] == 1
    set_class(teacher, 1)
    set_one(teacher, 2, 100)
    assert everything() == before


# ---- Scores above the highest score

def make_high(title="Quiz", student=ANA, score=20):
    """As the first versions of the app could save it."""
    ids = score_ids(CS101, title, student)
    execute_query("UPDATE scores SET score = %s WHERE enrollment_id = %s AND assessment_id = %s", (score, ids["enrollment_id"], ids["assessment_id"]))


def test_only_a_score_above_the_highest_score_gives_more_than_100():
    """The result of 200% was not a calculation mistake: 20 out of 10 is 200%."""
    assert average_result({"Quiz": 20}, {"Quiz": {"max_score": 10}}) == 200
    top = {"Quiz": {"max_score": 10}, "Exam": {"max_score": 3}, "Lab": {"max_score": 7}}
    assert average_result({title: item["max_score"] for title, item in top.items()}, top) == Decimal(100)


def test_high_scores_are_flagged_and_never_changed(teacher):
    assert results(teacher)["high_scores"] == []
    make_high()
    flagged = [{"student_number": "2099-0001", "title": "Quiz", "score": 20, "max_score": 10, "learning_outcomes": [2]}]
    assert results(teacher)["high_scores"] == flagged
    assert teacher.get(url(CS101, "outcomes")).json["high_scores"] == flagged
    assert results(teacher)["data"][0]["clo_info"] == [
        {"learning_outcome_code": 1, "average_normalized": 80}, {"learning_outcome_code": 2, "average_normalized": 200},
    ]
    counts = {item["course_code"]: item["high_score_count"] for item in teacher.get("/api/classes").json["classes"]}
    assert counts == {"CS101": 1, "CS102": 0}
    assert one("SELECT max(score) FROM scores") == (40,) and one("SELECT score FROM scores WHERE assessment_id = 2 AND enrollment_id = 1") == (20,)
    # The teacher corrects it
    assert save(teacher, ANA, "Quiz", 10).status_code == 200
    assert results(teacher)["high_scores"] == []


def test_new_scores_above_the_highest_score_stay_refused(teacher):
    assert save(teacher, ANA, "Quiz", 11).status_code == 400
    lower = assessment("Quiz", max_score=7, weight=0.7, learning_outcome_ids=[2])
    assert teacher.put(url(CS101, "assessments/2"), json=lower).status_code == 409  # 8 is saved


def test_the_command_checks_every_class_and_changes_nothing(app, teacher):
    check = lambda: app.test_cli_runner().invoke(args=["check-scores"]).output  # noqa: E731
    assert "No score is above the highest score, in 2 classes checked." in check()
    make_high()
    make_high("Midterm Exam", BEN, 50.5)
    before = rows("SELECT * FROM scores ORDER BY 1, 2")
    output = check()
    assert "CS101 CS3, 2026-2027 semester 1: 2" in output
    assert "Ana Aquino (2099-0001), Quiz: 20 of 10, LO2" in output and "Ben Bautista (2099-0002), Midterm Exam: 50.5 of 50, LO1" in output
    assert "2 scores are above the highest score, in 2 classes checked." in output
    assert rows("SELECT * FROM scores ORDER BY 1, 2") == before


def test_admins_are_told_that_a_total_may_be_wrong_without_names(admin, teacher):
    execute_query("""
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'One', 1), (1, 'PO2', 'Two', 2);
        INSERT INTO learning_outcome_links VALUES (2, 1), (1, 2)
    """)

    def affected():
        response = admin.get("/api/admin/programs/1/results")
        assert "Ana" not in response.text and "2099" not in response.text
        return [outcome["is_affected"] for outcome in response.json["outcomes"]]

    make_high()
    assert affected() == [False, False]  # two students are too few to say anything
    for number in range(3, 7):
        add_student(number)
        enroll(CS101, number)
    execute_query("UPDATE scores SET score = 5 WHERE score IS NULL")
    assert affected() == [True, False]


def test_a_class_without_students_has_targets(teacher):
    data = teacher.get(url(CS102, "outcome_results")).json
    assert (data["data"], data["class_target"], data["learning_outcomes"], data["high_scores"]) == ([], 60, [], [])
