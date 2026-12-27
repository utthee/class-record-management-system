"""Migrations 013 to 019: what they save, what they refuse, and what the database refuses after them."""
from decimal import Decimal

import psycopg2
import pytest

from tests.test_migrations import DATABASE, MIGRATIONS, before_ids, newest, run, structure  # noqa: F401 (two are fixtures)
from tests.test_migrations import undo as undo_between

UNUSED, PERCENTAGES, DECIMALS, INDEXES, LINKS, STUDENT_RULES, CLASS_RULES = NEWEST = [name for name in MIGRATIONS if "013" <= name < "020"]
PROBLEMS = (DATABASE / "checks" / "problems.sql").read_text(encoding="utf-8")
SECTION = "'CS3', 'CS101', '2026-2027', 1"


def undo(cursor, first):
    undo_between(cursor, first, "021")


def query(cursor, sql):
    cursor.execute(sql)
    return cursor.fetchall()


def problems(cursor):
    return query(cursor, PROBLEMS)


# ---- Undo and repeat each one

@pytest.mark.parametrize("name", NEWEST)
def test_undo_and_repeat_one(before_ids, name):
    after = structure(before_ids)
    undo(before_ids, name)
    before = structure(before_ids)
    assert before != after or name == INDEXES
    for later in [later for later in MIGRATIONS if name <= later < "021"]:
        run(before_ids, "migrations", later)
    assert structure(before_ids) == after
    undo(before_ids, name)
    assert structure(before_ids) == before


@pytest.mark.parametrize("name,missing", [
    (UNUSED, "012"), (PERCENTAGES, "013"), (DECIMALS, "014"), (INDEXES, "015"),
    (LINKS, "016"), (STUDENT_RULES, "016"), (CLASS_RULES, "016"),
])
def test_needs_the_earlier_migrations(before_ids, name, missing):
    undo(before_ids, next(migration for migration in MIGRATIONS if migration.startswith(missing)))
    before = structure(before_ids)
    with pytest.raises(psycopg2.errors.RaiseException, match=f"{missing} is missing"):
        run(before_ids, "migrations", name)
    before_ids.execute("ROLLBACK")
    assert structure(before_ids) == before


@pytest.mark.parametrize("skipped", [LINKS, STUDENT_RULES, CLASS_RULES])
def test_a_rule_can_wait_until_its_data_is_fixed(before_ids, skipped):
    """The last three do not need each other, so one that finds a problem does not hold up the rest."""
    after = structure(before_ids)
    undo(before_ids, LINKS)
    for name in (LINKS, STUDENT_RULES, CLASS_RULES):
        if name != skipped:
            run(before_ids, "migrations", name)
    run(before_ids, "migrations", skipped)
    assert structure(before_ids) == after


# ---- What is removed is saved

def test_unused_tables_are_saved_and_come_back(before_ids):
    undo(before_ids, UNUSED)
    before_ids.execute("""
        INSERT INTO public.faculty VALUES ('F-1', 'Fay', 'Cruz');
        INSERT INTO public.assessment_group VALUES
            ('Quizzes', 'CS3', '2026-2027', 1, 'CS101', 0.3), ('Exams', 'CS3', '2026-2027', 1, 'CS102', 0.7)""")
    faculty, groups = "SELECT * FROM public.faculty", "SELECT * FROM public.assessment_group ORDER BY 1"
    before = query(before_ids, faculty), query(before_ids, groups)

    run(before_ids, "migrations", UNUSED)
    saved = query(before_ids, "SELECT source, data FROM public.removed_data ORDER BY source, data ->> 'group_title'")
    assert [source for source, _ in saved] == ["assessment_group", "assessment_group", "faculty"]
    assert saved[1][1] == {"group_title": "Quizzes", "section_code": "CS3", "subject_code": "CS101",
                           "academic_year": "2026-2027", "semester": 1, "weight": 0.3}
    assert saved[2][1] == {"faculty_id": "F-1", "first_name": "Fay", "last_name": "Cruz"}

    run(before_ids, "rollbacks", UNUSED)
    assert (query(before_ids, faculty), query(before_ids, groups)) == before

    # A class that is removed in the meantime takes its groups along, as before
    run(before_ids, "migrations", UNUSED)
    before_ids.execute("DELETE FROM public.section WHERE subject_code = 'CS102'")
    run(before_ids, "rollbacks", UNUSED)
    assert (query(before_ids, faculty), query(before_ids, groups)) == (before[0], before[1][1:])


def test_stored_percentages_are_saved_and_come_back(before_ids):
    undo(before_ids, PERCENTAGES)
    before_ids.execute(f"""
        UPDATE public.enrolls SET grade = 80.905;
        INSERT INTO public.enrolls VALUES ('2099-0002', {SECTION}, NULL)""")
    run(before_ids, "migrations", PERCENTAGES)
    assert query(before_ids, "SELECT source, data ->> 'student_id', data ->> 'grade' FROM public.removed_data") == [("enrolls.grade", "2099-0001", "80.905")]
    run(before_ids, "rollbacks", PERCENTAGES)
    assert query(before_ids, "SELECT student_id, grade FROM public.enrolls ORDER BY 1") == [("2099-0001", 80.905), ("2099-0002", None)]
    assert query(before_ids, "SELECT count(*) FROM public.removed_data") == [(0,)]


def test_scores_become_the_exact_number_that_was_shown(before_ids):
    undo(before_ids, DECIMALS)
    scores = ["0", "0.1", "33.3", "49.995", "16.67", "12.3456", "99999", "0.0001"]
    before_ids.execute("INSERT INTO public.assessment VALUES ('T', 'CS3', '2026-2027', 1, 'CS101', 100000, '2026-10-01', 'x', 'Exam', 0.15)")
    for score in scores:
        before_ids.execute("UPDATE public.takes SET score = %s", (score,))
        shown = query(before_ids, "SELECT score FROM public.takes")[0][0]  # what the app read before
        run(before_ids, "migrations", DECIMALS)
        (exact, weight), = query(before_ids, "SELECT score, weight FROM public.takes JOIN public.assessment USING (title)")
        assert (exact, weight) == (Decimal(score), Decimal("0.15")) and str(float(exact)) == str(shown)
        run(before_ids, "rollbacks", DECIMALS)
        assert query(before_ids, "SELECT score FROM public.takes")[0][0] == shown


# ---- Data that breaks a rule stops the migration and is listed, not changed

@pytest.mark.parametrize("name,damage,problem", [
    (LINKS, "INSERT INTO public.takes (student_id, title, academic_year, semester, section_code, subject_code) VALUES ('2099-0002', 'T', '2026-2027', 1, 'CS3', 'CS101')", "A score of a student who is not in the class"),
    (STUDENT_RULES, "UPDATE public.students SET last_name = ' ' WHERE student_id = '2099-0001'", "A student without an ID or name"),
    (STUDENT_RULES, "UPDATE public.students SET email = 'ana' WHERE student_id = '2099-0001'", "An email address that is not complete"),
    (STUDENT_RULES, "UPDATE public.students SET year_level = 0 WHERE student_id = '2099-0001'", "A year level that is not from 1 to 9"),
    (STUDENT_RULES, "UPDATE public.students SET email = 'BEN@example.com' WHERE student_id = '2099-0001'", "The same email address for several students"),
    (CLASS_RULES, "INSERT INTO public.offering_schedule VALUES ('2026-2028', 1)", "A term that is not possible"),
    (CLASS_RULES, "INSERT INTO public.offering_schedule VALUES ('2026', 1)", "A term that is not possible"),
    (CLASS_RULES, "INSERT INTO public.offering_schedule VALUES ('2027-2028', 4)", "A term that is not possible"),
    (CLASS_RULES, "UPDATE public.section SET subject_name = '' WHERE subject_code = 'CS102'", "A class without a section, subject code or subject name"),
    (CLASS_RULES, "UPDATE public.learning_outcome SET description = ' '", "A learning outcome without a description"),
    (CLASS_RULES, "UPDATE public.assessment SET type = ''", "An assessment without a title or type"),
    (CLASS_RULES, "INSERT INTO public.program (code, name) VALUES ('BSCS', ' ')", "A program without a name"),
])
def test_broken_data_is_listed_and_kept(before_ids, name, damage, problem):
    before_ids.execute("INSERT INTO public.assessment VALUES ('T', 'CS3', '2026-2027', 1, 'CS101', 100, '2026-10-01', 'x', 'Exam', 0.5)")
    assert problems(before_ids) == []
    with pytest.raises(psycopg2.errors.IntegrityError):  # the rule works
        before_ids.execute(damage)

    undo(before_ids, LINKS)
    before_ids.execute(damage)
    found = problems(before_ids)
    assert [(migration, text) for migration, text, _ in found] == [(name[:3], problem)]
    before = structure(before_ids)
    with pytest.raises(psycopg2.errors.IntegrityError):
        run(before_ids, "migrations", name)
    before_ids.execute("ROLLBACK")
    assert structure(before_ids) == before and problems(before_ids) == found
