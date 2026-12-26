"""Targets of learning outcomes, and scores above the highest score."""
from decimal import Decimal

import psycopg2
import pytest

from src.database import FetchMode, execute_query
from src.utils.grades import average_result
from tests.conftest import CS101, CS102, assessment, one

BAD_TARGETS = [0, 101, -5, 60.5, "60", True, float("nan"), float("inf"), [60], {}]


@pytest.fixture(autouse=True)
def three_outcomes(clean_database, teacher):
    """LO1 has the Midterm Exam out of 50, LO2 has a Quiz out of 10, LO3 has nothing."""
    execute_query("""
        INSERT INTO learning_outcome VALUES
            (2, 'CS3', '2026-2027', 1, 'Read programs', 'CS101'), (3, 'CS3', '2026-2027', 1, 'Test programs', 'CS101');
        INSERT INTO enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1)
    """)
    teacher.post("/api/section/assessments/add", json=assessment())
    teacher.post("/api/section/assessments/add", json=assessment("Quiz", max_score=10, weight=0.7, selectedOutcomes=[2]))
    for student, title, score in (("2099-0001", "Midterm Exam", 40), ("2099-0001", "Quiz", 5), ("2099-0002", "Quiz", 8)):
        assert save(teacher, student, title, score).status_code == 200


def save(client, student, title, score):
    return client.put("/api/v2/class_record", json={**CS101, "student_id": student, "asmtId": title, "asmtScore": score})


def set_class(client, target):
    return client.put("/api/section/target", json={**CS101, "target": target})


def set_one(client, code, description, target):
    return client.put("/api/section/learning_outcomes/target", json={**CS101, "code": code, "description": description, "target": target})


def results(client):
    return client.get("/api/achievements", query_string=CS101).json


def targets(client):
    return [(item["target"], item["is_own"]) for item in results(client)["learning_outcomes"]]


# ---- Targets

def test_every_class_starts_at_60(teacher):
    assert results(teacher)["class_target"] == 60
    assert targets(teacher) == [(60, False)] * 3  # also LO3, which has no assessment yet


def test_the_class_target_only_changes_outcomes_without_their_own(teacher):
    assert set_one(teacher, 2, "Read programs", 75).status_code == 200
    assert set_one(teacher, 3, "Test programs", 60).status_code == 200  # the same number, but its own
    assert set_class(teacher, 70).status_code == 200
    assert targets(teacher) == [(70, False), (75, True), (60, True)]
    details = teacher.get("/api/section/details", query_string=CS101).json
    assert (details["outcome_target"], details["own_targets"]) == (70, [None, 75, 60])
    assert set_one(teacher, 2, "Read programs", None).status_code == 200  # back to the class target
    assert targets(teacher) == [(70, False), (70, False), (60, True)]


@pytest.mark.parametrize("target", BAD_TARGETS)
def test_only_whole_numbers_from_1_to_100(teacher, target):
    for response in (set_class(teacher, target), set_one(teacher, 1, "Write programs", target)):
        assert (response.status_code, response.json["message"]) == (400, "The target must be a whole number from 1 to 100.")
    assert set_class(teacher, None).status_code == 400  # a class always has a target
    assert teacher.put("/api/section/learning_outcomes/target", json={**CS101, "code": 1, "description": "Write programs"}).status_code == 400
    assert targets(teacher) == [(60, False)] * 3


@pytest.mark.parametrize("target", [1, 100])
def test_the_limits_are_allowed(teacher, target):
    assert set_class(teacher, target).status_code == set_one(teacher, 1, "Write programs", target).status_code == 200


@pytest.mark.parametrize("sql", ["UPDATE section SET outcome_target = 0", "UPDATE learning_outcome SET target = 101"])
def test_the_database_refuses_other_targets_too(sql):
    with pytest.raises(psycopg2.errors.CheckViolation):
        execute_query(sql)


def test_an_old_page_does_not_change_another_outcome(teacher):
    assert teacher.delete("/api/section/learning_outcomes", json={**CS101, "code": 3, "description": "Test programs"}).status_code == 200
    assert set_one(teacher, 3, "Test programs", 80).status_code == 409
    assert set_one(teacher, 2, "Test programs", 80).status_code == 409


def test_targets_follow_their_outcome(teacher):
    """Deleting an outcome renumbers the later ones, and editing the text keeps the target."""
    set_one(teacher, 3, "Test programs", 85)
    execute_query("INSERT INTO learning_outcome VALUES (4, 'CS3', '2026-2027', 1, 'Last', 'CS101')")
    set_one(teacher, 4, "Last", 90)
    teacher.delete("/api/section/learning_outcomes", json={**CS101, "code": 3, "description": "Test programs"})
    assert targets(teacher) == [(60, False), (60, False), (90, True)]
    form = {
        "sectionCodeValue": "CS3", "subjectCodeValue": "CS101", "subjectNameValue": "Programming", "academicYearValue": "2026-2027",
        "semesterValue": "1", "learningOutcomeValues": ["Write programs", "Read programs", "New text"],
    }
    assert teacher.put("/api/section", json={**CS101, **form}).status_code == 200
    assert targets(teacher) == [(60, False), (60, False), (90, True)]


def test_duplicating_copies_the_targets(teacher):
    set_class(teacher, 72)
    set_one(teacher, 2, "Read programs", 85)
    assert teacher.post("/api/section/duplicate", json={
        **CS101, "new_academic_year": "2026-2027", "new_semester": "2", "new_section_code": "CS9", "include_asmts": False,
    }).status_code == 200
    assert one("SELECT outcome_target FROM section WHERE section_code = 'CS9'") == (72,)
    assert one("SELECT array_agg(target ORDER BY code) FROM learning_outcome WHERE section_code = 'CS9'") == ([None, 85, None],)


def test_targets_change_no_score_grade_or_program_outcome(teacher):
    execute_query("""
        INSERT INTO program VALUES ('BSCS', 'Computer Science');
        INSERT INTO program_outcome (program_code, code, description, display_order) VALUES ('BSCS', 'PO1', 'One', 1);
        INSERT INTO learning_outcome_link VALUES (2, 'CS3', 'CS101', '2026-2027', 1, 1)
    """)

    def everything():
        return (
            teacher.get("/api/class_record", query_string=CS101).json, results(teacher)["data"],
            teacher.get("/api/section/program_outcomes", query_string=CS101).json,
            execute_query("SELECT * FROM takes ORDER BY 1, 2", fetch=FetchMode.ALL), execute_query("SELECT * FROM enrolls ORDER BY 1", fetch=FetchMode.ALL),
        )
    before = everything()
    assert before[2]["target"] == 60 and before[2]["programs"][0]["outcomes"][0]["result"]["reached"] == 1
    set_class(teacher, 1)
    set_one(teacher, 2, "Read programs", 100)
    assert everything() == before


# ---- Scores above the highest score

def make_high(title="Quiz", student="2099-0001", score=20):
    """As the first versions of the app could save it."""
    execute_query("UPDATE takes SET score = %s WHERE title = %s AND student_id = %s", (score, title, student))


def test_only_a_score_above_the_highest_score_gives_more_than_100():
    """The result of 200% was not a calculation mistake: 20 out of 10 is 200%."""
    assert average_result({"Quiz": 20}, {"Quiz": {"max_score": 10}}) == 200
    top = {"Quiz": {"max_score": 10}, "Exam": {"max_score": 3}, "Lab": {"max_score": 7}}
    assert average_result({title: item["max_score"] for title, item in top.items()}, top) == Decimal(100)


def test_high_scores_are_flagged_and_never_changed(teacher):
    assert results(teacher)["high_scores"] == []
    make_high()
    flagged = [{"student_id": "2099-0001", "title": "Quiz", "score": 20, "max_score": 10, "learning_outcomes": [2]}]
    assert results(teacher)["high_scores"] == flagged
    assert teacher.get("/api/section/program_outcomes", query_string=CS101).json["high_scores"] == flagged
    assert results(teacher)["data"][0]["clo_info"] == [
        {"learning_outcome_code": 1, "average_normalized": 80}, {"learning_outcome_code": 2, "average_normalized": 200},
    ]
    counts = {item["subject_code"]: item["high_score_count"] for item in teacher.get("/api/section").json["subjects"]}
    assert counts == {"CS101": 1, "CS102": 0}
    assert one("SELECT max(score) FROM takes") == (40,) and one("SELECT score FROM takes WHERE title = 'Quiz' AND student_id = '2099-0001'") == (20,)
    # The teacher corrects it
    assert save(teacher, "2099-0001", "Quiz", 10).status_code == 200
    assert results(teacher)["high_scores"] == []


def test_new_scores_above_the_highest_score_stay_refused(teacher):
    assert save(teacher, "2099-0001", "Quiz", 11).status_code == 400
    lower = assessment("Quiz", max_score=7, weight=0.7, selectedOutcomes=[2], old_title="Quiz")
    assert teacher.put("/api/section/assessments/edit", json=lower).status_code == 409  # 8 is saved


def test_the_command_checks_every_class_and_changes_nothing(app, teacher):
    check = lambda: app.test_cli_runner().invoke(args=["check-scores"]).output  # noqa: E731
    assert "No score is above the highest score, in 2 classes checked." in check()
    make_high()
    make_high("Midterm Exam", "2099-0002", 50.5)
    before = execute_query("SELECT * FROM takes ORDER BY 1, 2", fetch=FetchMode.ALL)
    output = check()
    assert "CS101 CS3, 2026-2027 semester 1: 2" in output
    assert "Ana Aquino (2099-0001), Quiz: 20 of 10, LO2" in output and "Ben Bautista (2099-0002), Midterm Exam: 50.5 of 50, LO1" in output
    assert "2 scores are above the highest score, in 2 classes checked." in output
    assert execute_query("SELECT * FROM takes ORDER BY 1, 2", fetch=FetchMode.ALL) == before


def test_admins_are_told_that_a_total_may_be_wrong_without_names(admin, teacher):
    execute_query("""
        INSERT INTO program VALUES ('BSCS', 'Computer Science');
        INSERT INTO program_outcome (program_code, code, description, display_order) VALUES ('BSCS', 'PO1', 'One', 1), ('BSCS', 'PO2', 'Two', 2);
        INSERT INTO learning_outcome_link VALUES (2, 'CS3', 'CS101', '2026-2027', 1, 1), (1, 'CS3', 'CS101', '2026-2027', 1, 2)
    """)

    def affected():
        response = admin.get("/api/admin/program_results", query_string={"program": "BSCS"})
        assert "Ana" not in response.text and "2099" not in response.text
        return [outcome["is_affected"] for outcome in response.json["outcomes"]]

    make_high()
    assert affected() == [False, False]  # two students are too few to say anything
    for number in range(3, 7):
        execute_query("INSERT INTO students VALUES (%s, 'X', 'Y', 1, 'BSCS', %s)", (f"2099-000{number}", f"{number}@example.com"))
        execute_query("INSERT INTO enrolls VALUES (%s, 'CS3', 'CS101', '2026-2027', 1)", (f"2099-000{number}",))
    execute_query("UPDATE takes SET score = 5 WHERE score IS NULL")
    assert affected() == [True, False]


def test_a_class_without_students_has_targets(teacher):
    data = teacher.get("/api/achievements", query_string=CS102).json
    assert (data["data"], data["class_target"], data["learning_outcomes"], data["high_scores"]) == ([], 60, [], [])
