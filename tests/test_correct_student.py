import pytest

from src.database import FetchMode, execute_query
from tests.conftest import one

CORRECT = ["correct-student", "2099-0001", "--by", "Maintainer"]


@pytest.fixture
def run(app):
    return lambda *options, answer="y\n", command=CORRECT: app.test_cli_runner().invoke(args=[*command, *options], input=answer)


def log():
    return execute_query("SELECT changed_by, target, changes FROM change_log ORDER BY id", fetch=FetchMode.ALL)


def test_corrects_a_shared_student_and_logs_it(run, app):
    execute_query("UPDATE section SET user_id = 2 WHERE subject_code = 'CS102'")
    execute_query("INSERT INTO enrolls VALUES ('2099-0001', 'CS3', 'CS102', '2026-2027', 1, 0)")

    result = run("--email", "new@example.com", "--last-name", "Reyes")
    assert result.exit_code == 0, result.output
    assert "Email: ana@example.com -> new@example.com" in result.output
    assert one("SELECT first_name, last_name, email FROM students WHERE student_id = '2099-0001'") == ("Ana", "Reyes", "new@example.com")
    assert log() == [("Maintainer", "2099-0001", {"last_name": ["Aquino", "Reyes"], "email": ["ana@example.com", "new@example.com"]})]
    assert one("SELECT computer_user <> '', now() - changed_at < interval '1 minute', action FROM change_log") == (True, True, "correct_student")


def test_new_id_keeps_the_classes(run):
    assert run("--new-id", "2099-0009").exit_code == 0
    assert one("SELECT student_id FROM enrolls") == ("2099-0009",)
    assert log() == [("Maintainer", "2099-0001", {"student_id": ["2099-0001", "2099-0009"]})]


@pytest.mark.parametrize("options,message", [
    (["--email", "ben@example.com"], "must be unique"),
    (["--email", "wrong"], "complete email"),
    (["--first-name", ""], "First name cannot be empty"),
    (["--new-id", "2099-00000001"], "too long"),
    (["--first-name", "Ana"], "Nothing to change"),
    ([], "Nothing to change"),
])
def test_mistakes_change_nothing(run, options, message):
    before = one("SELECT * FROM students WHERE student_id = '2099-0001'")
    assert message in run(*options).output
    assert one("SELECT * FROM students WHERE student_id = '2099-0001'") == before
    assert log() == []


def test_answering_no_changes_nothing(run):
    assert run("--first-name", "Anna", answer="n\n").exit_code != 0
    assert log() == []


def test_needs_a_name_and_a_real_student(run):
    assert "Missing option '--by'" in run(command=["correct-student", "2099-0001", "--first-name", "X"]).output
    assert "--by cannot be empty" in run(command=["correct-student", "2099-0001", "--by", " ", "--first-name", "X"]).output
    assert "no student with the ID" in run(command=["correct-student", "2099-9999", "--by", "M", "--first-name", "X"]).output


def test_teachers_cannot_run_it_from_the_browser(app, teacher):
    assert [r.rule for r in app.url_map.iter_rules() if "correct" in r.rule or "log" in r.rule.replace("login", "")] == []
    for url in ("/api/correct-student", "/api/student/correct", "/correct-student"):
        assert teacher.post(url, json={"student_id": "2099-0001", "by": "x", "first_name": "X"}).status_code in (404, 405)
    assert log() == []
