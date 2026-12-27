"""Undo and repeat each migration, and check that the tables and data come back the same."""
from pathlib import Path

import psycopg2
import pytest

import config
from tests.conftest import SCALE, TEST_DATABASE

DATABASE = Path(__file__).parent.parent / "database"
MIGRATIONS = sorted(path.name for path in (DATABASE / "rollbacks").glob("*.sql"))


@pytest.fixture
def newest():
    db = psycopg2.connect(host=config.HOST, user=config.USER, password=config.PASSWORD, database=TEST_DATABASE)
    db.autocommit = True
    with db.cursor() as cursor:
        yield cursor
    db.close()


def undo(cursor, first, last="999"):
    """Undo every migration from first to last, the newest one first."""
    for name in reversed(MIGRATIONS):
        if first <= name < last:
            run(cursor, "rollbacks", name)


def redo(cursor, first):
    for name in MIGRATIONS:
        if name >= first:
            run(cursor, "migrations", name)


@pytest.fixture
def before_ids(newest):
    """The database as it was after 020, before every record had an ID."""
    undo(newest, "021")
    drop_saved(newest)
    return newest


@pytest.fixture
def cursor(before_ids):
    """The database as it was after 012, for the tests of the first migrations."""
    undo(before_ids, "013", "021")
    return before_ids


def drop_saved(cursor):
    """Rollbacks keep what the older tables have no place for."""
    cursor.execute("SELECT string_agg('public.' || tablename, ', ') FROM pg_tables WHERE schemaname = 'public' AND tablename LIKE 'rollback_%'")
    [(tables,)] = cursor.fetchall()
    if tables:
        cursor.execute(f"DROP TABLE {tables}")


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
        # By name, because a column that is removed and added again comes last
        cursor.execute(f"SELECT to_jsonb(t) FROM public.{table} t ORDER BY to_jsonb(t)::text")
        rows[table] = [row for (row,) in cursor.fetchall()]
    return rows


def query_dicts(cursor, query) -> list[dict]:
    cursor.execute(query)
    return [dict(zip([column.name for column in cursor.description], row)) for row in cursor.fetchall()]


def run(cursor, folder, name):
    cursor.execute((DATABASE / folder / name).read_text(encoding="utf-8"))


def add_scores(cursor):
    """A saved score, an old zero and a missing score, plus a student without a grade."""
    cursor.execute("""
        INSERT INTO public.assessment VALUES
            ('Quiz', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 'x', 'Exam', 0.3),
            ('Old', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 'x', 'Exam', 0.3),
            ('New', 'CS3', '2026-2027', 1, 'CS101', 50, '2026-10-01', 'x', 'Exam', 0.4);
        UPDATE public.takes SET score = 33.3 WHERE title = 'Quiz';
        UPDATE public.takes SET score = 0, needs_review = true WHERE title = 'Old';
    """)


@pytest.fixture
def scores(cursor):
    add_scores(cursor)


def takes(cursor, columns="title, score, needs_review"):
    cursor.execute(f"SELECT {columns} FROM public.takes ORDER BY title")
    return cursor.fetchall()


def test_undo_all_and_repeat(newest):
    cursor = newest
    new = structure(cursor)
    undo(cursor, "021")
    add_scores(cursor)
    students = data(cursor)["students"]
    assert MIGRATIONS[-1] == "030_grade_categories.sql"
    undo(cursor, "001", "021")

    columns = {row[:2] for row in structure(cursor)}
    assert not {table for table, _ in columns} & {"login_session", "student_change_log", "change_log", "dismissed_email_notice", "program", "program_outcome", "learning_outcome_link", "deleted_outcome_code", "removed_benchmark", "school_setting", "removed_data"}
    assert ("takes", "needs_review") not in columns
    assert takes(cursor, "title, score") == [("New", 0), ("Old", 0), ("Quiz", 33.3)]
    # The missing score became 0, but it is listed so nothing is lost
    cursor.execute("SELECT student_id, title FROM public.rollback_004_missing_scores")
    assert cursor.fetchall() == [("2099-0001", "New")]
    cursor.execute("INSERT INTO public.enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1, 0)")
    assert takes(cursor, "DISTINCT ON (title) title, score")[0] == ("New", 0)  # the old default is back
    cursor.execute("DELETE FROM public.enrolls WHERE student_id = '2099-0002'")

    redo(cursor, "001")
    drop_saved(cursor)
    assert structure(cursor) == new
    undo(cursor, "021")
    assert data(cursor)["students"] == students
    # Every zero is kept and marked, because nobody can tell which ones are missing
    assert takes(cursor, "title, score::text, needs_review") == [("New", "0", True), ("Old", "0", True), ("Quiz", "33.3", False)]


@pytest.mark.parametrize("damage", [
    "UPDATE public.takes SET score = -5 WHERE title = 'Quiz'",
    "UPDATE public.takes SET score = 'NaN' WHERE title = 'Quiz'",
    "UPDATE public.assessment SET max_score = 0 WHERE title = 'Quiz'",
    "UPDATE public.assessment SET weight = 7 WHERE title = 'Quiz'",
])
def test_migration_stops_on_invalid_old_data(cursor, scores, damage):
    run(cursor, "rollbacks", "010_remove_benchmark.sql")  # 004 also checks the benchmark
    run(cursor, "rollbacks", "005_roles_and_change_log.sql")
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


ROLES = "005_roles_and_change_log.sql"


def users(cursor):
    cursor.execute("SELECT email, role, status FROM public.users ORDER BY id")
    return cursor.fetchall()


def test_roles_and_the_log_are_saved_by_the_rollback(cursor, scores):
    cursor.execute("""
        UPDATE public.users SET role = 'admin', status = 'active', faculty_id = 'F-1', department = 'CS' WHERE id = 1;
        INSERT INTO public.change_log (changed_by, computer_user, action, target, changes) VALUES
            ('Maintainer', 'pc', 'correct_student', '2099-0001', '{"email": ["old@example.com", "ana@example.com"]}');
        INSERT INTO public.change_log (changed_by, user_id, action, target, changes) VALUES
            ('admin@example.com', 1, 'change_role', 'x@example.com', '{"role": ["teacher", "admin"]}');
    """)
    before = data(cursor)
    run(cursor, "rollbacks", ROLES)
    cursor.execute("SELECT email, role, status, faculty_id, department FROM public.rollback_005_users WHERE user_id = 1")
    assert cursor.fetchone() == ("teacher@g.msuiit.edu.ph", "admin", "active", "F-1", "CS")
    cursor.execute("SELECT count(*) FROM public.rollback_005_change_log")
    assert cursor.fetchone() == (2,)
    cursor.execute("SELECT changed_by, computer_user, student_id FROM public.student_change_log")
    assert cursor.fetchall() == [("Maintainer", "pc", "2099-0001")]

    run(cursor, "migrations", ROLES)
    # Everyone is a teacher who waits for approval, and corrections are in the new log
    assert {row[1:] for row in users(cursor)} == {("teacher", "waiting")}
    cursor.execute("SELECT changed_by, action, target FROM public.change_log")
    assert cursor.fetchall() == [("Maintainer", "correct_student", "2099-0001")]
    cursor.execute("SELECT student_id FROM public.students WHERE email_changed_at IS NOT NULL")
    assert cursor.fetchall() == [("2099-0001",)]
    after = data(cursor)
    assert [after[t] for t in ("section", "enrolls", "takes", "assessment")] == [before[t] for t in ("section", "enrolls", "takes", "assessment")]


def test_roles_need_the_grades_release_first(cursor):
    run(cursor, "rollbacks", ROLES)
    run(cursor, "rollbacks", "004_missing_scores.sql")
    with pytest.raises(psycopg2.errors.RaiseException, match="Finish the grades release first"):
        run(cursor, "migrations", ROLES)


def test_roles_stop_on_duplicate_emails(cursor):
    run(cursor, "rollbacks", ROLES)
    cursor.execute("INSERT INTO public.users (email) VALUES ('TEACHER@g.msuiit.edu.ph')")
    with pytest.raises(psycopg2.errors.RaiseException, match="1 emails are in the users table more than once"):
        run(cursor, "migrations", ROLES)


@pytest.mark.parametrize("change", ["UPDATE public.change_log SET changed_by = 'x'", "DELETE FROM public.change_log", "TRUNCATE public.change_log"])
def test_the_change_log_cannot_be_changed(cursor, change):
    cursor.execute("INSERT INTO public.change_log (changed_by, computer_user, action, target, changes) VALUES ('M', 'pc', 'a', 'b', '{}')")
    with pytest.raises(psycopg2.errors.RaiseException, match="cannot be edited or deleted"):
        cursor.execute(change)


PROGRAMS = "007_program_outcomes.sql"
DELETED = "008_deleted_classes_and_codes.sql"
TARGETS = "009_outcome_targets.sql"


def test_program_outcomes_are_saved_by_the_rollback(cursor, scores):
    cursor.execute("""
        INSERT INTO public.program VALUES ('BSCS', 'Computer Science');
        INSERT INTO public.program_outcome (program_code, code, description, display_order, is_active) VALUES
            ('BSCS', 'PO1', 'One', 1, true), ('BSCS', 'PO2', 'Two', 2, false);
        INSERT INTO public.learning_outcome_link VALUES (1, 'CS3', 'CS101', '2026-2027', 1, 2);
    """)
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    cursor.execute("SELECT * FROM public.learning_outcome")
    before = data(cursor), cursor.fetchall()
    run(cursor, "rollbacks", PROGRAMS)
    cursor.execute("SELECT program_code, program_name, code, is_active FROM public.rollback_007_program_outcome ORDER BY code")
    assert cursor.fetchall() == [("BSCS", "Computer Science", "PO1", True), ("BSCS", "Computer Science", "PO2", False)]
    cursor.execute("SELECT learning_outcome_code, subject_code, program_outcome_id FROM public.rollback_007_learning_outcome_link")
    assert cursor.fetchall() == [(1, "CS101", 2)]
    cursor.execute("SELECT * FROM public.learning_outcome")
    assert (data(cursor), cursor.fetchall()) == before

    run(cursor, "migrations", PROGRAMS)
    run(cursor, "migrations", DELETED)
    run(cursor, "migrations", TARGETS)
    for table in ("program", "program_outcome", "learning_outcome_link"):  # nothing is invented
        cursor.execute(f"SELECT count(*) FROM public.{table}")
        assert cursor.fetchone() == (0,)


def test_program_outcomes_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    run(cursor, "rollbacks", PROGRAMS)
    run(cursor, "rollbacks", "006_email_notices.sql")
    with pytest.raises(psycopg2.errors.RaiseException, match="006 is missing"):
        run(cursor, "migrations", PROGRAMS)


def test_sample_outcomes_refuse_the_real_database():
    text = (DATABASE / "sample_program_outcomes.sql").read_text(encoding="utf-8")
    assert "current_database() = 'mcs'" in text
    descriptions = [line for line in text.splitlines() if "PO" in line and line.strip().startswith("('")]
    assert descriptions and all("SAMPLE" in line for line in descriptions)


def test_deleted_classes_are_saved_by_the_rollback(cursor, scores):
    before = data(cursor)
    cursor.execute("UPDATE public.section SET deleted_at = '2026-12-27 10:00+08' WHERE subject_code = 'CS102'")
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    cursor.execute("SELECT subject_code, deleted_at IS NOT NULL FROM public.rollback_008_deleted_section")
    assert cursor.fetchall() == [("CS102", True)]
    run(cursor, "migrations", DELETED)
    run(cursor, "migrations", TARGETS)
    assert data(cursor) == before
    cursor.execute("SELECT count(*) FROM public.section WHERE deleted_at IS NOT NULL")
    assert cursor.fetchone() == (0,)


def test_codes_deleted_before_the_migration_are_remembered(cursor, scores):
    cursor.execute("""
        INSERT INTO public.program VALUES ('BSCS', 'CS'), ('BSIT', 'IT');
        INSERT INTO public.program_outcome (program_code, code, description, display_order) VALUES
            ('BSCS', 'PO1', 'One', 1), ('BSCS', 'PO3', 'Added again', 2), ('BSIT', 'PO1', 'One', 1);
        INSERT INTO public.change_log (changed_by, computer_user, action, target, changes)
        SELECT 'ada', 'x', action, target, '{}' FROM (VALUES
            ('delete_outcome', 'BSIT PO7'), ('delete_program', 'BSIT'), ('add_program', 'BSIT'),
            ('delete_outcome', 'BSCS po2'), ('delete_outcome', 'BSCS PO3'), ('delete_outcome', 'GONE PO1'), ('add_outcome', 'BSCS PO9')
        ) AS log (action, target);
    """)
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    run(cursor, "migrations", DELETED)
    cursor.execute("SELECT * FROM public.deleted_outcome_code")
    assert cursor.fetchall() == [("BSCS", "PO2")]


def test_deleted_classes_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    run(cursor, "rollbacks", PROGRAMS)
    with pytest.raises(psycopg2.errors.RaiseException, match="007 is missing"):
        run(cursor, "migrations", DELETED)


def test_targets_are_saved_by_the_rollback(cursor, scores):
    cursor.execute("SELECT count(*) FROM public.section WHERE outcome_target <> 60")
    assert cursor.fetchone() == (0,)
    before = data(cursor)
    cursor.execute("UPDATE public.section SET outcome_target = 75 WHERE subject_code = 'CS101'")
    cursor.execute("UPDATE public.learning_outcome SET target = 80 WHERE subject_code = 'CS101' AND code = 1")
    run(cursor, "rollbacks", TARGETS)
    cursor.execute("SELECT subject_code, learning_outcome_code, target FROM public.rollback_009_outcome_target ORDER BY target")
    assert cursor.fetchall() == [("CS101", None, 75), ("CS101", 1, 80)]
    run(cursor, "migrations", TARGETS)
    assert data(cursor) == before  # every class uses 60 again
    cursor.execute("SELECT count(*) FROM public.learning_outcome WHERE target IS NOT NULL")
    assert cursor.fetchone() == (0,)


def test_targets_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", TARGETS)
    run(cursor, "rollbacks", DELETED)
    with pytest.raises(psycopg2.errors.RaiseException, match="008 is missing"):
        run(cursor, "migrations", TARGETS)


BENCHMARK = "010_remove_benchmark.sql"
STUDENTS = "011_new_students.sql"


def test_the_rollback_brings_the_old_benchmarks_back(cursor, scores):
    run(cursor, "rollbacks", BENCHMARK)
    cursor.execute("UPDATE public.assessment SET benchmark = 0.75 WHERE title = 'Quiz'")
    cursor.execute("UPDATE public.assessment SET benchmark = 0.5 WHERE title = 'Old'")
    before = takes(cursor)
    run(cursor, "migrations", BENCHMARK)
    # What a teacher does in the meantime: rename, delete and add
    cursor.execute("UPDATE public.assessment SET title = 'Renamed' WHERE title = 'Quiz'")
    cursor.execute("DELETE FROM public.assessment WHERE title = 'New'")
    cursor.execute("""INSERT INTO public.assessment (title, section_code, academic_year, semester, subject_code, max_score, date_taken, description, type, weight)
                      VALUES ('Added', 'CS3', '2026-2027', 1, 'CS101', 10, '2026-10-02', 'x', 'Exam', 0.1)""")
    run(cursor, "rollbacks", BENCHMARK)
    cursor.execute("SELECT title, benchmark::numeric FROM public.assessment ORDER BY title")
    assert [(title, float(value)) for title, value in cursor.fetchall()] == [("Added", 0.6), ("Old", 0.5), ("Renamed", 0.75)]
    assert len(before) == 3 and [row[1] for row in takes(cursor) if row[0] in ("Old", "Renamed")] == [0, 33.3]
    run(cursor, "migrations", BENCHMARK)


def test_benchmarks_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", BENCHMARK)
    run(cursor, "rollbacks", TARGETS)
    with pytest.raises(psycopg2.errors.RaiseException, match="009 is missing"):
        run(cursor, "migrations", BENCHMARK)


def test_students_to_review_are_saved_by_the_rollback(cursor, scores):
    before = data(cursor)
    cursor.execute("UPDATE public.students SET needs_review = true, added_by = 1, added_at = now() WHERE student_id = '2099-0002'")
    run(cursor, "rollbacks", STUDENTS)
    cursor.execute("SELECT student_id, needs_review, added_by FROM public.rollback_011_students")
    assert cursor.fetchall() == [("2099-0002", True, 1)]
    run(cursor, "migrations", STUDENTS)
    assert data(cursor) == before  # every student is kept, and nobody needs a review


def test_new_students_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", STUDENTS)
    run(cursor, "rollbacks", BENCHMARK)
    with pytest.raises(psycopg2.errors.RaiseException, match="010 is missing"):
        run(cursor, "migrations", STUDENTS)


SCALES = "012_grading_scales.sql"


def test_every_class_starts_with_the_original_scale(cursor, scores):
    run(cursor, "rollbacks", SCALES)
    before = data(cursor)
    run(cursor, "migrations", SCALES)
    cursor.execute("SELECT DISTINCT grading_scale::int[], has_custom_scale FROM public.section")
    assert cursor.fetchall() == [(SCALE, False)]
    cursor.execute("SELECT grading_scale::int[], can_customize_scale FROM public.school_setting")
    assert cursor.fetchall() == [(SCALE, True)]
    after = data(cursor)
    for row in after["section"]:
        del row["grading_scale"], row["has_custom_scale"]
    assert after == before


def test_scales_and_settings_are_saved_by_the_rollback(cursor, scores):
    custom = [99, 92, 86, 80, 74, 68, 62, 56, 55.5]
    cursor.execute("UPDATE public.section SET grading_scale = %s::numeric[], has_custom_scale = true WHERE subject_code = 'CS101'", (custom,))
    cursor.execute("UPDATE public.school_setting SET can_customize_scale = false")
    run(cursor, "rollbacks", SCALES)
    cursor.execute("SELECT subject_code, grading_scale::float[], has_custom_scale FROM public.rollback_012_grading_scale")
    assert cursor.fetchall() == [("CS101", custom, True)]
    cursor.execute("SELECT grading_scale::int[], can_customize_scale FROM public.rollback_012_school_setting")
    assert cursor.fetchall() == [(SCALE, False)]


def test_scales_need_the_earlier_migrations(cursor):
    run(cursor, "rollbacks", SCALES)
    run(cursor, "rollbacks", STUDENTS)
    with pytest.raises(psycopg2.errors.RaiseException, match="011 is missing"):
        run(cursor, "migrations", SCALES)


@pytest.mark.parametrize("scale", [
    "{98,92,86,80,74,68,62,56}", "{98,92,86,80,74,68,62,56,50,40}", "{101,92,86,80,74,68,62,56,50}", "{98,92,86,80,74,68,62,56,0}",
    "{98,98,86,80,74,68,62,56,50}", "{92,98,86,80,74,68,62,56,50}", "{98,NULL,86,80,74,68,62,56,50}", "{NaN,92,86,80,74,68,62,56,50}",
    "{}", "{{98,92,86,80,74,68,62,56,50}}", "[0:8]={98,92,86,80,74,68,62,56,50}", "{98,92,86,80,74,68,62,56,-1}",
])
def test_the_database_refuses_a_broken_scale(cursor, scale):
    for table in ("section", "school_setting"):
        with pytest.raises(psycopg2.errors.CheckViolation):
            cursor.execute(f"UPDATE public.{table} SET grading_scale = %s::numeric[]", (scale,))
