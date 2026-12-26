"""
Call every API route as everyone who could try it: signed out, waiting, declined,
deactivated, the teacher of the class, another teacher, and an admin.
"""
import pytest

from src.database import FetchMode, execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, CS101, INACTIVE, OTHER_TEACHER, SCALE, TEACHER, WAITING
# two_teachers prepares the same data for this file
from tests.test_other_teachers import ANA, CLASS_ROUTES, NEW_SCALE, NEW_STUDENT, TAKE_OVER, everything, send, two_teachers  # noqa: F401

ANA_SAVED = {field: value for field, value in ANA.items() if field != "originalId"}
EMAIL = {"to": "ana@example.com", "subject": "Hi", "html_content": "Hi"}

# Routes for every active user, that are not about one class: (method, route, body)
OWN_ROUTES = [
    ("GET", "/api/section", None),
    ("GET", "/api/section/academic_years", None),
    ("GET", "/api/section/deleted", None),
    ("GET", "/api/programs", None),
    ("POST", "/api/section", {**TAKE_OVER, "sectionCodeValue": "NEW"}),
]
# Routes about one student. They are refused unless the student is in your class.
STUDENT_ROUTES = [
    ("POST", "/api/edit/student", {**ANA, "first_name": "Anna"}),
    ("POST", "/api/student/email_notice/dismiss", {"student_id": "2099-0001", "email": "ana@example.com"}),
    ("POST", "/api/class_record/send_email", EMAIL),
    ("POST", "/api/class_record/send_email_batch", {"emails": [{"to": "ana@example.com", "subject": "Hi", "html": "Hi"}]}),
]
# A deleted class. Only its teacher can restore it.
RESTORE = ("POST", "/api/section/restore", {**CS101, "section_code": "OLD"})
STUDENT_ROUTES.append(RESTORE)
ADMIN_ROUTES = [
    ("GET", "/api/admin/users", None),
    ("POST", "/api/admin/users", {"email": "added@g.msuiit.edu.ph"}),
    ("PUT", "/api/admin/users/<int:user_id>/status", {"status": "inactive"}),
    ("PUT", "/api/admin/users/<int:user_id>/role", {"role": "admin"}),
    ("PUT", "/api/admin/users/<int:user_id>/details", {"department": "Biology"}),
    ("GET", "/api/admin/students", None),
    ("PUT", "/api/admin/students", {**ANA, "first_name": "Anna"}),
    ("GET", "/api/admin/log", None),
    ("GET", "/api/admin/grading_scale", None),
    ("PUT", "/api/admin/grading_scale", {"minimums": NEW_SCALE, "saved_minimums": SCALE}),
    ("GET", "/api/admin/school_years", None),
    ("POST", "/api/admin/school_years", {"academic_year": "2028-2029"}),
    ("DELETE", "/api/admin/school_years", {"academic_year": "2020-2021"}),
    ("PUT", "/api/admin/grading_scale/custom", {"can_customize": False}),
    ("GET", "/api/admin/students/review", None),
    ("PUT", "/api/admin/students/review", {**ANA_SAVED, "student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista", "email": "ben@example.com"}),
    ("POST", "/api/admin/students/import/preview", {"rows": [NEW_STUDENT]}),
    ("POST", "/api/admin/students/import", {"rows": [NEW_STUDENT]}),
    ("POST", "/api/admin/students/merge/preview", {"duplicate_id": "2099-0002", "correct_id": "2099-0001"}),
    ("POST", "/api/admin/students/merge", {"duplicate_id": "2099-0002", "correct_id": "2099-0001"}),
    ("GET", "/api/admin/programs", None),
    ("POST", "/api/admin/programs", {"code": "BSN", "name": "New", "outcomes": [{"description": "One"}]}),
    ("PUT", "/api/admin/programs", {"code": "BSX", "name": "Renamed"}),
    ("DELETE", "/api/admin/programs", {"code": "BSX"}),
    ("POST", "/api/admin/program_outcomes", {"program_code": "BSCS", "description": "Three"}),
    ("PUT", "/api/admin/program_outcomes/order", {"program_code": "BSCS", "ids": [2, 1]}),
    ("PUT", "/api/admin/program_outcomes/<int:outcome_id>", {"code": "PO2", "description": "Changed"}),
    ("PUT", "/api/admin/program_outcomes/<int:outcome_id>/status", {"is_active": False}),
    ("DELETE", "/api/admin/program_outcomes/<int:outcome_id>", {}),
    ("GET", "/api/admin/program_results", {"program": "BSCS"}),
]
AUTH_ROUTES = {
    ("GET", "/api/auth/client_id"), ("POST", "/api/auth/google"), ("GET", "/api/auth/verify"), ("POST", "/api/auth/signout"),
}
ALL = CLASS_ROUTES + OWN_ROUTES + STUDENT_ROUTES + ADMIN_ROUTES
DECLINED = 6


@pytest.fixture(autouse=True)
def prepare(two_teachers, monkeypatch):  # noqa: F811
    execute_query("UPDATE students SET needs_review = true, added_at = now() WHERE student_id = '2099-0002'")
    execute_query("INSERT INTO offering_schedule VALUES ('2020-2021', 1)")
    execute_query("INSERT INTO section VALUES ('OLD', 'CS101', 'Deleted', '2026-2027', 1, 1, now())")
    execute_query("INSERT INTO users (email, status) VALUES ('declined@g.msuiit.edu.ph', 'declined')")
    # Emails that are allowed are only counted
    monkeypatch.setattr("resend.Emails.send", lambda *args: {})
    monkeypatch.setattr("resend.Batch.send", lambda *args: {})


@pytest.fixture
def client_of(app):
    def client_of(user_id):
        client = app.test_client()
        if user_id:
            client.set_cookie("auth_token", start_session(user_id))
        return client
    return client_of


def call(client, method, route, body):
    route = route.replace("<int:user_id>", str(OTHER_TEACHER)).replace("<int:outcome_id>", "2")
    if route == "/api/admin/program_results":
        return client.get(route, query_string=body)
    if route in ("/api/admin/students/import", "/api/admin/students/merge"):
        # Only what the preview showed can be confirmed
        body = {**body, "token": client.post(f"{route}/preview", json=body).json.get("token")}
    if route in (RESTORE[1], "/api/admin/school_years"):
        return client.open(route, method=method, json=body)
    return send(client, method, route, body, CS101)


def snapshot():
    users = execute_query("SELECT * FROM users ORDER BY id", fetch=FetchMode.ALL)
    log = execute_query("SELECT * FROM change_log ORDER BY id", fetch=FetchMode.ALL)
    return everything(), users, log


def test_every_route_is_in_this_file(app):
    routes = {
        (method, rule.rule)
        for rule in app.url_map.iter_rules() if rule.rule.startswith("/api/")
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    assert routes == {(method, route) for method, route, _ in ALL} | AUTH_ROUTES
    assert len(routes) == 72


@pytest.mark.parametrize("method,route,body", ALL)
@pytest.mark.parametrize("user_id,expected", [
    (None, (401, None)), (WAITING, (403, "waiting")), (DECLINED, (403, "declined")), (INACTIVE, (403, "inactive")),
], ids=["signed out", "waiting", "declined", "deactivated"])
def test_no_access_without_an_active_account(client_of, method, route, body, user_id, expected):
    before = snapshot()
    response = call(client_of(user_id), method, route, body)
    assert (response.status_code, response.json.get("code")) == expected
    assert "Aquino" not in response.text and "Programming" not in response.text
    assert snapshot() == before


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES + STUDENT_ROUTES)
@pytest.mark.parametrize("user_id", [OTHER_TEACHER, ADMIN], ids=["another teacher", "admin"])
def test_no_access_to_the_class_of_someone_else(client_of, method, route, body, user_id):
    before = snapshot()
    response = call(client_of(user_id), method, route, body)
    assert response.status_code in (403, 404)
    assert "Aquino" not in response.text and "Programming" not in response.text
    assert snapshot() == before


@pytest.mark.parametrize("method,route,body", ADMIN_ROUTES)
@pytest.mark.parametrize("user_id", [TEACHER, OTHER_TEACHER], ids=["teacher", "another teacher"])
def test_teachers_cannot_use_admin_routes(client_of, method, route, body, user_id):
    before = snapshot()
    response = call(client_of(user_id), method, route, body)
    assert (response.status_code, response.json["code"]) == (403, "not_admin")
    assert snapshot() == before


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES + OWN_ROUTES + STUDENT_ROUTES)
@pytest.mark.parametrize("role", ["teacher", "admin"])
def test_the_teacher_of_the_class_has_access(client_of, method, route, body, role):
    """An admin who teaches has the same access to their own classes."""
    execute_query("UPDATE users SET role = %s WHERE id = %s", (role, TEACHER))
    assert call(client_of(TEACHER), method, route, body).status_code in (200, 201)


@pytest.mark.parametrize("method,route,body", ADMIN_ROUTES)
def test_admins_can_use_admin_routes(client_of, method, route, body):
    execute_query("INSERT INTO enrolls VALUES ('2099-0001', 'X1', 'MINE', '2026-2027', 1)")  # Ana is shared now
    response = call(client_of(ADMIN), method, route, body)
    assert response.status_code in (200, 201), response.json
    assert "score" not in response.text.replace("score_count", "").replace("duplicate_scores", "").replace("correct_scores", "")


@pytest.mark.parametrize("user_id,verify", [
    (None, 401), (WAITING, 200), (DECLINED, 403), (INACTIVE, 403), (TEACHER, 200), (ADMIN, 200),
], ids=["signed out", "waiting", "declined", "deactivated", "teacher", "admin"])
def test_login_routes(client_of, user_id, verify):
    client = client_of(user_id)
    assert client.get("/api/auth/client_id").status_code == 200
    assert client.get("/api/auth/verify").status_code == verify
    assert client.post("/api/auth/google", json={}).status_code == 400
    assert client.post("/api/auth/signout").status_code == 200
    assert client.get("/api/auth/verify").status_code == 401
