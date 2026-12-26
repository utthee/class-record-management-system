"""Undo and repeat each migration, and check that the tables and data come back the same."""
from pathlib import Path

import psycopg2
import pytest

import config
from tests.conftest import TEST_DATABASE

DATABASE = Path(__file__).parent.parent / "database"
MIGRATIONS = sorted(path.name for path in (DATABASE / "rollbacks").glob("*.sql"))


@pytest.fixture
def cursor():
    db = psycopg2.connect(host=config.HOST, user=config.USER, password=config.PASSWORD, database=TEST_DATABASE)
    db.autocommit = True
    with db.cursor() as cursor:
        yield cursor
    db.close()


def structure(cursor):
    cursor.execute("""
        SELECT table_name, column_name, data_type, character_maximum_length, is_nullable, column_default, is_identity
        FROM information_schema.columns WHERE table_schema = 'public'
        UNION ALL
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid), NULL, NULL, NULL, NULL
        FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND contype <> 'n'
        ORDER BY 1, 2
    """)
    return cursor.fetchall()


def data(cursor):
    rows = {}
    for table in ("students", "section", "enrolls", "takes", "assessment"):
        cursor.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3")
        rows[table] = cursor.fetchall()
    return rows


def run(cursor, folder, name):
    cursor.execute((DATABASE / folder / name).read_text(encoding="utf-8"))


@pytest.fixture
def scores(cursor):
    """A saved score, an old zero and a missing score, plus a student without a grade."""
    cursor.execute("""
        INSERT INTO public.assessment VALUES
            ('Quiz', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 0.6, 'x', 'Exam', 0.3),
            ('Old', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 0.6, 'x', 'Exam', 0.3),
            ('New', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 0.6, 'x', 'Exam', 0.4);
        UPDATE public.takes SET score = 33.3 WHERE title = 'Quiz';
        UPDATE public.takes SET score = 0, needs_review = true WHERE title = 'Old';
        UPDATE public.enrolls SET grade = NULL;
    """)


def takes(cursor, columns="title, score, needs_review"):
    cursor.execute(f"SELECT {columns} FROM public.takes ORDER BY title")
    return cursor.fetchall()


def test_undo_all_and_repeat(cursor, scores):
    new = structure(cursor)
    students = data(cursor)["students"]
    assert MIGRATIONS[-1] == "004_missing_scores.sql"
    for name in reversed(MIGRATIONS):
        run(cursor, "rollbacks", name)

    columns = {row[:2] for row in structure(cursor)}
    assert not {table for table, _ in columns} & {"login_session", "student_change_log"}
    assert ("takes", "needs_review") not in columns
    assert takes(cursor, "title, score") == [("New", 0), ("Old", 0), ("Quiz", 33.3)]
    # The missing score became 0, but it is listed so nothing is lost
    cursor.execute("SELECT student_id, title FROM public.rollback_004_missing_scores")
    assert cursor.fetchall() == [("2099-0001", "New")]
    cursor.execute("INSERT INTO public.enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1, 0)")
    assert takes(cursor, "DISTINCT ON (title) title, score")[0] == ("New", 0)  # the old default is back
    cursor.execute("DELETE FROM public.enrolls WHERE student_id = '2099-0002'")

    for name in MIGRATIONS:
        run(cursor, "migrations", name)
    cursor.execute("DROP TABLE public.rollback_004_missing_scores")
    assert structure(cursor) == new
    assert data(cursor)["students"] == students
    # Every zero is kept and marked, because nobody can tell which ones are missing
    assert takes(cursor) == [("New", 0, True), ("Old", 0, True), ("Quiz", 33.3, False)]


@pytest.mark.parametrize("damage", [
    "UPDATE public.takes SET score = -5 WHERE title = 'Quiz'",
    "UPDATE public.takes SET score = 'NaN' WHERE title = 'Quiz'",
    "UPDATE public.assessment SET max_score = 0 WHERE title = 'Quiz'",
    "UPDATE public.assessment SET weight = 7 WHERE title = 'Quiz'",
])
def test_migration_stops_on_invalid_old_data(cursor, scores, damage):
    run(cursor, "rollbacks", "004_missing_scores.sql")
    cursor.execute(damage)
    before = structure(cursor), str(data(cursor))
    with pytest.raises(psycopg2.errors.RaiseException, match="Nothing was changed. Fix these first"):
        run(cursor, "migrations", "004_missing_scores.sql")
    cursor.execute("ROLLBACK")
    assert (structure(cursor), str(data(cursor))) == before


@pytest.mark.parametrize("change", ["score = -1", "score = 'NaN'", "score = 'Infinity'", "score = NULL, needs_review = true"])
def test_the_database_refuses_invalid_scores(cursor, scores, change):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cursor.execute(f"UPDATE public.takes SET {change} WHERE title = 'Quiz'")
