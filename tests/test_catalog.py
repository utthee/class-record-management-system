"""Importing the catalog of the school with a preview, and approving it per college or program."""
import csv
from pathlib import Path

import pytest

from src.admin.catalog import FILES
from src.database import execute_query
from tests.conftest import CS101, class_form, one, rows, url

CATALOG = "/api/admin/catalog"
FOLDER = Path(__file__).parent.parent / "catalog"
PAGE = "https://example.com/page"
CS, MATH = "Bachelor of Science in Computer Science", "Bachelor of Science in Mathematics"


def file(*records):
    return [{"line": line, "values": {"source": PAGE, **record}} for line, record in enumerate(records, start=2)]


def small(**changes):
    """A catalog with one of everything. CS101 and BSCS are saved already."""
    return {"files": {
        "colleges": file({"code": "CCS", "name": "College of Computer Studies"}),
        "departments": file({"college": "CCS", "name": "Department of Computer Science"}),
        "programs": file({"code": "BSCS", "name": CS, "college": "CCS", "department": "Department of Computer Science", "curriculum_year": "2018"}, {"code": "", "name": MATH, "college": "CCS"}),
        "courses": file({"code": "CS101", "name": "Computer Programming"}, {"code": "GEC101", "name": "Self", "is_ge": "yes"}, {"code": "CSC200", "name": ""}),
        "program_courses": file(
            {"program_name": CS, "course": "CS101", "type": "major", "curriculum_year": "2018"}, {"program_name": CS, "course": "GEC101", "type": "ge", "curriculum_year": "2018"},
            {"program_name": MATH, "course": "GEC101", "type": "ge", "curriculum_year": ""}),
        "outcomes": file({"program_name": CS, "code": "CS01", "description": "Solve problems"}),
        **changes,
    }}


def preview(admin, data):
    response = admin.post(f"{CATALOG}/preview", json=data)
    assert response.status_code == 200, response.json
    return response.json


def save(admin, data, accepted=(), **changes):
    return admin.post(f"{CATALOG}/import", json={**data, "accepted": list(accepted), "token": preview(admin, data)["token"], **changes})


def statuses(plan):
    return {item["key"]: item["status"] for item in plan["items"]}


def log(action=None):
    return [row for row in rows("SELECT action, target, changes FROM change_log ORDER BY id") if action in (None, row[0])]


def real_catalog():
    """The files in the folder catalog, as the browser reads them."""
    files = {}
    for name in FILES:
        with open(FOLDER / f"{name}.csv", encoding="utf-8-sig", newline="") as opened:
            files[name] = [{"line": line, "values": values} for line, values in enumerate(csv.DictReader(opened), start=2)]
    return files


# ---- The preview

def test_preview_changes_nothing_and_shows_every_difference(admin):
    tables = ("colleges", "departments", "programs", "courses", "program_courses", "outcomes", "change_log")
    saved = [rows(f"SELECT * FROM {table}") for table in tables]
    plan = preview(admin, small())
    assert statuses(plan) == {
        "colleges:CCS": "new", "departments:computer science": "new", "programs:BSCS": "changed", f"programs:{MATH.lower()}": "left_out",
        "courses:CS101": "changed", "courses:GEC101": "new", "courses:CSC200": "new",
        f"program_courses:{CS.lower()}/CS101/2018": "new", f"program_courses:{CS.lower()}/GEC101/2018": "new", f"program_courses:{MATH.lower()}/GEC101/None": "left_out",
        f"outcomes:{CS.lower()}/CS01": "new",
    }
    changes = {item["key"]: item["changes"] for item in plan["items"] if item["changes"]}
    assert changes == {
        "programs:BSCS": {"program_name": [None, CS], "college": [None, "CCS"], "department_name": [None, "Department of Computer Science"]},
        "courses:CS101": {"course_name": ["Programming", "Computer Programming"]},
    }
    assert [(p["name"], p["needs_code"], p["needs_year"]) for p in plan["open_programs"]] == [(MATH, True, True)]
    assert plan["errors"] == [] and [rows(f"SELECT * FROM {table}") for table in tables] == saved


def test_nothing_saved_changes_without_a_choice(admin, teacher):
    before = teacher.get(url(CS101)).json
    answer = save(admin, small())
    assert answer.json == {"added": 6, "changed": 0, "skipped": 3}  # the outcome waits for the name of its program
    assert rows("SELECT code, name, needs_review, source FROM courses ORDER BY id") == [
        ("CS101", "Programming", False, None), ("CS102", "Data Structures", False, None), ("GEC101", "Self", True, PAGE), ("CSC200", None, True, PAGE)]
    assert rows("SELECT code, name, college_id, needs_review FROM programs") == [("BSCS", None, None, False)] and rows("SELECT * FROM outcomes") == []
    assert rows("SELECT course_id, type, curriculum_year, needs_review, source FROM program_courses ORDER BY id") == [(1, "major", 2018, True, PAGE), (3, "ge", 2018, True, PAGE)]
    assert teacher.get(url(CS101)).json == before
    assert log() == [("import_catalog", "MSU-IIT catalog", {"catalog_added": [None, "1 college, 1 department, 2 courses, 2 program links"]})]


def test_chosen_differences_are_used_and_logged(admin, teacher):
    execute_query("UPDATE classes SET custom_name = 'Computer Programming' WHERE id = 1")
    assert save(admin, small(), ["programs:BSCS", "courses:CS101"]).json == {"added": 7, "changed": 2, "skipped": 0}
    assert rows("SELECT name, needs_review, source FROM courses WHERE id = 1") == [("Computer Programming", True, PAGE)]
    assert rows("SELECT p.name, c.code, d.name, p.needs_review FROM programs p JOIN colleges c ON c.id = p.college_id JOIN departments d ON d.id = p.department_id") == [
        (CS, "CCS", "Department of Computer Science", True)]
    assert rows("SELECT program_id, code, description, needs_review, source FROM outcomes") == [(1, "CS01", "Solve problems", True, PAGE)]
    assert one("SELECT custom_name FROM classes WHERE id = 1") == (None,) and teacher.get(url(CS101)).json["course_name"] == "Computer Programming"
    assert ("update_from_catalog", "CS101, Computer Programming", {"course_name": ["Programming", "Computer Programming"]}) in log()
    # The same files again change nothing
    plan = preview(admin, small())
    assert set(statuses(plan).values()) == {"same", "left_out"}
    assert save(admin, small()).status_code == 409


def test_typed_codes_and_years(admin):
    data = {**small(), "programs": {MATH: {"code": " bs math ", "year": "2020"}}}
    plan = preview(admin, data)
    assert statuses(plan)["programs:BS MATH"] == "new" and statuses(plan)[f"program_courses:{MATH.lower()}/GEC101/2020"] == "new"
    assert save(admin, data).status_code == 200
    assert rows("SELECT p.code, curriculum_year FROM program_courses pc JOIN programs p ON p.id = program_id WHERE p.name = %s", (MATH,)) == [("BS MATH", 2020)]
    for typed, message in (({"code": "BSCS"}, "Two programs have the code BSCS."), ({"code": "BSMATHEMATICS"}, "longer than 10"), ({"code": "X", "year": "20"}, "must be a year")):
        assert message in preview(admin, {**small(), "programs": {MATH: typed}})["errors"][0]["message"]


def test_a_typed_code_can_be_a_program_of_students(admin):
    execute_query("INSERT INTO programs (code) VALUES ('BSMATH'), ('BSX')")
    assert preview(admin, small())["unnamed_programs"] == ["BSMATH", "BSX"]
    data = {**small(), "programs": {MATH: {"code": "BSMATH", "year": ""}}}
    plan = preview(admin, data)
    assert statuses(plan)["programs:BSMATH"] == "changed" and plan["unnamed_programs"] == ["BSX"]


def test_outcomes_are_only_added_to_other_outcomes_with_a_choice(admin):
    execute_query(f"UPDATE programs SET name = '{CS}'; INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'Mine', 1)")
    plan = preview(admin, small())
    assert statuses(plan)["add_outcomes:BSCS"] == "changed"
    save(admin, small())
    assert rows("SELECT code FROM outcomes") == [("PO1",)]
    assert save(admin, small(), ["add_outcomes:BSCS"]).json["added"] == 1
    assert rows("SELECT code, description, display_order FROM outcomes ORDER BY id") == [("PO1", "Mine", 1), ("CS01", "Solve problems", 2)]


def test_an_outcome_with_another_text_is_a_choice_and_a_deleted_code_stays_deleted(admin):
    execute_query(f"UPDATE programs SET name = '{CS}'; INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'cs01', 'Mine', 1)")
    key = f"outcomes:{CS.lower()}/CS01"
    save(admin, small())
    assert rows("SELECT description FROM outcomes") == [("Mine",)]
    save(admin, small(), [key])
    assert rows("SELECT code, description FROM outcomes") == [("cs01", "Solve problems")]
    execute_query("DELETE FROM outcomes; INSERT INTO deleted_outcome_codes VALUES (1, 'CS01')")
    [item] = [item for item in preview(admin, small())["items"] if item["key"] == key]
    assert (item["status"], item["reason"]) == ("left_out", "This code belonged to a deleted outcome.")


def test_departments_with_another_way_of_writing_are_the_same(admin):
    execute_query("INSERT INTO departments (name) VALUES ('Computer Science')")
    assert statuses(preview(admin, small()))["departments:computer science"] == "changed"
    save(admin, small())
    assert rows("SELECT name, college_id FROM departments") == [("Computer Science", None)]
    save(admin, small(), ["departments:computer science"])
    assert rows("SELECT name, college_id FROM departments") == [("Department of Computer Science", 1)]


def test_a_saved_course_keeps_what_the_file_does_not_know(admin):
    execute_query("UPDATE courses SET is_ge = true, code = 'cs 101' WHERE id = 1")
    data = small(courses=file({"code": "CS101", "name": "", "is_ge": "no"}, {"code": "GEC101", "name": "Self", "is_ge": "yes"}))
    assert statuses(preview(admin, data))["courses:CS 101"] == "same"


def test_a_course_is_only_linked_as_ge_if_it_is_ge(admin):
    execute_query("INSERT INTO courses (code, name) VALUES ('GEC101', 'Self')")
    save(admin, small())
    assert rows("SELECT type FROM program_courses") == [("major",)]
    save(admin, small(), ["courses:GEC101"])
    assert rows("SELECT type FROM program_courses ORDER BY id") == [("major",), ("ge",)]


@pytest.mark.parametrize("name, records, message", [
    ("courses", [{"code": "A1", "name": "A", "source": ""}], "It needs a source"),
    ("courses", [{"code": "A1", "name": "A", "source": "javascript:alert(1)"}], "It needs a source"),
    ("courses", [{"code": "", "name": "A"}], "code is empty."),
    ("courses", [{"code": "12345678901", "name": "A"}], "code can't be longer than 10"),
    ("courses", [{"code": "A1", "name": "A"}, {"code": "a 1", "name": "B"}], "in this file twice"),
    ("courses", [{"code": "A1", "name": "A", "is_ge": "maybe"}], "is_ge must be"),
    ("courses", [{"code": "A1", "name": "A", "department": "Nothing"}], "The department Nothing is not in the files"),
    ("departments", [{"college": "XYZ", "name": "A"}], "The college XYZ is not in the files"),
    ("program_courses", [{"program_name": "Nothing", "course": "CS101", "type": "major"}], "The program Nothing is not in programs.csv"),
    ("program_courses", [{"program_name": CS, "course": "ZZZ", "type": "major", "curriculum_year": "2018"}], "The course ZZZ is not in the files"),
    ("program_courses", [{"program_name": CS, "course": "CS101", "type": "x", "curriculum_year": "2018"}], "type must be"),
    ("program_courses", [{"program_name": CS, "course": "CS101", "type": "major", "curriculum_year": "20188"}], "must be a year"),
    ("outcomes", [{"program_name": CS, "code": "A", "description": "x" * 501}], "description can't be longer than 500"),
])
def test_problems_in_the_files_stop_the_import(admin, name, records, message):
    data = small(**{name: file(*records)})
    errors = preview(admin, data)["errors"]
    assert any(error["file"] == name and error["line"] in (2, 3) and message in error["message"] for error in errors), errors
    assert save(admin, data).status_code == 400 and one("SELECT count(*) FROM colleges") == (0,)


@pytest.mark.parametrize("data", [
    {}, {"files": []}, {"files": {}}, {"files": {"users": []}}, {"files": {"courses": {}}}, {"files": {"courses": [1]}}, {"files": {"courses": [{"values": []}]}},
    {**small(), "programs": ["BSCS"]}, {**small(), "programs": {CS: "x"}}, {**small(), "programs": {CS: {"code": 1}}}, {**small(), "programs": {"Nothing": {"code": "A"}}},
])
def test_wrong_requests(admin, data):
    assert admin.post(f"{CATALOG}/preview", json=data).status_code == 400


def test_only_what_the_preview_showed_can_be_saved(admin):
    token = preview(admin, small())["token"]
    execute_query("UPDATE courses SET name = 'Changed' WHERE id = 1")
    answer = admin.post(f"{CATALOG}/import", json={**small(), "accepted": [], "token": token})
    assert answer.status_code == 409 and one("SELECT count(*) FROM colleges") == (0,)
    assert save(admin, small(), ["courses:GEC101"]).status_code == 400  # it is new, so there is nothing to choose


def test_a_failure_saves_nothing(admin, monkeypatch):
    from src.admin import catalog
    monkeypatch.setattr(catalog, "count_items", lambda kinds: 1 / 0)
    assert save(admin, small()).status_code == 500
    assert one("SELECT (SELECT count(*) FROM colleges) + (SELECT count(*) FROM program_courses)") == (0,)


# ---- Reviewing

def test_approve_a_program_and_then_its_college(admin):
    execute_query("INSERT INTO courses (code, name, needs_review) VALUES ('OWN', 'Added by a teacher', true)")
    save(admin, small(courses=file(*[row["values"] for row in small()["files"]["courses"]], {"code": "CSC300", "name": "Offered", "department": "Department of Computer Science"})), ["programs:BSCS"])
    review = admin.get(f"{CATALOG}/review").json
    [college], [program] = review["colleges"], review["colleges"][0]["programs"]
    assert (program["code"], program["count"], program["text"]) == ("BSCS", 5, "1 program, 1 course, 2 program links, 1 outcome")
    assert (college["count"], college["text"]) == (8, "1 college, 1 department, 1 program, 2 courses, 2 program links, 1 outcome")
    assert (review["other"]["count"], review["other"]["nameless"]) == (0, ["CSC200"])

    approve = lambda **data: admin.post(f"{CATALOG}/approve", json=data)
    assert approve(kind="programs", id=1, count=4).status_code == 409  # not what the admin saw
    assert approve(kind="programs", id=99, count=1).status_code == 404 and approve(kind="users", id=1, count=1).status_code == 404
    assert approve(kind="programs", id=1, count=5).json == {"count": 5, "nameless": []}
    assert one("SELECT count(*) FROM program_courses WHERE needs_review") == (0,) and one("SELECT needs_review FROM outcomes") == (False,)
    assert approve(kind="colleges", id=1, count=3).status_code == 200
    assert rows("SELECT code FROM courses WHERE needs_review ORDER BY 1") == [("CSC200",), ("OWN",)]  # one has no name, and one is not from the catalog
    assert admin.get(f"{CATALOG}/review").json["colleges"] == []
    assert log("approve_catalog")[0] == ("approve_catalog", "BSCS", {"review": ["needs review", "correct"], "catalog_approved": [None, "1 program, 1 course, 2 program links, 1 outcome"]})


def test_correcting_a_record_finishes_its_review(admin):
    save(admin, small(), ["programs:BSCS"])
    admin.put("/api/admin/programs/1", json={"name": CS, "college_id": 1, "department_id": None})
    admin.put("/api/admin/colleges/1", json={"code": "CCS", "name": "College of Computer Studies"})
    admin.put("/api/admin/departments/1", json={"name": "Computer Science", "college_id": 1})
    admin.put("/api/admin/outcomes/1", json={"code": "CS01", "description": "Better"})
    admin.put("/api/admin/courses/1/programs/1", json={"program_id": 1, "type": "major", "curriculum_year": 2018})
    for table, waiting in (("programs", 0), ("colleges", 0), ("departments", 0), ("outcomes", 0), ("program_courses", 1)):
        assert one(f"SELECT count(*) FROM {table} WHERE needs_review") == (waiting,), table
    assert one("SELECT college_id, department_id FROM programs") == (1, None)


def test_the_college_and_department_of_a_program(admin):
    execute_query("INSERT INTO colleges (code, name) VALUES ('CCS', 'A'), ('CSM', 'B'); INSERT INTO departments (name, college_id) VALUES ('Physics', 2)")
    edit = lambda **data: admin.put("/api/admin/programs/1", json={"name": "New", **data})
    assert edit(college_id=1, department_id=1).status_code == 400 and edit(college_id=9).status_code == 404 and edit(department_id="1").status_code == 404
    assert edit(college_id=2, department_id=1).status_code == 200 and edit().status_code == 200
    assert log()[-1] == ("edit_program", "BSCS", {"program_name": [None, "New"], "college": [None, "CSM"], "department_name": [None, "Physics"]})
    assert "1 program, so it can't be deleted" in admin.delete("/api/admin/departments/1").json["message"]
    assert "1 department and 1 program, so it can't be deleted" in admin.delete("/api/admin/colleges/2").json["message"]


def test_imported_courses_wait_in_their_own_list(admin, teacher):
    save(admin, small())
    listed = lambda show: [course["code"] for course in admin.get("/api/admin/courses", query_string={"show": show}).json["courses"]]
    assert listed("imported") == ["CSC200", "GEC101"] and listed("attention") == ["CS102"]
    assert teacher.post("/api/classes", json=class_form(course_id=3, section_code="A")).status_code == 201
    assert listed("attention") == ["CS102", "GEC101"]
    counts = admin.get("/api/admin/courses").json
    assert (counts["attention_count"], counts["imported_count"]) == (2, 2)


# ---- The files in the folder catalog

def test_the_real_catalog(admin):
    files = real_catalog()
    codes = {row["values"]["name"]: {"code": f"P{number}", "year": "2019"} for number, row in enumerate(files["programs"]) if not row["values"]["code"] or not row["values"]["curriculum_year"]}
    plan = preview(admin, {"files": files})
    assert plan["errors"] == [] and "changed" in statuses(plan).values()
    assert save(admin, {"files": files, "programs": codes}, ["programs:BSCS"]).status_code == 200
    counted = "SELECT (SELECT count(*) FROM colleges), (SELECT count(*) FROM departments), (SELECT count(*) FROM programs), (SELECT count(*) FROM courses WHERE source IS NOT NULL), (SELECT count(*) FROM program_courses), (SELECT count(*) FROM outcomes)"
    assert one(counted) == tuple(len(files[name]) for name in FILES)
    # Colleges share courses, so the numbers change each time. One only has courses without a name left
    while waiting := [college for college in admin.get(f"{CATALOG}/review").json["colleges"] if college["count"]]:
        assert admin.post(f"{CATALOG}/approve", json={"kind": "colleges", "id": waiting[0]["id"], "count": waiting[0]["count"]}).status_code == 200
    review = admin.get(f"{CATALOG}/review").json
    assert not any(college["count"] for college in review["colleges"]) and review["other"]["count"] > 0


def test_every_row_of_the_catalog_has_an_official_source_and_nobody_in_it():
    official = ("msuiit.edu.ph", "drive.google.com/file/d/", "sites.google.com/msuiit.edu.ph/", "sites.google.com/g.msuiit.edu.ph/")
    for name, rows_ in real_catalog().items():
        for row in rows_:
            source = row["values"]["source"]
            assert source.startswith("https://") and any(place in source for place in official), (name, row)
    assert "@" not in "".join(path.read_text(encoding="utf-8-sig") for path in FOLDER.glob("*.csv"))
