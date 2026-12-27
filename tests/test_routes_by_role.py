"""
Call every API route as everyone who could try it: signed out, waiting, declined,
deactivated, the teacher of the class, another teacher, and an admin.
"""
import pytest

from src.database import execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, ANA, BEN, INACTIVE, OTHER_TEACHER, SCALE, TEACHER, WAITING, class_form, enroll, rows
# two_teachers prepares the same data for this file
from tests.test_other_teachers import (  # noqa: F401
    ANA_DETAILS, CLASS_ROUTES, EMAIL, MINE, NEW_SCALE, NEW_STUDENT, RESTORE, THEIRS, everything, send, two_teachers,
)

OLD = 4  # a deleted class of TEACHER
BEN_DETAILS = {**ANA_DETAILS, "student_number": "2099-0002", "first_name": "Ben", "last_name": "Bautista", "email": "ben@example.com"}
STUDENT = "/api/students/<int:student_id>"

# Routes for every active user, that are not about one class: (method, route, body)
OWN_ROUTES = [
    ("GET", "/api/classes", None),
    ("GET", "/api/school_years", None),
    ("GET", "/api/classes/deleted", None),
    ("GET", "/api/programs", None),
    ("GET", "/api/courses", None),
    ("POST", "/api/classes", class_form(section_code="NEW")),
]
# Routes about one student or a class without its ID. They are refused unless it is yours.
STUDENT_ROUTES = [
    ("PUT", STUDENT, {**ANA_DETAILS, "first_name": "Anna"}),
    ("DELETE", f"{STUDENT}/email_notice", {"email": "ana@example.com"}),
    ("POST", "/api/emails", EMAIL),
    ("POST", "/api/emails/batch", {"emails": [{"to": "ana@example.com", "subject": "Hi", "html": "Hi"}]}),
    ("GET", "/api/classes/find", {"academic_year": "2026-2027", "semester": "1", "section_code": "CS3", "course_code": "CS101"}),
    RESTORE,
]
A = "/api/admin"
PROGRAM, OUTCOME, COURSE = f"{A}/programs/<int:program_id>", f"{A}/outcomes/<int:outcome_id>", f"{A}/courses/<int:course_id>"
COURSE_FORM = {"code": "CS200", "name": "Algorithms", "is_ge": False, "department_id": 1}
LINK = {"program_id": 2, "type": "elective", "curriculum_year": 2023}
CATALOG = {"files": {"colleges": [{"line": 2, "values": {"code": "CED", "name": "Education", "source": "https://example.com"}}]}}
ADMIN_ROUTES = [
    ("GET", f"{A}/users", None),
    ("POST", f"{A}/users", {"email": "added@g.msuiit.edu.ph"}),
    ("PUT", f"{A}/users/<int:user_id>/status", {"status": "inactive"}),
    ("PUT", f"{A}/users/<int:user_id>/role", {"role": "admin"}),
    ("PUT", f"{A}/users/<int:user_id>/details", {"department_id": 1}),
    ("GET", f"{A}/students", None),
    ("PUT", f"{A}/students/<int:student_id>", {**ANA_DETAILS, "first_name": "Anna"}),
    ("GET", f"{A}/log", None),
    ("GET", f"{A}/grading_scale", None),
    ("PUT", f"{A}/grading_scale", {"minimums": NEW_SCALE, "saved_minimums": SCALE}),
    ("GET", f"{A}/school_years", None),
    ("POST", f"{A}/school_years", {"academic_year": "2028-2029"}),
    ("DELETE", f"{A}/school_years", {"academic_year": "2020-2021"}),
    ("PUT", f"{A}/grading_scale/custom", {"can_customize": False}),
    ("GET", f"{A}/students/review", None),
    ("PUT", f"{A}/students/<int:student_id>/review", BEN_DETAILS),
    ("POST", f"{A}/students/import/preview", {"rows": [NEW_STUDENT]}),
    ("POST", f"{A}/students/import", {"rows": [NEW_STUDENT]}),
    ("POST", f"{A}/students/merge/preview", {"duplicate_id": "2099-0002", "correct_id": "2099-0001"}),
    ("POST", f"{A}/students/merge", {"duplicate_id": "2099-0002", "correct_id": "2099-0001"}),
    ("GET", f"{A}/programs", None),
    ("POST", f"{A}/programs", {"code": "BSN", "name": "New", "outcomes": [{"description": "One"}]}),
    ("POST", f"{PROGRAM}/setup", {"name": "New", "outcomes": [{"description": "One"}]}),
    ("PUT", PROGRAM, {"name": "Renamed"}),
    ("DELETE", PROGRAM, None),
    ("GET", f"{PROGRAM}/results", None),
    ("GET", f"{A}/general_education", None),
    ("GET", f"{A}/general_education/results", None),
    ("POST", f"{A}/outcomes", {"program_id": 1, "description": "Three"}),
    ("PUT", f"{A}/outcomes/order", {"program_id": 1, "ids": [2, 1]}),
    ("PUT", OUTCOME, {"code": "PO2", "description": "Changed"}),
    ("PUT", f"{OUTCOME}/status", {"is_active": False}),
    ("DELETE", OUTCOME, None),
    ("GET", f"{A}/courses", None),
    ("POST", f"{A}/courses/merge/preview", {"duplicate_id": 4, "correct_id": 1}),
    ("POST", f"{A}/catalog/preview", CATALOG),
    ("POST", f"{A}/catalog/import", CATALOG),
    ("GET", f"{A}/catalog/review", None),
    ("POST", f"{A}/catalog/approve", {"kind": "other", "count": 1}),
    ("POST", f"{A}/courses/merge", {"duplicate_id": 4, "correct_id": 1}),
    ("POST", f"{A}/courses", COURSE_FORM),
    ("GET", COURSE, None),
    ("PUT", COURSE, COURSE_FORM),
    ("DELETE", COURSE, None),
    ("PUT", f"{COURSE}/class_names", {"class_ids": [1]}),
    ("PUT", f"{COURSE}/learning_outcomes", {"learning_outcomes": [{"description": "One", "outcome_ids": []}], "saved_outcomes": []}),
    ("POST", f"{COURSE}/programs", LINK),
    ("PUT", f"{COURSE}/programs/<int:link_id>", {"type": "elective", "curriculum_year": 2024}),
    ("DELETE", f"{COURSE}/programs/<int:link_id>", None),
    ("GET", f"{A}/departments", None),
    ("POST", f"{A}/departments", {"name": "Biology", "college_id": 1}),
    ("PUT", f"{A}/departments/<int:department_id>", {"name": "Renamed", "college_id": 1}),
    ("DELETE", f"{A}/departments/<int:department_id>", None),
    ("POST", f"{A}/colleges", {"code": "CSM", "name": "Science"}),
    ("PUT", f"{A}/colleges/<int:college_id>", {"code": "CCS", "name": "Renamed"}),
    ("DELETE", f"{A}/colleges/<int:college_id>", None),
]
AUTH_ROUTES = {
    ("GET", "/api/auth/client_id"), ("POST", "/api/auth/google"), ("GET", "/api/auth/verify"), ("POST", "/api/auth/signout"),
    ("GET", "/api/school-logo"), ("GET", "/api/school-logo/<version>.png"),
}
ALL = CLASS_ROUTES + OWN_ROUTES + STUDENT_ROUTES + ADMIN_ROUTES
DECLINED = 6


@pytest.fixture(autouse=True)
def prepare(two_teachers, monkeypatch):  # noqa: F811
    execute_query("""
        UPDATE students SET needs_review = true WHERE id = 2;
        INSERT INTO terms (academic_year, semester) VALUES ('2020-2021', 1);
        INSERT INTO classes (course_id, term_id, section_code, teacher_id, deleted_at) VALUES (1, 1, 'OLD', 1, now());
        INSERT INTO users (email, status) VALUES ('declined@g.msuiit.edu.ph', 'declined');
        INSERT INTO programs (code) VALUES ('BSNEW');
        INSERT INTO courses (code, name) VALUES ('UNUSED', 'Not used');
        INSERT INTO colleges (code, name) VALUES ('CCS', 'Computer Studies'), ('OLD', 'Empty');
        INSERT INTO departments (name, college_id) VALUES ('Computer Science', 1), ('Empty', 1);
    """)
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


# What the admin routes use. Some need a record that nothing else uses
IDS = {"user_id": OTHER_TEACHER, "outcome_id": 2, "student_id": ANA, "program_id": 2, "course_id": 1, "link_id": 1, "department_id": 1, "college_id": 1}
OTHER_IDS = {
    ("PUT", f"{A}/students/<int:student_id>/review"): {"student_id": BEN},
    ("POST", f"{PROGRAM}/setup"): {"program_id": 3},
    ("DELETE", COURSE): {"course_id": 4},
    ("DELETE", f"{A}/departments/<int:department_id>"): {"department_id": 2},
    ("DELETE", f"{A}/colleges/<int:college_id>"): {"college_id": 2},
}


def call(client, method, route, body):
    if "<int:class_id>" in route:
        return send(client, method, route, body, {**THEIRS, "class_id": OLD} if route == RESTORE[1] else THEIRS)
    address = route
    for name, number in {**IDS, **OTHER_IDS.get((method, route), {})}.items():
        address = address.replace(f"<int:{name}>", str(number))
    if route in (f"{A}/students/import", f"{A}/students/merge", f"{A}/courses/merge", f"{A}/catalog/import"):
        # Only what the preview showed can be confirmed
        body = {**body, "token": client.post(address.replace("/import", "/preview") if "/catalog/" in address else f"{address}/preview", json=body).json.get("token")}
    if method == "GET":
        return client.get(address, query_string=body)
    return client.open(address, method=method, json=body)


def snapshot():
    users = rows("SELECT * FROM users ORDER BY id")
    log = rows("SELECT * FROM change_log ORDER BY id")
    return everything(), users, log


def test_every_route_is_in_this_file(app):
    routes = {
        (method, rule.rule)
        for rule in app.url_map.iter_rules() if rule.rule.startswith("/api/")
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    assert routes == {(method, route) for method, route, _ in ALL} | AUTH_ROUTES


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
    enroll(MINE, ANA)  # Ana is shared now
    response = call(client_of(ADMIN), method, route, body)
    assert response.status_code in (200, 201), response.json
    assert "score" not in response.text.replace("score_count", "").replace("duplicate_scores", "").replace("correct_scores", "")


@pytest.mark.parametrize("user_id,verify", [
    (None, 401), (WAITING, 200), (DECLINED, 403), (INACTIVE, 403), (TEACHER, 200), (ADMIN, 200),
], ids=["signed out", "waiting", "declined", "deactivated", "teacher", "admin"])
def test_login_routes(client_of, user_id, verify):
    client = client_of(user_id)
    assert client.get("/api/auth/client_id").status_code == 200
    assert client.get("/api/school-logo").json == {"logo": None}
    assert client.get("/api/school-logo/1.png").status_code == 404
    assert client.get("/api/auth/verify").status_code == verify
    assert client.post("/api/auth/google", json={}).status_code == 400
    assert client.post("/api/auth/signout").status_code == 200
    assert client.get("/api/auth/verify").status_code == 401
