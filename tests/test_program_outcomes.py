"""Programs, their outcomes (POs), the links to learning outcomes (LOs) and the results."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from src.database import FetchMode, execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, CS101, CS102, OTHER_TEACHER, TEACHER, assessment, one

PROGRAMS = "/api/admin/programs"
OUTCOMES = "/api/admin/program_outcomes"
LINK = "/api/section/program_outcomes/link"
IN_CS101 = "section_code = 'CS3' AND subject_code = 'CS101'"


@pytest.fixture
def bscs(clean_database):
    """BSCS has PO1 and PO2, and PO3 that is not active. CS101 has a second LO."""
    execute_query("""
        INSERT INTO program VALUES ('BSCS', 'Computer Science');
        INSERT INTO program_outcome (program_code, code, description, display_order, is_active) VALUES
            ('BSCS', 'PO1', 'Solve problems', 1, true), ('BSCS', 'PO2', 'Build software', 2, true),
            ('BSCS', 'PO3', 'Old', 3, false);
        INSERT INTO learning_outcome VALUES (2, 'CS3', '2026-2027', 1, 'Read programs', 'CS101');
    """)


def rows(query):
    return execute_query(query, fetch=FetchMode.ALL)


def log():
    return rows("SELECT action, target, changes FROM change_log ORDER BY id")


def answer(response):
    return response.status_code, (response.json or {}).get("message")


def program(code="BSIT", name="Information Technology", outcomes=({"description": "One"},)):
    return {"code": code, "name": name, "outcomes": list(outcomes)}


def link(client, code=1, description="Write programs", po=1, is_linked=True, section=CS101):
    return client.put(LINK, json={**section, "code": code, "description": description, "program_outcome_id": po, "is_linked": is_linked})


def links():
    return rows(f"SELECT learning_outcome_code, program_outcome_id FROM learning_outcome_link WHERE {IN_CS101} ORDER BY 1, 2")


def at_the_same_time(app, user_id, *requests):
    """Send every request from its own login at the same moment."""
    start = Barrier(len(requests))

    def run(request):
        client = app.test_client()
        client.set_cookie("auth_token", start_session(user_id))
        start.wait()
        return request(client).status_code

    with ThreadPoolExecutor(len(requests)) as pool:
        return sorted(pool.map(run, requests))


# ---- Programs are saved together with their outcomes

def test_add_a_program_with_its_outcomes(admin):
    two = ({"description": " One "}, {"code": "IGNORED", "description": "Two"})
    assert admin.post(PROGRAMS, json=program(" bsit ", outcomes=two)).status_code == 201
    assert rows("SELECT * FROM program") == [("BSIT", "Information Technology")]
    assert rows("SELECT code, description, display_order, is_active FROM program_outcome ORDER BY id") == [
        ("PO1", "One", 1, True), ("PO2", "Two", 2, True),
    ]
    assert log() == [("add_program", "BSIT", {"program_name": [None, "Information Technology"], "outcomes": [None, "PO1, PO2"]})]


@pytest.mark.parametrize("outcomes,message", [
    ([], "A program needs at least one outcome."),
    (None, "A program needs at least one outcome."),
    (["PO1"], "The outcomes are not in the right format."),
    ([{"description": "One"}, {"description": " "}], "Outcome description cannot be empty."),
    ([{"description": "x" * 501}], "Outcome description can't be longer than 500 characters."),
])
def test_a_program_without_good_outcomes_is_not_saved(admin, outcomes, message):
    assert answer(admin.post(PROGRAMS, json={**program(), "outcomes": outcomes})) == (400, message)
    assert rows("SELECT * FROM program") == log() == []


def test_program_and_outcomes_are_saved_together_or_not_at_all(admin, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.admin.programs.add_to_log", broken)
    assert admin.post(PROGRAMS, json=program()).status_code == 500
    assert rows("SELECT * FROM program") == rows("SELECT * FROM program_outcome") == []


def test_a_program_can_only_be_added_once(admin, bscs):
    assert answer(admin.post(PROGRAMS, json=program("bscs"))) == (409, "This program already exists.")
    assert one("SELECT count(*) FROM program_outcome") == (3,)


def test_programs_of_students_without_outcomes_need_setup(admin):
    execute_query("UPDATE students SET program_code = ' bsit' WHERE student_id = '2099-0002'")
    listed = admin.get(PROGRAMS).json["programs"]
    assert listed == [
        {"code": "BSCS", "name": None, "student_count": 1, "outcomes": [], "needs_setup": True, "next_code": "PO1"},
        {"code": "BSIT", "name": None, "student_count": 1, "outcomes": [], "needs_setup": True, "next_code": "PO1"},
    ]
    assert rows("SELECT * FROM program") == []  # looking at them does not add them
    assert admin.post(PROGRAMS, json=program()).status_code == 201
    assert [item["needs_setup"] for item in admin.get(PROGRAMS).json["programs"]] == [True, False]


def test_rename_and_delete_a_program(admin, bscs):
    assert admin.put(PROGRAMS, json={"code": "BSCS", "name": "New name"}).status_code == 200
    assert admin.put(PROGRAMS, json={"code": "BSCS", "name": "New name"}).status_code == 200  # nothing changed
    assert answer(admin.delete(PROGRAMS, json={"code": "BSCS"})) == (409, "Students use this program, so it can't be deleted.")
    execute_query("UPDATE students SET program_code = NULL")
    assert admin.delete(PROGRAMS, json={"code": "BSCS"}).status_code == 200
    assert rows("SELECT * FROM program_outcome") == []
    assert log() == [
        ("rename_program", "BSCS", {"program_name": ["Computer Science", "New name"]}),
        ("delete_program", "BSCS", {"program_name": ["New name", None], "outcomes": ["PO1, PO2, PO3", None]}),
    ]
    assert admin.delete(PROGRAMS, json={"code": "BSCS"}).status_code == 404


def test_a_program_with_linked_outcomes_cannot_be_deleted(admin, teacher, bscs):
    link(teacher)
    execute_query("UPDATE students SET program_code = NULL")
    assert answer(admin.delete(PROGRAMS, json={"code": "BSCS"}))[0] == 409
    assert links() == [(1, 1)]


# ---- Outcomes of a program

def test_change_outcomes(admin, bscs):
    assert admin.post(OUTCOMES, json={"program_code": "BSCS", "description": "New"}).json["code"] == "PO4"
    assert admin.put(f"{OUTCOMES}/4", json={"code": "PO5", "description": "Better"}).status_code == 200
    assert admin.put(f"{OUTCOMES}/order", json={"program_code": "BSCS", "ids": [4, 1, 2, 3]}).status_code == 200
    assert admin.put(f"{OUTCOMES}/3/status", json={"is_active": True}).status_code == 200
    assert admin.delete(f"{OUTCOMES}/2").status_code == 200
    assert [(o["code"], o["description"], o["is_active"]) for o in admin.get(PROGRAMS).json["programs"][0]["outcomes"]] == [
        ("PO5", "Better", True), ("PO1", "Solve problems", True), ("PO3", "Old", True),
    ]
    assert log() == [
        ("add_outcome", "BSCS PO4", {"description": [None, "New"]}),
        ("edit_outcome", "BSCS PO4", {"outcome_code": ["PO4", "PO5"], "description": ["New", "Better"]}),
        ("order_outcomes", "BSCS", {"order": ["PO1, PO2, PO3, PO5", "PO5, PO1, PO2, PO3"]}),
        ("set_outcome_active", "BSCS PO3", {"is_active": [False, True]}),
        ("delete_outcome", "BSCS PO2", {"description": ["Build software", None]}),
    ]


def test_outcome_codes_are_used_once_per_program(admin, bscs):
    assert answer(admin.put(f"{OUTCOMES}/2", json={"code": "po1", "description": "Again"})) == (409, "This program already has an outcome with this code.")
    assert admin.put(f"{OUTCOMES}/2", json={"code": " ", "description": "Again"}).status_code == 400
    assert admin.post(OUTCOMES, json={"program_code": "BSX", "description": "Again"}).status_code == 404
    assert log() == []


def codes(admin):
    return [outcome["code"] for outcome in admin.get(PROGRAMS).json["programs"][0]["outcomes"]]


def test_saved_codes_stay_after_deleting_and_reordering(admin, bscs):
    admin.put(f"{OUTCOMES}/3/status", json={"is_active": True})
    assert admin.delete(f"{OUTCOMES}/2").status_code == 200
    assert codes(admin) == ["PO1", "PO3"]
    assert admin.put(f"{OUTCOMES}/order", json={"program_code": "BSCS", "ids": [3, 1]}).status_code == 200
    assert codes(admin) == ["PO3", "PO1"]


def test_deleted_codes_are_not_used_again(admin, bscs):
    def add():
        return admin.post(OUTCOMES, json={"program_code": "BSCS", "description": "New"}).json["code"]

    assert admin.delete(f"{OUTCOMES}/3").status_code == 200  # the last one
    assert admin.get(PROGRAMS).json["programs"][0]["next_code"] == "PO4"
    assert add() == "PO4"
    status, message = answer(admin.put(f"{OUTCOMES}/2", json={"code": "po3", "description": "Build software"}))
    assert (status, message) == (409, "po3 belonged to a deleted outcome, so it can't be used again.")
    # An admin can choose a code, and new ones continue it
    assert admin.put(f"{OUTCOMES}/4", json={"code": "SO-09", "description": "New"}).status_code == 200
    assert add() == "SO-10"


def test_two_admins_adding_at_the_same_time_get_different_codes(app, bscs):
    def add(client):
        return client.post(OUTCOMES, json={"program_code": "BSCS", "description": "New"})

    assert at_the_same_time(app, ADMIN, add, add, add) == [201, 201, 201]
    assert one("SELECT array_agg(code ORDER BY code) FROM program_outcome WHERE id > 3") == (["PO4", "PO5", "PO6"],)


@pytest.mark.parametrize("ids", [[1, 2], [1, 2, 3, 3], [1, 2, 9], None, ["1", "2", "3"], [True, 2, 3]])
def test_the_order_needs_every_outcome(admin, bscs, ids):
    assert admin.put(f"{OUTCOMES}/order", json={"program_code": "BSCS", "ids": ids}).status_code == 409
    assert log() == []


def test_the_last_active_outcome_stays(admin, bscs):
    assert admin.put(f"{OUTCOMES}/1/status", json={"is_active": False}).status_code == 200
    message = "This is the last active outcome of BSCS. A program needs at least one, so add or activate another one first."
    assert answer(admin.put(f"{OUTCOMES}/2/status", json={"is_active": False})) == (409, message)
    assert answer(admin.delete(f"{OUTCOMES}/2")) == (409, message)
    assert admin.delete(f"{OUTCOMES}/3").status_code == 200  # was not active
    assert one("SELECT array_agg(id ORDER BY id) FROM program_outcome") == ([1, 2],)


def test_a_linked_outcome_can_be_deactivated_but_not_deleted(admin, teacher, bscs):
    link(teacher)
    status, message = answer(admin.delete(f"{OUTCOMES}/1"))
    assert status == 409 and "deactivate it instead" in message
    assert admin.put(f"{OUTCOMES}/1/status", json={"is_active": False}).status_code == 200
    assert links() == [(1, 1)]  # kept, and back when it is active again
    assert [o["code"] for o in teacher.get("/api/section/program_outcomes", query_string=CS101).json["programs"][0]["outcomes"]] == ["PO2"]
    assert admin.get("/api/admin/program_results", query_string={"program": "BSCS"}).json["classes"] == []


@pytest.mark.parametrize("requests", [
    [lambda c: c.delete(f"{OUTCOMES}/1"), lambda c: c.delete(f"{OUTCOMES}/2")],
    [lambda c: c.put(f"{OUTCOMES}/1/status", json={"is_active": False}), lambda c: c.put(f"{OUTCOMES}/2/status", json={"is_active": False})],
    [lambda c: c.delete(f"{OUTCOMES}/1"), lambda c: c.put(f"{OUTCOMES}/2/status", json={"is_active": False})],
])
def test_two_admins_cannot_remove_the_last_two_outcomes(app, bscs, requests):
    for _ in range(5):
        assert at_the_same_time(app, ADMIN, *requests) == [200, 409]
        assert one("SELECT count(*) FROM program_outcome WHERE is_active") == (1,)
        execute_query("""
            DELETE FROM program_outcome;
            INSERT INTO program_outcome (id, program_code, code, description, display_order) OVERRIDING SYSTEM VALUE
            VALUES (1, 'BSCS', 'PO1', 'One', 1), (2, 'BSCS', 'PO2', 'Two', 2)
        """)


# ---- A class always has a learning outcome

def duplicate(client, subject):
    return client.post("/api/section/duplicate", json={
        **CS101, "subject_code": subject, "new_academic_year": "2026-2027", "new_semester": "2",
        "new_section_code": "CS9", "include_asmts": False,
    })


def class_form(outcomes, subject="CS200"):
    return {
        "academicYearValue": "2026-2027", "semesterValue": "1", "sectionCodeValue": "CS3", "subjectCodeValue": subject,
        "subjectNameValue": "Algorithms", "learningOutcomeValues": outcomes,
    }


@pytest.mark.parametrize("outcomes", [[], ["", "  "], None, "text", [1]])
def test_a_class_without_learning_outcomes_is_not_saved(teacher, outcomes):
    assert teacher.post("/api/section", json=class_form(outcomes)).status_code == 400
    assert one("SELECT count(*) FROM section") == (2,)


def test_a_new_class_is_saved_with_its_learning_outcomes(teacher):
    assert teacher.post("/api/section", json=class_form([" First ", "Second"])).status_code in (200, 201)
    assert rows("SELECT code, description FROM learning_outcome WHERE subject_code = 'CS200' ORDER BY code") == [(1, "First"), (2, "Second")]


def test_a_class_without_learning_outcomes_keeps_working(teacher):
    listed = {item["subject_code"]: item["needs_setup"] for item in teacher.get("/api/section").json["subjects"]}
    assert listed == {"CS101": False, "CS102": True}
    # It can be renamed and gets its first learning outcome later
    assert teacher.put("/api/section", json={**CS102, **class_form([], "CS102")}).status_code == 200
    # Scores and grades work without any learning outcome
    execute_query("INSERT INTO enrolls VALUES ('2099-0001', 'CS3', 'CS102', '2026-2027', 1, 0)")
    created = teacher.post("/api/section/assessments/add", json={**assessment(selectedOutcomes=[]), **CS102})
    assert created.status_code in (200, 201), created.json
    score = {**CS102, "student_id": "2099-0001", "asmtId": "Midterm Exam", "asmtScore": 40}
    assert teacher.put("/api/v2/class_record", json=score).status_code == 200
    assert teacher.get("/api/section/program_outcomes", query_string=CS102).json["learning_outcomes"] == []

    status, message = answer(duplicate(teacher, "CS102"))
    assert status == 409 and "Add a learning outcome" in message
    assert teacher.put("/api/section", json={**CS102, **class_form(["First"], "CS102")}).status_code == 200
    assert not any(item["needs_setup"] for item in teacher.get("/api/section").json["subjects"])


def test_saved_learning_outcomes_cannot_be_emptied(teacher):
    assert teacher.put("/api/section", json={**CS101, **class_form([], "CS101")}).status_code == 400
    assert one(f"SELECT count(*) FROM learning_outcome WHERE {IN_CS101}") == (1,)


def remove(client, code, description):
    return client.delete("/api/section/learning_outcomes", json={**CS101, "code": code, "description": description})


def test_an_old_form_does_not_rename_other_learning_outcomes(teacher, bscs):
    remove(teacher, 1, "Write programs")
    old = {**CS101, **class_form(["Write programs", "Read programs"], "CS101"), "savedOutcomes": ["Write programs", "Read programs"]}
    assert teacher.put("/api/section", json=old).status_code == 409
    assert rows(f"SELECT code, description FROM learning_outcome WHERE {IN_CS101}") == [(1, "Read programs")]
    assert teacher.put("/api/section", json={**old, "savedOutcomes": ["Read programs"]}).status_code == 200


def test_the_last_learning_outcome_stays(teacher, bscs):
    assert remove(teacher, 1, "Write programs").status_code == 200
    status, message = answer(remove(teacher, 1, "Read programs"))
    assert status == 409 and message.startswith("This is the last learning outcome.")


def test_deleting_a_learning_outcome_keeps_the_links_of_the_others(teacher, bscs):
    execute_query("INSERT INTO learning_outcome VALUES (3, 'CS3', '2026-2027', 1, 'Test programs', 'CS101')")
    teacher.post("/api/section/assessments/add", json=assessment(selectedOutcomes=[3]))
    link(teacher, 1, po=1)
    link(teacher, 2, "Read programs", po=1)
    link(teacher, 3, "Test programs", po=2)
    assert answer(remove(teacher, 3, "Test programs")) == (409, "LO3 is used by 1 assessment. Link it to another learning outcome first.")
    assert remove(teacher, 1, "Write programs").status_code == 200
    assert rows(f"SELECT code, description FROM learning_outcome WHERE {IN_CS101} ORDER BY code") == [(1, "Read programs"), (2, "Test programs")]
    assert links() == [(1, 1), (2, 2)]
    assert rows("SELECT learning_outcome_code FROM assessment_learning_outcome") == [(2,)]
    # The old number now belongs to another one
    assert remove(teacher, 1, "Write programs").status_code == 409
    assert link(teacher, 1, "Write programs").status_code == 409


def test_two_people_cannot_delete_the_last_two_learning_outcomes(app, bscs):
    for _ in range(5):
        statuses = at_the_same_time(
            app, TEACHER, lambda c: remove(c, 1, "Write programs"), lambda c: remove(c, 2, "Read programs")
        )
        assert statuses == [200, 409]
        execute_query(f"DELETE FROM learning_outcome WHERE {IN_CS101}")
        execute_query("""INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 1, 'Write programs', 'CS101'),
                         (2, 'CS3', '2026-2027', 1, 'Read programs', 'CS101')""")


# ---- Links

def test_link_and_unlink(teacher, bscs):
    for _ in range(2):  # the same tick twice is fine
        assert link(teacher).status_code == 200
    assert link(teacher, po=2).status_code == 200
    assert link(teacher, 2, "Read programs", po=1).status_code == 200
    assert links() == [(1, 1), (1, 2), (2, 1)]  # many to many
    assert link(teacher, is_linked=False).status_code == 200
    assert links() == [(1, 2), (2, 1)]
    assert log() == []  # only admin changes are logged


def test_links_need_an_active_outcome(teacher, bscs):
    assert link(teacher, po=3).status_code == 409
    assert link(teacher, po=99).status_code == 409
    execute_query("INSERT INTO learning_outcome_link VALUES (1, 'CS3', 'CS101', '2026-2027', 1, 3)")
    assert link(teacher, po=3, is_linked=False).status_code == 200  # an old link can be removed


@pytest.mark.parametrize("wrong", [{"code": "1"}, {"po": True}, {"po": None}, {"is_linked": 1}])
def test_links_are_checked(teacher, bscs, wrong):
    assert link(teacher, **wrong).status_code == 400
    assert links() == []


def test_only_the_teacher_of_the_class_links(other_teacher, admin, bscs):
    for client in (other_teacher, admin):
        assert link(client).status_code in (403, 404)
    assert links() == []


def test_linking_and_deleting_an_outcome_at_the_same_time(app, bscs):
    """Either the link is saved and the outcome stays, or the other way around."""
    for _ in range(5):
        start = Barrier(2)

        def run(user_id, request):
            client = app.test_client()
            client.set_cookie("auth_token", start_session(user_id))
            start.wait()
            return request(client).status_code

        with ThreadPoolExecutor(2) as pool:
            linked = pool.submit(run, TEACHER, link)
            deleted = pool.submit(run, ADMIN, lambda c: c.delete(f"{OUTCOMES}/1"))
            assert sorted([linked.result(), deleted.result()]) == [200, 409]
        execute_query("DELETE FROM learning_outcome_link")
        execute_query("DELETE FROM program_outcome WHERE id = 1")
        execute_query("""INSERT INTO program_outcome (id, program_code, code, description, display_order)
                         OVERRIDING SYSTEM VALUE VALUES (1, 'BSCS', 'PO1', 'One', 1)""")


def test_duplicating_copies_the_links(teacher, bscs):
    link(teacher)
    link(teacher, 2, "Read programs", po=2)
    execute_query("INSERT INTO learning_outcome_link VALUES (2, 'CS3', 'CS101', '2026-2027', 1, 3)")  # not active anymore
    assert duplicate(teacher, "CS101").status_code in (200, 201)
    copied = rows("SELECT learning_outcome_code, program_outcome_id FROM learning_outcome_link WHERE section_code = 'CS9' ORDER BY 1, 2")
    assert copied == links() == [(1, 1), (2, 2), (2, 3)]


# ---- Results

def fill_class(count, program_code="BSCS", scores=None, section="CS3", subject="CS101", first=100, term=1):
    """Students with a score out of 100 for an assessment of LO1."""
    where = (section, subject, "2026-2027", term)
    execute_query("""INSERT INTO assessment (section_code, subject_code, academic_year, semester, title, max_score, benchmark, weight, type, date_taken, description)
                     VALUES (%s, %s, %s, %s, 'Quiz', 100, 0.6, 1, 'Quiz', '2026-10-01', '') ON CONFLICT DO NOTHING""", where)
    execute_query("""INSERT INTO assessment_learning_outcome (section_code, subject_code, academic_year, semester, title, learning_outcome_code)
                     VALUES (%s, %s, %s, %s, 'Quiz', 1) ON CONFLICT DO NOTHING""", where)
    for index in range(count):
        student = f"2098-{first + index:04}"
        execute_query("INSERT INTO students VALUES (%s, 'Secret', 'Person', 1, %s, %s)", (student, program_code, f"{student}@example.com"))
        execute_query("INSERT INTO enrolls VALUES (%s, %s, %s, '2026-2027', %s, 0)", (student, section, subject, term))
        execute_query("""INSERT INTO takes (student_id, section_code, subject_code, academic_year, semester, title, score)
                         VALUES (%s, %s, %s, %s, %s, 'Quiz', %s)
                         ON CONFLICT (student_id, title, section_code, academic_year, semester, subject_code) DO UPDATE SET score = EXCLUDED.score""", (student, *where, scores[index] if scores else 80))


def class_results(client, section=CS101):
    return client.get("/api/section/program_outcomes", query_string=section).json


def test_not_enough_data_without_links_or_scores(teacher, admin, bscs):
    def result():
        return class_results(teacher)["programs"][0]["outcomes"][0]["result"]

    def total():
        return admin.get("/api/admin/program_results", query_string={"program": "BSCS"}).json["outcomes"][0]["result"]

    assert result() is total() is None  # no links
    link(teacher)
    assert result() is total() is None  # no scores
    fill_class(5, scores=[None] * 5)
    assert result() is total() is None  # the work is there, but nothing is scored
    execute_query("UPDATE takes SET score = 0")
    assert result() == total() == {"students": 6, "reached": 0, "attainment": "0.00", "average": "0.00"}  # a real 0, for Ana too


def test_students_only_count_for_their_own_program(teacher, admin, bscs):
    execute_query("""INSERT INTO program VALUES ('BSIT', 'IT');
        INSERT INTO program_outcome (program_code, code, description, display_order) VALUES ('BSIT', 'PO1', 'Support', 1)""")
    fill_class(2, "bsit ", [100, 50])
    fill_class(5, "BSCS", [60, 59, 80, 80, 80], first=200)
    fill_class(1, None, [10], first=300)
    fill_class(1, "BSX", [10], first=400)
    link(teacher)
    link(teacher, po=4)
    data = class_results(teacher)
    assert [(p["code"], p["student_count"]) for p in data["programs"]] == [("BSCS", 6), ("BSIT", 2)]  # Ana is in BSCS without scores
    assert data["programs"][0]["outcomes"][0]["result"] == {"students": 5, "reached": 4, "attainment": "80.00", "average": "71.80"}
    assert data["programs"][1]["outcomes"][0]["result"] == {"students": 2, "reached": 1, "attainment": "50.00", "average": "75.00"}
    assert data["not_set_up"] == [{"code": "BSX", "student_count": 1}]
    assert data["without_program"] == 1


def test_results_use_the_same_learning_outcome_results(teacher, bscs):
    """LO1 is 1/3 of 100 and LO2 is 2/3, so the PO is the average of the rounded results."""
    execute_query("DELETE FROM enrolls")
    fill_class(1, scores=[33.33])
    execute_query("""INSERT INTO assessment (section_code, subject_code, academic_year, semester, title, max_score, benchmark, weight, type, date_taken, description)
                     VALUES ('CS3', 'CS101', '2026-2027', 1, 'Lab', 3, 0.6, 1, 'Quiz', '2026-10-01', '');
                     INSERT INTO assessment_learning_outcome (section_code, subject_code, academic_year, semester, title, learning_outcome_code)
                     VALUES ('CS3', 'CS101', '2026-2027', 1, 'Lab', 2);
                     INSERT INTO takes (student_id, section_code, subject_code, academic_year, semester, title, score)
                     VALUES ('2098-0100', 'CS3', 'CS101', '2026-2027', 1, 'Lab', 2)
                     ON CONFLICT (student_id, title, section_code, academic_year, semester, subject_code) DO UPDATE SET score = 2""")
    link(teacher)
    link(teacher, 2, "Read programs")
    shown = teacher.get("/api/achievements", query_string=CS101).json["data"][0]["clo_info"]
    assert [item["average_normalized"] for item in shown] == [33.33, 66.67]
    assert class_results(teacher)["programs"][0]["outcomes"][0]["result"]["average"] == "50.00"


def test_links_change_no_grades_or_learning_outcome_results(teacher, bscs):
    fill_class(3, scores=[10, 60, 99])

    def everything():
        return [
            teacher.get("/api/class_record", query_string=CS101).json, teacher.get("/api/achievements", query_string=CS101).json,
            rows("SELECT * FROM takes ORDER BY 1, 2, 3"), rows("SELECT * FROM learning_outcome ORDER BY 1, 6"),
        ]
    before = everything()
    link(teacher)
    link(teacher, 2, "Read programs", po=2)
    assert everything() == before


def results(admin, **filters):
    return admin.get("/api/admin/program_results", query_string={"program": "BSCS", **filters})


def test_admins_see_totals_without_names_or_small_groups(admin, teacher, bscs):
    execute_query("INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 1, 'Sort', 'CS102')")
    link(teacher)
    link(teacher, 1, "Sort", po=1, section=CS102)
    fill_class(5, scores=[100, 100, 100, 50, 50])
    fill_class(1, scores=[7], subject="CS102", first=200)

    response = results(admin)
    text = response.get_data(as_text=True)
    assert not any(secret in text for secret in ("2098", "2099", "Secret", "Person", "Ana", "Aquino", "example.com", "Tess", "teacher@"))
    data = response.json
    total = {"students": 5, "reached": 3, "attainment": "60.00", "average": "80.00"}
    assert (data["outcomes"][0]["result"], data["outcomes"][0]["is_partial"]) == (total, True)
    assert [(c["subject_code"], c["results"]["1"]) for c in data["classes"]] == [("CS101", total), ("CS102", "hidden")]
    assert data["outcomes"][1]["result"] is None  # PO2 has no links


def test_program_results_of_one_term(admin, teacher, bscs):
    execute_query("""INSERT INTO section VALUES ('CS3', 'CS101', 'Programming', '2026-2027', 2, 2);
                     INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 2, 'Later', 'CS101');
                     INSERT INTO learning_outcome_link VALUES (1, 'CS3', 'CS101', '2026-2027', 1, 1), (1, 'CS3', 'CS101', '2026-2027', 2, 1)""")
    fill_class(5, scores=[100] * 5)
    fill_class(5, scores=[0] * 5, first=200, term=2)
    assert results(admin).json["outcomes"][0]["result"]["attainment"] == "50.00"  # classes of every teacher
    data = results(admin, academic_year="2026-2027", semester="2").json
    assert data["outcomes"][0]["result"]["attainment"] == "0.00" and len(data["classes"]) == 1
    assert data["terms"] == [{"academic_year": "2026-2027", "semester": 2}, {"academic_year": "2026-2027", "semester": 1}]
    assert results(admin, program="BSX").status_code == 404
