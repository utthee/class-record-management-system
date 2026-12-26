import pytest

from src.database import FetchMode, execute_query
from tests.conftest import CS101, assessment, one

ANA, BEN = "2099-0001", "2099-0002"


@pytest.fixture(autouse=True)
def old_zeros(clean_database, teacher):
    """Two students with 80 in the final and an old zero in the quiz, like after the migration."""
    teacher.post("/api/add/student", query_string=CS101, json={"student_id": BEN})
    teacher.post("/api/section/assessments/add", json=assessment("Quiz", weight=0.4))
    teacher.post("/api/section/assessments/add", json=assessment("Final", weight=0.6, max_score=100))
    execute_query("UPDATE takes SET score = 0, needs_review = true WHERE title = 'Quiz'")
    execute_query("UPDATE takes SET score = 80 WHERE title = 'Final'")
    execute_query("UPDATE enrolls SET grade = 48")


def review(client, answer, *items):
    body = {**CS101, "answer": answer, "items": [{"student_id": student, "title": title} for student, title in items]}
    response = client.post("/api/class_record/review_zeros", json=body)
    return response.status_code, response.json.get("reviewed", response.json.get("message"))


def quiz(student):
    return one(
        "SELECT score, needs_review, grade FROM takes JOIN enrolls USING (student_id) WHERE title = 'Quiz' AND student_id = %s",
        (student,)
    )


def records(client):
    return client.get("/api/class_record", query_string=CS101).json["class_records"]


def test_unreviewed_zeros_count_as_zero_and_are_listed(teacher):
    for student in records(teacher):
        assert (student["percentage"], student["missing"], student["needs_review"]) == ("48.00", [], ["Quiz"])


def test_keep_and_mark_as_missing(teacher):
    assert review(teacher, "keep", (ANA, "Quiz")) == (200, 1)
    assert review(teacher, "missing", (BEN, "Quiz")) == (200, 1)
    assert quiz(ANA) == (0, False, 48)
    assert quiz(BEN) == (None, False, 80)
    ana, ben = records(teacher)
    assert (ana["missing"], ana["needs_review"], ben["missing"], ben["needs_review"]) == ([], [], ["Quiz"], [])


def test_review_only_touches_old_zeros(teacher):
    before = execute_query("SELECT * FROM takes WHERE title = 'Final' ORDER BY student_id", fetch=FetchMode.ALL)
    assert review(teacher, "missing", (ANA, "Final"), (ANA, "Quiz"), (ANA, "Nope")) == (200, 1)
    assert review(teacher, "missing", (ANA, "Quiz")) == (200, 0)  # already reviewed
    assert execute_query("SELECT * FROM takes WHERE title = 'Final' ORDER BY student_id", fetch=FetchMode.ALL) == before


@pytest.mark.parametrize("answer,items", [("delete", [(ANA, "Quiz")]), ("keep", []), ("keep", [(None, "Quiz")]), ("keep", [("2099-9999", "Quiz")])])
def test_mistakes_change_nothing(teacher, answer, items):
    assert review(teacher, answer, *items)[0] in (400, 404)
    assert quiz(ANA) == quiz(BEN) == (0, True, 48)


def test_typing_a_score_ends_the_review_and_undo_brings_it_back(teacher):
    def save(score, **extra):
        body = {**CS101, "asmtId": "Quiz", "asmtScore": score, "student_id": ANA, **extra}
        return teacher.put("/api/v2/class_record", json=body).json["needs_review"]

    assert save(None) == []
    assert save(0, needs_review=True) == ["Quiz"]  # sent by Undo
    assert save(5, needs_review=True) == []  # only a 0 can need a review
    assert save(0) == []
