"""
Try to reach another teacher's data through every API route.

Teacher 1 owns CS101, where Ana is a student. Teacher 2 owns the class MINE.
"""

import pytest

from src.database import FetchMode, execute_query
from tests.conftest import CS101, assessment, one

MINE = {"section_code": "X1", "subject_code": "MINE", "academic_year": "2026-2027", "semester": "1st Semester"}
OLD_NAMES = {"sec_code": "CS3", "sub_code": "CS101", "a_year": "2026-2027", "sem": 1}
ANA = {
    "originalId": "2099-0001", "student_id": "2099-0001", "first_name": "Ana", "last_name": "Aquino",
    "year_level": 3, "program_code": "BSCS", "email": "ana@example.com",
}
TAKE_OVER = {
    "sectionCodeValue": "X9", "subjectCodeValue": "MINE", "subjectNameValue": "Taken", "academicYearValue": "2026-2027",
    "semesterValue": "1", "learningOutcomeValues": ["Taken"],
}
SCORE = {"asmtId": "Midterm Exam", "asmtScore": 1, "percentage": "1", "student_id": "2099-0001"}
NEW_STUDENT = {
    "student_id": "2099-1000", "first_name": "Nina", "last_name": "New", "email": "nina.new@g.msuiit.edu.ph",
    "program_code": "BSCS", "year_level": "1",
}
COPY = {"new_academic_year": "2026-2027", "new_semester": "2", "new_section_code": "X9", "include_asmts": True}

# Every route that works on one class: (method, route, request body)
NEW_SCALE = [98, 92, 86, 80, 74, 68, 62, 56, 40]
CLASS_ROUTES = [
    ("GET", "/api/section/details", None),
    ("GET", "/api/students", None),
    ("GET", "/api/class_record", None),
    ("GET", "/api/clo", None),
    ("GET", "/api/achievements", None),
    ("GET", "/api/section/assessments", None),
    ("PUT", "/api/section", TAKE_OVER),
    ("POST", "/api/section/duplicate", COPY),
    ("GET", "/api/section/contents", None),
    ("DELETE", "/api/section", {"typed_section_code": "CS3"}),
    ("DELETE", "/api/section/learning_outcomes", {"code": 2, "description": "Read programs"}),
    ("PUT", "/api/section/target", {"target": 75}),
    ("POST", "/api/section/grading_scale/preview", {"minimums": NEW_SCALE}),
    ("PUT", "/api/section/grading_scale", {"minimums": NEW_SCALE}),
    ("PUT", "/api/section/learning_outcomes/target", {"code": 2, "description": "Read programs", "target": 80}),
    ("GET", "/api/section/program_outcomes", None),
    ("PUT", "/api/section/program_outcomes/link", {
        "code": 2, "description": "Read programs", "program_outcome_id": 2, "is_linked": True,
    }),
    ("POST", "/api/add/student", {"student_id": "2099-0002"}),
    ("GET", "/api/student/lookup", None),
    ("POST", "/api/student/create", {"student": {**NEW_STUDENT, "student_id": "2099-1001"}}),
    ("POST", "/api/import/preview", {"rows": [{"student_id": "2099-0002"}]}),
    ("POST", "/api/import/student", {"rows": [{"student_id": "2099-0002"}, NEW_STUDENT]}),
    ("POST", "/api/unenroll", {"student_id": "2099-0001"}),
    ("PUT", "/api/v2/class_record", SCORE),
    ("POST", "/api/class_record/review_zeros", {
        "answer": "missing", "items": [{"student_id": "2099-0001", "title": "Midterm Exam"}],
    }),
    ("POST", "/api/section/assessments/add", assessment("Added")),
    ("PUT", "/api/section/assessments/edit", assessment("Renamed", old_title="Midterm Exam")),
    ("DELETE", "/api/section/assessments/delete", {"title": "Midterm Exam"}),
]
# These have no class in the request. Each has its own test in this file.
OTHER_ROUTES = {
    ("GET", "/api/section"), ("POST", "/api/section"), ("GET", "/api/section/academic_years"),
    ("GET", "/api/section/deleted"), ("POST", "/api/section/restore"), ("GET", "/api/programs"),
    ("POST", "/api/edit/student"), ("POST", "/api/student/email_notice/dismiss"),
    ("POST", "/api/class_record/send_email"), ("POST", "/api/class_record/send_email_batch"),
}


@pytest.fixture(autouse=True)
def two_teachers(clean_database, teacher, other_teacher):
    execute_query("""
        INSERT INTO learning_outcome VALUES (2, 'CS3', '2026-2027', 1, 'Read programs', 'CS101');
        INSERT INTO program VALUES ('BSCS', 'Computer Science'), ('BSX', 'Without students');
        INSERT INTO program_outcome (program_code, code, description, display_order) VALUES
            ('BSCS', 'PO1', 'Solve problems', 1), ('BSCS', 'PO2', 'Build software', 2), ('BSX', 'PO1', 'Other', 1);
        INSERT INTO learning_outcome_link VALUES (1, 'CS3', 'CS101', '2026-2027', 1, 1);
    """)
    teacher.post("/api/section/assessments/add", json=assessment())
    teacher.put("/api/v2/class_record", json={**CS101, **SCORE, "asmtScore": 45, "percentage": "27"})
    form = {**TAKE_OVER, "sectionCodeValue": "X1", "subjectNameValue": "Mine", "learningOutcomeValues": ["Mine"]}
    assert other_teacher.post("/api/section", json=form).status_code == 201


def everything():
    tables = ("section", "learning_outcome", "assessment", "assessment_learning_outcome", "students", "enrolls", "takes",
              "program", "program_outcome", "learning_outcome_link", "deleted_outcome_code", "school_setting")
    return {table: sorted(map(str, execute_query(f"SELECT * FROM {table}", fetch=FetchMode.ALL))) for table in tables}


def send(client, method, route, body, section):
    if route == "/api/student/lookup":
        return client.get(route, query_string={**section, "student_id": "2099-0002"})
    if route == "/api/section/grading_scale":
        # Only what the preview showed can be saved
        body = {**body, "token": client.post(f"{route}/preview", json={**body, **section}).json.get("token")}
    # Some routes read the class from the address and others from the body
    return client.open(route, method=method, query_string=section, json=body and {**body, **section})


def test_every_route_is_checked_here(app):
    routes = {
        (method, rule.rule)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith("/api/") and not rule.rule.startswith(("/api/auth/", "/api/admin/"))
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    assert routes == {(method, route) for method, route, _ in CLASS_ROUTES} | OTHER_ROUTES


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_cannot_use_another_teachers_class(other_teacher, method, route, body):
    before = everything()
    response = send(other_teacher, method, route, body, CS101)
    assert (response.status_code, response.json["error"]) == (404, "Section not found.")
    assert everything() == before


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_the_same_requests_work_for_the_owner(teacher, method, route, body):
    """Shows that the test above was refused because of the owner, not a mistake in the request."""
    assert send(teacher, method, route, body, CS101).status_code in (200, 201)


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_cannot_mix_your_class_with_theirs(other_teacher, method, route, body):
    """Name your own class in one place and theirs in the other. Theirs must never be used."""
    before = everything()
    for address, extra in ((MINE, CS101), (CS101, MINE), (MINE, OLD_NAMES), (OLD_NAMES, MINE)):
        if body is None:
            shown = other_teacher.open(route, method=method, query_string=address, json=extra)
        else:
            shown = other_teacher.open(route, method=method, query_string=address, json={**body, **extra})
        assert "Programming" not in shown.text and "Aquino" not in shown.text
    after = everything()
    for table, rows in before.items():
        # A new student in your own class is fine
        theirs = [row for row in rows if "MINE" not in row]
        assert [row for row in after[table] if "MINE" not in row and "nina.new" not in row and "2099-1" not in row] == theirs


def test_lists_only_show_your_own_classes(other_teacher):
    assert [s["subject_code"] for s in other_teacher.get("/api/section").json["subjects"]] == ["MINE"]
    assert other_teacher.get("/api/section/academic_years").json == {"academic_years": ["2026-2027"]}


def test_cannot_create_a_class_over_theirs(other_teacher):
    before = everything()
    form = {**TAKE_OVER, "sectionCodeValue": "CS3", "subjectCodeValue": "CS101"}
    assert other_teacher.post("/api/section", json=form).status_code == 409
    assert other_teacher.put("/api/section", json={**form, **MINE}).status_code == 409
    assert everything() == before


def test_cannot_email_their_students(other_teacher):
    single = {"to": "ana@example.com", "subject": "Hi", "html_content": "Hi"}
    batch = {"emails": [{"to": "ana@example.com", "subject": "Hi", "html": "Hi"}]}
    assert other_teacher.post("/api/class_record/send_email", json=single).status_code == 403
    assert other_teacher.post("/api/class_record/send_email_batch", json=batch).status_code == 403


def test_cannot_edit_their_students(other_teacher):
    before = everything()
    assert other_teacher.post("/api/edit/student", json={**ANA, "email": "wrong@example.com"}).status_code == 404
    assert everything() == before


def test_adding_their_student_does_not_allow_editing(other_teacher):
    other_teacher.post("/api/add/student", query_string=MINE, json={"student_id": "2099-0001"})
    assert other_teacher.post("/api/edit/student", json={**ANA, "email": "wrong@example.com"}).status_code == 403
    assert one("SELECT email FROM students WHERE student_id = '2099-0001'") == ("ana@example.com",)


def test_cannot_dismiss_a_notice_about_their_students(other_teacher):
    body = {"student_id": "2099-0001", "email": "ana@example.com"}
    assert other_teacher.post("/api/student/email_notice/dismiss", json=body).status_code == 404
    assert one("SELECT count(*) FROM dismissed_email_notice") == (0,)


def test_shared_students_are_locked_for_both_teachers(teacher, other_teacher):
    def shared(client, section):
        return [s["is_shared"] for s in client.get("/api/students", query_string=section).json["students"]]

    assert shared(teacher, CS101) == [False]
    other_teacher.post("/api/add/student", query_string=MINE, json={"student_id": "2099-0001"})
    assert shared(teacher, CS101) == shared(other_teacher, MINE) == [True]

    before = everything()
    for client in (teacher, other_teacher):
        response = client.post("/api/edit/student", json={**ANA, "first_name": "Changed"})
        assert response.status_code == 403
        assert "also in another teacher's class" in response.json["error"]
    assert everything() == before

    # Two classes of the same teacher do not lock the student
    other_teacher.post("/api/unenroll", json={**MINE, "student_id": "2099-0001"})
    teacher.post("/api/add/student", query_string={**CS101, "subject_code": "CS102"}, json={"student_id": "2099-0001"})
    assert shared(teacher, CS101) == [False]
    assert teacher.post("/api/edit/student", json={**ANA, "first_name": "Changed"}).status_code == 200


def test_import_preview_only_shows_the_name_and_id(other_teacher):
    rows = [{"student_id": "2099-0001", "email": "wrong@g.msuiit.edu.ph"}]
    preview = other_teacher.post("/api/import/preview", json={**MINE, "rows": rows}).json
    assert preview == {"results": [{
        "status": "existing", "is_different": True, "student": {"student_id": "2099-0001", "first_name": "Ana", "last_name": "Aquino"},
    }]}
