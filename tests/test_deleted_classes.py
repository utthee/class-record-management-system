"""Deleting, restoring and duplicating classes."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import db_cursor, execute_query
from src.grades.class_grades import lock_class
from src.utils.sessions import start_session
from tests.conftest import ANA, CS101, CS102, TEACHER, assessment, class_form, enroll, one, rows, save_score, score_ids, url
from tests.test_other_teachers import ANA_DETAILS, CLASS_ROUTES, everything, send

NEW = class_form(section_code="CS3")  # the same course, term and section as CS101


@pytest.fixture(autouse=True)
def full_class(clean_database, teacher):
    """CS101 has one student, one scored assessment, and one link. Ben has no score."""
    execute_query("""
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'One', 1), (1, 'PO2', 'Two', 2);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2023);
        INSERT INTO learning_outcome_links VALUES (1, 1);
        INSERT INTO enrollments (class_id, student_id) VALUES (1, 2);
    """)
    teacher.post(url(CS101, "assessments"), json=assessment())
    assert save_score(teacher, CS101, "Midterm Exam", 45).status_code == 200


def delete(client, class_id=CS101, typed="CS3"):
    return client.delete(url(class_id), json={"typed_section_code": typed})


def restore(client, class_id=CS101):
    return client.post(url(class_id, "restore"))


def listed(client):
    return [item["course_code"] for item in client.get("/api/classes").json["classes"]]


def log():
    return rows("SELECT changed_by, action, target, changes FROM change_log ORDER BY id")


def test_shows_what_the_class_has(teacher):
    assert teacher.get(url(CS101, "contents")).json == {"student_count": 2, "assessment_count": 1, "score_count": 1, "session_count": 0}


@pytest.mark.parametrize("typed", ["", None, "cs3", "CS", "CS101", 3])
def test_the_section_code_has_to_be_typed(teacher, typed):
    response = delete(teacher, typed=typed)
    assert (response.status_code, response.json["message"]) == (400, "Type the section code CS3 to delete this class.")
    assert listed(teacher) == ["CS101", "CS102"] and log() == []


def test_delete_and_restore_change_nothing_in_the_class(teacher):
    before = everything()
    grades = teacher.get(url(CS101, "grades")).json
    assert delete(teacher).status_code == 200
    deleted = teacher.get("/api/classes/deleted").json["classes"]
    assert [(c["course_code"], c["semester"], c["student_count"], c["assessment_count"], c["score_count"]) for c in deleted] == [
        ("CS101", "1st Semester", 2, 1, 1),
    ]
    after = everything()
    assert {k: v for k, v in after.items() if k != "classes"} == {k: v for k, v in before.items() if k != "classes"}
    assert restore(teacher).status_code == 200
    after = everything()
    del before["classes"], after["classes"]  # only the time of the last change is different
    assert after == before
    assert teacher.get(url(CS101, "grades")).json == grades
    assert teacher.get("/api/classes/deleted").json == {"classes": []}
    assert log() == [
        ("teacher@g.msuiit.edu.ph", "delete_class", "CS101 CS3, 1st Semester 2026-2027", {"class_status": ["active", "deleted"]}),
        ("teacher@g.msuiit.edu.ph", "restore_class", "CS101 CS3, 1st Semester 2026-2027", {"class_status": ["deleted", "active"]}),
    ]


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_a_deleted_class_can_not_be_opened_or_changed(teacher, method, route, body):
    delete(teacher)
    before = everything()
    response = send(teacher, method, route, body)
    assert (response.status_code, response.json["message"]) == (404, "Class not found.")
    assert everything() == before


def test_only_the_owner_can_delete_see_and_restore(teacher, other_teacher, admin):
    for client in (other_teacher, admin):
        assert delete(client).status_code == 404
    delete(teacher)
    for client in (other_teacher, admin):
        assert client.get("/api/classes/deleted").json == {"classes": []}
        assert restore(client).status_code == 404
    assert listed(teacher) == ["CS102"]
    assert restore(teacher, CS102).status_code == 404  # not deleted
    assert restore(teacher).status_code == 200
    assert restore(teacher).status_code == 404  # already restored
    assert len(log()) == 2


def test_a_change_that_can_not_be_logged_is_not_saved(teacher, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.classes.deleted_classes.add_to_log", broken)
    assert delete(teacher).status_code == 500
    assert listed(teacher) == ["CS101", "CS102"]


def test_deleted_classes_are_not_in_results_or_totals(teacher, admin):
    def shown():
        results = admin.get("/api/admin/programs/1/results").json
        users = {u["email"]: u["class_count"] for u in admin.get("/api/admin/users").json["users"]}
        links = [o["link_count"] for o in admin.get("/api/admin/programs").json["programs"][0]["outcomes"]]
        return len(results["classes"]), len(results["terms"]), users["teacher@g.msuiit.edu.ph"], links

    assert shown() == (1, 1, 2, [1, 0])
    delete(teacher)
    assert shown() == (0, 0, 1, [0, 0])


def test_grades_can_not_be_emailed_from_a_deleted_class(teacher):
    delete(teacher)
    response = teacher.post("/api/emails", json={"to": "ana@example.com", "subject": "Hi", "html_content": "Hi"})
    assert response.status_code == 403


def test_commands_leave_deleted_classes_out(app, teacher):
    assert "CS101" in app.test_cli_runner().invoke(args=["grade-report"]).output
    delete(teacher)
    assert "CS101" not in app.test_cli_runner().invoke(args=["grade-report"]).output


def test_an_outcome_linked_in_a_deleted_class_stays(teacher, admin):
    delete(teacher)
    outcome = admin.get("/api/admin/programs").json["programs"][0]["outcomes"][0]
    assert (outcome["link_count"], outcome["deleted_link_count"]) == (0, 1)
    assert admin.delete("/api/admin/outcomes/1").status_code == 409
    restore(teacher)
    assert one("SELECT count(*) FROM learning_outcome_links") == (1,)


def test_students_of_a_deleted_class_stay_protected(teacher, other_teacher, admin):
    """The class can come back, so another teacher can't change where its grades are sent."""
    execute_query("INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (1, 1, 'X1', 2)")
    enroll(3, ANA)
    delete(teacher)
    assert other_teacher.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "email": "new@example.com"}).status_code == 403
    assert teacher.put(f"/api/students/{ANA}", json=ANA_DETAILS).status_code == 404  # not in an open class anymore
    assert [s["id"] for s in admin.get("/api/admin/students").json["students"]] == [ANA]


def test_a_new_class_offers_to_restore_the_deleted_one(teacher, other_teacher):
    delete(teacher)
    execute_query("INSERT INTO learning_outcomes (class_id, number, description) VALUES (2, 1, 'One')")
    before = everything()
    for response in (teacher.post("/api/classes", json=NEW), teacher.put(url(CS102), json=NEW)):
        assert (response.status_code, response.json["code"], response.json["class"]["id"]) == (409, "deleted_class", CS101)
        assert "CS101 CS3, 1st Semester 2026-2027 is in your deleted classes" in response.json["message"]
    # Someone else only hears that it exists, as before
    response = other_teacher.post("/api/classes", json=NEW)
    assert (response.status_code, response.json["code"]) == (409, "class_exists") and "deleted" not in response.json["message"]
    assert "class" not in response.json
    assert everything() == before

    restore(teacher)
    response = teacher.post(url(CS101, "duplicate"), json=NEW)
    assert (response.status_code, response.json["code"]) == (409, "class_exists")  # it is itself, and not deleted


def test_duplicating_offers_to_restore_too(teacher):
    execute_query("INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (1, 1, 'CS9', 1)")
    assert delete(teacher, 3, "CS9").status_code == 200
    copy = {"academic_year": "2026-2027", "semester": "1", "section_code": "CS9", "include_assessments": True}
    response = teacher.post(url(CS101, "duplicate"), json=copy)
    assert (response.status_code, response.json["code"]) == (409, "deleted_class")
    assert (response.json["class"]["id"], response.json["class"]["section_code"]) == (3, "CS9")  # not the ID of its term, which is 1


def test_scores_and_deleting_wait_for_each_other(app, teacher):
    """A score that is saved while the class is being deleted is refused, not lost quietly."""
    client = app.test_client()
    client.set_cookie("auth_token", start_session(TEACHER))
    body = {**score_ids(CS101, "Midterm Exam"), "score": 10}
    with ThreadPoolExecutor(1) as pool:
        with db_cursor() as cursor:
            lock_class(cursor, CS101, exclusive=True)
            waiting = pool.submit(client.put, url(CS101, "scores"), json=body)
            for _ in range(100):  # until it waits for the lock
                if one("SELECT count(*) FROM pg_locks WHERE NOT granted")[0]:
                    break
                execute_query("SELECT pg_sleep(0.02)")
            else:
                pytest.fail("The score did not wait.")
            cursor.execute("UPDATE classes SET deleted_at = now() WHERE id = 1")
        assert waiting.result().status_code == 404
    assert one("SELECT max(score) FROM scores") == (45,)


# ---- Duplicating with special characters

@pytest.mark.parametrize("section_code,course_code", [
    ("A/B #1", "CS 1%"), ("?a=1&b=2", "C++"), ("%2F", "a\\b"), ("Ñ-ü 日本", "É/É"), ("'\"<b>", "x;--"), ("..", "."), ("/", "//"),
])
def test_duplicate_works_with_every_code(teacher, section_code, course_code):
    form = class_form(section_code=section_code, new_course={"code": course_code, "name": "Odd"}, learning_outcomes=["One", "Two"])
    original = teacher.post("/api/classes", json=form).json["id"]
    # The new course is not in a program yet, so an admin links it first
    execute_query("INSERT INTO program_courses (program_id, course_id, type, curriculum_year) SELECT 1, course_id, 'major', 2023 FROM classes WHERE id = %s", (original,))
    first, second = [outcome["id"] for outcome in teacher.get(url(original)).json["learning_outcomes"]]
    for learning_outcome_id, po in ((first, 1), (first, 2), (second, 2)):
        assert teacher.put(url(original, f"learning_outcomes/{learning_outcome_id}/links/{po}"), json={"is_linked": True}).status_code == 200
    teacher.post(url(original, "assessments"), json=assessment(learning_outcome_ids=[second]))
    copy = {"academic_year": "2026-2027", "semester": "2nd Semester", "section_code": f" {section_code} ", "include_assessments": True}
    response = teacher.post(url(original, "duplicate"), json=copy)
    assert response.status_code == 201, response.json

    def content(class_id):
        return [rows(query, (class_id,)) for query in (
            "SELECT number, description FROM learning_outcomes WHERE class_id = %s ORDER BY 1",
            "SELECT number, outcome_id FROM learning_outcome_links JOIN learning_outcomes lo ON lo.id = learning_outcome_id WHERE class_id = %s ORDER BY 1, 2",
            "SELECT title, number FROM assessment_learning_outcomes l JOIN assessments a ON a.id = assessment_id JOIN learning_outcomes lo ON lo.id = learning_outcome_id WHERE l.class_id = %s",
            "SELECT title, max_score FROM assessments WHERE class_id = %s",
        )]
    assert content(response.json["id"]) == content(original)
    assert content(original)[:3] == [[(1, "One"), (2, "Two")], [(1, 1), (1, 2), (2, 2)], [("Midterm Exam", 2)]]
    # Old links and deleting work with them too
    old = {"academic_year": "2026-2027", "semester": "1", "section_code": section_code, "course_code": course_code}
    assert teacher.get("/api/classes/find", query_string=old).json == {"id": original}
    assert delete(teacher, original, section_code).status_code == 200
    assert restore(teacher, original).status_code == 200
