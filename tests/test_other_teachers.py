"""
Try to reach another teacher's data through every API route, with every kind of ID.

Teacher 1 owns CS101, where Ana is a student. Teacher 2 owns the class MINE.
"""
import pytest

from src.database import execute_query
from tests.conftest import ANA, CS101, CS102, assessment, class_form, enroll, one, rows, save_score, url

MINE = 3
CLASS = "/api/classes/<int:class_id>"
# The records in CS101 that the routes use, see two_teachers
THEIRS = {"class_id": CS101, "learning_outcome_id": 2, "assessment_id": 1, "enrollment_id": 1, "outcome_id": 2, "category_id": 1, "extra_id": 101, "session_id": 1}
# The same in MINE
OWN = {"class_id": MINE, "learning_outcome_id": 3, "assessment_id": 2, "enrollment_id": 2, "outcome_id": 2, "category_id": 2, "extra_id": 102, "session_id": 2}
ANA_DETAILS = {
    "student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "year_level": 3, "program_code": "BSCS", "email": "ana@example.com",
}
NEW_STUDENT = {
    "student_number": "2099-1000", "first_name": "Nina", "last_name": "New", "email": "nina.new@g.msuiit.edu.ph",
    "program_code": "BSCS", "year_level": "1",
}
COPY = {"academic_year": "2026-2027", "semester": "2", "section_code": "X9", "include_assessments": True}
NEW_SCALE = [98, 92, 86, 80, 74, 68, 62, 56, 40]
CATEGORIES = {
    "categories": [{"id": "{category_id}", "name": "All", "weight": 0.3, "counting": "equal"}, {"id": "{extra_id}", "name": "Extra", "weight": 0.1, "counting": "points"}],
    "saved_ids": ["{category_id}", "{extra_id}"],
}
EMAIL = {"to": "ana@example.com", "subject": "Hi", "html_content": "Hi"}

# Every route with a class in its address: (method, route, request body). A name in {} is replaced by an ID
CLASS_ROUTES = [
    ("GET", CLASS, None),
    ("PUT", CLASS, class_form(section_code="X9")),
    ("DELETE", CLASS, {"typed_section_code": "CS3"}),
    ("GET", f"{CLASS}/contents", None),
    ("POST", f"{CLASS}/duplicate", COPY),
    ("GET", f"{CLASS}/overview", None),
    ("PUT", f"{CLASS}/target", {"target": 75}),
    ("PUT", f"{CLASS}/targets", {"target": 75, "learning_outcomes": [{"id": "{learning_outcome_id}", "target": 80}]}),
    ("POST", f"{CLASS}/grading_scale/preview", {"minimums": NEW_SCALE}),
    ("PUT", f"{CLASS}/grading_scale", {"minimums": NEW_SCALE}),
    ("GET", f"{CLASS}/outcomes", None),
    ("DELETE", f"{CLASS}/learning_outcomes/<int:learning_outcome_id>", None),
    ("PUT", f"{CLASS}/learning_outcomes/<int:learning_outcome_id>/target", {"target": 80}),
    ("PUT", f"{CLASS}/learning_outcomes/<int:learning_outcome_id>/links/<int:outcome_id>", {"is_linked": True}),
    ("GET", f"{CLASS}/students", None),
    ("POST", f"{CLASS}/students", {"student_number": "2099-0002"}),
    ("GET", f"{CLASS}/students/lookup", None),
    ("POST", f"{CLASS}/students/new", {"student": {**NEW_STUDENT, "student_number": "2099-1001"}}),
    ("POST", f"{CLASS}/students/import/preview", {"rows": [{"student_number": "2099-0002"}]}),
    ("POST", f"{CLASS}/students/import", {"rows": [{"student_number": "2099-0002"}, NEW_STUDENT]}),
    ("PUT", f"{CLASS}/enrollments/<int:enrollment_id>", {"joined_on": "2026-10-20"}),
    ("DELETE", f"{CLASS}/enrollments/<int:enrollment_id>", None),
    ("GET", f"{CLASS}/grades", None),
    ("GET", f"{CLASS}/outcome_results", None),
    ("GET", f"{CLASS}/export", None),
    ("PUT", f"{CLASS}/scores", {"enrollment_id": "{enrollment_id}", "assessment_id": "{assessment_id}", "score": 1}),
    ("POST", f"{CLASS}/scores/review", {"answer": "missing", "items": [{"enrollment_id": "{enrollment_id}", "assessment_id": "{assessment_id}"}]}),
    ("GET", f"{CLASS}/assessments", None),
    ("POST", f"{CLASS}/assessments", assessment("Added", category_id="{category_id}", learning_outcome_ids=["{learning_outcome_id}"])),
    ("PUT", f"{CLASS}/assessments/<int:assessment_id>", assessment("Renamed", category_id="{category_id}", learning_outcome_ids=["{learning_outcome_id}"])),
    ("DELETE", f"{CLASS}/assessments/<int:assessment_id>", None),
    ("PUT", f"{CLASS}/categories", CATEGORIES),
    ("GET", f"{CLASS}/attendance", None),
    ("PUT", f"{CLASS}/attendance/settings", {"late_percent": 75, "absence_limit": 3}),
    ("POST", f"{CLASS}/attendance/sessions", {"held_on": "2026-10-20", "label": "Lab"}),
    ("PUT", f"{CLASS}/attendance/sessions/<int:session_id>", {"held_on": "2026-10-21"}),
    ("DELETE", f"{CLASS}/attendance/sessions/<int:session_id>", None),
    ("PUT", f"{CLASS}/attendance/sessions/<int:session_id>/marks", {"marks": [{"enrollment_id": "{enrollment_id}", "status": "absent"}]}),
    ("POST", f"{CLASS}/categories/merge", {"into_id": "{extra_id}", "from_ids": ["{category_id}"]}),
]
RESTORE = ("POST", f"{CLASS}/restore", None)  # only for a deleted class
# These have no class in the address. Each has its own test in this file.
OTHER_ROUTES = {
    ("GET", "/api/classes"), ("POST", "/api/classes"), ("GET", "/api/classes/find"), ("GET", "/api/classes/deleted"),
    ("GET", "/api/school_years"), ("GET", "/api/courses"), ("GET", "/api/programs"),
    ("PUT", "/api/students/<int:student_id>"), ("DELETE", "/api/students/<int:student_id>/email_notice"),
    ("POST", "/api/emails"), ("POST", "/api/emails/batch"),
}
TABLES = (
    "classes", "learning_outcomes", "assessments", "assessment_learning_outcomes", "students", "enrollments", "scores", "programs", "outcomes",
    "learning_outcome_links", "deleted_outcome_codes", "school_settings", "courses", "program_courses", "course_learning_outcomes",
    "course_learning_outcome_links", "terms", "grade_categories", "departments", "colleges", "attendance_sessions", "attendance_marks",
)


@pytest.fixture(autouse=True)
def two_teachers(clean_database, teacher, other_teacher):
    """MINE has a student, a learning outcome and an assessment of its own, so every kind of ID exists twice."""
    execute_query("""
        INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 2, 'Read programs');
        UPDATE programs SET name = 'Computer Science';
        INSERT INTO programs (code, name, needs_review, source) VALUES ('BSX', 'Without students', true, 'https://example.com');
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES
            (1, 'PO1', 'Solve problems', 1), (1, 'PO2', 'Build software', 2), (2, 'PO1', 'Other', 1);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2023);
        INSERT INTO learning_outcome_links VALUES (1, 1);
    """)
    teacher.post(url(CS101, "assessments"), json=assessment())
    assert save_score(teacher, CS101, "Midterm Exam", 45).status_code == 200
    added = other_teacher.post("/api/classes", json={**class_form(section_code="X1", learning_outcomes=["Mine", "Mine too"]), "new_course": {"code": "MINE", "name": "Mine"}})
    assert (added.status_code, added.json["id"]) == (201, MINE)
    enroll(MINE, 2)
    execute_query("""
        INSERT INTO attendance_sessions (class_id, held_on) VALUES (1, '2026-10-01'), (3, '2026-10-01');
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status) VALUES (1, 1, 1, 'present'), (2, 2, 3, 'present');
    """)
    execute_query("INSERT INTO grade_categories (id, class_id, name, weight, display_order) OVERRIDING SYSTEM VALUE VALUES (101, 1, 'Extra', 0.1, 2), (102, 3, 'Extra', 0.1, 9)")
    assert other_teacher.post(url(MINE, "assessments"), json=assessment("My Exam", learning_outcome_ids=[4])).status_code == 200


def everything():
    return {table: sorted(map(str, rows(f"SELECT to_jsonb(t) FROM {table} t"))) for table in TABLES}


def fill(value, ids):
    """Replace "{assessment_id}" and so on, everywhere in a body."""
    if isinstance(value, dict):
        return {key: fill(item, ids) for key, item in value.items()}
    if isinstance(value, list):
        return [fill(item, ids) for item in value]
    return ids[value[1:-1]] if isinstance(value, str) and value.startswith("{") else value


def send(client, method, route, body, ids=THEIRS):
    address = route
    for name, number in ids.items():
        address = address.replace(f"<int:{name}>", str(number))
    body = fill(body, ids)
    if address.endswith("/students/lookup"):
        return client.get(address, query_string={"student_number": "2099-0002"})
    if route == f"{CLASS}/grading_scale":
        # Only what the preview showed can be saved
        body = {**body, "token": client.post(f"{address}/preview", json=body).json.get("token")}
    response = client.open(address, method=method, json=body)
    if "/categories" in route and response.status_code == 409 and response.json["code"] == "confirm_grades":
        # Shows the old and new grades first
        response = client.open(address, method=method, json={**body, "token": response.json["token"]})
    return response


def test_every_route_is_checked_here(app):
    routes = {
        (method, rule.rule)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith("/api/") and not rule.rule.startswith(("/api/auth/", "/api/admin/", "/api/school-logo"))
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }
    assert routes == {(method, route) for method, route, _ in [*CLASS_ROUTES, RESTORE]} | OTHER_ROUTES


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_cannot_use_another_teachers_class(other_teacher, admin, method, route, body):
    before = everything()
    for client in (other_teacher, admin):
        response = send(client, method, route, body)
        assert (response.status_code, response.json["error"]) == (404, "Class not found.")
    assert everything() == before


@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_the_same_requests_work_for_the_owner(teacher, method, route, body):
    """Shows that the test above was refused because of the owner, not a mistake in the request."""
    assert send(teacher, method, route, body).status_code in (200, 201)


@pytest.mark.parametrize("theirs", ["category_id", "learning_outcome_id", "assessment_id", "enrollment_id", "session_id"])
@pytest.mark.parametrize("method,route,body", CLASS_ROUTES)
def test_cannot_use_their_records_through_your_own_class(other_teacher, method, route, body, theirs):
    """Your own class in the address does not open the records of another class."""
    if theirs not in f"{route}{body}":
        return
    before = everything()
    response = send(other_teacher, method, route, body, {**OWN, theirs: THEIRS[theirs]})
    # A review of a score that does not exist changes nothing, and says so
    assert response.status_code in (400, 404) or response.json.get("code") == "categories_changed" or response.json == {"reviewed": 0}
    assert "Aquino" not in response.text and "Read programs" not in response.text
    assert everything() == before


@pytest.mark.parametrize("class_id", [0, 99, 2**31, 2**63, "x", "1%20OR%201=1", "-1"])
def test_ids_that_do_not_exist(teacher, class_id):
    for method, address in (("GET", url(class_id)), ("DELETE", url(CS101, f"assessments/{class_id}")), ("DELETE", url(CS101, f"enrollments/{class_id}"))):
        assert teacher.open(address, method=method).status_code in (404, 405)
    assert one("SELECT count(*) FROM assessments") == (2,)


def test_the_database_refuses_a_score_from_two_classes():
    """Even a mistake in the app could not mix a student of one class with an assessment of another."""
    import psycopg2
    for class_id in (CS101, MINE):
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            execute_query("INSERT INTO scores (enrollment_id, assessment_id, class_id) VALUES (1, 2, %s)", (class_id,))
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            execute_query("INSERT INTO assessment_learning_outcomes VALUES (1, 3, %s)", (class_id,))


def test_lists_only_show_your_own_classes(other_teacher):
    assert [c["course_code"] for c in other_teacher.get("/api/classes").json["classes"]] == ["MINE"]
    assert other_teacher.get("/api/school_years").json["academic_years"] == ["2026-2027"]


def test_old_links_only_find_your_own_classes(teacher, other_teacher, admin):
    old = {"academic_year": "2026-2027", "semester": "1", "section_code": "CS3", "course_code": "CS101"}
    assert teacher.get("/api/classes/find", query_string=old).json == {"id": CS101}
    for client in (other_teacher, admin):
        assert client.get("/api/classes/find", query_string=old).status_code == 404
    for change in ({"semester": "2"}, {"section_code": "X"}, {"course_code": "CS1"}, {"academic_year": ""}):
        assert teacher.get("/api/classes/find", query_string={**old, **change}).status_code == 404
    assert teacher.get("/api/classes/find").status_code == 400


def test_cannot_create_a_class_over_theirs(other_teacher):
    before = everything()
    form = class_form(section_code="CS3")
    assert other_teacher.post("/api/classes", json=form).status_code == 409
    assert other_teacher.put(url(MINE), json=form).status_code == 409
    assert everything() == before


def test_cannot_email_their_students(other_teacher):
    assert other_teacher.post("/api/emails", json=EMAIL).status_code == 403
    assert other_teacher.post("/api/emails/batch", json={"emails": [{"to": "ana@example.com", "subject": "Hi", "html": "Hi"}]}).status_code == 403


def test_cannot_edit_their_students(other_teacher):
    before = everything()
    for student_id in (ANA, 99):
        assert other_teacher.put(f"/api/students/{student_id}", json={**ANA_DETAILS, "email": "wrong@example.com"}).status_code == 404
    assert everything() == before


def test_adding_their_student_does_not_allow_editing(other_teacher):
    other_teacher.post(url(MINE, "students"), json={"student_number": "2099-0001"})
    assert other_teacher.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "email": "wrong@example.com"}).status_code == 403
    assert one("SELECT email FROM students WHERE id = 1") == ("ana@example.com",)


def test_cannot_dismiss_a_notice_about_their_students(other_teacher):
    assert other_teacher.delete(f"/api/students/{ANA}/email_notice", json={"email": "ana@example.com"}).status_code == 404
    assert one("SELECT count(*) FROM dismissed_email_notices") == (0,)


def test_shared_students_are_locked_for_both_teachers(teacher, other_teacher):
    def shared(client, class_id):
        return next(s["is_shared"] for s in client.get(url(class_id, "students")).json["students"] if s["id"] == ANA)

    assert shared(teacher, CS101) is False
    other_teacher.post(url(MINE, "students"), json={"student_number": "2099-0001"})
    assert shared(teacher, CS101) is shared(other_teacher, MINE) is True

    before = everything()
    for client in (teacher, other_teacher):
        response = client.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "first_name": "Changed"})
        assert response.status_code == 403
        assert "also in another teacher's class" in response.json["error"]
    assert everything() == before

    # Two classes of the same teacher do not lock the student
    [enrollment] = [s["enrollment_id"] for s in other_teacher.get(url(MINE, "students")).json["students"] if s["id"] == ANA]
    assert other_teacher.delete(url(MINE, f"enrollments/{enrollment}")).status_code == 200
    teacher.post(url(CS102, "students"), json={"student_number": "2099-0001"})
    assert shared(teacher, CS101) is False
    assert teacher.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "first_name": "Changed"}).status_code == 200


def test_import_preview_only_shows_the_name_and_id(other_teacher):
    listed = [{"student_number": "2099-0001", "email": "wrong@g.msuiit.edu.ph"}]
    preview = other_teacher.post(url(MINE, "students/import/preview"), json={"rows": listed}).json
    assert preview == {"results": [{
        "status": "existing", "is_different": True, "student": {"student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino"},
    }]}
