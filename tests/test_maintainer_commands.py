import logging

import pytest

from src.admin.model import warn_without_admin
from src.database import FetchMode, execute_query
from tests.conftest import one


@pytest.fixture
def run(app, monkeypatch):
    monkeypatch.setenv("TEACHER_EMAILS", "waiting@g.msuiit.edu.ph, NEW@g.msuiit.edu.ph,teacher@g.msuiit.edu.ph,inactive@g.msuiit.edu.ph,x@gmail.com,")
    return lambda *args, answer="y\n": app.test_cli_runner().invoke(args=args, input=answer)


def log():
    return execute_query("SELECT changed_by, action, target, changes FROM change_log ORDER BY id", fetch=FetchMode.ALL)


def users():
    return dict(execute_query("SELECT email, role || ' ' || status FROM users", fetch=FetchMode.ALL))


def test_import_shows_a_preview_then_approves_only_the_list(run):
    execute_query("INSERT INTO users (email) VALUES ('old@g.msuiit.edu.ph')")
    before = users()
    refused = run("import-teachers", "--by", "Yusuf", answer="n\n")
    for text in (
        "Database: mcs_test", "Approve 2 teachers?", "inactive@g.msuiit.edu.ph (inactive)", "x@gmail.com",
        "old@g.msuiit.edu.ph (0 classes)",
    ):
        assert text in refused.output, text
    assert users() == before and log() == []

    result = run("import-teachers", "--by", "Yusuf")
    assert result.exit_code == 0, result.output
    assert users() == {**before, "waiting@g.msuiit.edu.ph": "teacher active", "new@g.msuiit.edu.ph": "teacher active"}
    change = {"status": ["waiting", "active"]}
    assert log() == [("Yusuf", "approve", f"{name}@g.msuiit.edu.ph", change) for name in ("waiting", "new")]
    assert "Nobody to approve" in run("import-teachers", "--by", "Yusuf").output
    assert len(log()) == 2


def test_import_with_an_empty_list(run, monkeypatch):
    monkeypatch.delenv("TEACHER_EMAILS")
    assert "Nobody to approve" in run("import-teachers", "--by", "Yusuf").output


def test_make_admin(run):
    assert run("make-admin", "Teacher@g.msuiit.edu.ph", "--by", "Yusuf").exit_code == 0
    assert run("make-admin", "inactive@g.msuiit.edu.ph", "--by", "Yusuf").exit_code == 0  # emergency
    assert run("make-admin", "first@g.msuiit.edu.ph", "--by", "Yusuf").exit_code == 0  # never signed in
    assert {email.split("@")[0]: state for email, state in users().items()} | {} == {
        "teacher": "admin active", "inactive": "admin active", "first": "admin active", "admin": "admin active",
        "other": "teacher active", "waiting": "teacher waiting",
    }
    assert [row[1:] for row in log()] == [
        ("make_admin", "teacher@g.msuiit.edu.ph", {"role": ["teacher", "admin"]}),
        ("make_admin", "inactive@g.msuiit.edu.ph", {"role": ["teacher", "admin"], "status": ["inactive", "active"]}),
        ("make_admin", "first@g.msuiit.edu.ph", {"role": ["teacher", "admin"], "status": ["waiting", "active"]}),
    ]
    assert "already an active admin" in run("make-admin", "teacher@g.msuiit.edu.ph", "--by", "Yusuf").output


def test_failed_commands_are_errors_and_change_nothing(run):
    before = users()
    for args, message in (
        (("make-admin", "x@gmail.com", "--by", "Yusuf"), "Error: Enter an email that ends in @g.msuiit.edu.ph. Nothing was changed."),
        (("make-admin", "teacher@g.msuiit.edu.ph"), "Missing option '--by'"),
        (("make-admin", "teacher@g.msuiit.edu.ph", "--by", " "), "--by cannot be empty"),
        (("import-teachers",), "Missing option '--by'"),
    ):
        result = run(*args)
        assert result.exit_code != 0 and message in result.output, args
    assert run("make-admin", "new@g.msuiit.edu.ph", "--by", "Yusuf", answer="n\n").exit_code != 0
    assert users() == before and log() == []


def test_database_problems_are_short_errors(run):
    execute_query("DROP TABLE change_log")
    result = run("make-admin", "teacher@g.msuiit.edu.ph", "--by", "Yusuf")
    assert result.exit_code == 1
    assert 'Error: Database error: relation "change_log" does not exist. Nothing was changed.' in result.output
    assert users()["teacher@g.msuiit.edu.ph"] == "teacher active"


def test_warning_without_an_active_admin(app, caplog):
    def warning():
        caplog.clear()
        with app.app_context(), caplog.at_level(logging.WARNING):
            warn_without_admin()
        return caplog.text

    assert warning() == ""
    execute_query("UPDATE users SET status = 'inactive' WHERE role = 'admin'")
    assert "THERE IS NO ACTIVE ADMIN" in warning() and "flask make-admin" in warning()
    execute_query("ALTER TABLE users DROP COLUMN role")
    assert "COULD NOT CHECK FOR AN ACTIVE ADMIN" in warning()


def test_only_safe_fields_can_be_logged(app):
    from src.utils.change_log import add_to_log

    for field in ("score", "password", "token"):
        with pytest.raises(ValueError, match="must not be logged"):
            add_to_log(None, "x", "y", {field: ["a", "b"]}, "M")


def test_correcting_an_email_remembers_when(run):
    result = run("correct-student", "2099-0001", "--by", "Yusuf", "--email", "ana@gmail.com")
    assert "ana@gmail.com is not a school email" in result.output
    assert one("SELECT now() - email_changed_at < interval '1 minute' FROM students WHERE student_id = '2099-0001'") == (True,)
    run("correct-student", "2099-0002", "--by", "Yusuf", "--first-name", "Benny")
    assert one("SELECT email_changed_at FROM students WHERE student_id = '2099-0002'") == (None,)
