import re

import jwt
import pytest

from src.database import execute_query
from tests.conftest import one


# The sign-in page shows the logo of the school, so these two are open to everyone. They only read one public picture
LOGO_ROUTES = {"/api/school-logo", "/api/school-logo/<version>.png"}


def test_every_api_route_needs_a_login(app, anonymous):
    checked = 0
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/") or rule.rule.startswith("/api/auth/"):
            continue
        if rule.rule in LOGO_ROUTES:
            assert rule.methods == {"GET", "HEAD", "OPTIONS"}
            continue
        url = re.sub(r"<int:\w+>", "1", rule.rule)
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            assert anonymous.open(url, method=method, json={}).status_code == 401, f"{method} {url}"
            checked += 1
    assert checked >= 80


def test_login_signed_with_another_key_is_rejected(anonymous):
    anonymous.set_cookie("auth_token", jwt.encode({"user_id": 1}, "keysosecretnooneknow", algorithm="HS256"))
    assert anonymous.get("/api/classes").status_code == 401


def test_teachers_only_list_their_own_classes(teacher, other_teacher):
    assert len(teacher.get("/api/classes").json["classes"]) == 2
    assert other_teacher.get("/api/classes").json["classes"] == []


def test_only_edit_students_in_your_classes(teacher, other_teacher):
    body = {
        "student_number": "2099-0001", "first_name": "Anna", "last_name": "Aquino",
        "year_level": 4, "program_code": "bsit ", "email": "ana@example.com",
    }
    assert other_teacher.put("/api/students/1", json=body).status_code == 404
    refused = teacher.put("/api/students/1", json=body)
    assert (refused.status_code, refused.json["message"]) == (400, "There is no program with the code BSIT. An administrator can add it.")
    execute_query("INSERT INTO programs (code) VALUES ('BSIT')")
    assert teacher.put("/api/students/1", json=body).json == {"success": True}
    assert one("SELECT first_name, year_level, program_id FROM students WHERE id = 1") == ("Anna", 4, 2)


def log_in(client, monkeypatch, email, **changes):
    account = {"email": email, "email_verified": True, "name": "Google Name", "picture": "photo", **changes}
    monkeypatch.setattr("src.auth.controller.verify_google_token", lambda token: account)
    return client.post("/api/auth/google", json={"token": "x"})


def test_login_uses_the_status_in_the_database(anonymous, monkeypatch):
    # The list from before roles does not give access anymore
    monkeypatch.setenv("TEACHER_EMAILS", "new@g.msuiit.edu.ph,inactive@g.msuiit.edu.ph")
    refused = log_in(anonymous, monkeypatch, "inactive@g.msuiit.edu.ph")
    assert (refused.status_code, refused.json["code"]) == (403, "inactive")
    assert anonymous.get_cookie("auth_token") is None

    waiting = log_in(anonymous, monkeypatch, "new@g.msuiit.edu.ph")
    assert (waiting.status_code, waiting.json["user"]["status"], waiting.json["user"]["role"]) == (200, "waiting", "teacher")
    assert anonymous.get("/api/classes").json["code"] == "waiting"

    assert log_in(anonymous, monkeypatch, "OTHER@g.msuiit.edu.ph").json["user"]["id"] == 2  # same account in upper case
    assert anonymous.get("/api/classes").status_code == 200


@pytest.mark.parametrize("email,changes", [
    ("teacher@gmail.com", {}), ("teacher@g.msuiit.edu.ph.evil.com", {}), ("teacher@g.msuiit.edu.ph", {"email_verified": False}),
])
def test_only_verified_school_accounts_can_log_in(anonymous, monkeypatch, email, changes):
    assert log_in(anonymous, monkeypatch, email, **changes).status_code == 403
    assert one("SELECT count(*) FROM users") == (5,)


def test_a_declined_account_stays_declined(anonymous, monkeypatch):
    log_in(anonymous, monkeypatch, "new@g.msuiit.edu.ph")
    execute_query("UPDATE users SET status = 'declined' WHERE email = 'new@g.msuiit.edu.ph'")
    assert anonymous.get("/api/auth/verify").json["code"] == "declined"
    for _ in range(2):
        response = log_in(anonymous, monkeypatch, "new@g.msuiit.edu.ph")
        assert (response.status_code, response.json["code"]) == (403, "declined")
    assert one("SELECT count(*), min(status) FROM users WHERE email = 'new@g.msuiit.edu.ph'") == (1, "declined")


def test_a_teacher_added_by_an_admin_gets_a_name_at_the_first_login(anonymous, monkeypatch):
    execute_query("INSERT INTO users (email, status) VALUES ('added@g.msuiit.edu.ph', 'active')")
    assert log_in(anonymous, monkeypatch, "added@g.msuiit.edu.ph").json["user"]["name"] == "Google Name"
    assert log_in(anonymous, monkeypatch, "teacher@g.msuiit.edu.ph").json["user"]["name"] == "Tess Teacher"


def test_signing_in_again_changes_nothing(anonymous, monkeypatch):
    log_in(anonymous, monkeypatch, "teacher@g.msuiit.edu.ph")  # gets a picture the first time
    before = one("SELECT to_jsonb(u) FROM users u WHERE id = 1")
    assert log_in(anonymous, monkeypatch, "teacher@g.msuiit.edu.ph").json["user"]["name"] == "Tess Teacher"
    assert one("SELECT to_jsonb(u) FROM users u WHERE id = 1") == before


def test_removing_access_works_on_the_next_request(teacher, admin):
    assert teacher.get("/api/classes").status_code == 200
    execute_query("UPDATE users SET status = 'inactive' WHERE id = 1")
    response = teacher.get("/api/classes")
    assert (response.status_code, response.json["code"]) == (403, "inactive")
    assert teacher.get("/api/auth/verify").json["code"] == "inactive"
    assert teacher.post("/api/auth/signout").status_code == 200


def test_verify_returns_the_role_from_the_database(teacher, waiting):
    user = teacher.get("/api/auth/verify").json["user"]
    assert user == {
        "id": 1, "email": "teacher@g.msuiit.edu.ph", "name": "Tess Teacher", "picture": None,
        "role": "teacher", "status": "active", "faculty_id": None, "department": None,
    }
    execute_query("UPDATE users SET role = 'admin' WHERE id = 1")
    assert teacher.get("/api/auth/verify").json["user"]["role"] == "admin"
    assert waiting.get("/api/auth/verify").json["user"]["status"] == "waiting"


def test_a_route_without_a_rule_is_refused(app, admin, monkeypatch):
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/api/"):
            assert app.view_functions[rule.endpoint].allowed_roles, rule.rule

    def forgotten():
        return "private"

    monkeypatch.setitem(app.view_functions, "classes.school_years", forgotten)
    response = admin.get("/api/school_years")
    assert response.status_code == 403 and "private" not in response.text


def test_login_page_can_read_the_client_id(anonymous):
    assert anonymous.get("/api/auth/client_id").json == {"client_id": "test-client-id"}
