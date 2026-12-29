"""Classes, and the students and assessments in them."""
import pytest

from tests.conftest import ANA, BEN, CS101, CS102, SCALE, assessment, class_form, one, rows, save_score, url


@pytest.mark.parametrize("title", [
    "Rizal's Quiz",
    "Quiz_1",
    "50% Exam",
    "X') Over (), (Select 1) As \"Y",
    "A Very Long Midterm Examination Title That Is More Than Sixty Three Characters",
])
def test_any_title_works_in_grades(teacher, title):
    assert teacher.post(url(CS101, "assessments"), json=assessment(title)).status_code == 200
    assert save_score(teacher, CS101, title, 45).status_code == 200

    record = teacher.get(url(CS101, "grades")).json
    assert record["class_records"][0][title] == 45
    assert record["assessments"][title]["max_score"] == 50

    achievement = teacher.get(url(CS101, "outcome_results")).json["data"][0]
    assert achievement["clo_info"][0]["average_normalized"] == 90


def test_a_title_stays_as_it_was_typed(teacher):
    def save(title):
        return teacher.post(url(CS101, "assessments"), json={**assessment(title), "description": "about BFS and DFS"})

    # A small letter at the start could clash with the other keys of a row in Grades
    assert save("percentage of SQL joins").status_code == 200
    assert one("SELECT title, description FROM assessments") == ("Percentage of SQL joins", "About BFS and DFS")
    assert save("Percentage of sql joins").json["error"] == "This assessment title already exists"
    assert save("SQL quiz").status_code == 200
    ids = dict(rows("SELECT title, id FROM assessments"))
    change = lambda title: teacher.put(url(CS101, f"assessments/{ids['SQL quiz']}"), json=assessment(title)).status_code
    assert (change("SQL Quiz"), change("PERCENTAGE of SQL joins")) == (200, 409)


def test_grades_without_assessments(teacher):
    assert teacher.get(url(CS101, "grades")).json == {
        "class_records": None, "assessments": None,
    }


def test_missing_and_zero_are_different(teacher):
    def save(score):
        assert save_score(teacher, CS101, "Midterm Exam", score).status_code == 200
        shown = teacher.get(url(CS101, "grades")).json["class_records"][0]["Midterm Exam"]
        return shown, one("SELECT score, needs_review FROM scores")

    teacher.post(url(CS101, "assessments"), json=assessment())
    assert one("SELECT score, needs_review FROM scores") == (None, False)  # new cells start empty
    assert save(0) == (0, (0, False))
    assert save(None) == (None, (None, False))


def test_new_students_start_without_scores(teacher):
    teacher.post(url(CS101, "assessments"), json=assessment())
    teacher.post(url(CS101, "students"), json={"student_number": "2099-0002"})
    assert one("SELECT score FROM scores JOIN enrollments e ON e.id = enrollment_id WHERE student_id = 2") == (None,)


def test_saving_an_unknown_assessment_is_an_error(teacher):
    for ids in ({"enrollment_id": 1, "assessment_id": 99}, {"enrollment_id": 99, "assessment_id": 1}):
        assert teacher.put(url(CS101, "scores"), json={**ids, "score": 1}).status_code == 404
    assert teacher.put(url(CS101, "scores"), json={"enrollment_id": "1", "score": 1}).status_code == 400


def test_same_section_code_in_two_courses(teacher):
    response = teacher.post(url(CS102, "students"), json={"student_number": "2099-0001"})
    assert response.status_code == 200
    assert response.json["first_name"] == "Ana"


def test_enroll_errors(teacher):
    def enroll(student_id):
        response = teacher.post(url(CS101, "students"), json={"student_number": student_id})
        return response.status_code, response.json["error"]

    assert enroll("2099-0001") == (409, "Student 2099-0001 is already enrolled.")
    assert enroll("2099-9999") == (404, "Student 2099-9999 does not exist in the database.")
    assert enroll("") == (400, "Student ID cannot be empty.")


@pytest.mark.parametrize("change,message", [
    ({"first_name": " "}, "First name cannot be empty."),
    ({"year_level": "x"}, "Year level must be a number from 1 to 9."),
    ({"email": "ana@example"}, "Enter a complete email address."),
    ({"email": "ben@example.com"}, "Student ID and Email must be unique."),
])
def test_edit_student_errors(teacher, change, message):
    body = {
        "student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino",
        "year_level": 3, "program_code": "", "email": "ana@example.com", **change,
    }
    assert teacher.put(f"/api/students/{ANA}", json=body).json["error"] == message
    assert one("SELECT first_name, email FROM students WHERE id = 1") == ("Ana", "ana@example.com")


def test_removing_a_student_takes_the_scores_of_this_class_along(teacher):
    teacher.post(url(CS101, "assessments"), json=assessment())
    save_score(teacher, CS101, "Midterm Exam", 45)
    assert teacher.delete(url(CS101, "enrollments/1")).json == {"success": True}
    assert teacher.delete(url(CS101, "enrollments/1")).status_code == 404
    assert rows("SELECT * FROM scores") == rows("SELECT * FROM enrollments") == []
    assert one("SELECT count(*) FROM students") == (2,)


def test_import_students_who_exist(teacher):
    listed = [{"student_number": "2099-0001"}, {"student_number": "2099-0002"}]
    assert teacher.post(url(CS101, "students/import"), json={"rows": listed}).json == {"created": 0, "enrolled": 1}
    assert rows("SELECT student_id FROM enrollments ORDER BY 1") == [(ANA,), (BEN,)]


def test_edit_and_delete_assessment(teacher):
    teacher.post(url(CS101, "assessments"), json=assessment())
    assert teacher.post(url(CS101, "assessments"), json=assessment()).status_code == 409
    teacher.post(url(CS101, "assessments"), json=assessment("Quiz"))
    assert teacher.put(url(CS101, "assessments/1"), json=assessment("Quiz")).status_code == 409
    assert teacher.put(url(CS101, "assessments/1"), json=assessment("Final Exam")).status_code == 200
    assert teacher.put(url(CS101, "assessments/99"), json=assessment("Other")).status_code == 404

    listed = teacher.get(url(CS101, "assessments")).json["assessments"]
    assert [(a["title"], a["learning_outcome_ids"], a["date_given"]) for a in listed] == [("Final Exam", [1], "2026-10-01"), ("Quiz", [1], "2026-10-01")]

    save_score(teacher, CS101, "Final Exam", 45)
    assert teacher.delete(url(CS101, "assessments/1")).status_code == 200
    assert teacher.delete(url(CS101, "assessments/1")).status_code == 404
    assert one("SELECT count(*) FROM scores") == (1,)  # of the Quiz, which is not scored yet


def test_failed_assessment_is_not_half_saved(teacher):
    response = teacher.post(url(CS101, "assessments"), json=assessment(learning_outcome_ids=[1, 99]))
    assert (response.status_code, response.json["error"]) == (400, "Choose a learning outcome from the list.")
    assert one("SELECT count(*) FROM assessments") == (0,)


def test_title_that_is_too_long(teacher):
    response = teacher.post(url(CS101, "assessments"), json=assessment("A" * 101))
    assert (response.status_code, response.json["message"]) == (400, "Title can't be longer than 100 characters.")


def test_add_edit_and_read_class(teacher):
    added = teacher.post("/api/classes", json=class_form())
    assert (added.status_code, added.json["id"]) == (201, 3)
    assert teacher.post("/api/classes", json=class_form()).json["code"] == "class_exists"

    edited = class_form(section_code="CS5", course_name="Programming Lab", learning_outcomes=["One", "Second", "Third"], saved_outcomes=["One", "Two"])
    assert teacher.put(url(3), json=edited).status_code == 200
    shown = teacher.get(url(3)).json
    assert [(o["description"], o["target"]) for o in shown.pop("learning_outcomes")] == [("One", None), ("Second", None), ("Third", None)]
    assert shown == {
        "id": 3, "course_id": 1, "course_code": "CS101", "course_name": "Programming Lab", "section_code": "CS5",
        "academic_year": "2026-2027", "semester": "1st Semester", "outcome_target": 60,
        "grading_scale": {"minimums": SCALE, "school_default": SCALE, "status": "default", "can_change": True},
    }


def test_duplicate_class(teacher):
    teacher.post(url(CS101, "assessments"), json=assessment())
    copy = {"academic_year": "2026-2027", "semester": "2nd Semester", "section_code": "CS3", "include_assessments": True}
    response = teacher.post(url(CS101, "duplicate"), json=copy)
    assert response.status_code == 201
    assert teacher.post(url(CS101, "duplicate"), json=copy).status_code == 409
    copied = teacher.get(url(response.json["id"], "assessments")).json
    assert copied["assessments"][0]["learning_outcome_ids"] == [copied["learning_outcomes"][0]["id"]] != [1]


def test_class_list_has_student_counts(teacher, monkeypatch):
    from src.classes import model

    queries = []
    run_query = model.execute_query
    monkeypatch.setattr(model, "execute_query", lambda *a, **k: queries.append(a) or run_query(*a, **k))

    teacher.post(url(CS101, "students"), json={"student_number": "2099-0002"})
    classes = teacher.get("/api/classes").json["classes"]
    assert {c["course_code"]: c["student_count"] for c in classes} == {"CS101": 2, "CS102": 0}
    assert len(queries) == 1
    assert next(c for c in classes if c["id"] == CS101) == {
        "id": 1, "course_id": 1, "course_code": "CS101", "course_name": "Programming", "section_code": "CS3", "academic_year": "2026-2027",
        "semester": "1st Semester", "student_count": 2, "needs_setup": False, "high_score_count": 0, "has_custom_scale": False,
    }


def test_a_rule_only_the_database_noticed_is_a_clear_error(teacher, monkeypatch):
    monkeypatch.setattr("src.students.model.clean_details", lambda details: {**details, "program_code": None})
    details = {"student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "email": "ana@example.com", "year_level": 0}
    response = teacher.put(f"/api/students/{ANA}", json=details)
    assert response.status_code == 400 and "not possible" in response.json["message"]
    assert one("SELECT year_level FROM students WHERE id = 1") == (3,)
