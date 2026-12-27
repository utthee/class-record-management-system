"""Courses, the programs they are in, general education (GE), default learning outcomes, colleges and departments."""
import pytest

from src.database import execute_query
from src.outcomes.program_outcome_rules import visible_groups
from tests.conftest import ANA, BEN, BSCS, CS101, CS102, assessment, class_form, enroll, one, rows, url
from tests.test_program_outcomes import class_results, fill_class

COURSES = "/api/admin/courses"
GE = "/api/admin/general_education"
FORM = {"code": "CS101", "name": "Programming", "is_ge": False, "department_id": None}
BSIT = 2


def log():
    return rows("SELECT action, target, changes FROM change_log ORDER BY id")


def answer(response):
    return response.status_code, (response.json or {}).get("message")


def course(admin, course_id=1):
    return admin.get(f"{COURSES}/{course_id}").json


@pytest.fixture
def outcomes(clean_database):
    """BSCS has PO1 (1) and PO2 (2), BSIT has PO1 (3), and GE has GEO1 (4) and one that is not active (5)."""
    execute_query("""
        UPDATE programs SET name = 'Computer Science';
        INSERT INTO programs (code, name) VALUES ('BSIT', 'Information Technology');
        INSERT INTO outcomes (program_id, code, description, display_order, is_active) VALUES
            (1, 'PO1', 'Solve', 1, true), (1, 'PO2', 'Build', 2, true), (2, 'PO1', 'Support', 1, true), (NULL, 'GEO1', 'Think', 1, true), (NULL, 'GEO2', 'Old', 2, false);
    """)


def link_course(program_id, course_id=1, kind="major"):
    execute_query("INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (%s, %s, %s, 2023)", (program_id, course_id, kind))


def make_ge(course_id=1):
    execute_query("UPDATE courses SET is_ge = true WHERE id = %s", (course_id,))


def shown(client, class_id=CS101):
    return {program["code"]: [outcome["code"] for outcome in program["outcomes"]] for program in class_results(client, class_id)["programs"]}


# ---- Choosing or adding a course for a class

def test_choose_an_existing_course(teacher, other_teacher):
    assert [(c["id"], c["code"], c["name"]) for c in teacher.get("/api/courses").json["courses"]] == [(1, "CS101", "Programming"), (2, "CS102", "Data Structures")]
    for client in (teacher, other_teacher):  # a teacher from anywhere can teach it
        section = f"X{client is teacher}"
        class_id = client.post("/api/classes", json=class_form(section_code=section)).json["id"]
        assert client.get(url(class_id)).json["course_name"] == "Programming"
    assert one("SELECT count(*) FROM courses") == (2,) and one("SELECT count(custom_name) FROM classes") == (0,) and log() == []


def test_add_a_new_course_with_the_class(teacher, admin):
    form = {**class_form(), "new_course": {"code": " MAT051 ", "name": " Calculus "}}
    class_id = teacher.post("/api/classes", json=form).json["id"]
    assert teacher.get(url(class_id)).json["course_code"] == "MAT051"
    assert rows("SELECT code, name, needs_review, created_by, is_ge FROM courses WHERE id = 3") == [("MAT051", "Calculus", True, 1, False)]
    assert log() == [("create_course", "MAT051", {"course_name": [None, "Calculus"], "review": [None, "needs review"]})]
    assert course(admin, 3)["attention"] == ["review", "setup"]
    # The same code again, also with other capitals, is the same course
    again = teacher.post("/api/classes", json={**form, "section_code": "Z", "new_course": {"code": "mat051", "name": "Other"}})
    assert (again.status_code, again.json["code"]) == (409, "course_exists")
    for wrong in ({"code": "", "name": "X"}, {"code": "X" * 11, "name": "X"}, {"code": "X", "name": " "}, "MAT", []):
        assert teacher.post("/api/classes", json={**form, "section_code": "Z", "new_course": wrong}).status_code == 400
    for wrong in (99, "1", None, True):
        assert teacher.post("/api/classes", json=class_form(course_id=wrong)).status_code in (400, 404)
    assert one("SELECT count(*) FROM courses") == (3,) and one("SELECT count(*) FROM classes") == (3,)


def test_a_class_that_fails_leaves_no_course_behind(teacher):
    form = {**class_form(academic_year="2050-2051"), "new_course": {"code": "NEW", "name": "New"}}
    assert teacher.post("/api/classes", json=form).json["code"] == "term_closed"
    assert one("SELECT count(*) FROM courses") == (2,) and log() == []


def test_a_class_can_keep_its_own_name(teacher, admin):
    form = class_form(section_code="CS3", learning_outcomes=["Write programs"])
    teacher.put(url(CS101), json={**form, "course_name": "Programming for Biology"})
    assert teacher.get(url(CS101)).json["course_name"] == "Programming for Biology"
    assert course(admin)["attention"] == ["setup", "names"]
    assert [(c["id"], c["course_name"], c["teacher"]) for c in course(admin)["other_names"]] == [(CS101, "Programming for Biology", "Tess Teacher")]
    # The name of the course again
    teacher.put(url(CS101), json={**form, "course_name": "Programming"})
    assert one("SELECT custom_name FROM classes WHERE id = 1") == (None,)


# ---- Reviewing and correcting courses

def test_correct_a_course(admin, teacher):
    execute_query("INSERT INTO departments (name) VALUES ('Computer Science'); UPDATE courses SET needs_review = true WHERE id = 1")
    changed = {"code": "CSC101", "name": "Computer Programming 1", "is_ge": True, "department_id": 1}
    assert admin.put(f"{COURSES}/1", json=changed).status_code == 200
    assert admin.put(f"{COURSES}/1", json=changed).status_code == 200  # nothing changed
    saved = course(admin)
    assert {field: saved[field] for field in changed} == changed and saved["department"] == "Computer Science" and saved["attention"] == []
    assert log() == [("edit_course", "CS101", {
        "course_code": ["CS101", "CSC101"], "course_name": ["Programming", "Computer Programming 1"], "department_name": [None, "Computer Science"],
        "is_ge": [False, True], "review": ["needs review", "correct"],
    })]
    # Its classes follow
    shown = teacher.get(url(CS101)).json
    assert (shown["course_code"], shown["course_name"]) == ("CSC101", "Computer Programming 1")


@pytest.mark.parametrize("change,status", [
    ({"code": "cs102"}, 409), ({"code": " "}, 400), ({"name": ""}, 400), ({"is_ge": None}, 400), ({"is_ge": "yes"}, 400),
    ({"department_id": 9}, 404), ({"department_id": "1"}, 404),
])
def test_wrong_corrections_change_nothing(admin, change, status):
    before = rows("SELECT * FROM courses ORDER BY id")
    assert admin.put(f"{COURSES}/1", json={**FORM, **change}).status_code == status
    assert rows("SELECT * FROM courses ORDER BY id") == before and log() == []


def test_a_course_with_different_names_waits_for_an_admin(admin, teacher):
    """As after the migration: the course has no name, and every class has its own."""
    execute_query("UPDATE courses SET name = NULL, needs_review = true WHERE id = 1; UPDATE classes SET custom_name = 'Programming' WHERE id = 1")
    execute_query("INSERT INTO classes (course_id, term_id, section_code, teacher_id, custom_name) VALUES (1, 1, 'CS4', 2, 'Intro')")
    assert course(admin)["attention"] == ["review", "setup", "names"]
    assert [c["course_name"] for c in course(admin)["other_names"]] == ["Programming", "Intro"]
    assert answer(admin.put(f"{COURSES}/1/class_names", json={"class_ids": [3]}))[0] == 409  # no name to use yet
    # A new class of it needs a name
    assert answer(teacher.post("/api/classes", json=class_form()))[1].startswith("Enter the name of this course.")
    assert teacher.post("/api/classes", json=class_form(section_code="CS6", course_name="Programming 1")).status_code == 201

    admin.put(f"{COURSES}/1", json=FORM)
    assert teacher.get(url(CS101)).json["course_name"] == "Programming" and one("SELECT custom_name FROM classes WHERE id = 1") == (None,)
    assert [c["course_name"] for c in course(admin)["other_names"]] == ["Intro", "Programming 1"]  # these keep their name
    assert admin.put(f"{COURSES}/1/class_names", json={"class_ids": [3]}).status_code == 200
    assert [c["course_name"] for c in course(admin)["other_names"]] == ["Programming 1"]
    assert log()[-1] == ("use_course_name", "CS101 CS4, 1st Semester 2026-2027", {"course_name": ["Intro", "Programming"]})
    for wrong in ([], None, ["1"], 1):
        assert admin.put(f"{COURSES}/1/class_names", json={"class_ids": wrong}).status_code == 400


def test_codes_that_look_swapped_are_listed(admin):
    execute_query("""INSERT INTO courses (code, name) VALUES ('CS3', 'App Development'), ('CCC181', 'App Development');
                     INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (3, 1, 'CCC181', 2)""")
    assert "swapped" in course(admin, 3)["attention"] and "swapped" in course(admin, 4)["attention"]
    assert [(c["course_code"], c["section_code"], c["teacher"]) for c in course(admin, 4)["swapped_classes"]] == [("CS3", "CCC181", "Otto Other")]
    assert (("CS3", "CCC181")) in [(c["course_code"], c["section_code"]) for c in course(admin, 3)["swapped_classes"]]
    assert "swapped" not in course(admin, 1)["attention"]


def test_find_courses(admin):
    def codes(**query):
        found = admin.get(COURSES, query_string=query).json
        return [c["code"] for c in found["courses"]]

    link_course(BSCS, 1)
    assert codes() == ["CS101", "CS102"] and codes(search="data") == ["CS102"] and codes(search="%") == []
    assert codes(show="attention") == ["CS102"] and admin.get(COURSES).json["attention_count"] == 1
    execute_query("INSERT INTO courses (code, name) SELECT 'Z' || n, 'Many' FROM generate_series(1, 120) n")
    found = admin.get(COURSES).json
    assert (len(found["courses"]), found["has_more"], found["attention_count"]) == (100, True, 121)


def test_delete_a_course(admin):
    assert admin.post(COURSES, json={**FORM, "code": "NEW"}).json == {"id": 3}
    link_course(BSCS, 3)
    assert answer(admin.delete(f"{COURSES}/1")) == (409, "CS101 has 1 class, so it can't be deleted.")
    execute_query("UPDATE classes SET deleted_at = now() WHERE id = 1")
    assert answer(admin.delete(f"{COURSES}/1")) == (409, "CS101 has 1 class, including 1 deleted, so it can't be deleted.")
    assert admin.delete(f"{COURSES}/3").status_code == 200 and admin.delete(f"{COURSES}/3").status_code == 404
    assert [entry[:2] for entry in log()] == [("add_course", "NEW"), ("delete_course", "NEW")]


# ---- Courses and programs

def test_a_course_can_be_in_many_programs_and_curricula(admin, outcomes):
    links = f"{COURSES}/1/programs"
    assert admin.post(links, json={"program_id": BSCS, "type": "major", "curriculum_year": 2023}).json == {"id": 1}
    assert admin.post(links, json={"program_id": BSCS, "type": "elective", "curriculum_year": 2018}).status_code == 201
    assert admin.post(links, json={"program_id": BSIT, "type": "service", "curriculum_year": 2023}).status_code == 201
    assert answer(admin.post(links, json={"program_id": BSCS, "type": "service", "curriculum_year": 2023})) == (409, "This program already has this course in the curriculum of 2023.")
    assert admin.put(f"{links}/2", json={"type": "elective", "curriculum_year": 2023}).status_code == 409
    assert admin.put(f"{links}/2", json={"type": "service", "curriculum_year": 2019}).status_code == 200
    assert admin.put(f"{COURSES}/2/programs/2", json={"type": "service", "curriculum_year": 2019}).status_code == 404  # a link of another course
    assert admin.delete(f"{links}/3").status_code == 200 and admin.delete(f"{links}/3").status_code == 404
    assert [(p["code"], p["type"], p["curriculum_year"]) for p in course(admin)["programs"]] == [("BSCS", "major", 2023), ("BSCS", "service", 2019)]
    assert log() == [
        ("link_course", "CS101", {"program": [None, "BSCS"], "course_type": [None, "Major"], "curriculum_year": [None, 2023]}),
        ("link_course", "CS101", {"program": [None, "BSCS"], "course_type": [None, "Elective"], "curriculum_year": [None, 2018]}),
        ("link_course", "CS101", {"program": [None, "BSIT"], "course_type": [None, "Service"], "curriculum_year": [None, 2023]}),
        ("edit_course_link", "CS101 in BSCS", {"course_type": ["Elective", "Service"], "curriculum_year": [2018, 2019]}),
        ("unlink_course", "CS101", {"program": ["BSIT", None], "course_type": ["Service", None], "curriculum_year": [2023, None]}),
    ]


@pytest.mark.parametrize("change", [{"program_id": 9}, {"program_id": None}, {"type": "x"}, {"type": "ge"}, {"curriculum_year": 1800}, {"curriculum_year": "2023"}, {"curriculum_year": None}])
def test_wrong_links_are_refused(admin, outcomes, change):
    assert admin.post(f"{COURSES}/1/programs", json={"program_id": 1, "type": "major", "curriculum_year": 2023, **change}).status_code in (400, 409)
    assert rows("SELECT * FROM program_courses") == [] and log() == []


def test_a_ge_link_needs_a_ge_course(admin, outcomes):
    make_ge()
    assert admin.post(f"{COURSES}/1/programs", json={"program_id": 1, "type": "ge", "curriculum_year": 2023}).status_code == 201
    assert admin.put(f"{COURSES}/1", json=FORM).status_code == 409  # not GE anymore, while the link says so


def test_programs_are_suggested_and_never_linked_automatically(admin, teacher, outcomes):
    execute_query("UPDATE students SET program_id = 2 WHERE id = 2")
    enroll(CS101, BEN)
    execute_query("INSERT INTO learning_outcome_links VALUES (1, 3)")  # an old link to BSIT PO1
    data = course(admin)
    assert "setup" in data["attention"] and data["programs"] == []
    assert [(p["code"], p["student_count"], p["link_count"]) for p in data["suggested_programs"]] == [("BSIT", 1, 1), ("BSCS", 1, 0)]
    admin.post(f"{COURSES}/1/programs", json={"program_id": BSIT, "type": "service", "curriculum_year": 2023})
    data = course(admin)
    assert "setup" not in data["attention"] and [p["code"] for p in data["suggested_programs"]] == ["BSCS"]


# ---- Which outcomes a class shows

def test_a_class_only_shows_outcomes_of_its_course(teacher, outcomes):
    assert shown(teacher) == {} and class_results(teacher)["needs_setup"] is True
    link_course(BSIT)
    assert shown(teacher) == {"BSIT": ["PO1"]} and class_results(teacher)["needs_setup"] is False
    link_course(BSCS)
    assert shown(teacher) == {"BSCS": ["PO1", "PO2"], "BSIT": ["PO1"]}
    assert shown(teacher, CS102) == {}


def test_a_ge_course_shows_ge_outcomes_and_the_programs_it_was_linked_to(teacher, outcomes):
    make_ge()
    assert shown(teacher) == {"GE": ["GEO1"]}  # without any link to a program
    assert class_results(teacher)["needs_setup"] is False
    link_course(BSIT, kind="ge")
    assert shown(teacher) == {"GE": ["GEO1"], "BSIT": ["PO1"]}


def test_only_outcomes_that_are_shown_can_be_linked(teacher, outcomes):
    def link(outcome_id, is_linked=True):
        return teacher.put(url(CS101, f"learning_outcomes/1/links/{outcome_id}"), json={"is_linked": is_linked}).status_code

    link_course(BSCS)
    assert [link(i) for i in (1, 3, 4, 5)] == [200, 409, 409, 409]
    make_ge()
    assert link(4) == 200


def test_links_from_before_are_never_hidden(teacher, admin, outcomes):
    """Outcomes that a class was linked to stay visible and keep counting, also without a link of the course."""
    execute_query("INSERT INTO learning_outcome_links VALUES (1, 1)")
    assert shown(teacher) == {"BSCS": ["PO1", "PO2"]} and class_results(teacher)["needs_setup"] is True
    assert class_results(teacher)["programs"][0]["outcomes"][0]["linked"] == [1]


# ---- Results of general education

def test_every_student_counts_for_ge_and_only_their_own_program_for_pos(teacher, admin, outcomes):
    make_ge()
    link_course(BSCS)
    execute_query("DELETE FROM enrollments; INSERT INTO learning_outcome_links VALUES (1, 4), (1, 1)")
    fill_class(5, BSCS, [100] * 5)
    fill_class(5, BSIT, [50] * 5, first=200)
    fill_class(5, None, [0] * 5, first=300)
    data = {program["code"]: program for program in class_results(teacher)["programs"]}
    assert list(data) == ["GE", "BSCS"] and data["GE"]["student_count"] == 15
    assert data["GE"]["outcomes"][0]["result"] == {"students": 15, "reached": 5, "attainment": "33.33", "average": "50.00"}
    assert data["BSCS"]["outcomes"][0]["result"]["students"] == 5
    assert class_results(teacher)["not_counted"] == [] and class_results(teacher)["without_program"] == 0  # everyone counts for GE

    results = f"{GE}/results"
    assert admin.get(results).json["outcomes"][0]["result"] == data["GE"]["outcomes"][0]["result"]
    for program_id, average in ((BSCS, "100.00"), (BSIT, "50.00")):
        filtered = admin.get(results, query_string={"program_id": program_id, "academic_year": "2026-2027", "semester": "1"}).json
        assert filtered["outcomes"][0]["result"] == {"students": 5, "reached": 5 if program_id == BSCS else 0, "attainment": "100.00" if program_id == BSCS else "0.00", "average": average}
    assert admin.get(results, query_string={"program_id": 99}).status_code == 404
    assert admin.get(f"/api/admin/programs/{BSCS}/results").json["outcomes"][0]["result"]["students"] == 5


@pytest.mark.parametrize("sizes,visible", [
    ({1: 10, 2: 10}, {1, 2}), ({1: 10, 2: 3}, set()), ({1: 10, 2: 3, 3: 2}, {1}), ({1: 10, 2: 6, 3: 2}, {1}), ({1: 4}, set()), ({1: 5, 2: 0}, {1}), ({}, set()),
])
def test_small_groups_cannot_be_found_by_subtracting(sizes, visible):
    assert visible_groups(sizes) == visible
    hidden = sum(size for program, size in sizes.items() if program not in visible)
    assert hidden == 0 or hidden >= 5 or not visible


def test_ge_results_hide_a_small_program(admin, outcomes):
    make_ge()
    execute_query("DELETE FROM enrollments; INSERT INTO learning_outcome_links VALUES (1, 4)")
    fill_class(8, BSCS)
    fill_class(2, BSIT, first=200)
    assert admin.get(f"{GE}/results").json["outcomes"][0]["result"]["students"] == 10
    for program_id in (BSCS, BSIT):  # with one of them, the other could be computed
        data = admin.get(f"{GE}/results", query_string={"program_id": program_id}).json
        assert (data["outcomes"][0]["result"], data["outcomes"][0]["is_partial"], data["classes"][0]["results"]["4"]) == (None, True, "hidden")


def test_manage_ge_outcomes(admin, outcomes):
    data = admin.get(GE).json
    assert (data["next_code"], [o["code"] for o in data["outcomes"]], data["courses"]) == ("GEO3", ["GEO1", "GEO2"], [])
    assert admin.post("/api/admin/outcomes", json={"program_id": None, "description": "Write"}).json == {"code": "GEO3"}
    assert admin.put("/api/admin/outcomes/order", json={"program_id": None, "ids": [6, 4, 5]}).status_code == 200
    assert admin.put("/api/admin/outcomes/order", json={"program_id": None, "ids": [1, 2]}).status_code == 409  # those are POs
    assert admin.put("/api/admin/outcomes/4", json={"code": "GEO3", "description": "x"}).status_code == 409
    assert admin.delete("/api/admin/outcomes/6").status_code == 200
    assert admin.get(GE).json["next_code"] == "GEO4"  # GEO3 is not used again
    assert admin.put("/api/admin/outcomes/4/status", json={"is_active": False}).status_code == 200  # GE may have none
    assert [entry[:2] for entry in log()] == [("add_outcome", "GE GEO3"), ("order_outcomes", "GE"), ("delete_outcome", "GE GEO3"), ("set_outcome_active", "GE GEO1")]
    assert admin.post("/api/admin/outcomes", json={"program_id": "1", "description": "x"}).status_code == 404


# ---- Default learning outcomes

def test_defaults_are_copied_into_new_classes(admin, teacher, outcomes):
    link_course(BSCS)
    defaults = [{"description": "Write programs", "outcome_ids": [1, 2]}, {"description": "Test programs", "outcome_ids": []}]
    assert admin.put(f"{COURSES}/1/learning_outcomes", json={"learning_outcomes": defaults, "saved_outcomes": []}).status_code == 200
    assert log() == [("change_default_outcomes", "CS101", {"learning_outcomes": [None, "LO1 Write programs (BSCS PO1, BSCS PO2); LO2 Test programs"]})]
    assert teacher.get("/api/courses").json["courses"][0]["learning_outcomes"] == ["Write programs", "Test programs"]
    assert rows("SELECT * FROM learning_outcome_links") == []  # existing classes stay the same

    execute_query("UPDATE outcomes SET is_active = false WHERE id = 2")
    # The teacher changed the order and one text
    class_id = teacher.post("/api/classes", json=class_form(learning_outcomes=["Something else", "Write programs"])).json["id"]
    assert rows("SELECT number, outcome_id FROM learning_outcome_links JOIN learning_outcomes lo ON lo.id = learning_outcome_id WHERE class_id = %s", (class_id,)) == [(2, 1)]

    changed = [{"description": "New", "outcome_ids": []}]
    assert admin.put(f"{COURSES}/1/learning_outcomes", json={"learning_outcomes": changed, "saved_outcomes": []}).status_code == 409  # an old page
    assert admin.put(f"{COURSES}/1/learning_outcomes", json={"learning_outcomes": changed, "saved_outcomes": defaults}).status_code == 200
    assert rows("SELECT description FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,)) == [("Something else",), ("Write programs",)]


@pytest.mark.parametrize("wrong", [None, [1], [{"description": " ", "outcome_ids": []}], [{"description": "A"}], [{"description": "A", "outcome_ids": ["1"]}],
                                   [{"description": "A", "outcome_ids": []}] * 2, [{"description": "A", "outcome_ids": [3]}]])
def test_wrong_defaults_are_refused(admin, outcomes, wrong):
    link_course(BSCS)
    assert admin.put(f"{COURSES}/1/learning_outcomes", json={"learning_outcomes": wrong, "saved_outcomes": []}).status_code in (400, 409)
    assert rows("SELECT * FROM course_learning_outcomes") == [] and log() == []


def test_an_outcome_of_a_default_can_not_be_deleted(admin, outcomes):
    link_course(BSCS)
    admin.put(f"{COURSES}/1/learning_outcomes", json={"learning_outcomes": [{"description": "A", "outcome_ids": [1]}], "saved_outcomes": []})
    assert admin.delete("/api/admin/outcomes/1").status_code == 409


# ---- Colleges and departments

def test_colleges_and_departments(admin):
    colleges, departments = "/api/admin/colleges", "/api/admin/departments"
    assert admin.post(colleges, json={"code": " ccs ", "name": "Computer Studies"}).json == {"id": 1}
    assert admin.post(colleges, json={"code": "CCS", "name": "Again"}).status_code == 409
    assert admin.post(departments, json={"name": "Computer Science", "college_id": None}).status_code == 400
    assert admin.post(departments, json={"name": "Computer Science", "college_id": 1}).json == {"id": 1}
    assert admin.post(departments, json={"name": "computer SCIENCE", "college_id": 1}).status_code == 409
    execute_query("INSERT INTO departments (name) VALUES ('Biology')")  # as after the migration, without a college
    biology, = one("SELECT id FROM departments WHERE name = 'Biology'")
    assert admin.put(f"{departments}/{biology}", json={"name": "Biology", "college_id": 1}).status_code == 200
    execute_query("UPDATE courses SET department_id = 1; UPDATE users SET department_id = 1 WHERE id = 1")
    assert answer(admin.delete(f"{departments}/1")) == (409, "Computer Science has 2 courses and 1 teacher, so it can't be deleted.")
    assert answer(admin.delete(f"{colleges}/1")) == (409, "CCS has 2 departments, so it can't be deleted.")
    assert admin.delete(f"{departments}/{biology}").status_code == 200
    assert admin.put(f"{colleges}/1", json={"code": "CCS", "name": "College of Computer Studies"}).status_code == 200
    data = admin.get(departments).json
    assert data["colleges"] == [{"id": 1, "code": "CCS", "name": "College of Computer Studies", "department_count": 1, "program_count": 0, "needs_review": False, "source": None}]
    assert data["departments"] == [{"id": 1, "name": "Computer Science", "college_id": 1, "college": "CCS", "course_count": 2, "teacher_count": 1, "program_count": 0, "needs_review": False, "source": None}]
    assert log() == [
        ("add_college", "CCS", {"college_name": [None, "Computer Studies"]}),
        ("add_department", "Computer Science", {"college": [None, "CCS"]}),
        ("edit_department", "Biology", {"college": [None, "CCS"]}),
        ("delete_department", "Biology", {"department_name": ["Biology", None]}),
        ("edit_college", "CCS", {"college_name": ["Computer Studies", "College of Computer Studies"]}),
    ]


def test_a_change_is_not_saved_without_its_log_entry(admin, outcomes, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.admin.courses.add_to_log", broken)
    monkeypatch.setattr("src.admin.departments.add_to_log", broken)
    assert admin.put(f"{COURSES}/1", json={**FORM, "name": "Other"}).status_code == 500
    assert admin.post(f"{COURSES}/1/programs", json={"program_id": 1, "type": "major", "curriculum_year": 2023}).status_code == 500
    assert admin.post("/api/admin/colleges", json={"code": "X", "name": "X"}).status_code == 500
    assert one("SELECT name FROM courses WHERE id = 1") == ("Programming",)
    assert one("SELECT (SELECT count(*) FROM program_courses), (SELECT count(*) FROM colleges)") == (0, 0)


# ---- The database itself

def test_scores_are_never_removed_by_accident(teacher):
    import psycopg2
    teacher.post(url(CS101, "assessments"), json=assessment())
    for query in ("DELETE FROM enrollments", "DELETE FROM assessments", "DELETE FROM classes WHERE id = 1", f"DELETE FROM students WHERE id = {ANA}",
                  "DELETE FROM courses", "DELETE FROM terms", "DELETE FROM users WHERE id = 1", "DELETE FROM programs"):
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            execute_query(query)
    assert one("SELECT count(*) FROM scores") == (1,)


def test_every_link_has_an_index_and_a_delete_rule(clean_database):
    """Without an index, deleting one record reads the whole other table. RESTRICT and CASCADE are chosen, never left open."""
    assert rows("""
        SELECT conrelid::regclass::text, conname FROM pg_constraint c
        WHERE contype = 'f' AND connamespace = 'public'::regnamespace AND (confdeltype NOT IN ('r', 'c') OR NOT EXISTS (
            SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND (i.indkey::int2[])[0] = ANY (c.conkey)
        )) ORDER BY 1, 2
    """) == [("courses", "courses_created_by_fkey"), ("students", "students_created_by_fkey")]


def test_updated_at_changes_with_the_record():
    execute_query("UPDATE courses SET name = 'New' WHERE id = 1")
    assert rows("SELECT id, updated_at > created_at FROM courses ORDER BY id") == [(1, True), (2, False)]
