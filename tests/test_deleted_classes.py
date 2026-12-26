"""Deleting, restoring and duplicating classes."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import FetchMode, db_cursor, execute_query
from src.utils.class_grades import lock_section
from src.utils.sessions import start_session
from tests.conftest import CS101, CS102, TEACHER, assessment, one
from tests.test_other_teachers import ANA, CLASS_ROUTES, everything, send

SCORE = {"asmtId": "Midterm Exam", "asmtScore": 45, "student_id": "2099-0001"}
NEW = {
    "academicYearValue": "2026-2027", "semesterValue": "1", "sectionCodeValue": "CS3", "subjectCodeValue": "CS101",
    "subjectNameValue": "Again", "learningOutcomeValues": ["Again"],
}


@pytest.fixture(autouse=True)
def full_class(clean_database, teacher):
    """CS101 has one student, one scored assessment, and one link. Ben has no score."""
    execute_query("""
        INSERT INTO program VALUES ('BSCS', 'Computer Science');
        INSERT INTO program_outcome (program_code, code, description, display_order) VALUES ('BSCS', 'PO1', 'One', 1), ('BSCS', 'PO2', 'Two', 2);
        INSERT INTO learning_outcome_link VALUES (1, 'CS3', 'CS101', '2026-2027', 1, 1);
        INSERT INTO enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1);
    """)
    teacher.post("/api/section/assessments/add", json=assessment())
    assert teacher.put("/api/v2/class_record", json={**CS101, **SCORE}).status_code == 200


def delete(client, section=CS101, typed="CS3"):
    return client.delete("/api/section", json={**section, "typed_section_code": typed})


def restore(client, section=CS101):
    return client.post("/api/section/restore", json=section)


def listed(client):
    return [item["subject_code"] for item in client.get("/api/section").json["subjects"]]


def log():
    return execute_query("SELECT changed_by, action, target, changes FROM change_log ORDER BY id", fetch=FetchMode.ALL)


def test_shows_what_the_class_has(teacher):
    assert teacher.get("/api/section/contents", query_string=CS101).json == {"student_count": 2, "assessment_count": 1, "score_count": 1}


@pytest.mark.parametrize("typed", ["", None, "cs3", "CS", "CS101", 3])
def test_the_section_code_has_to_be_typed(teacher, typed):
    response = delete(teacher, typed=typed)
    assert (response.status_code, response.json["message"]) == (400, "Type the section code CS3 to delete this class.")
    assert listed(teacher) == ["CS101", "CS102"] and log() == []


def test_delete_and_restore_change_nothing_in_the_class(teacher):
    before = everything()
    grades = teacher.get("/api/class_record", query_string=CS101).json
    assert delete(teacher).status_code == 200
    deleted = teacher.get("/api/section/deleted").json["classes"]
    assert [(c["subject_code"], c["semester"], c["student_count"], c["assessment_count"], c["score_count"]) for c in deleted] == [
        ("CS101", "1st Semester", 2, 1, 1),
    ]
    after = everything()
    assert {k: v for k, v in after.items() if k != "section"} == {k: v for k, v in before.items() if k != "section"}
    assert restore(teacher).status_code == 200
    assert everything() == before
    assert teacher.get("/api/class_record", query_string=CS101).json == grades
    assert teacher.get("/api/section/deleted").json == {"classes": []}
    assert log() == [
        ("teacher@g.msuiit.edu.ph", "delete_class", "CS101 CS3, 1st Semester 2026-2027", {"class_status": ["active", "deleted"]}),
        ("teacher@g.msuiit.edu.ph", "restore_class", "CS101 CS3, 1st Semester 2026-2027", {"class_status": ["deleted", "active"]}),
    ]


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_a_deleted_class_can_not_be_opened_or_changed(teacher, method, route, body):
    delete(teacher)
    before = everything()
    response = send(teacher, method, route, body, CS101)
    assert (response.status_code, response.json["message"]) == (404, "Section not found.")
    assert everything() == before


def test_only_the_owner_can_delete_see_and_restore(teacher, other_teacher, admin):
    for client in (other_teacher, admin):
        assert delete(client).status_code == 404
    delete(teacher)
    for client in (other_teacher, admin):
        assert client.get("/api/section/deleted").json == {"classes": []}
        assert restore(client).status_code == 404
    assert listed(teacher) == ["CS102"]
    assert restore(teacher, CS102).status_code == 404  # not deleted
    assert restore(teacher).status_code == 200
    assert restore(teacher).status_code == 404  # already restored
    assert len(log()) == 2


def test_a_change_that_can_not_be_logged_is_not_saved(teacher, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.section.deleted.add_to_log", broken)
    assert delete(teacher).status_code == 500
    assert listed(teacher) == ["CS101", "CS102"]


def test_deleted_classes_are_not_in_results_or_totals(teacher, admin):
    def shown():
        results = admin.get("/api/admin/program_results", query_string={"program": "BSCS"}).json
        users = {u["email"]: u["class_count"] for u in admin.get("/api/admin/users").json["users"]}
        links = [o["link_count"] for o in admin.get("/api/admin/programs").json["programs"][0]["outcomes"]]
        return len(results["classes"]), len(results["terms"]), users["teacher@g.msuiit.edu.ph"], links

    assert shown() == (1, 1, 2, [1, 0])
    delete(teacher)
    assert shown() == (0, 0, 1, [0, 0])


def test_grades_can_not_be_emailed_from_a_deleted_class(teacher):
    delete(teacher)
    response = teacher.post("/api/class_record/send_email", json={"to": "ana@example.com", "subject": "Hi", "html_content": "Hi"})
    assert response.status_code == 403


def test_commands_leave_deleted_classes_out(app, teacher):
    execute_query("UPDATE enrolls SET grade = 1")
    delete(teacher)
    output = app.test_cli_runner().invoke(args=["recalculate-grades"]).output
    assert "already matches" in output and "CS101" not in output


def test_an_outcome_linked_in_a_deleted_class_stays(teacher, admin):
    delete(teacher)
    outcome = admin.get("/api/admin/programs").json["programs"][0]["outcomes"][0]
    assert (outcome["link_count"], outcome["deleted_link_count"]) == (0, 1)
    assert admin.delete("/api/admin/program_outcomes/1").status_code == 409
    restore(teacher)
    assert one("SELECT count(*) FROM learning_outcome_link") == (1,)


def test_students_of_a_deleted_class_stay_protected(teacher, other_teacher, admin):
    """The class can come back, so another teacher can't change where its grades are sent."""
    execute_query("""INSERT INTO section VALUES ('X1', 'MINE', 'Mine', '2026-2027', 1, 2);
                     INSERT INTO enrolls VALUES ('2099-0001', 'X1', 'MINE', '2026-2027', 1)""")
    delete(teacher)
    assert other_teacher.post("/api/edit/student", json={**ANA, "email": "new@example.com"}).status_code == 403
    assert teacher.post("/api/edit/student", json=ANA).status_code == 404  # not in an open class anymore
    assert [s["student_id"] for s in admin.get("/api/admin/students").json["students"]] == ["2099-0001"]


def test_a_new_class_offers_to_restore_the_deleted_one(teacher, other_teacher):
    delete(teacher)
    before = everything()
    copy = {**CS102, "new_academic_year": "2026-2027", "new_semester": "1", "new_section_code": "CS3", "include_asmts": False}
    renamed = {**CS102, **NEW}
    for response in (teacher.post("/api/section", json=NEW), teacher.put("/api/section", json=renamed)):
        assert (response.status_code, response.json["code"]) == (409, "deleted_class")
        assert "CS101 CS3, 1st Semester 2026-2027 is in your deleted classes" in response.json["message"]
    # Someone else only hears that it exists, as before
    response = other_teacher.post("/api/section", json=NEW)
    assert response.status_code == 409 and response.json.get("code") is None and "deleted" not in response.json["message"]
    assert everything() == before

    execute_query("INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 1, 'One', 'CS102')")
    delete(teacher, CS102)
    restore(teacher)
    response = teacher.post("/api/section/duplicate", json={**copy, **CS101, "new_section_code": "CS3"})
    assert response.status_code == 409 and response.json.get("code") is None  # it is itself, and not deleted


def test_duplicating_offers_to_restore_too(teacher):
    execute_query("INSERT INTO section VALUES ('CS9', 'CS101', 'Old', '2026-2027', 1, 1)")
    delete(teacher, {**CS101, "section_code": "CS9"}, "CS9")
    response = teacher.post("/api/section/duplicate", json={
        **CS101, "new_academic_year": "2026-2027", "new_semester": "1", "new_section_code": "CS9", "include_asmts": True,
    })
    assert (response.status_code, response.json["code"]) == (409, "deleted_class")


def test_scores_and_deleting_wait_for_each_other(app, teacher):
    """A score that is saved while the class is being deleted is refused, not lost quietly."""
    client = app.test_client()
    client.set_cookie("auth_token", start_session(TEACHER))
    section = ("CS3", "CS101", "2026-2027", "1")
    with ThreadPoolExecutor(1) as pool:
        with db_cursor() as cursor:
            lock_section(cursor, section, exclusive=True)
            waiting = pool.submit(client.put, "/api/v2/class_record", json={**CS101, **SCORE, "asmtScore": 10})
            for _ in range(100):  # until it waits for the lock
                if one("SELECT count(*) FROM pg_locks WHERE NOT granted")[0]:
                    break
                execute_query("SELECT pg_sleep(0.02)")
            else:
                pytest.fail("The score did not wait.")
            cursor.execute("UPDATE section SET deleted_at = now() WHERE subject_code = 'CS101'")
        assert waiting.result().status_code == 404
    assert one("SELECT max(score) FROM takes") == (45,)


# ---- Duplicating with special characters

@pytest.mark.parametrize("section_code,subject_code", [
    ("A/B #1", "CS 1%"), ("?a=1&b=2", "C++"), ("%2F", "a\\b"), ("Ñ-ü 日本", "É/É"), ("'\"<b>", "x;--"), ("..", "."), ("/", "//"),
])
def test_duplicate_works_with_every_code(teacher, section_code, subject_code):
    form = {**NEW, "sectionCodeValue": section_code, "subjectCodeValue": subject_code, "learningOutcomeValues": ["One", "Two"]}
    assert teacher.post("/api/section", json=form).status_code == 201
    original = {**CS101, "section_code": section_code, "subject_code": subject_code}
    for code, po in ((1, 1), (1, 2), (2, 2)):
        assert teacher.put("/api/section/program_outcomes/link", json={
            **original, "code": code, "description": ["One", "Two"][code - 1], "program_outcome_id": po, "is_linked": True,
        }).status_code == 200
    teacher.post("/api/section/assessments/add", json={**assessment(selectedOutcomes=[2]), **original})
    response = teacher.post("/api/section/duplicate", json={
        **original, "new_academic_year": "2026-2027", "new_semester": "2nd Semester", "new_section_code": f" {section_code} ", "include_asmts": True,
    })
    assert response.status_code == 200, response.json

    def content(semester):
        key = (section_code, subject_code, semester)
        where = "WHERE section_code = %s AND subject_code = %s AND semester = %s ORDER BY 1, 2"
        return [execute_query(f"SELECT {columns} FROM {table} {where}", key, FetchMode.ALL) for table, columns in (
            ("learning_outcome", "code, description"), ("learning_outcome_link", "learning_outcome_code, program_outcome_id"),
            ("assessment_learning_outcome", "title, learning_outcome_code"), ("assessment", "title, max_score"),
        )]
    assert content(2) == content(1)
    assert content(2)[:3] == [[(1, "One"), (2, "Two")], [(1, 1), (1, 2), (2, 2)], [("Midterm Exam", 2)]]
    # Deleting works with them too
    assert delete(teacher, original, section_code).status_code == 200
    assert restore(teacher, original).status_code == 200
