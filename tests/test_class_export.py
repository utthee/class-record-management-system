"""Opens the Excel file of a class and compares every number and text in it with what the app shows."""
import json
import random
import re
import subprocess
import zipfile
from html import unescape
from io import BytesIO

import pytest
from openpyxl import load_workbook

from src.database import execute_query
from src.grades.class_export import file_name
from src.grades.class_workbook import count_lines
from tests.conftest import ANA, BEN, CS101, CS102, assessment, enroll, one, rows, save_score, url

DANGEROUS = ['=1+1', '+1', '-1', '@SUM(A1)', '=HYPERLINK("http://example.com","x")', "\t=1+1", "=cmd|'/c calc'!A0"]


def download(client, class_id=CS101):
    response = client.get(url(class_id, "export"))
    assert response.status_code == 200, response.text
    return response


def open_file(client, class_id=CS101):
    return load_workbook(BytesIO(download(client, class_id).data))


def read_record(book) -> tuple[list[dict], dict]:
    """The students, by the heading of each column, and the columns: {title: (category, highest, weight)}."""
    sheet = book["Class record"]
    grid = [[cell.value for cell in row] for row in sheet.iter_rows()]
    head = next(number for number, row in enumerate(grid) if row[0] == "Student number")
    titles, category, columns = grid[head], None, {}
    for col, title in enumerate(titles[3:-4], 3):
        category = grid[head - 1][col] or category
        columns[title] = (category, grid[head + 1][col], grid[head + 2][col])
    return [dict(zip(titles, row)) for row in grid[head + 3:]], columns


def find_table(sheet, heading: str) -> list[list]:
    """The rows below a heading, until an empty one."""
    grid = [[cell.value for cell in row] for row in sheet.iter_rows()]
    start = next(number for number, row in enumerate(grid) if row[0] == heading) + 1
    end = next((number for number in range(start, len(grid)) if not any(value is not None for value in grid[number])), len(grid))
    return grid[start:end]


def compare_with_app(client, class_id):
    """Every score, percentage, final grade and result in the file is the one that the app shows."""
    book, grades, work = open_file(client, class_id), client.get(url(class_id, "grades")).json, client.get(url(class_id, "assessments")).json
    students, columns = read_record(book)
    in_app = {row["student_number"]: row for row in grades["class_records"]}
    assert [student["Student number"] for student in students] and {student["Student number"] for student in students} == set(in_app)
    for student in students:
        mine = in_app[student["Student number"]]
        assert student["Name"] == f"{mine['last_name']}, {mine['first_name']}"
        for title in columns:
            assert student[title] == mine[title], (student["Name"], title)
        assert (student["Percentage"] is None) == (mine["percentage"] is None)
        if mine["percentage"] is not None:
            assert f"{student['Percentage']:.2f}" == mine["percentage"]
        if mine["is_incomplete"]:
            so_far = student["Grade so far"]
            assert (student["Final grade"], so_far and f"{so_far:.2f}") == (mine["final_grade"], mine["grade_so_far"]) and mine["final_grade"] == "INC"
        else:
            assert (f"{student['Final grade']:.2f}", student["Grade so far"], mine["grade_so_far"]) == (mine["final_grade"], None, None)
        assert (student["Status"] == "Incomplete") == mine["is_incomplete"]
    names = {category["id"]: category["name"] for category in work["categories"]}
    assert set(columns) == {item["title"] for item in work["assessments"]}
    for item in work["assessments"]:
        category, highest, weight = columns[item["title"]]
        assert category.startswith(names[item["category_id"]]) and highest == item["max_score"]
        assert weight == (pytest.approx(item["share"], abs=1e-12) if item["is_counted"] else "Not counted")

    counts = {f"{row[0]:.2f}" if isinstance(row[0], (int, float)) else row[0]: row[2] for row in find_table(book["Summary"], "Final grade")}
    shown = [row["final_grade"] for row in grades["class_records"]]
    # Everybody is in one row, INC or a final grade, and together they are the class
    assert counts.pop("Total") == len(shown) == sum(counts.values())
    assert counts == {grade: shown.count(grade) for grade in counts} and len(counts) == 11
    compare_outcomes(client, class_id, book)
    return book


def compare_outcomes(client, class_id, book):
    results = client.get(url(class_id, "outcome_results")).json
    if not results["learning_outcomes"]:
        assert book.sheetnames == ["Class record", "Summary"]
        return
    heading = next([cell.value for cell in row] for row in book["Outcomes"].iter_rows() if row[0].value == "Outcome")
    assert heading[3:7] == ["Class average", "Reached the target", "Students who reached it", "Students with a result"]
    for row, outcome in zip(find_table(book["Outcomes"], "Outcome"), results["learning_outcomes"], strict=True):
        assert row[:3] == [f"LO{outcome['code']}", outcome["description"], outcome["target"]]
        # The same rule, written again
        found = [item["average_normalized"] for student in results["data"] for item in student["clo_info"] if item["learning_outcome_code"] == outcome["code"] and item["average_normalized"] is not None]
        result = outcome["result"]
        assert (result is None) == (found == [])
        if result is None:
            assert row[3] == "Not enough data"
            continue
        reached = sum(number >= outcome["target"] for number in found)
        assert (result["reached"], result["students"]) == (reached, len(found)) and float(result["attainment"]) == pytest.approx(reached / len(found) * 100, abs=0.00501)
        assert float(result["average"]) == pytest.approx(sum(found) / len(found), abs=0.00501)
        assert row[3:7] == [float(result["average"]), float(result["attainment"]), reached, len(found)]
    per_student = {row["student_number"]: {f"LO{item['learning_outcome_code']}": item["average_normalized"] for item in row["clo_info"]} for row in results["data"]}
    grid = find_table(book["Outcomes"], "Student number")
    for row in grid:
        for col, outcome in enumerate(results["learning_outcomes"], 2):
            assert row[col] == per_student[row[0]].get(f"LO{outcome['code']}")

    programs = client.get(url(class_id, "outcomes")).json["programs"]
    sheet = [[cell.value for cell in row] for row in book["Outcomes"].iter_rows()]
    for program in programs:
        start = next(number for number, row in enumerate(sheet) if row[0] == f"{program['code']}: {program['name']}") + 2
        for row, outcome in zip(sheet[start:], program["outcomes"], strict=False):
            assert row[:2] == [outcome["code"], outcome["description"]]
            result = outcome["result"]
            assert row[3] == "Not enough data" if result is None else (f"{row[3]:.2f}", f"{row[4]:.2f}", row[5], row[6]) == (
                result["average"], result["attainment"], result["reached"], result["students"])


@pytest.fixture
def scored(teacher):
    """Ana has every score, and Ben misses one. Practice does not count."""
    enroll(CS101, BEN)
    execute_query("""
        INSERT INTO grade_categories (class_id, name, weight, counting, display_order) VALUES (1, 'Quizzes', 0.4, 'points', 1), (1, 'Exam', 0.6, 'equal', 2);
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id, is_counted) VALUES
            (1, 'Quiz 1', 'x', 'Quiz', '2026-09-01', 10, 1, true), (1, 'Quiz 2', 'x', 'Quiz', '2026-09-02', 30, 1, true),
            (1, 'Practice', 'x', 'Quiz', '2026-09-03', 10, 1, false), (1, 'Final', 'x', 'Exam', '2026-10-01', 100, 2, true);
        INSERT INTO assessment_learning_outcomes (assessment_id, learning_outcome_id, class_id) VALUES (1, 1, 1), (4, 1, 1);
        UPDATE programs SET name = 'Computer Science';
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'Solve problems', 1), (1, 'PO2', 'Build software', 2);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2023);
        INSERT INTO learning_outcome_links VALUES (1, 1);
    """)
    for title, mine, other in (("Quiz 1", 9.25, 0), ("Quiz 2", 15, None), ("Practice", 3, None), ("Final", 77.5, 40)):
        for student, score in ((ANA, mine), (BEN, other)):
            assert save_score(teacher, CS101, title, score, student).status_code == 200
    return teacher


def test_the_file_has_what_the_app_shows(scored):
    book = compare_with_app(scored, CS101)
    assert book.sheetnames == ["Class record", "Summary", "Outcomes"]
    students, columns = read_record(book)
    assert list(columns) == ["Quiz 1", "Quiz 2", "Practice", "Final"]
    assert columns["Practice"] == ("Quizzes (40%)", 10, "Not counted")
    ana, ben = students
    assert (ana["Student number"], ana["Program"], ana["Quiz 1"], ana["Status"]) == ("2099-0001", "BSCS", 9.25, "Passing")
    # A 0 is a score, and a missing score is an empty cell
    assert (ben["Quiz 1"], ben["Quiz 2"], ben["Status"]) == (0, None, "Incomplete")
    # INC can't be mistaken for a final grade, and what there is so far says so
    assert (ana["Final grade"], ana["Grade so far"]) == (2.25, None)
    assert (ben["Final grade"], ben["Grade so far"]) == ("INC", 5)
    sheet = book["Class record"]
    cells = {row[0].value: [cell.number_format for cell in row[7:9]] + [row[9].number_format] for row in sheet.iter_rows(min_row=8)}
    assert cells["2099-0002"][0] == '0.00"% so far"' and cells["2099-0002"][2] == '0.00" so far"'
    assert cells["2099-0001"][0] == '0.00"%"'
    assert find_table(book["Summary"], "Final grade")[-2:] == [["INC", "Counted work is missing", 1, None], ["Total", None, 2, None]]


def test_the_download(scored):
    response = download(scored)
    assert response.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert response.headers["Content-Disposition"] == "attachment; filename=CS101_CS3_2026-2027_1st-Semester.xlsx"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("code,section,semester,name", [
    ("CSC181", "CS3", "1st Semester", "CSC181_CS3_2026-2027_1st-Semester.xlsx"), ("CS 1%", "A/B #1", "Summer Term", "CS-1_A-B-1_2026-2027_Summer-Term.xlsx"),
    ("ÑAN-1", '..\\"\r\nX: 1', "2nd Semester", "NAN-1_X-1_2026-2027_2nd-Semester.xlsx"), ("語", "=1", "1st Semester", "1_2026-2027_1st-Semester.xlsx"),
])
def test_the_name_only_has_safe_characters(code, section, semester, name):
    assert file_name({"course_code": code, "section_code": section, "academic_year": "2026-2027", "semester": semester}) == name


def test_types_of_the_cells(scored):
    sheet = open_file(scored)["Class record"]
    ana = next(row for row in sheet.iter_rows() if row[0].value == "2099-0001")
    assert [cell.data_type for cell in ana] == ["s"] * 3 + ["n"] * 7 + ["s"]
    assert ana[7].number_format == '0.00"%"' and ana[8].number_format == "0.00"


def test_layout_and_printing(scored):
    book = open_file(scored)
    sheet = book["Class record"]
    head = next(cell.row for cell in sheet["A"] if cell.value == "Student number")
    assert sheet.freeze_panes == f"C{head + 3}"
    assert sheet.print_title_rows == f"${head - 1}:${head + 2}"
    for page in book:
        assert (page.page_setup.orientation, page.page_setup.paperSize) == ("landscape", 9)
        assert page.sheet_properties.pageSetUpPr.fitToPage and (page.page_setup.fitToWidth or 1, page.page_setup.fitToHeight) == (1, 0)


# ---- Names that could cause trouble

def use_names(names):
    for number, name in enumerate(names, 10):
        execute_query(
            "INSERT INTO students (student_number, first_name, last_name, year_level, email) VALUES (%s, %s, %s, 1, %s)",
            (f"{number:04}", name, name, f"{number}@example.com"))
        execute_query("INSERT INTO enrollments (class_id, student_id) SELECT 1, max(id) FROM students")


def test_text_is_never_a_formula(scored):
    use_names(DANGEROUS[:-2])
    execute_query("UPDATE students SET student_number = '=1+2' WHERE id = 1")
    execute_query("UPDATE classes SET custom_name = '=1+1', section_code = '@A1' WHERE id = 1")
    execute_query("UPDATE learning_outcomes SET description = '=1+1'; UPDATE outcomes SET description = '-1+1', code = '=PO' WHERE id = 1")
    execute_query("UPDATE grade_categories SET name = '=2+2' WHERE id = 1; UPDATE assessments SET title = '+Quiz' WHERE id = 1; UPDATE users SET name = '=A1' WHERE id = 1")
    data = download(scored).data
    with zipfile.ZipFile(BytesIO(data)) as file:
        sheets = [file.read(name).decode() for name in file.namelist() if "/worksheets/sheet" in name]
        assert len(sheets) == 3 and not any("<f>" in sheet or "<f " in sheet or "<hyperlink" in sheet for sheet in sheets)
        assert not any("external" in name or "vba" in name.lower() for name in file.namelist())
    book, found = load_workbook(BytesIO(data)), 0
    for sheet in book:
        for cell in (cell for row in sheet.iter_rows() for cell in row):
            if isinstance(cell.value, str):
                assert cell.data_type == "s" or cell.value.startswith("=")  # openpyxl guesses from the text
                if cell.value.startswith(("=", "+", "-", "@", "\t")):
                    assert cell.quotePrefix, cell.value  # stays text after someone edits it in Excel
                    found += 1
    assert found >= 14


def test_special_characters_and_long_names(scored):
    names = ["Ñoño Müller-Łuczak", "O'Brien \"Bo\"", "<b>&amp;</b>", "李小龍", "😀 Emoji", "_x0041_ escaped", "a" * 50, "Maria Clara de los Santos y Alba Bautista Reyes"]
    use_names(names)
    long = "A very long title of an assessment that a teacher typed because it says exactly what this is about"
    execute_query("UPDATE assessments SET title = %s WHERE id = 1", (long,))
    execute_query("UPDATE grade_categories SET name = %s WHERE id = 2", (long[:98] + " &",))
    execute_query("UPDATE learning_outcomes SET description = %s", ("Explain & apply <things> " * 30,))
    book = compare_with_app(scored, CS101)
    students, columns = read_record(book)
    assert long in columns
    assert {f"{name}, {name}" for name in names} <= {student["Name"] for student in students}
    sheet = book["Class record"]
    assert all(11 <= item.width <= 40 or column == "C" for column, item in sheet.column_dimensions.items())


@pytest.mark.parametrize("text,width,lines", [("", 10, 1), ("short", 10, 1), ("two words here", 10, 2), ("a" * 25, 11, 3), ("one two three four", 6, 4)])
def test_lines_of_a_wrapped_text(text, width, lines):
    assert count_lines(text, width) == lines


# ---- Other classes

def test_a_random_class_with_200_students(scored):
    """Many categories, odd weights and scores, missing scores, students without a program, and ties in the averages."""
    rng = random.Random(200)
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email)
            SELECT '2030-' || lpad(g::text, 4, '0'), 'First ' || g %% 7, (ARRAY['de la Cruz', 'Dela Cruz', 'Ñañez', 'Nanez', 'abad', 'Abad'])[g %% 6 + 1] || g %% 5, 1 + g %% 4, CASE WHEN g %% 9 > 0 THEN 1 END, g || '@example.com'
            FROM generate_series(1, 198) g;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2030-%%';
        UPDATE classes SET grading_scale = '{95.5,90,85,80.25,75,70,65,60,55.25}', has_custom_scale = true WHERE id = 1;
        INSERT INTO learning_outcomes (class_id, number, description, target) VALUES (1, 2, 'Second', 75), (1, 3, 'Without work', NULL);
        INSERT INTO grade_categories (class_id, name, weight, counting, display_order) VALUES (1, 'Labs', 0.123, 'equal', 3);
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id)
            SELECT 1, 'Lab ' || g, 'x', 'Quiz', date '2026-09-01' + g, 5 + g * 3, 3 FROM generate_series(1, 14) g;
        INSERT INTO assessment_learning_outcomes (assessment_id, learning_outcome_id, class_id) SELECT id, 2, 1 FROM assessments WHERE title LIKE 'Lab%%';
    """)
    for enrollment, item, highest in rows("SELECT enrollment_id, assessment_id, max_score FROM scores JOIN assessments a ON a.id = assessment_id WHERE enrollment_id > 2"):
        # A quarter of the students misses some work, and a few have no lab at all
        if enrollment % 4 or rng.random() > 0.2 and enrollment % 28:
            execute_query("UPDATE scores SET score = %s WHERE enrollment_id = %s AND assessment_id = %s", (rng.randint(highest, highest * 4) / 4, enrollment, item))
    book = compare_with_app(scored, CS101)
    students, _ = read_record(book)
    assert len(students) == 200
    assert find_table(book["Summary"], "Check this first")[0][0].startswith("Weights add up to 112.3%")
    assert [row[1] for row in find_table(book["Summary"], "Final grade")][:3] == ["95.5 and up", "90 to 95.49", "85 to 89.99"]
    counts = {row[0]: row[2] for row in find_table(book["Summary"], "Final grade")}
    assert counts["Total"] == 200 and 20 < counts["INC"] < 60 and sum(value > 0 for value in counts.values()) > 7
    assert find_table(book["Outcomes"], "Outcome")[1][6] < 200  # students without a lab are not in the result


def test_the_order_of_names_is_the_one_of_the_app(scored):
    use_names(["de Leon", "De Asis", "Ñunez", "nunag", "Nuval", "abad", "Zamora", "Ábalos"])
    names = [student["Name"].split(",")[0] for student in read_record(open_file(scored))[0]]
    script = f"console.log(JSON.stringify({json.dumps(sorted(names))}.sort((a, b) => a.localeCompare(b))))"
    assert names == json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_many_assessments_print_on_more_pages(scored):
    execute_query("INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) SELECT 1, 'Work ' || g, 'x', 'Quiz', '2026-09-05', 10, 1 FROM generate_series(1, 30) g")
    sheet = open_file(scored)["Class record"]
    assert (sheet.page_setup.scale, sheet.print_title_cols) == (60, "$A:$B")


def test_scores_above_the_highest_are_marked(scored):
    execute_query("UPDATE scores SET score = 120 WHERE enrollment_id = 1 AND assessment_id = 4; UPDATE scores SET score = 0, needs_review = true WHERE enrollment_id = 2 AND assessment_id = 1")
    book = compare_with_app(scored, CS101)
    notes = " ".join(row[0] for row in find_table(book["Summary"], "Check this first"))
    assert "highest possible score: 1." in notes and "not reviewed yet: 1." in notes
    marked = [cell.value for row in book["Class record"].iter_rows(min_row=8) for cell in row if cell.fill.fgColor.rgb == "FFFDF1DC" and isinstance(cell.value, (int, float))]
    assert marked == [120]


def test_a_class_without_outcomes_has_two_sheets(teacher):
    enroll(CS102, ANA)
    teacher.post(url(CS102, "assessments"), json=assessment(learning_outcome_ids=[]))
    book = compare_with_app(teacher, CS102)
    assert book.sheetnames == ["Class record", "Summary"]
    [ana] = read_record(book)[0]
    assert (ana["Midterm Exam"], ana["Final grade"], ana["Grade so far"], ana["Status"]) == (None, "INC", None, "Incomplete")
    assert ana["Percentage"] is None


def test_nothing_to_export(teacher):
    for class_id in (CS101, CS102):  # without assessments, and without students
        response = teacher.get(url(class_id, "export"))
        assert (response.status_code, response.json["error"]) == (409, "This class has no grades to export yet.")


def test_only_your_own_classes(scored, other_teacher, admin, waiting, inactive, anonymous):
    for client, status in ((other_teacher, 404), (admin, 404), (waiting, 403), (inactive, 403), (anonymous, 401)):
        response = client.get(url(CS101, "export"))
        assert response.status_code == status and response.is_json
    scored.delete(url(CS101), json={"typed_section_code": "CS3"})
    assert scored.get(url(CS101, "export")).status_code == 404


def test_an_export_changes_nothing(scored):
    def everything():
        return {table: rows(f"SELECT to_jsonb(t)::text FROM {table} t ORDER BY 1") for table, in rows("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
    before = everything()
    download(scored)
    assert everything() == before


# ---- On paper

@pytest.mark.parametrize("title", ["1CS & 2: " + "A very long name of a course & more " * 8, "CS101"])
def test_the_notes_of_a_wide_table_are_whole_on_every_page(scored, title):
    """They are in the header of the page. Above the table, the second page would cut them off."""
    execute_query("UPDATE courses SET name = %s WHERE id = 1", (title[:128],))
    execute_query("INSERT INTO attendance_sessions (class_id, held_on) SELECT 1, date '2026-08-10' + g FROM generate_series(1, 40) g")
    execute_query("INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) SELECT 1, 'More ' || g, 'x', 'Quiz', '2026-10-01', 10, (SELECT min(id) FROM grade_categories WHERE class_id = 1) FROM generate_series(1, 30) g")
    book = open_file(scored)
    for name, words in (("Attendance", ("40 class days", "P Present, L Late, A Absent, E Excused", "not marked", "not joined yet")), ("Class record", ("2 students", "Blank means not scored yet. INC means some counted work is still missing."))):
        sheet = book[name]
        head = next(row[0].row for row in sheet.iter_rows() if row[0].value in ("Student number", "Category"))
        assert sheet.print_area.split("!")[1].startswith(f"$A${head}:") and sheet.print_title_cols == "$A:$B"
        with zipfile.ZipFile(BytesIO(download(scored).data)) as file:
            text = file.read(f"xl/worksheets/sheet{book.sheetnames.index(name) + 1}.xml").decode()
        header = unescape(re.search("<oddHeader>(.*?)</oddHeader>", text, re.DOTALL)[1])
        assert len(header) <= 255 and all(word in header for word in words)
        # A digit right after the size of the letters would make them huge
        assert re.findall(r"&(\d+)", header.replace("&&", "")) == ["12", "8"]


def test_a_narrow_table_keeps_its_notes_above_it(scored):
    execute_query("INSERT INTO attendance_sessions (class_id, held_on) VALUES (1, '2026-10-01')")
    sheet = open_file(scored)["Attendance"]
    assert not sheet.print_area and not sheet.oddHeader.left.text
    assert {str(cells) for cells in sheet.merged_cells.ranges} == {"A2:I2", "A3:I3", "A4:I4"}  # as wide as the table, on more lines if needed


# ---- Attendance

LETTERS = {"present": "P", "late": "L", "absent": "A", "excused": "E", None: "–"}


def compare_attendance(client, book):
    """Every total, rate and mark in the Attendance sheet is the one of the app."""
    data = client.get(url(CS101, "attendance")).json
    in_app = {student["student_number"]: student for student in data["students"]}
    sheet = book["Attendance"]
    grid = [[cell.value for cell in row] for row in sheet.iter_rows()]
    start = next(number for number, row in enumerate(grid) if row[0] == "Student number")
    has_date = any(student["joined_on"] for student in in_app.values())
    first = 8 + bool(data["settings"]["absence_limit"]) + has_date
    assert len(grid[start]) == first + len(data["sessions"]) and len(grid) - start - 1 == len(in_app)
    for row in grid[start + 1:]:
        mine = in_app[row[0]]
        assert row[1] == f"{mine['last_name']}, {mine['first_name']}"
        assert row[2:7] == [mine[field] for field in ("present", "late", "absent", "excused", "unmarked")]
        assert row[7] is None if mine["rate"] is None else f"{row[7]:.2f}" == mine["rate"]
        if has_date:
            assert (row[first - 1] and row[first - 1].date().isoformat()) == mine["joined_on"]
        for cell, session in zip(row[first:], data["sessions"], strict=True):
            before = mine["joined_on"] and session["held_on"] < mine["joined_on"]
            status = mine["marks"].get(str(session["id"]))
            assert cell == (None if before and not status else LETTERS[status])
    return grid, start


def test_the_attendance_sheet(scored):
    execute_query("""
        UPDATE classes SET absence_limit = 1 WHERE id = 1;
        UPDATE enrollments SET joined_on = '2026-10-02' WHERE id = 2;
        INSERT INTO attendance_sessions (class_id, held_on, label) VALUES (1, '2026-10-01', '=Lab'), (1, '2026-10-02', ''), (1, '2026-10-03', '');
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status, note) VALUES (1, 1, 1, 'late', NULL), (2, 1, 1, 'absent', '=1+1 & <b>'), (2, 2, 1, 'excused', NULL);
    """)
    book = compare_with_app(scored, CS101)
    assert book.sheetnames == ["Class record", "Summary", "Attendance", "Outcomes"]
    grid, start = compare_attendance(scored, book)
    assert grid[start][8:] == ["Absence limit", "Joined on", "Oct 1 =Lab", "Oct 2", "Oct 3"]
    assert [[row[8], *row[10:]] for row in grid[start + 1:]] == [["At the limit", "L", "A", "–"], [None, None, "E", "–"]]
    sheet = book["Attendance"]
    assert [cell.comment.text for row in sheet.iter_rows() for cell in row if cell.comment] == ["=1+1 & <b>"]
    assert (sheet.freeze_panes, sheet.print_title_rows, sheet.page_setup.orientation) == (f"C{start + 2}", f"${start + 1}:${start + 1}", "landscape")
    # It does not count, so the class record says nothing about it
    assert not any("Attendance" in str(cell.value) for row in book["Class record"].iter_rows() for cell in row)


def test_attendance_in_the_class_record_if_it_counts(scored):
    execute_query("""
        UPDATE grade_categories SET weight = 0.5 WHERE name = 'Exam';
        INSERT INTO grade_categories (class_id, name, weight, counting, display_order, is_attendance) VALUES (1, 'Attendance', 0.1, 'equal', 9, true);
        INSERT INTO attendance_sessions (class_id, held_on) VALUES (1, '2026-10-01');
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status) VALUES (1, 1, 1, 'late'), (1, 2, 1, 'excused');
    """)
    book = open_file(scored)
    students, columns = read_record(book)
    assert columns["Attendance rate"] == ("Attendance (10%)", 100, 0.1)
    app = {row["student_number"]: row for row in scored.get(url(CS101, "grades")).json["class_records"]}
    ana, ben = students
    assert (ana["Attendance rate"], ben["Attendance rate"]) == (50, "Excused")
    assert f"{ana['Percentage']:.2f}" == app["2099-0001"]["percentage"] and f"{ana['Final grade']:.2f}" == app["2099-0001"]["final_grade"]
    assert ["Attendance", 0.1, "From attendance", 0] in find_table(book["Summary"], "Category")


def test_attendance_of_200_students_and_60_class_days(scored):
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, email) SELECT '2030-' || lpad(g::text, 4, '0'), 'F' || g, 'L' || g, 1, g || '@example.com' FROM generate_series(1, 198) g;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2030-%%';
        INSERT INTO attendance_sessions (class_id, held_on, label) SELECT 1, date '2026-08-10' + g / 2, CASE WHEN g %% 2 = 0 THEN 'Lecture' ELSE 'Lab' END FROM generate_series(0, 59) g;
        SELECT setseed(0.5);
        INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status)
            SELECT s.id, e.id, 1, (ARRAY['present', 'present', 'present', 'late', 'absent', 'excused'])[1 + floor(random() * 6)::int]
            FROM attendance_sessions s CROSS JOIN enrollments e WHERE e.class_id = 1 AND random() > 0.1;
    """)
    book = open_file(scored)
    compare_attendance(scored, book)
    sheet = book["Attendance"]
    assert (sheet.max_row, sheet.max_column) == (205, 68)
    assert (sheet.page_setup.scale, sheet.print_title_cols) == (60, "$A:$B")
