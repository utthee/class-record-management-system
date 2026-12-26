"""Teachers are told when an admin changes an email, until each one dismisses the notice."""
import pytest

from src.database import FetchMode, execute_query
from tests.conftest import CS101, assessment, one

ANA = "2099-0001"
MINE = {**CS101, "section_code": "X1", "subject_code": "BIO"}
MINE_TOO = {**MINE, "section_code": "X2"}


@pytest.fixture(autouse=True)
def shared_student(clean_database, teacher):
    """Ana is in one class of the first teacher and in two classes of the other one."""
    execute_query("""
        INSERT INTO section VALUES ('X1', 'BIO', 'Biology', '2026-2027', 1, 2), ('X2', 'BIO', 'Biology', '2026-2027', 1, 2);
        INSERT INTO enrolls VALUES ('2099-0001', 'X1', 'BIO', '2026-2027', 1), ('2099-0001', 'X2', 'BIO', '2026-2027', 1);
    """)
    teacher.post("/api/section/assessments/add", json=assessment())


def change_email(admin, new):
    old, = one("SELECT email FROM students WHERE student_id = %s", (ANA,))
    body = {
        "originalId": ANA, "student_id": ANA, "first_name": "Ana", "last_name": "Aquino", "year_level": 3,
        "program_code": "BSCS", "email": new, "confirm_email": {"from": old, "to": new},
    }
    assert admin.put("/api/admin/students", json=body).status_code == 200


def sees_notice(client, section):
    student, = client.get("/api/students", query_string=section).json["students"]
    return student["email_changed_at"] is not None


def dismiss(client, email):
    return client.post("/api/student/email_notice/dismiss", json={"student_id": ANA, "email": email}).status_code


def test_dismissing_hides_it_for_that_teacher_only(admin, teacher, other_teacher):
    assert not sees_notice(teacher, CS101)
    change_email(admin, "first@example.com")
    assert sees_notice(teacher, CS101) and sees_notice(other_teacher, MINE) and sees_notice(other_teacher, MINE_TOO)

    assert dismiss(other_teacher, "first@example.com") == 200
    assert not sees_notice(other_teacher, MINE) and not sees_notice(other_teacher, MINE_TOO)
    assert sees_notice(teacher, CS101)
    assert teacher.get("/api/class_record", query_string=CS101).json["class_records"][0]["email_changed_at"]

    assert dismiss(teacher, "first@example.com") == 200
    assert not sees_notice(teacher, CS101)
    assert teacher.get("/api/class_record", query_string=CS101).json["class_records"][0]["email_changed_at"] is None


def test_it_comes_back_when_the_email_changes_again(admin, teacher, other_teacher):
    change_email(admin, "first@example.com")
    assert dismiss(teacher, "first@example.com") == 200
    change_email(admin, "second@example.com")
    assert sees_notice(teacher, CS101) and sees_notice(other_teacher, MINE)
    assert dismiss(teacher, "second@example.com") == 200
    assert not sees_notice(teacher, CS101) and sees_notice(other_teacher, MINE)


def test_other_corrections_do_not_bring_it_back(admin, teacher, app):
    change_email(admin, "first@example.com")
    dismiss(teacher, "first@example.com")
    app.test_cli_runner().invoke(args=["correct-student", ANA, "--by", "M", "--first-name", "Anna", "--new-id", "2099-0009"], input="y\n")
    assert one("SELECT student_id, first_name FROM students WHERE email = 'first@example.com'") == ("2099-0009", "Anna")
    assert not sees_notice(teacher, CS101)


def test_a_change_the_teacher_has_not_seen_is_not_dismissed(admin, teacher):
    change_email(admin, "first@example.com")
    change_email(admin, "second@example.com")  # while the page still shows the first one
    assert dismiss(teacher, "first@example.com") == 409
    assert sees_notice(teacher, CS101)


def test_the_log_and_the_admin_list_keep_the_change(admin, teacher, other_teacher):
    change_email(admin, "first@example.com")
    before = execute_query("SELECT * FROM change_log", fetch=FetchMode.ALL)
    for client in (teacher, other_teacher):
        dismiss(client, "first@example.com")
        dismiss(client, "first@example.com")  # twice is fine
    assert execute_query("SELECT * FROM change_log", fetch=FetchMode.ALL) == before
    assert admin.get("/api/admin/log").json["entries"][0]["changes"] == {"email": ["ana@example.com", "first@example.com"]}
    assert admin.get("/api/admin/students").json["students"][0]["email_changed_at"]


def test_only_for_students_in_your_classes(admin, teacher):
    change_email(admin, "first@example.com")
    assert dismiss(admin, "first@example.com") == 404
    body = {"student_id": "2099-9999", "email": "x"}
    assert teacher.post("/api/student/email_notice/dismiss", json=body).status_code == 404
    assert one("SELECT count(*) FROM dismissed_email_notice") == (0,)
