import jwt
import pytest

from tests.conftest import CS101, assessment, one

SECTION_REQUESTS = [
    ("GET", "/api/section/details", None),
    ("GET", "/api/students", None),
    ("GET", "/api/class_record", None),
    ("GET", "/api/clo", None),
    ("GET", "/api/achievements", None),
    ("GET", "/api/section/assessments", None),
    ("POST", "/api/add/student", {"student_id": "2099-0002"}),
    ("POST", "/api/import/student", {}),
    ("POST", "/api/import/preview", {**CS101, "students": ["2099-0002"]}),
    ("POST", "/api/unenroll", {**CS101, "student_id": "2099-0001"}),
    ("PUT", "/api/v2/class_record", {**CS101, "asmtId": "X", "asmtScore": 1, "percentage": "1", "student_id": "2099-0001"}),
    ("POST", "/api/section/assessments/add", assessment()),
    ("PUT", "/api/section/assessments/edit", assessment(old_title="X")),
    ("DELETE", "/api/section/assessments/delete", {**CS101, "title": "X"}),
    ("PUT", "/api/section", {
        **CS101, "sectionCodeValue": "CS3", "subjectCodeValue": "CS101", "subjectNameValue": "Taken over",
        "academicYearValue": "2026-2027", "semesterValue": "1", "learningOutcomeValues": ["Changed"],
    }),
    ("POST", "/api/section/2026-2027/1st Semester/CS3/CS101/duplicate", {
        "academic_year": "2026-2027", "semester": "2nd Semester", "section_code": "CS9",
        "subject_code": "CS101", "include_asmts": True,
    }),
]


def test_every_api_route_needs_a_login(app, anonymous):
    checked = 0
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/") or rule.rule.startswith("/api/auth/"):
            continue
        url = rule.rule.replace("<", "").replace(">", "")
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            assert anonymous.open(url, method=method, json={}).status_code == 401, f"{method} {url}"
            checked += 1
    assert checked >= 18


def test_login_signed_with_another_key_is_rejected(anonymous):
    anonymous.set_cookie("auth_token", jwt.encode({"user_id": 1}, "keysosecretnooneknow", algorithm="HS256"))
    assert anonymous.get("/api/section").status_code == 401


@pytest.mark.parametrize("method,url,body", SECTION_REQUESTS)
def test_other_teachers_cannot_use_a_section(other_teacher, method, url, body):
    response = other_teacher.open(url, method=method, json=body, query_string=CS101)
    assert response.status_code == 404
    assert one("SELECT count(*) FROM enrolls") == (1,)
    assert one("SELECT description FROM learning_outcome") == ("Write programs",)


def test_teachers_only_list_their_own_sections(teacher, other_teacher):
    assert len(teacher.get("/api/section").json["subjects"]) == 2
    assert other_teacher.get("/api/section").json["subjects"] == []


def test_only_edit_students_in_your_sections(teacher, other_teacher):
    body = {
        "originalId": "2099-0001", "student_id": "2099-0001", "first_name": "Anna", "last_name": "Aquino",
        "year_level": 4, "program_code": "BSIT", "email": "ana@example.com",
    }
    assert other_teacher.post("/api/edit/student", json=body).status_code == 404
    assert teacher.post("/api/edit/student", json=body).json == {"success": True}
    assert one("SELECT first_name, year_level, program_code FROM students WHERE student_id = '2099-0001'") == ("Anna", 4, "BSIT")


def log_in(client, monkeypatch, email):
    monkeypatch.setattr("src.auth.controller.verify_google_token", lambda token: {"email": email, "name": "Someone"})
    return client.post("/api/auth/google", json={"token": "x"}).status_code


def test_only_approved_teachers_can_log_in(anonymous, monkeypatch):
    assert log_in(anonymous, monkeypatch, "student@g.msuiit.edu.ph") == 403
    assert log_in(anonymous, monkeypatch, "teacher@gmail.com") == 403
    assert anonymous.get("/api/section").status_code == 401
    assert log_in(anonymous, monkeypatch, "other@g.msuiit.edu.ph") == 200
    assert anonymous.get("/api/section").status_code == 200


def test_removed_teacher_loses_access(teacher, monkeypatch):
    monkeypatch.setattr("src.utils.access.TEACHER_EMAILS", set())
    assert teacher.get("/api/section").status_code == 403
    assert teacher.get("/api/auth/verify").json["authenticated"] is False


def test_login_page_can_read_the_client_id(anonymous):
    assert anonymous.get("/api/auth/client_id").json == {"client_id": "test-client-id"}
