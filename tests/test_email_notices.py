"""Teachers are told when an admin changes an email, until each one dismisses the notice."""
import pytest

from src.database import execute_query
from tests.conftest import ANA, CS101, assessment, one, rows, url

MINE, MINE_TOO = 3, 4


@pytest.fixture(autouse=True)
def shared_student(clean_database, teacher):
    """Ana is in one class of the first teacher and in two classes of the other one."""
    execute_query("""
        INSERT INTO courses (code, name) VALUES ('BIO', 'Biology');
        INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (3, 1, 'X1', 2), (3, 1, 'X2', 2);
        INSERT INTO enrollments (class_id, student_id) VALUES (3, 1), (4, 1);
    """)
    teacher.post(url(CS101, "assessments"), json=assessment())


def change_email(admin, new):
    old, = one("SELECT email FROM students WHERE id = %s", (ANA,))
    body = {
        "student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "year_level": 3,
        "program_code": "BSCS", "email": new, "confirm_email": {"from": old, "to": new},
    }
    assert admin.put(f"/api/admin/students/{ANA}", json=body).status_code == 200


def sees_notice(client, class_id):
    student, = client.get(url(class_id, "students")).json["students"]
    return student["email_changed_at"] is not None


def dismiss(client, email):
    return client.delete(f"/api/students/{ANA}/email_notice", json={"email": email}).status_code


def test_dismissing_hides_it_for_that_teacher_only(admin, teacher, other_teacher):
    assert not sees_notice(teacher, CS101)
    change_email(admin, "first@example.com")
    assert sees_notice(teacher, CS101) and sees_notice(other_teacher, MINE) and sees_notice(other_teacher, MINE_TOO)

    assert dismiss(other_teacher, "first@example.com") == 200
    assert not sees_notice(other_teacher, MINE) and not sees_notice(other_teacher, MINE_TOO)
    assert sees_notice(teacher, CS101)
    assert teacher.get(url(CS101, "grades")).json["class_records"][0]["email_changed_at"]

    assert dismiss(teacher, "first@example.com") == 200
    assert not sees_notice(teacher, CS101)
    assert teacher.get(url(CS101, "grades")).json["class_records"][0]["email_changed_at"] is None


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
    app.test_cli_runner().invoke(args=["correct-student", "2099-0001", "--by", "M", "--first-name", "Anna", "--new-id", "2099-0009"], input="y\n")
    assert one("SELECT student_number, first_name FROM students WHERE email = 'first@example.com'") == ("2099-0009", "Anna")
    assert not sees_notice(teacher, CS101)


def test_a_change_the_teacher_has_not_seen_is_not_dismissed(admin, teacher):
    change_email(admin, "first@example.com")
    change_email(admin, "second@example.com")  # while the page still shows the first one
    assert dismiss(teacher, "first@example.com") == 409
    assert sees_notice(teacher, CS101)


def test_the_log_and_the_admin_list_keep_the_change(admin, teacher, other_teacher):
    change_email(admin, "first@example.com")
    before = rows("SELECT * FROM change_log")
    for client in (teacher, other_teacher):
        dismiss(client, "first@example.com")
        dismiss(client, "first@example.com")  # twice is fine
    assert rows("SELECT * FROM change_log") == before
    assert admin.get("/api/admin/log").json["entries"][0]["changes"] == {"email": ["ana@example.com", "first@example.com"]}
    assert admin.get("/api/admin/students").json["students"][0]["email_changed_at"]


def test_only_for_students_in_your_classes(admin, teacher):
    change_email(admin, "first@example.com")
    assert dismiss(admin, "first@example.com") == 404
    assert teacher.delete("/api/students/99/email_notice", json={"email": "x"}).status_code == 404
    assert one("SELECT count(*) FROM dismissed_email_notices") == (0,)
