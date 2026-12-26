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


def test_undo_all_and_repeat(cursor):
    new, rows = structure(cursor), data(cursor)
    assert MIGRATIONS
    for name in reversed(MIGRATIONS):
        cursor.execute((DATABASE / "rollbacks" / name).read_text(encoding="utf-8"))
    old_tables = {row[0] for row in structure(cursor)}
    assert not {"login_session", "student_change_log"} & old_tables
    assert data(cursor) == rows

    for name in MIGRATIONS:
        cursor.execute((DATABASE / "migrations" / name).read_text(encoding="utf-8"))
    assert structure(cursor) == new
    assert data(cursor) == rows
