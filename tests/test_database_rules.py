"""Migrations 013 to 019: what they save, what they refuse, and what the database refuses after them."""
from decimal import Decimal

import psycopg2
import pytest

from src.database import FetchMode, execute_query
from tests.conftest import CS101, assessment, one
from tests.test_migrations import DATABASE, MIGRATIONS, newest, run, structure  # noqa: F401 (newest is a fixture)

UNUSED, PERCENTAGES, DECIMALS, INDEXES, LINKS, STUDENT_RULES, CLASS_RULES = NEWEST = [name for name in MIGRATIONS if "013" <= name < "020"]
PROBLEMS = (DATABASE / "checks" / "problems.sql").read_text(encoding="utf-8")
SECTION = "'CS3', 'CS101', '2026-2027', 1"


def undo(cursor, first):
    for name in reversed(MIGRATIONS):
        if name >= first:
            run(cursor, "rollbacks", name)


def query(cursor, sql):
    cursor.execute(sql)
    return cursor.fetchall()


def rows(sql):
    return execute_query(sql, fetch=FetchMode.ALL)


def problems(cursor):
    return query(cursor, PROBLEMS)


# ---- Undo and repeat each one

@pytest.mark.parametrize("name", NEWEST)
def test_undo_and_repeat_one(newest, name):
    after = structure(newest)
    undo(newest, name)
    before = structure(newest)
    assert before != after or name == INDEXES
    for later in MIGRATIONS[MIGRATIONS.index(name):]:
        run(newest, "migrations", later)
    assert structure(newest) == after
    undo(newest, name)
    assert structure(newest) == before


@pytest.mark.parametrize("name,missing", [
    (UNUSED, "012"), (PERCENTAGES, "013"), (DECIMALS, "014"), (INDEXES, "015"),
    (LINKS, "016"), (STUDENT_RULES, "016"), (CLASS_RULES, "016"),
])
def test_needs_the_earlier_migrations(newest, name, missing):
    undo(newest, next(migration for migration in MIGRATIONS if migration.startswith(missing)))
    before = structure(newest)
    with pytest.raises(psycopg2.errors.RaiseException, match=f"{missing} is missing"):
        run(newest, "migrations", name)
    newest.execute("ROLLBACK")
    assert structure(newest) == before


@pytest.mark.parametrize("skipped", [LINKS, STUDENT_RULES, CLASS_RULES])
def test_a_rule_can_wait_until_its_data_is_fixed(newest, skipped):
    """The last three do not need each other, so one that finds a problem does not hold up the rest."""
    after = structure(newest)
    undo(newest, LINKS)
    for name in (LINKS, STUDENT_RULES, CLASS_RULES):
        if name != skipped:
            run(newest, "migrations", name)
    run(newest, "migrations", skipped)
    assert structure(newest) == after


# ---- What is removed is saved

def test_unused_tables_are_saved_and_come_back(newest):
    undo(newest, UNUSED)
    newest.execute(f"""
        INSERT INTO public.faculty VALUES ('F-1', 'Fay', 'Cruz');
        INSERT INTO public.assessment_group VALUES
            ('Quizzes', 'CS3', '2026-2027', 1, 'CS101', 0.3), ('Exams', 'CS3', '2026-2027', 1, 'CS102', 0.7)""")
    faculty, groups = "SELECT * FROM public.faculty", "SELECT * FROM public.assessment_group ORDER BY 1"
    before = query(newest, faculty), query(newest, groups)

    run(newest, "migrations", UNUSED)
    saved = query(newest, "SELECT source, data FROM public.removed_data ORDER BY source, data ->> 'group_title'")
    assert [source for source, _ in saved] == ["assessment_group", "assessment_group", "faculty"]
    assert saved[1][1] == {"group_title": "Quizzes", "section_code": "CS3", "subject_code": "CS101",
                           "academic_year": "2026-2027", "semester": 1, "weight": 0.3}
    assert saved[2][1] == {"faculty_id": "F-1", "first_name": "Fay", "last_name": "Cruz"}

    run(newest, "rollbacks", UNUSED)
    assert (query(newest, faculty), query(newest, groups)) == before

    # A class that is removed in the meantime takes its groups along, as before
    run(newest, "migrations", UNUSED)
    newest.execute("DELETE FROM public.section WHERE subject_code = 'CS102'")
    run(newest, "rollbacks", UNUSED)
    assert (query(newest, faculty), query(newest, groups)) == (before[0], before[1][1:])


def test_stored_percentages_are_saved_and_come_back(newest):
    undo(newest, PERCENTAGES)
    newest.execute(f"""
        UPDATE public.enrolls SET grade = 80.905;
        INSERT INTO public.enrolls VALUES ('2099-0002', {SECTION}, NULL)""")
    run(newest, "migrations", PERCENTAGES)
    assert query(newest, "SELECT source, data ->> 'student_id', data ->> 'grade' FROM public.removed_data") == [("enrolls.grade", "2099-0001", "80.905")]
    run(newest, "rollbacks", PERCENTAGES)
    assert query(newest, "SELECT student_id, grade FROM public.enrolls ORDER BY 1") == [("2099-0001", 80.905), ("2099-0002", None)]
    assert query(newest, "SELECT count(*) FROM public.removed_data") == [(0,)]


def test_scores_become_the_exact_number_that_was_shown(newest):
    undo(newest, DECIMALS)
    scores = ["0", "0.1", "33.3", "49.995", "16.67", "12.3456", "99999", "0.0001"]
    newest.execute("INSERT INTO public.assessment VALUES ('T', 'CS3', '2026-2027', 1, 'CS101', 100000, '2026-10-01', 'x', 'Exam', 0.15)")
    for score in scores:
        newest.execute("UPDATE public.takes SET score = %s", (score,))
        shown = query(newest, "SELECT score FROM public.takes")[0][0]  # what the app read before
        run(newest, "migrations", DECIMALS)
        (exact, weight), = query(newest, "SELECT score, weight FROM public.takes JOIN public.assessment USING (title)")
        assert (exact, weight) == (Decimal(score), Decimal("0.15")) and str(float(exact)) == str(shown)
        run(newest, "rollbacks", DECIMALS)
        assert query(newest, "SELECT score FROM public.takes")[0][0] == shown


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
def test_broken_data_is_listed_and_kept(newest, name, damage, problem):
    newest.execute("INSERT INTO public.assessment VALUES ('T', 'CS3', '2026-2027', 1, 'CS101', 100, '2026-10-01', 'x', 'Exam', 0.5)")
    assert problems(newest) == []
    with pytest.raises(psycopg2.errors.IntegrityError):  # the rule works
        newest.execute(damage)

    undo(newest, LINKS)
    newest.execute(damage)
    found = problems(newest)
    assert [(migration, text) for migration, text, _ in found] == [(name[:3], problem)]
    before = structure(newest)
    with pytest.raises(psycopg2.errors.IntegrityError):
        run(newest, "migrations", name)
    newest.execute("ROLLBACK")
    assert structure(newest) == before and problems(newest) == found


# ---- The app with the new links and rules

def test_scores_follow_the_enrollment(teacher):
    teacher.post("/api/section/assessments/add", json=assessment("Quiz"))
    execute_query("UPDATE takes SET score = 5")
    execute_query("UPDATE students SET student_id = '2099-0009' WHERE student_id = '2099-0001'")
    assert rows("SELECT student_id, score FROM takes") == [("2099-0009", 5)]
    execute_query("UPDATE section SET section_code = 'CS4' WHERE subject_code = 'CS101'")
    assert rows("SELECT section_code, score FROM takes") == [("CS4", 5)]
    execute_query("DELETE FROM enrolls")
    assert rows("SELECT * FROM takes") == []
    assert one("SELECT count(*) FROM students WHERE student_id = '2099-0009'") == (1,)


@pytest.mark.parametrize("has_link", [True, False])
def test_merging_students_keeps_the_scores_with_and_without_the_link(newest, admin, teacher, has_link):
    if not has_link:
        for name in (CLASS_RULES, STUDENT_RULES, LINKS):
            run(newest, "rollbacks", name)
    execute_query("UPDATE students SET needs_review = true WHERE student_id = '2099-0001'")
    teacher.post("/api/section/assessments/add", json=assessment("Quiz"))
    execute_query("UPDATE takes SET score = 5")
    ids = {"duplicate_id": "2099-0001", "correct_id": "2099-0002"}
    token = admin.post("/api/admin/students/merge/preview", json=ids).json["token"]
    assert admin.post("/api/admin/students/merge", json={**ids, "token": token}).status_code == 200
    assert rows("SELECT student_id, score FROM takes") == [("2099-0002", 5)]


def test_a_rule_only_the_database_noticed_is_a_clear_error(teacher, monkeypatch):
    monkeypatch.setattr("src.student.model.clean_details", lambda details: {**details, "program_code": None})
    details = {"student_id": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "email": "ana@example.com", "year_level": 0}
    response = teacher.post("/api/edit/student", json={"originalId": "2099-0001", **details})
    assert response.status_code == 400 and "not possible" in response.json["message"]
    assert one("SELECT year_level FROM students WHERE student_id = '2099-0001'") == (3,)
