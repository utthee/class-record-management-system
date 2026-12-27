"""
Migrations 021 to 028 give every record an ID, and 029 to 032 build on them. They must keep every
row, score and grade, and guess nothing.
"""
import psycopg2
import pytest

from src.grades.class_grades import all_classes, read_grades
from src.grades.model import get_outcome_results
from tests.conftest import one_each
from tests.test_migrations import MIGRATIONS, before_ids, drop_saved, newest, redo, run, structure, undo  # noqa: F401 (two are fixtures)

TABLES = ("students", "section", "learning_outcome", "learning_outcome_link", "enrolls", "assessment", "assessment_learning_outcome", "takes",
          "program", "program_outcome", "deleted_outcome_code", "offering_schedule", "removed_benchmark", "dismissed_email_notice", "users")

# Names that are different, a swapped class, odd program codes, a deleted class, a missing score and an old zero
DATA = """
    UPDATE users SET department = ' Computer Science ' WHERE id IN (1, 2);
    UPDATE users SET department = 'computer science' WHERE id = 3;
    UPDATE users SET department = 'Biology' WHERE id = 4;
    INSERT INTO students (student_id, first_name, last_name, year_level, program_code, email, needs_review, added_by, added_at, email_changed_at) VALUES
        ('2099-0003', 'Cara', 'Cruz', 1, 'bsit ', 'cara@example.com', true, 1, '2026-12-01', '2026-12-02'),
        ('2099-0004', 'Dan', 'Diaz', 2, NULL, 'dan@example.com', false, NULL, NULL, NULL),
        ('OLD1', 'Eve', 'Old', 2, '', 'eve@example.com', false, NULL, NULL, NULL);
    INSERT INTO program (code, name) VALUES ('BSN', 'Nursing');
    INSERT INTO program_outcome (id, program_code, code, description, display_order, is_active) OVERRIDING SYSTEM VALUE VALUES
        (5, 'BSN', 'PO1', 'Care', 1, true), (9, 'BSN', 'PO3', 'Old', 2, false);
    INSERT INTO deleted_outcome_code VALUES ('BSN', 'PO2');
    INSERT INTO section (section_code, subject_code, subject_name, academic_year, semester, user_id, deleted_at, outcome_target, has_custom_scale, grading_scale) VALUES
        ('CS4', 'CS101', 'Intro to Programming', '2026-2027', 1, 2, NULL, 75, true, '{95,90,85,80.5,75,70,65,60,55.25}'),
        ('CS3', 'CS102', 'Data Structures', '2026-2027', 2, 2, '2026-12-05', 60, false, '{98,92,86,80,74,68,62,56,50}'),
        ('CCC181', 'CS3', 'App Development', '2026-2027', 1, 2, NULL, 60, false, '{98,92,86,80,74,68,62,56,50}'),
        ('A/B #1', 'cs 1%', ' Odd ', '2026-2027', 1, 1, NULL, 60, false, '{98,92,86,80,74,68,62,56,50}');
    INSERT INTO learning_outcome (code, section_code, academic_year, semester, description, subject_code, target) VALUES
        (2, 'CS3', '2026-2027', 1, 'Read programs', 'CS101', 80), (1, 'CS4', '2026-2027', 1, 'Write programs', 'CS101', NULL);
    INSERT INTO learning_outcome_link (learning_outcome_code, section_code, subject_code, academic_year, semester, program_outcome_id) VALUES
        (2, 'CS3', 'CS101', '2026-2027', 1, 5), (1, 'CS3', 'CS101', '2026-2027', 1, 9);
    INSERT INTO enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1), ('2099-0003', 'CS3', 'CS101', '2026-2027', 1), ('2099-0003', 'CS4', 'CS101', '2026-2027', 1);
    INSERT INTO assessment VALUES
        ('Quiz', 'CS3', '2026-2027', 1, 'CS101', 30, '2026-10-01', 'x', 'Exam', 0.35), ('Exam', 'CS3', '2026-2027', 1, 'CS101', 7, '2026-10-02', 'x', 'Exam', 0.333),
        ('Quiz', 'CS4', '2026-2027', 1, 'CS101', 10, '2026-10-01', 'x', 'Exam', 1);
    INSERT INTO assessment_learning_outcome VALUES ('Quiz', 'CS3', '2026-2027', 1, 'CS101', 1), ('Exam', 'CS3', '2026-2027', 1, 'CS101', 2), ('Exam', 'CS3', '2026-2027', 1, 'CS101', 1);
    UPDATE takes SET score = 17.123456789 WHERE title = 'Quiz' AND section_code = 'CS3' AND student_id <> '2099-0003';
    UPDATE takes SET score = 5.5 WHERE title = 'Exam' AND student_id = '2099-0001';
    UPDATE takes SET score = 0, needs_review = true WHERE title = 'Exam' AND student_id = '2099-0002';
    UPDATE takes SET score = 12 WHERE section_code = 'CS4';
    INSERT INTO removed_benchmark VALUES ('Quiz', 'CS3', '2026-2027', 1, 'CS101', 0.6);
    INSERT INTO dismissed_email_notice VALUES (1, '2099-0003', '2026-12-02');
"""


def query(cursor, sql, params=()):
    cursor.execute(sql, params)
    return cursor.fetchall()


def saved(cursor):
    return {table: sorted(str(row) for (row,) in query(cursor, f"SELECT to_jsonb(t) FROM public.{table} t")) for table in TABLES}


@pytest.fixture
def old(before_ids):
    before_ids.execute("SET search_path TO public")
    before_ids.execute(DATA)
    return before_ids


def test_every_row_moves_and_comes_back(old):
    before, old_structure = saved(old), structure(old)
    redo(old, "021")
    counts = query(old, """SELECT (SELECT count(*) FROM students), (SELECT count(*) FROM classes), (SELECT count(*) FROM learning_outcomes),
        (SELECT count(*) FROM learning_outcome_links), (SELECT count(*) FROM enrollments), (SELECT count(*) FROM assessments), (SELECT count(*) FROM scores)""")
    assert counts == [tuple(len(before[table]) for table in ("students", "section", "learning_outcome", "learning_outcome_link", "enrolls", "assessment", "takes"))]
    assert query(old, "SELECT to_regnamespace('replaced')") == [(None,)]

    undo(old, "021")
    drop_saved(old)
    assert structure(old) == old_structure
    after = saved(old)
    # Only spaces and capitals around codes and names are cleaned
    cleaned = {"students": [("bsit ", "BSIT"), ("'program_code': ''", "'program_code': None")], "section": [("' Odd '", "'Odd'")],
               "users": [("' Computer Science '", "'Computer Science'"), ("'computer science'", "'Computer Science'")]}
    for table, rows in before.items():
        for dirty, clean in cleaned.get(table, []):
            rows = [row.replace(dirty, clean) for row in rows]
        assert after[table] == sorted(rows), table


def test_each_one_can_be_undone_on_its_own(old):
    names = [name for name in MIGRATIONS if name >= "021"]
    for number, name in enumerate(names):
        before = structure(old), query(old, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = relnamespace WHERE nspname = 'replaced'")
        run(old, "migrations", name)
        run(old, "rollbacks", name)
        drop_saved(old)
        old.execute("SET search_path TO public")
        assert structure(old) == before[0], name
        if number < 7:  # 028 makes the old tables again, with other names for the rules of PostgreSQL itself
            assert query(old, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = relnamespace WHERE nspname = 'replaced'") == before[1], name
        run(old, "migrations", name)


def test_grades_and_results_stay_the_same(old):
    """The old tables, computed by hand here, against what the app computes from the new ones."""
    from src.grades.grade_rules import average_result, compute_grade

    def rows(sql, *params):
        return query(old, sql, params)

    expected, outcomes = {}, {}
    where = "section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s"
    for *key, scale in rows("SELECT section_code, subject_code, academic_year, semester, grading_scale FROM section WHERE deleted_at IS NULL"):
        assessments = {title: {"max_score": top, "weight": weight} for title, top, weight in rows(f"SELECT title, max_score, weight FROM assessment WHERE {where} ORDER BY date_taken, title", *key)}
        items, categories = one_each(assessments)
        linked = {}
        for code, title in rows(f"SELECT learning_outcome_code, title FROM assessment_learning_outcome WHERE {where} ORDER BY 1, 2", *key):
            linked.setdefault(code, {})[title] = assessments[title]
        for student, in rows(f"SELECT student_id FROM enrolls WHERE {where}", *key):
            scores = dict(rows(f"SELECT title, score FROM takes WHERE student_id = %s AND {where} ORDER BY title", student, *key))
            expected[(*key[:2], student)] = compute_grade(scores, items, scale, categories)
            outcomes[(*key[:2], student)] = {code: average_result(scores, items) for code, items in linked.items()}
    assert len(expected) == 4 and str(expected["CS4", "CS101", "2099-0003"].percentage) == "120.00"

    redo(old, "021")
    old.execute("SET search_path TO public")
    numbers = dict(query(old, "SELECT id, student_number FROM students"))
    found, results = {}, {}
    for row in all_classes(old):
        for student, result in read_grades(old, row["id"]).items():
            found[row["section_code"], row["course_code"], numbers[student]] = result.grade
        for student in get_outcome_results(row["id"])["data"]:
            results[row["section_code"], row["course_code"], student["student_number"]] = {
                item["learning_outcome_code"]: item["average_normalized"] for item in student["clo_info"]
            }
    assert found == expected
    assert results == {key: {code: None if value is None else float(value) for code, value in items.items()} for key, items in outcomes.items()}


def test_different_names_are_not_guessed(old):
    redo(old, "021")
    assert query(old, "SELECT code, name, needs_review FROM public.courses ORDER BY code COLLATE \"C\"") == [
        ("CS101", None, True), ("CS102", "Data Structures", False), ("CS3", "App Development", False), ("cs 1%", "Odd", False),
    ]
    assert sorted(query(old, "SELECT code, section_code, custom_name FROM public.classes JOIN public.courses c ON c.id = course_id"), key=str) == [
        ("CS101", "CS3", "Programming"), ("CS101", "CS4", "Intro to Programming"), ("CS102", "CS3", None), ("CS102", "CS3", None),
        ("CS3", "CCC181", None), ("cs 1%", "A/B #1", None),
    ]


def test_programs_come_from_the_codes_of_students(old):
    redo(old, "021")
    assert query(old, "SELECT code, name FROM public.programs ORDER BY id") == [("BSCS", None), ("BSIT", None), ("BSN", "Nursing")]
    assert query(old, "SELECT student_number, p.code FROM public.students LEFT JOIN public.programs p ON p.id = program_id ORDER BY 1") == [
        ("2099-0001", "BSCS"), ("2099-0002", "BSCS"), ("2099-0003", "BSIT"), ("2099-0004", None), ("OLD1", None),
    ]
    assert query(old, "SELECT o.id, p.code, o.code FROM public.outcomes o JOIN public.programs p ON p.id = program_id ORDER BY 1") == [(5, "BSN", "PO1"), (9, "BSN", "PO3")]
    # IDs go on after the ones that were kept
    assert query(old, "INSERT INTO public.outcomes (code, description, display_order) VALUES ('GEO1', 'x', 1) RETURNING id") == [(10,)]
    assert query(old, "INSERT INTO public.users (email) VALUES ('new@g.msuiit.edu.ph') RETURNING id") == [(6,)]
    assert query(old, "SELECT u.id, d.name FROM public.users u JOIN public.departments d ON d.id = department_id ORDER BY 1") == [
        (1, "Computer Science"), (2, "Computer Science"), (3, "Computer Science"), (4, "Biology"),
    ]


def test_two_classes_that_would_become_one_stop_it(old):
    old.execute("INSERT INTO section (section_code, subject_code, subject_name, academic_year, semester, user_id) VALUES ('CS3', 'cs101', 'X', '2026-2027', 1, 2)")
    with pytest.raises(psycopg2.errors.RaiseException, match="These classes would be the same: .*CS101 CS3"):
        redo(old, "021")
    old.execute("ROLLBACK")
    assert query(old, "SELECT count(*) FROM public.section") == [(7,)]


@pytest.mark.parametrize("damage,part", [
    ("UPDATE public.scores SET score = score + 0.000000001 WHERE score = 5.5", "scores"),
    ("DELETE FROM public.scores WHERE score IS NULL", "scores"),
    ("UPDATE public.students SET last_name = 'Other' WHERE id = 1", "students"),
    ("DELETE FROM public.learning_outcome_links", "links of learning outcomes"),
    ("UPDATE public.classes SET custom_name = 'Other' WHERE id = 1", "classes"),
    ("UPDATE public.classes SET deleted_at = NULL", "classes"),
    ("UPDATE public.assessments SET weight = 0.36 WHERE weight = 0.35", "assessments"),
    ("UPDATE public.learning_outcomes SET target = 81 WHERE target = 80", "learning outcomes"),
    ("DELETE FROM public.assessment_learning_outcomes", "learning outcomes of assessments"),
    ("INSERT INTO public.enrollments (class_id, student_id) VALUES (1, 4)", "enrollments"),
])
def test_the_old_tables_stay_if_anything_is_different(old, damage, part):
    for name in MIGRATIONS:
        if "021" <= name < "028":
            run(old, "migrations", name)
    old.execute(damage)
    with pytest.raises(psycopg2.errors.RaiseException, match=f"not the same as the old ones: .*{part}"):
        run(old, "migrations", "028_remove_replaced_tables.sql")
    old.execute("ROLLBACK")
    assert query(old, "SELECT count(*) FROM replaced.takes") == [(7,)]


@pytest.mark.parametrize("number", range(21, 32))
def test_needs_the_earlier_migrations(newest, number):
    names = [name for name in MIGRATIONS if name.startswith(f"0{number}")]
    undo(newest, f"0{number - 1}" if number > 21 else "018")
    drop_saved(newest)
    before = structure(newest)
    with pytest.raises(psycopg2.errors.RaiseException, match="is missing|018 or 020"):
        run(newest, "migrations", names[0])
    newest.execute("ROLLBACK")
    assert structure(newest) == before


def test_undoing_the_catalog_keeps_its_sources(newest):
    newest.execute("""
        INSERT INTO public.colleges (code, name, needs_review, source) VALUES ('CCS', 'Computer Studies', true, 'https://example.com');
        UPDATE public.programs SET college_id = 1;
        UPDATE public.courses SET source = 'https://example.com' WHERE id = 1;
    """)
    undo(newest, "029")
    assert query(newest, "SELECT table_name, id, source, college_id FROM public.rollback_029_catalog ORDER BY 1") == [
        ("colleges", 1, "https://example.com", None), ("courses", 1, "https://example.com", None), ("programs", 1, None, 1)]


def test_what_the_old_tables_have_no_place_for_is_kept(newest):
    newest.execute("""
        INSERT INTO public.colleges (code, name) VALUES ('CCS', 'Computer Studies');
        INSERT INTO public.departments (name, college_id) VALUES ('IT', 1);
        UPDATE public.courses SET is_ge = true WHERE id = 1;
        INSERT INTO public.outcomes (code, description, display_order) VALUES ('GEO1', 'Think', 1);
        INSERT INTO public.learning_outcome_links VALUES (1, 1);
        INSERT INTO public.program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'ge', 2023);
    """)
    undo(newest, "021")
    for table, count in (("021_colleges", 1), ("021_departments", 1), ("022_ge_outcomes", 1), ("024_courses", 2), ("024_program_courses", 1), ("025_ge_links", 1)):
        assert query(newest, f"SELECT count(*) FROM public.rollback_{table}") == [(count,)], table


# ---- 031, attendance

def test_attendance_changes_no_grade_and_no_time(newest):
    newest.execute("""
        INSERT INTO public.grade_categories (class_id, name, weight, display_order) VALUES (1, 'All', 1, 1);
        INSERT INTO public.assessments (class_id, title, description, type, date_given, max_score, category_id) VALUES (1, 'Quiz', 'x', 'Quiz', '2026-10-01', 10, 1);
        UPDATE public.scores SET score = 7;
    """)
    undo(newest, "031")
    times = "SELECT 'class', id, updated_at FROM public.classes UNION ALL SELECT 'category', id, updated_at FROM public.grade_categories ORDER BY 1, 2"
    before = query(newest, times)
    redo(newest, "031")
    assert query(newest, times) == before and len(before) > 1
    assert query(newest, "SELECT DISTINCT late_percent, absence_limit FROM public.classes") == [(50, None)]
    assert query(newest, "SELECT DISTINCT is_attendance FROM public.grade_categories") == [(False,)]
    newest.execute("SET search_path TO public")
    assert {str(result.grade.percentage) for result in read_grades(newest, 1).values()} == {"70.00"}


def test_undoing_attendance_keeps_it_in_other_tables(newest):
    newest.execute("""
        INSERT INTO public.attendance_sessions (class_id, held_on, label) VALUES (1, '2026-10-01', 'Lab');
        INSERT INTO public.attendance_marks (session_id, enrollment_id, class_id, status, note) VALUES (1, 1, 1, 'late', 'Traffic');
        UPDATE public.classes SET late_percent = 75 WHERE id = 1;
        INSERT INTO public.grade_categories (class_id, name, weight, display_order, is_attendance) VALUES (1, 'Attendance', 0.1, 9, true);
    """)
    undo(newest, "031")
    assert query(newest, "SELECT label FROM public.rollback_031_sessions") == [("Lab",)]
    assert query(newest, "SELECT status, note FROM public.rollback_031_marks") == [("late", "Traffic")]
    assert query(newest, "SELECT class_id, late_percent::text, category_id FROM public.rollback_031_settings") == [(1, "75.00", 1)]
    # The category stays without work, so the older code shows INC and no final grade
    assert query(newest, "SELECT name, weight::text FROM public.grade_categories") == [("Attendance", "0.1")]
    redo(newest, "031")
    assert query(newest, "SELECT is_attendance FROM public.grade_categories") == [(False,)]


# ---- 032, the date a student joined a class late

ATTENDANCE = """
    INSERT INTO public.attendance_sessions (class_id, held_on) VALUES (1, '2026-10-01');
    INSERT INTO public.attendance_marks (session_id, enrollment_id, class_id, status, note) VALUES (1, 1, 1, 'late', 'Traffic');
"""


def test_everybody_is_there_from_the_start(newest):
    """Also a student who was added to the app long after the others. No mark changes."""
    newest.execute(ATTENDANCE + "UPDATE public.enrollments SET created_at = '2026-01-01' WHERE id = 1")
    undo(newest, "032")
    kept = "SELECT to_jsonb(e)::text FROM public.enrollments e UNION ALL SELECT to_jsonb(m)::text FROM public.attendance_marks m ORDER BY 1"
    before = query(newest, kept)
    redo(newest, "032")
    assert query(newest, "SELECT DISTINCT joined_on FROM public.enrollments") == [(None,)]
    assert query(newest, kept.replace("to_jsonb(e)", "(to_jsonb(e) - 'joined_on')")) == before and len(before) > 1


def test_undoing_it_keeps_the_dates_and_the_marks(newest):
    newest.execute(ATTENDANCE + "UPDATE public.enrollments SET joined_on = '2026-10-05' WHERE id = 1")
    undo(newest, "032")
    assert query(newest, "SELECT enrollment_id, class_id, joined_on::text FROM public.rollback_032_joined_on") == [(1, 1, "2026-10-05")]
    assert query(newest, "SELECT status, note FROM public.attendance_marks") == [("late", "Traffic")]
