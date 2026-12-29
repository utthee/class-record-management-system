"""The release tool: it finds every difference in the data and names it, and keeps browser tabs out during its checks."""
import urllib.error
from io import StringIO

import psycopg2
import pytest

import config
from src.database import execute_query
from tests.conftest import CS101, SCHEMA, TEST_DATABASE, assessment, rows, save_score, url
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
    assert (tmp_path / "result.txt").read_text() == (tmp_path / f"result_{release.STAMP}.txt").read_text()
    assert (tmp_path / "result.txt").read_text().endswith("\nthe second try\n")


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


# ---- The results of the classes. Nothing may change

def one_class():
    return {"CS101/CS3": [
        {"2099-0001": ["90.00", "1.50", "()", "()"], "2099-0002": ["None", "None", "()", "()"]}, {"2099-0001": [{"learning_outcome_code": 1, "average_normalized": 80.0}]},
        {"BSCS PO1": [[1], {"students": 2}]}, {"1": {"target": 60, "result": {"students": 1, "attainment": "100.00"}}},
        {"2099-0001": {"absent": 1, "rate": "87.50"}},
    ]}


@pytest.mark.parametrize("change,line", [
    (lambda item: item[0]["2099-0001"].__setitem__(0, "90.01"), "final grades are different for 2099-0001"),
    (lambda item: item[0].update({f"x{number}": 1 for number in range(6)}), "final grades are different for x0, x1, x2, x3, x4 and 1 more"),
    (lambda item: item[1]["2099-0001"][0].update(average_normalized=80.01), "results per student are different for 2099-0001"),
    (lambda item: item[2]["BSCS PO1"][1].update(students=3), "program outcomes are different for BSCS PO1"),
    (lambda item: item[3]["1"]["result"].update(attainment="99.99"), "learning outcomes are different for 1"),
    (lambda item: item[4]["2099-0001"].update(rate="87.51"), "attendance results are different for 2099-0001"),
])
def test_any_other_result_stops_the_release(change, line):
    after = one_class()
    assert release.compare_results(one_class(), after) == []
    change(after["CS101/CS3"])
    assert release.compare_results(one_class(), after) == [f"CS101/CS3: {line}"]


def test_a_class_can_not_disappear():
    assert release.compare_results(one_class(), {}) == ["CS101/CS3: the class is gone"]


# ---- A release that was closed halfway

@pytest.fixture
def project(tmp_path, monkeypatch):
    """A small project in Git with an old and a new version, and a release that was closed while it changed the code."""
    root = tmp_path / "project"
    (root / "release").mkdir(parents=True)
    (root / "screens").mkdir()
    (tmp_path / "backups" / "30000101_000000" / "dist").mkdir(parents=True)
    for name, value in {"ROOT": root, "RELEASE": root / "release", "UNFINISHED": root / "release" / "unfinished.json", "DIST": root / "screens", "BACKUPS": tmp_path / "backups" / release.STAMP}.items():
        monkeypatch.setattr(release, name, value)
    monkeypatch.setattr(release, "stop_app", lambda port=None: False)
    monkeypatch.setattr(release, "git_is_running", lambda: False)

    def commit(files):
        for name, text in files.items():
            (root / name).write_text(text)
        release.git("add", ".")
        release.git("-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qm", "x")
        return release.git("rev-parse", "HEAD")

    release.git("init", "-q", "-b", "main")
    (root / ".gitignore").write_text("release\nscreens\n")
    old = commit({"a.py": "old", "b.py": "old"})
    release.git("switch", "-qc", release.BRANCH)
    new = commit({"a.py": "new", "c.py": "new"})
    (root / "screens" / "index.html").write_text("half new")
    (tmp_path / "backups" / "30000101_000000" / "dist" / "index.html").write_text("old screens")

    closed = release.Release(new)
    closed.stamp = "20000101_000000"  # long ago, so the locks of the test are newer
    (tmp_path / "backups" / "20000101_000000").mkdir()
    (tmp_path / "backups" / "30000101_000000" / "dist").rename(tmp_path / "backups" / "20000101_000000" / "dist")
    closed.remember(is_started=True, backup="mcs.dump", old_main=old, branch="main", code_changed=True, screens_changed=True)
    closed.root, closed.old, closed.new = root, old, new
    return closed


def contents(root):
    return {path.name: path.read_text() for path in root.glob("*.py")}


@pytest.mark.parametrize("merged", [False, True])
def test_the_next_start_puts_everything_back(project, merged):
    if merged:
        release.git("switch", "-q", "main")
        release.git("merge", "-q", "--ff-only", release.BRANCH)
    (project.root / ".git" / "index.lock").touch()
    old = release.Release.unfinished()
    assert (old.expected, old.old_main, old.code_changed, old.backup) == (project.new, project.old, True, release.Path("mcs.dump"))
    assert old.put_back_after_closing() is False
    assert contents(project.root) == {"a.py": "old", "b.py": "old"}
    assert release.git("rev-parse", "main") == release.git("rev-parse", "HEAD") == project.old and release.git("status", "--porcelain") == ""
    assert (release.DIST / "index.html").read_text() == "old screens"
    assert not (project.root / ".git" / "index.lock").exists()
    # Closed again after that: nothing is done twice
    again = release.Release.unfinished()
    assert (again.code_changed, again.screens_changed) == (False, False)


def test_work_from_after_the_closed_release_is_never_lost(project, capsys):
    (project.root / "a.py").write_text("my own work")
    (project.root / "mine.py").write_text("a new file")
    with pytest.raises(release.Stop, match="Some files are not back(.|\n)*mine.py"):  # mine.py is not of the release, so it stays
        release.Release.unfinished().put_back_after_closing()
    assert contents(project.root) == {"a.py": "old", "b.py": "old", "mine.py": "a new file"}
    assert (release.BACKUPS / "changed files" / "a.py").read_text() == "my own work"
    assert "a.py was changed or only half written" in capsys.readouterr().out
    (project.root / "mine.py").unlink()
    assert release.Release.unfinished().put_back_after_closing() is False


def test_a_commit_from_after_the_closed_release_stops_it(project):
    release.git("switch", "-q", "main")
    (project.root / "b.py").write_text("mine")
    release.git("-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qam", "mine")
    mine = release.git("rev-parse", "main")
    with pytest.raises(release.Stop, match="main has commits from after"):
        release.Release.unfinished().put_back_after_closing()
    assert release.git("rev-parse", "main") == mine and release.UNFINISHED.exists()


def test_a_lock_stays_while_git_is_running(project, monkeypatch):
    monkeypatch.setattr(release, "git_is_running", lambda: True)
    monkeypatch.setattr(release.time, "sleep", lambda seconds: None)
    lock = project.root / ".git" / "index.lock"
    lock.touch()
    with pytest.raises(release.Stop, match="Git is running"):
        release.Release.unfinished().put_back_after_closing()
    assert lock.exists()


def test_scores_that_were_saved_after_it_was_closed_stay(before, project, teacher):
    """Without a change to the database, the backup is never put back after the release was closed."""
    save_score(teacher, CS101, "Midterm Exam", 50)
    assert release.Release.unfinished().put_back_after_closing() is False
    assert rows("SELECT score FROM scores WHERE score IS NOT NULL") == [(50,)]


def test_a_release_that_only_had_to_open_the_app_is_finished(project, monkeypatch, capsys):
    project.remember(is_checked=True)
    opened, cleaned = [], []
    monkeypatch.setattr(release, "find_postgres", lambda: (None, ""))
    monkeypatch.setattr(release, "listeners", lambda port: {})
    monkeypatch.setattr(release, "start_app", lambda port=None: opened.append(port))
    monkeypatch.setattr(release.Release, "tool", lambda self, *command: cleaned.append(command))
    assert release.Release(project.new).go() == 0
    assert opened == [None] and cleaned == [("dropdb", "--if-exists", "mcs_backup_test_20000101_000000")]
    assert contents(project.root)["a.py"] == "new" and not release.UNFINISHED.exists()
    assert "RESULT: RELEASED" in capsys.readouterr().out


def test_only_one_release_at_a_time(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(release, "RELEASE", tmp_path)
    monkeypatch.setattr(release, "log_files", [])
    (tmp_path / "result.txt").write_text("the first window")
    first = release.only_one_release()
    assert release.main() == 1
    assert "already running in another window" in capsys.readouterr().out and (tmp_path / "result.txt").read_text() == "the first window"
    first.close()
    release.only_one_release().close()


def test_only_temporary_copies_are_removed(before, monkeypatch, capsys):
    names = ("mcs_backup_test_30000101_000000", "mcs_empty_test_30000101_000000", "mcs_failed_30000101_000000", "mcs_backup_test_mine")
    for name in names:
        run_alone(f'CREATE DATABASE "{name}"')
    try:
        monkeypatch.setattr(release.Release, "tool", lambda self, command, *options: run_alone(f'DROP DATABASE "{options[-1]}"') if options[-1] in names else None)
        release.Release("x").remove_temporary_copies()
        text = capsys.readouterr().out
        left = {name for name, in release.query("SELECT datname FROM pg_database")}
        assert [name in left for name in names] == [False, False, True, True]
        assert [f"Removed {name}," in text for name in names] == [True, True, False, False]
    finally:
        for name in names:
            run_alone(f'DROP DATABASE IF EXISTS "{name}"')


def test_damaged_names_are_listed_and_not_changed(before, tmp_path, monkeypatch, capsys):
    tool = release.Release("x")
    tool.show_damaged_names()
    assert "No student name has a damaged letter" in capsys.readouterr().out
    execute_query("UPDATE students SET last_name = 'Mu\ufffdoz' WHERE id = 1; UPDATE students SET first_name = 'Peña' WHERE id = 2")
    names = rows("SELECT * FROM students ORDER BY id")
    with open(tmp_path / "result.txt", "w", encoding="utf-8") as file:
        monkeypatch.setattr(release, "log_files", [file])
        tool.show_damaged_names()
    shown, saved = capsys.readouterr().out, (tmp_path / "result.txt").read_text(encoding="utf-8")
    assert "1 student has a name with a damaged letter" in shown and "2099-0001" not in shown
    assert "Student numbers: 2099-0001\n" in saved and "2099-0002" not in saved and "Mu" not in saved
    assert rows("SELECT * FROM students ORDER BY id") == names
