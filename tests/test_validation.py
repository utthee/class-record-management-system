import pytest

from tests.conftest import CS101, assessment, one


@pytest.fixture(autouse=True)
def midterm(clean_database, teacher):
    assert teacher.post("/api/section/assessments/add", json=assessment(weight=1)).status_code == 200


def save(client, **changes):
    body = {**CS101, "asmtId": "Midterm Exam", "asmtScore": 45, "percentage": "90", "student_id": "2099-0001", **changes}
    response = client.put("/api/v2/class_record", json=body)
    return response.status_code, response.json["message"]


@pytest.mark.parametrize("score", [0, 0.5, 33.3, 45, 50, 50.0])
def test_valid_scores(teacher, score):
    assert save(teacher, asmtScore=score)[0] == 200
    assert one("SELECT score FROM takes") == (score,)


@pytest.mark.parametrize("score,message", [
    (-1, "Scores can't be negative"),
    (-0.01, "Scores can't be negative"),
    (50.01, "Highest score is 50"),
    (51, "Highest score is 50"),
    (1e300, "Highest score is 50"),
    ("abc", "Enter a number"),
    ("45", "Enter a number"),
    ("", "Enter a number"),
    ("NaN", "Enter a number"),
    (float("nan"), "Enter a number"),
    (float("inf"), "Enter a number"),
    (float("-inf"), "Enter a number"),
    (True, "Enter a number"),
    ([45], "Enter a number"),
    ({"score": 45}, "Enter a number"),
])
def test_invalid_scores_are_refused_and_nothing_changes(teacher, score, message):
    save(teacher)
    assert save(teacher, asmtScore=score) == (400, message)
    assert one("SELECT score FROM takes") == (45,)


def test_a_request_without_a_score_does_not_clear_it(teacher):
    save(teacher)
    body = {**CS101, "asmtId": "Midterm Exam", "student_id": "2099-0001"}
    assert teacher.put("/api/v2/class_record", json=body).status_code == 400
    assert one("SELECT score FROM takes") == (45,)


def test_unknown_student_or_assessment(teacher):
    assert save(teacher, asmtId="Nope")[0] == 404
    assert save(teacher, student_id="2099-0002")[0] == 404


@pytest.mark.parametrize("body", [[1], "text", 5])
def test_body_must_be_an_object(teacher, body):
    response = teacher.put("/api/v2/class_record", json=body)
    assert (response.status_code, response.json["message"]) == (400, "The request is not in the right format.")


HIGHEST = "The highest score must be a whole number from 1 to 999999."
WEIGHT = "Weight must be a number from 0.01% to 100%."


@pytest.mark.parametrize("change,message", [
    ({"title": "  "}, "Title cannot be empty."),
    ({"title": 5}, "Title cannot be empty."),
    ({"description": None}, "Description cannot be empty."),
    ({"description": "x" * 129}, "Description can't be longer than 128 characters."),
    ({"type": ""}, "Type cannot be empty."),
    ({"date_held": "soon"}, "Enter a valid date."),
    ({"date_held": None}, "Enter a valid date."),
    ({"max_score": 0}, HIGHEST), ({"max_score": -5}, HIGHEST), ({"max_score": 12.7}, HIGHEST),
    ({"max_score": "x"}, HIGHEST), ({"max_score": float("nan")}, HIGHEST), ({"max_score": 10**9}, HIGHEST),
    ({"weight": 0}, WEIGHT), ({"weight": -1}, WEIGHT), ({"weight": 7}, WEIGHT),
    ({"weight": "0.3"}, WEIGHT), ({"weight": float("nan")}, WEIGHT), ({"weight": True}, WEIGHT),
    ({"benchmark": float("inf")}, "Benchmark must be a number from 0.01% to 100%."),
    ({"selectedOutcomes": [99]}, "Choose a learning outcome from the list."),
    ({"selectedOutcomes": "1"}, "Choose a learning outcome from the list."),
])
def test_invalid_assessments_are_refused(teacher, change, message):
    before = one("SELECT * FROM assessment")
    added = teacher.post("/api/section/assessments/add", json={**assessment("New"), **change})
    edited = teacher.put("/api/section/assessments/edit", json={**assessment(old_title="Midterm Exam"), **change})
    assert (added.status_code, added.json["message"]) == (edited.status_code, edited.json["message"]) == (400, message)
    assert one("SELECT count(*) FROM assessment") == (1,)
    assert one("SELECT * FROM assessment") == before


def test_highest_score_cannot_go_below_a_saved_score(teacher):
    def edit(max_score):
        body = assessment(old_title="Midterm Exam", max_score=max_score, weight=1)
        response = teacher.put("/api/section/assessments/edit", json=body)
        return response.status_code, response.json["message"]

    save(teacher, asmtScore=45.5)
    assert edit(45) == (
        409, "The highest score can't be 45, because 1 saved score is above it (up to 45.5). Change the scores first."
    )
    assert one("SELECT max_score FROM assessment") == (50,)
    assert edit(46)[0] == 200
    assert edit(100)[0] == 200
