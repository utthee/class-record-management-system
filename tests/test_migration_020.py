"""Migration 020 corrects made-up students that break the rules of 018, and turns these rules on."""
import psycopg2
import pytest

from tests.test_migrations_013_to_019 import STUDENT_RULES, problems, query, undo
from tests.test_migrations import before_ids, newest, run, structure  # noqa: F401 (two are fixtures)

FIX = "020_fix_students.sql"
BROKEN = """
    INSERT INTO public.students (student_id, first_name, last_name, year_level, email) VALUES
        ('2003-0001', 'Asa', 'De Jesus', 1, 'asa.de jesus8@g.msuiit.edu.ph'),
        ('2003-0002', 'Asa', 'De Jesus', 2, 'asa.dejesus8@g.msuiit.edu.ph'),
        ('2003-0003', 'Asa', 'Dejesus', 3, 'asa. dejesus8 @g.msuiit.edu.ph'),
        ('2003-0004', ' ', 'Cruz', 0, 'cruz@example.com'),
        ('2003-0005', 'Cy', 'Cruz', 12, 'not an email'),
        ('2003-0006', 'Dan', 'Cruz', 4, 'BEN@example.com')
"""


@pytest.fixture
def before(before_ids):
    """The database without 018, like the one that had these students."""
    undo(before_ids, FIX)
    run(before_ids, "rollbacks", STUDENT_RULES)
    before_ids.execute(BROKEN)
    return before_ids


def students(cursor):
    return query(cursor, "SELECT student_id, first_name, last_name, year_level, email FROM public.students ORDER BY 1")


def test_corrects_only_what_breaks_a_rule(before):
    saved, old_structure = students(before), structure(before)
    assert len(problems(before)) == 7
    run(before, "migrations", FIX)
    assert problems(before) == []
    assert {row[0]: row[1:] for row in students(before) if row not in saved} == {
        "2003-0001": ("Asa", "De Jesus", 1, "asa.dejesus82@g.msuiit.edu.ph"),  # 0002 already had it
        "2003-0003": ("Asa", "Dejesus", 3, "asa.dejesus83@g.msuiit.edu.ph"),
        "2003-0004": ("Unknown", "Cruz", 1, "cruz@example.com"),
        "2003-0005": ("Cy", "Cruz", 9, "2003-0005@g.msuiit.edu.ph"),
        "2099-0002": ("Ben", "Bautista", 3, "ben2@example.com"),
    }
    assert query(before, "SELECT count(*) FROM public.removed_data WHERE source = '020 students'") == [(5,)]
    with pytest.raises(psycopg2.errors.UniqueViolation):  # the rules are on
        before.execute("UPDATE public.students SET email = 'ASA.dejesus8@g.msuiit.edu.ph' WHERE student_id = '2003-0004'")

    run(before, "rollbacks", FIX)
    assert (students(before), structure(before)) == (saved, old_structure)


def test_a_student_who_was_changed_since_is_kept_by_the_rollback(before):
    run(before, "migrations", FIX)
    before.execute("UPDATE public.students SET email = 'new@example.com' WHERE student_id = '2003-0001'")
    run(before, "rollbacks", FIX)
    emails = {row[0]: row[4] for row in students(before)}
    assert emails["2003-0001"] == "new@example.com" and emails["2003-0003"] == "asa. dejesus8 @g.msuiit.edu.ph"


def test_changes_nothing_where_the_rules_are_on(before_ids):
    undo(before_ids, FIX)
    saved, old_structure = students(before_ids), structure(before_ids)
    run(before_ids, "migrations", FIX)
    assert (students(before_ids), structure(before_ids)) == (saved, old_structure)
    assert query(before_ids, "SELECT count(*) FROM public.removed_data") == [(0,)]


def test_a_student_without_an_id_stops_it(before):
    before.execute("INSERT INTO public.students (student_id, first_name, last_name, year_level, email) VALUES (' ', 'A', 'B', 1, 'a@b.co')")
    saved = students(before)
    with pytest.raises(psycopg2.errors.RaiseException, match="has no ID"):
        run(before, "migrations", FIX)
    before.execute("ROLLBACK")
    assert students(before) == saved
