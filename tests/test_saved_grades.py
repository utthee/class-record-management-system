"""The stored percentage must always match the stored scores."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import db_cursor, execute_query
from src.utils import class_grades
from src.utils.class_grades import read_grades
from src.utils.sessions import start_session
from tests.conftest import CS101, TEACHER, assessment, one

SECTION = ("CS3", "CS101", "2026-2027", 1)
ANA, BEN = "2099-0001", "2099-0002"


@pytest.fixture(autouse=True)
def two_assessments(clean_database, teacher):
    teacher.post("/api/add/student", query_string=CS101, json={"student_id": BEN})
    teacher.post("/api/section/assessments/add", json=assessment("Quiz", weight=0.4, max_score=50))
    teacher.post("/api/section/assessments/add", json=assessment("Final", weight=0.6, max_score=100))


def save(client, title, score, student=ANA, **extra):
    body = {**CS101, "asmtId": title, "asmtScore": score, "student_id": student, **extra}
    return client.put("/api/v2/class_record", json=body)


def stored(student=ANA):
    return one("SELECT grade FROM enrolls WHERE student_id = %s", (student,))[0]


def check_stored_matches_scores():
    with db_cursor() as cursor:
        for student, result in read_grades(cursor, SECTION).items():
            expected = result.grade.percentage
            assert stored(student) == (None if expected is None else float(expected)), student


def test_saving_returns_the_new_grade(teacher):
    assert stored() is None
    saved = save(teacher, "Quiz", 43).json
    assert (saved["score"], saved["percentage"], saved["final_grade"], saved["missing"]) == (43, "86.00", "1.50", ["Final"])
    saved = save(teacher, "Final", 77.5).json
    assert (saved["percentage"], saved["final_grade"], saved["missing"]) == ("80.90", "1.75", [])
    assert stored() == 80.9

    # Clearing makes a score missing again, and 0 is a real score
    assert save(teacher, "Quiz", None).json["percentage"] == "77.50"
    assert save(teacher, "Quiz", 0).json["percentage"] == "46.50"
    save(teacher, "Quiz", None)
    saved = save(teacher, "Final", None).json
    assert (saved["percentage"], saved["final_grade"]) == (None, None)
    assert stored() is None


def test_the_browser_cannot_send_its_own_percentage(teacher):
    save(teacher, "Quiz", 25, percentage="999")
    assert stored() == 50


def test_assessment_changes_update_every_student(teacher):
    for student in (ANA, BEN):
        save(teacher, "Quiz", 25, student)
        save(teacher, "Final", 80, student)
    assert stored(ANA) == stored(BEN) == 68

    def edit(title, **changes):
        body = assessment(title, old_title=title, **changes)
        assert teacher.put("/api/section/assessments/edit", json=body).status_code == 200
        check_stored_matches_scores()

    edit("Quiz", weight=0.2, max_score=50)
    assert stored(ANA) == stored(BEN) == 58
    edit("Quiz", weight=0.2, max_score=100)
    assert stored() == 53
    teacher.post("/api/section/assessments/add", json=assessment("Extra", weight=0.2, max_score=10))
    check_stored_matches_scores()
    assert stored() == 66.25  # 53 x 100% / 80%, because the new one is not scored yet
    teacher.delete("/api/section/assessments/delete", json={**CS101, "title": "Quiz"})
    check_stored_matches_scores()
    assert stored() == 64


def test_class_record_shows_the_computed_grade(teacher):
    save(teacher, "Quiz", 43)
    execute_query("UPDATE enrolls SET grade = 1")  # an outdated stored value is never shown
    ana, ben = teacher.get("/api/class_record", query_string=CS101).json["class_records"]
    assert (ana["percentage"], ana["final_grade"], ana["missing"], ana["Quiz"], ana["Final"]) == ("86.00", "1.50", ["Final"], 43, None)
    assert (ben["percentage"], ben["final_grade"], ben["missing"]) == (None, None, ["Final", "Quiz"])


def test_learning_outcomes_leave_out_missing_scores(teacher):
    save(teacher, "Quiz", 43)
    ana, ben = teacher.get("/api/achievements", query_string=CS101).json["data"]
    assert ana["clo_info"] == [{"learning_outcome_code": 1, "average_normalized": 86}]
    assert ben["clo_info"] == [{"learning_outcome_code": 1, "average_normalized": None}]
    assert ana["total_students"] == 2


def test_decimal_scores_are_exact(teacher):
    # PostgreSQL keeps 33.3 as 33.29999924, which must not reach the calculation
    assert save(teacher, "Final", 33.3).json["percentage"] == "33.30"
    assert save(teacher, "Final", 49.995).json["final_grade"] == "3.00"


# ---- Requests that arrive at the same moment

def together(app, requests):
    """Send every request at once, each from its own window. Returns the status codes."""
    def run(request):
        client = app.test_client()
        client.set_cookie("auth_token", start_session(TEACHER))
        return request(client).status_code

    with ThreadPoolExecutor(len(requests)) as pool:
        return list(pool.map(run, requests))


@pytest.fixture
def slow_saves(monkeypatch):
    """Pause between reading the scores and saving the percentage, so two saves always overlap."""
    read_now = class_grades.read_grades

    def slowly(*args):
        grades = read_now(*args)
        time.sleep(0.2)
        return grades

    monkeypatch.setattr(class_grades, "read_grades", slowly)


def test_two_saves_for_the_same_student(app, slow_saves):
    codes = together(app, [lambda c: save(c, "Quiz", 50), lambda c: save(c, "Final", 80)])
    assert codes == [200, 200]
    assert stored() == 88
    check_stored_matches_scores()


def test_two_saves_for_the_same_score(app, slow_saves):
    assert together(app, [lambda c: save(c, "Quiz", 50), lambda c: save(c, "Quiz", 10)]) == [200, 200]
    assert (one("SELECT score FROM takes WHERE title = 'Quiz' AND score IS NOT NULL")[0], stored()) in [(50, 100), (10, 20)]


def test_a_score_and_a_weight_change(app, teacher, slow_saves):
    save(teacher, "Final", 80)
    body = assessment("Quiz", old_title="Quiz", weight=0.1, max_score=50)
    codes = together(app, [
        lambda c: save(c, "Quiz", 50), lambda c: c.put("/api/section/assessments/edit", json=body),
    ])
    assert codes == [200, 200]
    check_stored_matches_scores()
    assert stored() == 58  # 100% x 0.1 + 80% x 0.6


def test_a_score_above_a_highest_score_that_is_being_lowered(app, slow_saves):
    body = assessment("Quiz", old_title="Quiz", weight=0.4, max_score=20)
    codes = together(app, [
        lambda c: save(c, "Quiz", 50), lambda c: c.put("/api/section/assessments/edit", json=body),
    ])
    assert sorted(codes) in ([200, 400], [200, 409])  # only one of them may win
    assert one("SELECT count(*) FROM takes JOIN assessment USING (title) WHERE score > max_score") == (0,)
    check_stored_matches_scores()


def test_many_changes_at_once(app, teacher):
    for number in range(6):
        teacher.post("/api/section/assessments/add", json=assessment(f"T{number}", weight=0.1, max_score=20))
    for turn in range(5):
        requests = [
            lambda c, n=number, s=student: save(c, f"T{n}", (turn * 3 + n) % 20, s)
            for number in range(6) for student in (ANA, BEN)
        ]
        requests.append(lambda c: c.post("/api/section/assessments/add", json=assessment(f"New{turn}", weight=0.05)))
        requests.append(lambda c: c.delete("/api/section/assessments/delete", json={**CS101, "title": f"New{turn - 1}"}))
        codes = together(app, requests)
        assert codes[:-1] == [200] * 13
        check_stored_matches_scores()


def test_adding_a_student_and_an_assessment(app, teacher):
    execute_query("DELETE FROM enrolls WHERE student_id = %s", (BEN,))
    for turn in range(8):
        together(app, [
            lambda c: c.post("/api/add/student", query_string=CS101, json={"student_id": BEN}),
            lambda c: c.post("/api/section/assessments/add", json=assessment(f"New{turn}", weight=0.05)),
        ])
        cells, assessments = one("SELECT (SELECT count(*) FROM takes WHERE student_id = %s), (SELECT count(*) FROM assessment)", (BEN,))
        assert cells == assessments
        execute_query("DELETE FROM enrolls WHERE student_id = %s", (BEN,))


# ---- The command

def test_recalculate_command_shows_the_changes_first(app, teacher):
    save(teacher, "Quiz", 43)
    execute_query("UPDATE enrolls SET grade = 0")
    runner = app.test_cli_runner()

    refused = runner.invoke(args=["recalculate-grades"], input="n\n")
    assert "CS101 CS3, 2026-2027 semester 1: 2 of 2 students" in refused.output
    assert (stored(ANA), stored(BEN)) == (0, 0)

    assert runner.invoke(args=["recalculate-grades"], input="y\n").exit_code == 0
    assert (stored(ANA), stored(BEN)) == (86, None)
    assert "already matches" in runner.invoke(args=["recalculate-grades"]).output
