"""schema.sql must give a new database exactly what the migrations give an old one."""
import re
from pathlib import Path

import psycopg2
import pytest

import config
from tests.conftest import SCHEMA, TEST_DATABASE

DATABASE = Path(__file__).parent.parent / "database"
ORIGINAL = Path(__file__).parent / "original_schema.sql"

# Everything that makes a table what it is, one line each. A column that was removed leaves a gap in
# PostgreSQL's own numbers, so columns are counted again.
EVERYTHING = """
    SELECT 'column', c.relname, a.attname, concat_ws(' | ',
        row_number() OVER (PARTITION BY c.oid ORDER BY a.attnum), format_type(a.atttypid, a.atttypmod),
        a.attnotnull, a.attidentity, pg_get_expr(d.adbin, d.adrelid))
    FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
    WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
    UNION ALL
    SELECT 'rule', conrelid::regclass::text, conname, pg_get_constraintdef(oid) || ' ' || convalidated
    FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND contype <> 'n'
    UNION ALL
    SELECT 'index', tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'
    UNION ALL
    SELECT 'function', proname, '', pg_get_functiondef(oid) FROM pg_proc WHERE pronamespace = 'public'::regnamespace
    UNION ALL
    SELECT 'trigger', tgrelid::regclass::text, tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal
    UNION ALL
    SELECT 'other', c.relname, c.relkind::text, '' FROM pg_class c
    WHERE c.relnamespace = 'public'::regnamespace AND c.relkind NOT IN ('r', 'i')
"""


def build(cursor, *files):
    cursor.execute("DROP SCHEMA IF EXISTS replaced CASCADE; DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    for sql in files:
        cursor.execute(sql)
    cursor.execute("SET search_path TO public")
    cursor.execute(EVERYTHING)
    found = set(cursor.fetchall())
    cursor.execute("SELECT to_jsonb(s) FROM school_settings s")
    return found, cursor.fetchall()


@pytest.fixture
def cursor():
    db = psycopg2.connect(host=config.HOST, user=config.USER, password=config.PASSWORD, database=TEST_DATABASE)
    db.autocommit = True
    with db.cursor() as cursor:
        yield cursor
    db.close()


def test_schema_is_the_original_with_every_migration(cursor):
    migrations = [path.read_text(encoding="utf-8") for path in sorted((DATABASE / "migrations").glob("*.sql"))]
    new, new_settings = build(cursor, SCHEMA)
    migrated, migrated_settings = build(cursor, ORIGINAL.read_text(encoding="utf-8"), *migrations)
    assert sorted(new - migrated) == [] and sorted(migrated - new) == []
    assert new_settings == migrated_settings
    assert len(new) > 200  # the query above really found something


def test_no_index_is_there_twice(cursor):
    build(cursor, SCHEMA)
    cursor.execute("""
        SELECT a.indexrelid::regclass, b.indexrelid::regclass FROM pg_index a
        JOIN pg_index b ON a.indrelid = b.indrelid AND a.indexrelid < b.indexrelid AND a.indkey::text = b.indkey::text
            AND COALESCE(pg_get_expr(a.indexprs, a.indrelid), '') = COALESCE(pg_get_expr(b.indexprs, b.indrelid), '')
        JOIN pg_class c ON c.oid = a.indrelid AND c.relnamespace = 'public'::regnamespace
    """)
    assert cursor.fetchall() == []


def test_the_diagram_has_every_table_and_link(cursor):
    build(cursor, SCHEMA)
    page = (DATABASE.parent / "docs" / "database.md").read_text(encoding="utf-8")
    drawn = "\n".join(re.findall(r"```mermaid\n(.*?)```", page, re.DOTALL))

    cursor.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'")
    columns = set(cursor.fetchall())
    tables = {}
    for name, body in re.findall(r"^    (\w+) \{\n(.*?)^    \}", drawn, re.DOTALL | re.MULTILINE):
        tables[name] = {line.split()[1] for line in body.splitlines()}
    assert set(tables) == {table for table, _ in columns}
    assert {(table, column) for table, names in tables.items() for column in names} <= columns

    cursor.execute("SELECT confrelid::regclass::text, conrelid::regclass::text FROM pg_constraint WHERE contype = 'f' AND connamespace = 'public'::regnamespace")
    assert set(re.findall(r"^    (\w+) \|\|--o\{ (\w+) :", drawn, re.MULTILINE)) == set(cursor.fetchall())
