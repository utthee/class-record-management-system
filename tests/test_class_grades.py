"""Grades always follow the saved scores. They are computed every time and never stored."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import execute_query
from src.grades import model
from src.utils.sessions import start_session
from tests.conftest import ANA, BEN, CS101, TEACHER, assessment, one, save_score, url


@pytest.fixture(autouse=True)
def two_assessments(clean_database, teacher):
    teacher.post(url(CS101, "students"), json={"student_number": "2099-0002"})
    teacher.post(url(CS101, "assessments"), json=assessment("Quiz", weight=0.4, max_score=50))
    teacher.post(url(CS101, "assessments"), json=assessment("Final", weight=0.6, max_score=100))


def save(client, title, score, student=ANA, **extra):
    return save_score(client, CS101, title, score, student, **extra)


def percentage(client, student=ANA):
    """What the Grades page shows."""
    rows = client.get(url(CS101, "grades")).json["class_records"]
    shown = next(row["percentage"] for row in rows if row["id"] == student)
    return None if shown is None else float(shown)


def test_saving_returns_the_new_grade(teacher):
    assert percentage(teacher) is None
    saved = save(teacher, "Quiz", 43).json
    assert (saved["score"], saved["percentage"], saved["final_grade"], saved["missing"]) == (43, "86.00", "INC", ["Final"])
    assert (saved["grade_so_far"], saved["is_incomplete"]) == ("1.50", True)
    saved = save(teacher, "Final", 77.5).json
    assert (saved["percentage"], saved["final_grade"], saved["missing"]) == ("80.90", "1.75", [])
    assert (saved["grade_so_far"], saved["is_incomplete"]) == (None, False)
    assert percentage(teacher) == 80.9

    # Clearing makes a score missing again, and 0 is a real score
    assert save(teacher, "Quiz", None).json["percentage"] == "77.50"
    assert save(teacher, "Quiz", 0).json["percentage"] == "46.50"
    save(teacher, "Quiz", None)
    saved = save(teacher, "Final", None).json
    assert (saved["percentage"], saved["final_grade"], saved["grade_so_far"]) == (None, "INC", None)
    assert percentage(teacher) is None


def test_the_browser_cannot_send_its_own_percentage(teacher):
    save(teacher, "Quiz", 25, percentage="999")
    assert percentage(teacher) == 50


def test_assessment_changes_update_every_student(teacher):
    for student in (ANA, BEN):
        save(teacher, "Quiz", 25, student)
        save(teacher, "Final", 80, student)
    assert percentage(teacher, ANA) == percentage(teacher, BEN) == 68

    def edit(title, **changes):
        assert teacher.put(url(CS101, "assessments/1"), json=assessment(title, **changes)).status_code == 200

    edit("Quiz", weight=0.2, max_score=50)
    assert percentage(teacher, ANA) == percentage(teacher, BEN) == 58
    edit("Quiz", weight=0.2, max_score=100)
    assert percentage(teacher) == 53
    teacher.post(url(CS101, "assessments"), json=assessment("Extra", weight=0.2, max_score=10))
    assert percentage(teacher) == 66.25  # 53 x 100% / 80%, because the new one is not scored yet
    teacher.delete(url(CS101, "assessments/1"))
    assert percentage(teacher) == 80  # its category has no scored work now, so only the Final counts


def test_the_class_shows_the_computed_grade(teacher):
    save(teacher, "Quiz", 43)
    ana, ben = teacher.get(url(CS101, "grades")).json["class_records"]
    assert (ana["percentage"], ana["final_grade"], ana["missing"], ana["Quiz"], ana["Final"]) == ("86.00", "INC", ["Final"], 43, None)
    assert (ben["percentage"], ben["final_grade"], ben["missing"]) == (None, "INC", ["Final", "Quiz"])


def test_learning_outcomes_leave_out_missing_scores(teacher):
    save(teacher, "Quiz", 43)
    ana, ben = teacher.get(url(CS101, "outcome_results")).json["data"]
    assert ana["clo_info"] == [{"learning_outcome_code": 1, "average_normalized": 86}]
    assert ben["clo_info"] == [{"learning_outcome_code": 1, "average_normalized": None}]


def test_a_class_result_only_counts_students_with_a_result(teacher):
    """Like for program outcomes. Ben has no score, so he did not miss the target."""
    def result():
        return teacher.get(url(CS101, "outcome_results")).json["learning_outcomes"][0]["result"]
    assert result() is None  # not 0%
    save(teacher, "Quiz", 43)
    assert result() == {"students": 1, "reached": 1, "attainment": "100.00", "average": "86.00"}
    save(teacher, "Quiz", 0, BEN)  # a 0 is a result
    assert result() == {"students": 2, "reached": 1, "attainment": "50.00", "average": "43.00"}


def test_decimal_scores_are_exact(teacher):
    assert save(teacher, "Final", 33.3).json["percentage"] == "33.30"
    assert save(teacher, "Final", 49.995).json["grade_so_far"] == "3.00"
    # More digits than the old "real" could keep
    assert save(teacher, "Final", 66.123456789).json["score"] == 66.123456789
    assert one("SELECT score::text FROM scores WHERE assessment_id = 2 AND enrollment_id = 1") == ("66.123456789",)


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
    """Pause before a save is finished, so two saves always overlap."""
    read_now = model.read_grades

    def slowly(*args):
        grades = read_now(*args)
        time.sleep(0.2)
        return grades

    monkeypatch.setattr(model, "read_grades", slowly)


def test_two_saves_for_the_same_student(app, teacher, slow_saves):
    codes = together(app, [lambda c: save(c, "Quiz", 50), lambda c: save(c, "Final", 80)])
    assert codes == [200, 200]
    assert percentage(teacher) == 88


def test_two_saves_for_the_same_score(app, teacher, slow_saves):
    assert together(app, [lambda c: save(c, "Quiz", 50), lambda c: save(c, "Quiz", 10)]) == [200, 200]
    assert (one("SELECT score FROM scores WHERE assessment_id = 1 AND score IS NOT NULL")[0], percentage(teacher)) in [(50, 100), (10, 20)]


def test_a_score_and_a_weight_change(app, teacher, slow_saves):
    save(teacher, "Final", 80)
    body = assessment("Quiz", weight=0.1, max_score=50)
    codes = together(app, [
        lambda c: save(c, "Quiz", 50), lambda c: c.put(url(CS101, "assessments/1"), json=body),
    ])
    assert codes == [200, 200]
    assert percentage(teacher) == 58  # 100% x 0.1 + 80% x 0.6


def test_a_score_above_a_highest_score_that_is_being_lowered(app, teacher, slow_saves):
    body = assessment("Quiz", weight=0.4, max_score=20)
    codes = together(app, [
        lambda c: save(c, "Quiz", 50), lambda c: c.put(url(CS101, "assessments/1"), json=body),
    ])
    assert sorted(codes) in ([200, 400], [200, 409])  # only one of them may win
    assert one("SELECT count(*) FROM scores JOIN assessments a ON a.id = assessment_id WHERE score > max_score") == (0,)


def test_many_changes_at_once(app, teacher):
    for number in range(6):
        teacher.post(url(CS101, "assessments"), json=assessment(f"T{number}", weight=0.1, max_score=20))
    for turn in range(5):
        requests = [
            lambda c, n=number, s=student: save(c, f"T{n}", (turn * 3 + n) % 20, s)
            for number in range(6) for student in (ANA, BEN)
        ]
        requests.append(lambda c: c.post(url(CS101, "assessments"), json=assessment(f"New{turn}", weight=0.05)))
        old = one("SELECT id FROM assessments WHERE title = %s", (f"New{turn - 1}",)) or (99,)
        requests.append(lambda c: c.delete(url(CS101, f"assessments/{old[0]}")))
        codes = together(app, requests)
        assert codes[:-1] == [200] * 13
    

def test_adding_a_student_and_an_assessment(app, teacher):
    execute_query("DELETE FROM scores USING enrollments e WHERE e.id = enrollment_id AND student_id = %s", (BEN,))
    execute_query("DELETE FROM enrollments WHERE student_id = %s", (BEN,))
    for turn in range(8):
        together(app, [
            lambda c: c.post(url(CS101, "students"), json={"student_number": "2099-0002"}),
            lambda c: c.post(url(CS101, "assessments"), json=assessment(f"New{turn}", weight=0.05)),
        ])
        cells, assessments = one("SELECT (SELECT count(*) FROM scores JOIN enrollments e ON e.id = enrollment_id WHERE student_id = %s), (SELECT count(*) FROM assessments)", (BEN,))
        assert cells == assessments
        execute_query("DELETE FROM scores USING enrollments e WHERE e.id = enrollment_id AND student_id = %s", (BEN,))
        execute_query("DELETE FROM enrollments WHERE student_id = %s", (BEN,))
