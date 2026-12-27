"""The release tool: it finds every difference in the data and names it, and keeps browser tabs out during its checks."""
import urllib.error
from io import StringIO

import psycopg2
import pytest

import config
from src.database import execute_query
from tests.conftest import CS101, SCHEMA, TEST_DATABASE, assessment, enroll, rows, save_score, url
from tools import release

COPY = f"release_{TEST_DATABASE}"


def connect(database, autocommit=False):
    db = psycopg2.connect(host=config.HOST, user=config.USER, password=config.PASSWORD, database=database)
    db.autocommit = autocommit
    return db


def run_alone(command):
    db = connect("postgres", autocommit=True)
    db.cursor().execute(command)
    db.close()


@pytest.fixture(autouse=True)
def test_database_only(monkeypatch):
    """The tool reads .env, which has the real database. These tests never use it."""
    monkeypatch.setattr(release, "DATABASE", TEST_DATABASE)
    monkeypatch.setattr(release, "CONNECT", {"host": config.HOST, "user": config.USER, "password": config.PASSWORD})
    monkeypatch.setattr(release, "app_env", {**release.os.environ, "FLASK_APP": "run.py", "FLASK_DEBUG": "false"})
    monkeypatch.setattr(release, "PORT", release.free_port())


@pytest.fixture
def before(teacher):
    """The data before a release: its summary, and a copy like the restored backup."""
    teacher.post(url(CS101, "assessments"), json=assessment())
    save_score(teacher, CS101, "Midterm Exam", 45)
    run_alone(f'DROP DATABASE IF EXISTS "{COPY}"')
    run_alone(f'CREATE DATABASE "{COPY}"')
    old, new = connect(TEST_DATABASE), connect(COPY)
    with new.cursor() as target, old.cursor() as source:
        target.execute(SCHEMA)
        target.execute("SET session_replication_role = replica; DELETE FROM public.school_settings")
        source.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        for table, in source.fetchall():
            data = StringIO()
            source.copy_expert(f'COPY public."{table}" TO STDOUT', data)
            data.seek(0)
            target.copy_expert(f'COPY public."{table}" FROM STDIN', data)
    new.commit()
    old.close()
    new.close()
    yield release.summary()
    run_alone(f'DROP DATABASE "{COPY}"')


def differences(before):
    return release.compare(before, release.summary(), COPY, TEST_DATABASE)


def test_the_copy_is_the_same(before):
    assert differences(before) == [] == release.compare(before, release.summary(COPY))


@pytest.mark.parametrize("change,line", [
    # What signing in did to the first try of the file names release
    ("UPDATE users SET name = name WHERE id = 1", "users: 5 rows before, 5 now. Changed in 1 row: updated_at"),
    ("UPDATE scores SET score = score - 0.0001 WHERE score IS NOT NULL", "scores: 1 row before, 1 now. Changed in 1 row: score, updated_at"),
    ("DELETE FROM scores", "scores: 1 row before, 0 now. 1 row removed"),
    ("INSERT INTO terms (academic_year, semester) VALUES ('2030-2031', 1), ('2030-2031', 2)", "terms: 2 rows before, 4 now. 2 rows added"),
    ("INSERT INTO deleted_outcome_codes VALUES (1, 'PO9')", "deleted_outcome_codes: 0 rows before, 1 now. 1 row added"),
    ("DELETE FROM learning_outcomes WHERE id = 99; UPDATE students SET email = 'secret@example.com' WHERE id = 2", "students: 2 rows before, 2 now. Changed in 1 row: email, updated_at"),
])
def test_names_the_table_the_counts_and_the_columns_but_no_values(before, change, line):
    execute_query(change)
    found = differences(before)
    assert found == [line]
    assert "secret" not in found[0] and "44.9" not in found[0]


def test_every_table_is_compared(before):
    """Only logins are left out, and the tables that the release itself adds."""
    tables = {name for name, in rows("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
    assert set(before) == tables - {"login_sessions"} - set(release.NEW_TABLES)


def test_two_changes_and_a_missing_table(before):
    execute_query("UPDATE classes SET outcome_target = 61; INSERT INTO colleges (code, name) VALUES ('X', 'X')")
    assert [line.split(":")[0] for line in differences(before)] == ["classes", "colleges"]
    assert release.compare({"a": (1, "x")}, {"b": (1, "x")}) == ["a: the table is gone", "b: the table is new"]


def test_the_release_stops_and_shows_the_difference(before):
    tool = release.Release("commit")
    tool.before, tool.copy = before, COPY
    tool.must_be_the_same(None, "Changed:")
    execute_query("UPDATE users SET name = name WHERE id = 1")
    with pytest.raises(release.Stop, match="Changed:\n    users: 5 rows before, 5 now. Changed in 1 row: updated_at"):
        tool.must_be_the_same(None, "Changed:")


def test_browser_tabs_cannot_reach_the_app_during_the_checks(before, tmp_path, monkeypatch):
    monkeypatch.setattr(release, "BACKUPS", tmp_path)
    port = release.free_port()
    assert port != release.PORT
    release.start_app(port)
    try:
        assert release.fetch("/api/classes", port)[0] == 401
        # A tab only knows the normal address
        for method, path in (("GET", "/api/auth/verify"), ("POST", "/api/auth/google"), ("PUT", "/api/classes/1/scores")):
            with pytest.raises(urllib.error.URLError):
                release.send(method, path)
        assert not release.listeners(release.PORT)
    finally:
        assert release.stop_app(port)
    assert not release.listeners(port)
    assert differences(before) == []


def test_every_try_keeps_its_own_result(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "RELEASE", tmp_path)
    monkeypatch.setattr(release, "log_files", [])
    (tmp_path / "commit.txt").write_text("abc")
    (tmp_path / "result_20261227_210926.txt").write_text("the first try")
    monkeypatch.setattr(release.Release, "go", lambda self: release.say("the second try") or 0)
    assert release.main() == 0
    assert (tmp_path / "result_20261227_210926.txt").read_text() == "the first try"
    assert (tmp_path / "result.txt").read_text() == (tmp_path / f"result_{release.STAMP}.txt").read_text() == "the second try\n"


def test_a_later_release_says_what_was_different_in_a_failed_one(before, tmp_path, monkeypatch, capsys):
    """The failed one keeps its database and its backup. The backup is only pretended here."""
    failed, look = "mcs_failed_30000101_000000", "mcs_look_30000101_000001"
    (tmp_path / "30000101_000000").mkdir()
    (tmp_path / "30000101_000000" / "mcs.dump").touch()
    monkeypatch.setattr(release, "BACKUPS", tmp_path / "30000101_000001")
    monkeypatch.setattr(release, "STAMP", "30000101_000001")

    def tool(self, name, *args):
        if name == "createdb":
            run_alone(f'CREATE DATABASE "{look}" TEMPLATE "{COPY}"')
        elif name == "dropdb":
            run_alone(f'DROP DATABASE IF EXISTS "{look}"')

    monkeypatch.setattr(release.Release, "tool", tool)
    run_alone(f'DROP DATABASE IF EXISTS "{failed}"')
    run_alone(f'CREATE DATABASE "{failed}" TEMPLATE "{COPY}"')
    try:
        release.query("UPDATE users SET name = name WHERE id = 1", database=failed)
        release.Release("x").explain_failed_release()
    finally:
        run_alone(f'DROP DATABASE "{failed}"')
    text = capsys.readouterr().out
    assert failed in text and "users: 5 rows before, 5 now. Changed in 1 row: updated_at" in text


# ---- What may change in the results: only who counts for "Reached the target"

def lo(code, result):
    return {"learning_outcome_code": code, "average_normalized": result}


def one_class():
    """Three students, and one of them has no result for LO1. The old code has no result of the class."""
    return {"CS101/CS3": [
        {"1": ["90.00", "1.50", "()", "()"]}, {"1": [lo(1, 80.0), lo(2, 50.0)], "2": [lo(1, 40.25), lo(2, 70.0)], "3": [lo(1, None), lo(2, 60.0)]},
        {"BSCS PO1": [[1], {"students": 2}]}, {"1": {"target": 60, "result": None}, "2": {"target": 60, "result": None}, "3": {"target": 75, "result": None}},
    ]}


def released():
    after = one_class()
    results = after["CS101/CS3"][3]
    results["1"]["result"] = {"students": 2, "reached": 1, "attainment": "50.00", "average": "60.13"}
    results["2"]["result"] = {"students": 3, "reached": 2, "attainment": "66.67", "average": "60.00"}
    return after


def test_the_expected_changes_are_listed():
    assert release.compare_results(one_class(), released()) == (["CS101/CS3, LO1: 33.33% (1 of 3) becomes 50.00% (1 of 2 with a result)"], [])


@pytest.mark.parametrize("change,line", [
    (lambda item: item[0]["1"].__setitem__(1, "1.75"), "CS101/CS3: final grades are different"),
    (lambda item: item[0]["1"].__setitem__(0, "90.01"), "CS101/CS3: final grades are different"),
    (lambda item: item[1]["1"][0].update(average_normalized=80.01), "CS101/CS3: results per student are different"),
    (lambda item: item[2]["BSCS PO1"][1].update(students=3), "CS101/CS3: program outcomes are different"),
    (lambda item: item[3]["1"].update(target=61), "CS101/CS3: targets are different"),
    (lambda item: item[3]["1"]["result"].update(attainment="50.01"), "CS101/CS3, LO1: the result is not 50.00% (1 of 2 with a result)"),
    (lambda item: item[3]["1"]["result"].update(average="60.12"), "CS101/CS3, LO1: the result is not 50.00% (1 of 2 with a result)"),
    (lambda item: item[3]["1"]["result"].update(students=3, attainment="33.33"), "CS101/CS3, LO1: the result is not 50.00% (1 of 2 with a result)"),
    (lambda item: item[3]["2"].update(result=None), "CS101/CS3, LO2: the result is not 66.67% (2 of 3 with a result)"),
    (lambda item: item[3]["3"].update(result={"students": 1}), "CS101/CS3, LO3: the result is not not enough data"),
    (lambda item: item[3].pop("2"), "CS101/CS3, LO2: the result is not 66.67% (2 of 3 with a result)"),
])
def test_every_other_change_stops_the_release(change, line):
    after = released()
    change(after["CS101/CS3"])
    assert line in release.compare_results(one_class(), after)[1]


def test_a_class_can_not_disappear():
    assert release.compare_results(one_class(), {})[1] == ["CS101/CS3: the class is gone"]


def test_what_the_tool_expects_is_what_flask_computes(before, teacher):
    """The rule is written twice, in the app and in the check. Here they meet, with a student without a result."""
    from src.grades.model import get_outcome_results
    enroll(CS101, 2)
    found = get_outcome_results(CS101)
    old = [{}, {row["student_number"]: row["clo_info"] for row in found["data"]}, {}, {str(item["code"]): {"target": item["target"], "result": None} for item in found["learning_outcomes"]}]
    [(was, now, result)] = release.expected_outcomes(old).values()
    assert (was, now) == ("50.00% (1 of 2)", "100.00% (1 of 1 with a result)")
    assert result == found["learning_outcomes"][0]["result"]
