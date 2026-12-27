from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import FetchMode, execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, ANA, BEN, CS101, INACTIVE, OTHER_TEACHER, TEACHER, WAITING, assessment, enroll, one, url

ANA_DETAILS = {
    "student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino",
    "year_level": 3, "program_code": "BSCS", "email": "ana@example.com",
}


def log():
    return execute_query("SELECT changed_by, user_id, computer_user, action, target, changes FROM change_log ORDER BY id", fetch=FetchMode.ALL)


def state(user_id):
    return one("SELECT role, status FROM users WHERE id = %s", (user_id,))


def put(client, user_id, what, **body):
    response = client.put(f"/api/admin/users/{user_id}/{what}", json=body)
    return response.status_code, response.json.get("message")


def test_list_has_everyone_but_no_scores(admin):
    users = admin.get("/api/admin/users").json["users"]
    assert [(u["name"], u["role"], u["status"], u["class_count"]) for u in users] == [
        ("Ada Admin", "admin", "active", 0), ("Ina Inactive", "teacher", "inactive", 0), ("Otto Other", "teacher", "active", 0),
        ("Tess Teacher", "teacher", "active", 2), ("Will Waiting", "teacher", "waiting", 0),
    ]


def test_approve_decline_and_reverse(admin, waiting):
    assert put(admin, WAITING, "status", status="declined")[0] == 200
    assert waiting.get("/api/auth/verify").json["code"] == "declined"
    assert put(admin, WAITING, "status", status="active")[0] == 200
    assert waiting.get("/api/classes").status_code == 401  # must sign in again
    assert [(row[0], row[1], row[2], row[3], row[4], row[5]) for row in log()] == [
        ("admin@g.msuiit.edu.ph", ADMIN, None, "decline", "waiting@g.msuiit.edu.ph", {"status": ["waiting", "declined"]}),
        ("admin@g.msuiit.edu.ph", ADMIN, None, "approve", "waiting@g.msuiit.edu.ph", {"status": ["declined", "active"]}),
    ]


def test_an_approved_account_works_without_a_new_login(admin, waiting):
    assert waiting.get("/api/classes").json["code"] == "waiting"
    put(admin, WAITING, "status", status="active")
    assert waiting.get("/api/classes").status_code == 200


def test_deactivating_works_right_away_and_keeps_the_classes(admin, teacher):
    before = one("SELECT count(*), max(teacher_id) FROM classes"), one("SELECT count(*) FROM enrollments")
    assert put(admin, TEACHER, "status", status="inactive")[0] == 200
    assert teacher.get("/api/classes").json["code"] == "inactive"
    assert (one("SELECT count(*), max(teacher_id) FROM classes"), one("SELECT count(*) FROM enrollments")) == before
    assert put(admin, TEACHER, "status", status="active")[0] == 200
    assert teacher.get("/api/classes").status_code == 401  # the old login stays closed


@pytest.mark.parametrize("user_id,status", [
    (TEACHER, "active"), (TEACHER, "declined"), (TEACHER, "waiting"), (WAITING, "inactive"),
    (INACTIVE, "declined"), (TEACHER, None), (TEACHER, ["inactive"].__str__()),
])
def test_other_status_changes_are_refused(admin, user_id, status):
    before = state(user_id)
    assert put(admin, user_id, "status", status=status)[0] == 409
    assert state(user_id) == before and log() == []


def test_roles(admin, teacher):
    assert teacher.get("/api/admin/users").status_code == 403
    assert put(admin, TEACHER, "role", role="admin")[0] == 200
    assert teacher.get("/api/admin/users").status_code == 200
    assert len(teacher.get("/api/classes").json["classes"]) == 2  # still manages their own classes
    assert put(admin, TEACHER, "role", role="teacher")[0] == 200
    assert teacher.get("/api/admin/users").status_code == 403
    assert [row[5] for row in log()] == [{"role": ["teacher", "admin"]}, {"role": ["admin", "teacher"]}]
    assert put(admin, TEACHER, "role", role="owner") == (400, "Choose teacher or admin.")
    assert put(admin, WAITING, "role", role="admin")[0] == 409
    assert put(admin, 999, "role", role="admin")[0] == 404


def test_nobody_changes_their_own_role_or_status(admin):
    execute_query("UPDATE users SET role = 'admin' WHERE id = 2")  # not even with a second admin
    assert put(admin, ADMIN, "role", role="teacher") == (403, "You can't change your own role.")
    assert put(admin, ADMIN, "status", status="inactive") == (403, "You can't change the status of your own account.")
    assert state(ADMIN) == ("admin", "active") and log() == []


def client_for(app, user_id):
    client = app.test_client()
    client.set_cookie("auth_token", start_session(user_id))
    return client


@pytest.mark.parametrize("what,body", [("role", {"role": "teacher"}), ("status", {"status": "inactive"})])
def test_two_admins_cannot_remove_each_other(app, what, body):
    for _ in range(8):
        execute_query("UPDATE users SET role = 'admin', status = 'active' WHERE id IN (2, 3)")
        pairs = [(client_for(app, OTHER_TEACHER), ADMIN), (client_for(app, ADMIN), OTHER_TEACHER)]
        with ThreadPoolExecutor(2) as pool:
            codes = sorted(pool.map(lambda pair: put(pair[0], pair[1], what, **body)[0], pairs))
        assert codes == [200, 403]
        assert one("SELECT count(*) FROM users WHERE role = 'admin' AND status = 'active'") == (1,)


def test_faculty_details(admin, teacher):
    execute_query("INSERT INTO departments (name) VALUES ('Computer Science')")
    assert put(admin, TEACHER, "details", department_id=99) == (404, "This department was not found.")
    assert put(admin, TEACHER, "details", faculty_id=" 2020-0001 ", department_id=1)[0] == 200
    user = teacher.get("/api/auth/verify").json["user"]
    assert (user["faculty_id"], user["department"]) == ("2020-0001", "Computer Science")
    assert put(admin, OTHER_TEACHER, "details", faculty_id="2020-0001") == (409, "Another teacher already has this Faculty ID.")
    assert put(admin, TEACHER, "details", faculty_id="x" * 11)[0] == 400
    assert put(admin, TEACHER, "details", faculty_id="2020-0001", department_id=1)[0] == 200  # no change
    assert put(admin, ADMIN, "details", faculty_id="A-1")[0] == 200
    assert put(admin, TEACHER, "details", faculty_id="", department_id=None)[0] == 200
    assert [row[5] for row in log()] == [
        {"faculty_id": [None, "2020-0001"], "department": [None, "Computer Science"]},
        {"faculty_id": [None, "A-1"]},
        {"faculty_id": ["2020-0001", None], "department": ["Computer Science", None]},
    ]


def test_add_a_teacher_before_their_first_login(admin):
    def add(email, **details):
        response = admin.post("/api/admin/users", json={"email": email, **details})
        return response.status_code, response.json.get("message")

    assert add(" New@g.msuiit.edu.ph ", faculty_id="F-9")[0] == 201
    assert one("SELECT role, status, faculty_id FROM users WHERE email = 'new@g.msuiit.edu.ph'") == ("teacher", "active", "F-9")
    assert add("NEW@g.msuiit.edu.ph") == (409, "This person is already in the list. Search for their email.")
    assert add("other2@g.msuiit.edu.ph", faculty_id="F-9") == (409, "Another teacher already has this Faculty ID.")
    for wrong in ("x@gmail.com", "", None, "@g.msuiit.edu.ph", "a b@g.msuiit.edu.ph", 5):
        assert add(wrong) == (400, "Enter an email that ends in @g.msuiit.edu.ph."), wrong
    assert [(row[3], row[4]) for row in log()] == [("add_teacher", "new@g.msuiit.edu.ph")]


# ---- Shared students

BIO = 3  # a class of the other teacher


@pytest.fixture
def shared():
    execute_query("""
        INSERT INTO courses (code, name) VALUES ('BIO', 'Biology');
        INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (3, 1, 'X1', 2);
    """)
    enroll(BIO, ANA, BEN)


def correct(client, student_id=ANA, **changes):
    response = client.put(f"/api/admin/students/{student_id}", json={**ANA_DETAILS, **changes})
    return response.status_code, response.json.get("code")


def test_only_shared_students_are_listed_without_scores(admin, shared):
    def names(search):
        return [s["first_name"] for s in admin.get("/api/admin/students", query_string={"search": search}).json["students"]]

    student, = admin.get("/api/admin/students").json["students"]
    assert set(student) == {
        "id", "student_number", "first_name", "last_name", "year_level", "program_code", "email", "email_changed_at", "teachers",
    }
    assert student["teachers"] == ["Otto Other", "Tess Teacher"]
    assert names("aquino ana") == names("2099-0001") == ["Ana"]
    assert names("%") == names("ben") == names("\\") == []


def test_correct_a_shared_student(admin, shared):
    assert correct(admin, last_name="Reyes") == (200, None)
    assert log()[0][3:] == ("correct_student", "2099-0001", {"last_name": ["Aquino", "Reyes"]})
    assert one("SELECT email_changed_at FROM students WHERE id = 1") == (None,)
    assert correct(admin, BEN, student_number="2099-0002", email="ben@example.com") == (403, None)  # one teacher
    assert correct(admin, 99) == (404, None)
    assert correct(admin, last_name="") == (400, None)
    assert len(log()) == 1


def test_email_change_needs_both_addresses(admin, teacher, other_teacher, shared):
    new = "ana@g.msuiit.edu.ph"
    for confirm in (None, {}, {"from": "x@example.com", "to": new}, {"from": "ana@example.com", "to": "y@example.com"}):
        assert correct(admin, email=new, confirm_email=confirm) == (409, "confirm_email")
    assert log() == []
    assert correct(admin, email=new, confirm_email={"from": "ana@example.com", "to": new}) == (200, None)
    assert log()[0][5] == {"email": ["ana@example.com", new]}

    # Both teachers can see that it changed, in the class list and before sending grades
    for client, section in ((teacher, CS101), (other_teacher, BIO)):
        client.post(url(section, "assessments"), json=assessment(learning_outcome_ids=[]))
        students = client.get(url(section, "students")).json["students"]
        assert next(s for s in students if s["id"] == ANA)["email_changed_at"]
        record = client.get(url(section, "grades")).json["class_records"]
        assert next(s for s in record if s["id"] == ANA)["email_changed_at"]


def test_a_teachers_own_email_change_clears_the_notice(teacher):
    execute_query("UPDATE students SET email_changed_at = now()")
    teacher.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "first_name": "Anna"})
    assert one("SELECT email_changed_at IS NULL FROM students WHERE id = 1") == (False,)
    teacher.put(f"/api/students/{ANA}", json={**ANA_DETAILS, "email": "new@example.com"})
    assert one("SELECT email_changed_at IS NULL FROM students WHERE id = 1") == (True,)


# ---- Change log

def test_log_pages(admin):
    execute_query(
        "INSERT INTO change_log (changed_by, computer_user, action, target, changes) "
        "SELECT 'Yusuf', 'pc', 'approve', n || '@g.msuiit.edu.ph', '{\"status\": [\"waiting\", \"active\"]}' FROM generate_series(1, 120) n"
    )
    seen, before = [], None
    for expected in (50, 50, 20):
        page = admin.get("/api/admin/log", query_string={"before": before} if before else {}).json
        assert len(page["entries"]) == expected
        seen += [entry["target"] for entry in page["entries"]]
        before = page["entries"][-1]["id"]
    assert page["has_more"] is False
    assert seen == [f"{n}@g.msuiit.edu.ph" for n in range(120, 0, -1)]
    assert page["entries"][0]["computer_user"] == "pc" and page["entries"][0]["changed_at"]


def test_a_change_is_not_saved_without_its_log_entry(admin, monkeypatch):
    def fail(*args):
        raise RuntimeError("no log")

    monkeypatch.setattr("src.admin.accounts.add_to_log", fail)
    assert put(admin, TEACHER, "status", status="inactive")[0] == 500
    assert state(TEACHER) == ("teacher", "active")
