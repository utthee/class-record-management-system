import jwt

from tests.conftest import one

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
