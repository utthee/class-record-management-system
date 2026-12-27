import pytest

from src.database import execute_query
from tests.conftest import ANA, BEN, CS101, assessment, one, rows, save_score, score_ids, url


@pytest.fixture(autouse=True)
def old_zeros(clean_database, teacher):
    """Two students with 80 in the final and an old zero in the quiz, like after the migration."""
    teacher.post(url(CS101, "students"), json={"student_number": "2099-0002"})
    teacher.post(url(CS101, "assessments"), json=assessment("Quiz", weight=0.4))
    teacher.post(url(CS101, "assessments"), json=assessment("Final", weight=0.6, max_score=100))
    execute_query("UPDATE scores SET score = 0, needs_review = true WHERE assessment_id = 1")
    execute_query("UPDATE scores SET score = 80 WHERE assessment_id = 2")


def review(client, answer, *items):
    items = [score_ids(CS101, title, student) for student, title in items]
    response = client.post(url(CS101, "scores/review"), json={"answer": answer, "items": items})
    return response.status_code, response.json.get("reviewed", response.json.get("message"))


def quiz(student):
    return one("SELECT score, needs_review FROM scores JOIN enrollments e ON e.id = enrollment_id WHERE assessment_id = 1 AND student_id = %s", (student,))


def records(client):
    return client.get(url(CS101, "grades")).json["class_records"]


def test_unreviewed_zeros_count_as_zero_and_are_listed(teacher):
    for student in records(teacher):
        assert (student["percentage"], student["missing"], student["needs_review"]) == ("48.00", [], ["Quiz"])


def test_keep_and_mark_as_missing(teacher):
    assert review(teacher, "keep", (ANA, "Quiz")) == (200, 1)
    assert review(teacher, "missing", (BEN, "Quiz")) == (200, 1)
    assert quiz(ANA) == (0, False)
    assert quiz(BEN) == (None, False)
    ana, ben = records(teacher)
    assert (ana["percentage"], ben["percentage"]) == ("48.00", "80.00")
    assert (ana["missing"], ana["needs_review"], ben["missing"], ben["needs_review"]) == ([], [], ["Quiz"], [])


def test_review_only_touches_old_zeros(teacher):
    before = rows("SELECT * FROM scores WHERE assessment_id = 2 ORDER BY enrollment_id")
    assert review(teacher, "missing", (ANA, "Final"), (ANA, "Quiz")) == (200, 1)
    assert review(teacher, "missing", (ANA, "Quiz")) == (200, 0)  # already reviewed
    assert rows("SELECT * FROM scores WHERE assessment_id = 2 ORDER BY enrollment_id") == before


@pytest.mark.parametrize("answer,items", [("delete", [(ANA, "Quiz")]), ("keep", []), ("keep", [(None, "Quiz")]), ("keep", [(99, "Quiz")])])
def test_mistakes_change_nothing(teacher, answer, items):
    assert review(teacher, answer, *items)[0] in (400, 404)
    assert quiz(ANA) == quiz(BEN) == (0, True)


def test_typing_a_score_ends_the_review_and_undo_brings_it_back(teacher):
    def save(score, **extra):
        return save_score(teacher, CS101, "Quiz", score, **extra).json["needs_review"]

    assert save(None) == []
    assert save(0, needs_review=True) == ["Quiz"]  # sent by Undo
    assert save(5, needs_review=True) == []  # only a 0 can need a review
    assert save(0) == []
