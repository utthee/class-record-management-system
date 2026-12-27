"""Programs, their outcomes (POs), the links to learning outcomes (LOs) and the results."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from src.database import execute_query
from src.utils.sessions import start_session
from tests.conftest import ADMIN, ANA, BSCS, CS101, CS102, TEACHER, assessment, class_form, enroll, one, rows, save_score, url

PROGRAMS = "/api/admin/programs"
OUTCOMES = "/api/admin/outcomes"


@pytest.fixture
def bscs(clean_database):
    """BSCS has PO1 and PO2, and PO3 that is not active. Both courses are in it. CS101 has a second LO."""
    execute_query("""
        UPDATE programs SET name = 'Computer Science';
        INSERT INTO outcomes (program_id, code, description, display_order, is_active) VALUES
            (1, 'PO1', 'Solve problems', 1, true), (1, 'PO2', 'Build software', 2, true), (1, 'PO3', 'Old', 3, false);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2023), (1, 2, 'major', 2023);
        INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 2, 'Read programs');
    """)


def log():
    return rows("SELECT action, target, changes FROM change_log ORDER BY id")


def answer(response):
    return response.status_code, (response.json or {}).get("message")


def program(code="BSIT", name="Information Technology", outcomes=({"description": "One"},)):
    return {"code": code, "name": name, "outcomes": list(outcomes)}


def link(client, learning_outcome_id=1, po=1, is_linked=True, class_id=CS101):
    return client.put(url(class_id, f"learning_outcomes/{learning_outcome_id}/links/{po}"), json={"is_linked": is_linked})


def links(class_id=CS101):
    return rows("SELECT number, outcome_id FROM learning_outcome_links JOIN learning_outcomes lo ON lo.id = learning_outcome_id WHERE class_id = %s ORDER BY 1, 2", (class_id,))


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
    assert rows("SELECT code, name FROM programs ORDER BY 1") == [("BSCS", None), ("BSIT", "Information Technology")]
    assert rows("SELECT code, description, display_order, is_active FROM outcomes ORDER BY id") == [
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
    assert rows("SELECT code FROM programs") == [("BSCS",)] and log() == []


def test_program_and_outcomes_are_saved_together_or_not_at_all(admin, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.admin.programs.add_to_log", broken)
    assert admin.post(PROGRAMS, json=program()).status_code == 500
    assert rows("SELECT code FROM programs") == [("BSCS",)] and rows("SELECT * FROM outcomes") == []


def test_a_program_can_only_be_added_once(admin, bscs):
    assert answer(admin.post(PROGRAMS, json=program("bscs"))) == (409, "This program already exists.")
    assert one("SELECT count(*) FROM outcomes") == (3,)


def test_programs_without_a_name_or_outcomes_need_setup(admin):
    [listed] = admin.get(PROGRAMS).json["programs"]
    assert listed == {
        "id": BSCS, "code": "BSCS", "name": None, "student_count": 2, "course_count": 0, "outcomes": [], "needs_setup": True, "next_code": "PO1",
        "college_id": None, "college": None, "department_id": None, "department": None, "needs_review": False, "source": None,
    }
    assert admin.post(OUTCOMES, json={"program_id": BSCS, "description": "New"}).status_code == 409  # set it up first
    setup = f"{PROGRAMS}/{BSCS}/setup"
    assert admin.post(setup, json={"name": " ", "outcomes": [{"description": "One"}]}).status_code == 400
    assert answer(admin.post(setup, json={"name": "Computer Science", "outcomes": []})) == (400, "A program needs at least one outcome.")
    assert log() == [] and admin.get(PROGRAMS).json["programs"] == [listed]
    assert admin.post(setup, json={"name": "Computer Science", "outcomes": [{"description": "One"}]}).status_code == 200
    assert admin.post(setup, json={"name": "Again", "outcomes": [{"description": "One"}]}).status_code == 409
    [listed] = admin.get(PROGRAMS).json["programs"]
    assert (listed["id"], listed["name"], listed["needs_setup"], len(listed["outcomes"])) == (BSCS, "Computer Science", False, 1)
    assert log() == [("add_program", "BSCS", {"program_name": [None, "Computer Science"], "outcomes": [None, "PO1"]})]


def test_rename_and_delete_a_program(admin, bscs):
    address = f"{PROGRAMS}/{BSCS}"
    for _ in range(2):  # the second time nothing changes
        assert admin.put(address, json={"name": "New name"}).status_code == 200
    assert answer(admin.delete(address)) == (409, "Students use this program, so it can't be deleted.")
    execute_query("UPDATE students SET program_id = NULL")
    assert answer(admin.delete(address)) == (409, "Courses are linked to this program, so it can't be deleted.")
    execute_query("DELETE FROM program_courses")
    assert admin.delete(address).status_code == 200
    assert rows("SELECT * FROM outcomes") == []
    assert log() == [
        ("rename_program", "BSCS", {"program_name": ["Computer Science", "New name"]}),
        ("delete_program", "BSCS", {"program_name": ["New name", None], "outcomes": ["PO1, PO2, PO3", None]}),
    ]
    assert admin.delete(address).status_code == 404


def test_a_program_with_linked_outcomes_cannot_be_deleted(admin, teacher, bscs):
    link(teacher)
    execute_query("UPDATE students SET program_id = NULL; DELETE FROM program_courses")
    assert answer(admin.delete(f"{PROGRAMS}/{BSCS}"))[0] == 409
    assert links() == [(1, 1)]


# ---- Outcomes of a program

def test_change_outcomes(admin, bscs):
    assert admin.post(OUTCOMES, json={"program_id": BSCS, "description": "New"}).json["code"] == "PO4"
    assert admin.put(f"{OUTCOMES}/4", json={"code": "PO5", "description": "Better"}).status_code == 200
    assert admin.put(f"{OUTCOMES}/order", json={"program_id": BSCS, "ids": [4, 1, 2, 3]}).status_code == 200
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
    assert answer(admin.put(f"{OUTCOMES}/2", json={"code": "po1", "description": "Again"})) == (409, "There is already an outcome with this code.")
    assert admin.put(f"{OUTCOMES}/2", json={"code": " ", "description": "Again"}).status_code == 400
    assert admin.post(OUTCOMES, json={"program_id": 99, "description": "Again"}).status_code == 404
    assert log() == []


def codes(admin):
    return [outcome["code"] for outcome in admin.get(PROGRAMS).json["programs"][0]["outcomes"]]


def test_saved_codes_stay_after_deleting_and_reordering(admin, bscs):
    admin.put(f"{OUTCOMES}/3/status", json={"is_active": True})
    assert admin.delete(f"{OUTCOMES}/2").status_code == 200
    assert codes(admin) == ["PO1", "PO3"]
    assert admin.put(f"{OUTCOMES}/order", json={"program_id": BSCS, "ids": [3, 1]}).status_code == 200
    assert codes(admin) == ["PO3", "PO1"]


def test_deleted_codes_are_not_used_again(admin, bscs):
    def add():
        return admin.post(OUTCOMES, json={"program_id": BSCS, "description": "New"}).json["code"]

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
        return client.post(OUTCOMES, json={"program_id": BSCS, "description": "New"})

    assert at_the_same_time(app, ADMIN, add, add, add) == [201, 201, 201]
    assert one("SELECT array_agg(code ORDER BY code) FROM outcomes WHERE id > 3") == (["PO4", "PO5", "PO6"],)


@pytest.mark.parametrize("ids", [[1, 2], [1, 2, 3, 3], [1, 2, 9], None, ["1", "2", "3"], [True, 2, 3]])
def test_the_order_needs_every_outcome(admin, bscs, ids):
    assert admin.put(f"{OUTCOMES}/order", json={"program_id": BSCS, "ids": ids}).status_code == 409
    assert log() == []


def test_the_last_active_outcome_stays(admin, bscs):
    assert admin.put(f"{OUTCOMES}/1/status", json={"is_active": False}).status_code == 200
    message = "This is the last active outcome of BSCS. A program needs at least one, so add or activate another one first."
    assert answer(admin.put(f"{OUTCOMES}/2/status", json={"is_active": False})) == (409, message)
    assert answer(admin.delete(f"{OUTCOMES}/2")) == (409, message)
    assert admin.delete(f"{OUTCOMES}/3").status_code == 200  # was not active
    assert one("SELECT array_agg(id ORDER BY id) FROM outcomes") == ([1, 2],)


def test_a_linked_outcome_can_be_deactivated_but_not_deleted(admin, teacher, bscs):
    link(teacher)
    status, message = answer(admin.delete(f"{OUTCOMES}/1"))
    assert status == 409 and "deactivate it instead" in message
    assert admin.put(f"{OUTCOMES}/1/status", json={"is_active": False}).status_code == 200
    assert links() == [(1, 1)]  # kept, and back when it is active again
    assert [o["code"] for o in teacher.get(url(CS101, "outcomes")).json["programs"][0]["outcomes"]] == ["PO2"]
    assert admin.get(f"{PROGRAMS}/{BSCS}/results").json["classes"] == []


@pytest.mark.parametrize("requests", [
    [lambda c: c.delete(f"{OUTCOMES}/1"), lambda c: c.delete(f"{OUTCOMES}/2")],
    [lambda c: c.put(f"{OUTCOMES}/1/status", json={"is_active": False}), lambda c: c.put(f"{OUTCOMES}/2/status", json={"is_active": False})],
    [lambda c: c.delete(f"{OUTCOMES}/1"), lambda c: c.put(f"{OUTCOMES}/2/status", json={"is_active": False})],
])
def test_two_admins_cannot_remove_the_last_two_outcomes(app, bscs, requests):
    for _ in range(5):
        assert at_the_same_time(app, ADMIN, *requests) == [200, 409]
        assert one("SELECT count(*) FROM outcomes WHERE is_active") == (1,)
        execute_query("""
            DELETE FROM outcomes;
            INSERT INTO outcomes (id, program_id, code, description, display_order) OVERRIDING SYSTEM VALUE
            VALUES (1, 1, 'PO1', 'One', 1), (2, 1, 'PO2', 'Two', 2)
        """)


# ---- A class always has a learning outcome

def duplicate(client, class_id):
    copy = {"academic_year": "2026-2027", "semester": "2", "section_code": "CS9", "include_assessments": False}
    return client.post(url(class_id, "duplicate"), json=copy)


@pytest.mark.parametrize("outcomes", [[], ["", "  "], None, "text", [1]])
def test_a_class_without_learning_outcomes_is_not_saved(teacher, outcomes):
    assert teacher.post("/api/classes", json=class_form(learning_outcomes=outcomes)).status_code == 400
    assert one("SELECT count(*) FROM classes") == (2,)


def test_a_new_class_is_saved_with_its_learning_outcomes(teacher):
    assert teacher.post("/api/classes", json=class_form(learning_outcomes=[" First ", "Second"])).json["id"] == 3
    assert rows("SELECT number, description FROM learning_outcomes WHERE class_id = 3 ORDER BY 1") == [(1, "First"), (2, "Second")]


def test_a_class_without_learning_outcomes_keeps_working(teacher):
    listed = {item["course_code"]: item["needs_setup"] for item in teacher.get("/api/classes").json["classes"]}
    assert listed == {"CS101": False, "CS102": True}
    # It can be renamed and gets its first learning outcome later
    form = class_form(course_id=2, section_code="CS3")
    assert teacher.put(url(CS102), json={**form, "learning_outcomes": []}).status_code == 200
    # Scores and grades work without any learning outcome
    enroll(CS102, ANA)
    assert teacher.post(url(CS102, "assessments"), json=assessment(learning_outcome_ids=[])).status_code == 200
    assert save_score(teacher, CS102, "Midterm Exam", 40).status_code == 200
    assert teacher.get(url(CS102, "outcomes")).json["learning_outcomes"] == []

    status, message = answer(duplicate(teacher, CS102))
    assert status == 409 and "Add a learning outcome" in message
    assert teacher.put(url(CS102), json={**form, "learning_outcomes": ["First"]}).status_code == 200
    assert not any(item["needs_setup"] for item in teacher.get("/api/classes").json["classes"])


def test_saved_learning_outcomes_cannot_be_emptied(teacher):
    assert teacher.put(url(CS101), json=class_form(section_code="CS3", learning_outcomes=[])).status_code == 400
    assert one("SELECT count(*) FROM learning_outcomes WHERE class_id = 1") == (1,)


def remove(client, learning_outcome_id):
    return client.delete(url(CS101, f"learning_outcomes/{learning_outcome_id}"))


def test_an_old_form_does_not_rename_other_learning_outcomes(teacher, bscs):
    remove(teacher, 1)
    old = class_form(section_code="CS3", learning_outcomes=["Write programs", "Read programs"], saved_outcomes=["Write programs", "Read programs"])
    assert teacher.put(url(CS101), json=old).status_code == 409
    assert rows("SELECT number, description FROM learning_outcomes WHERE class_id = 1") == [(1, "Read programs")]
    assert teacher.put(url(CS101), json={**old, "saved_outcomes": ["Read programs"]}).status_code == 200


def test_the_last_learning_outcome_stays(teacher, bscs):
    assert remove(teacher, 1).status_code == 200
    status, message = answer(remove(teacher, 2))
    assert status == 409 and message.startswith("This is the last learning outcome.")


def test_deleting_a_learning_outcome_keeps_the_links_of_the_others(teacher, bscs):
    execute_query("INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 3, 'Test programs')")
    teacher.post(url(CS101, "assessments"), json=assessment(learning_outcome_ids=[3]))
    link(teacher, 1, po=1)
    link(teacher, 2, po=1)
    link(teacher, 3, po=2)
    assert answer(remove(teacher, 3)) == (409, "LO3 is used by 1 assessment. Link it to another learning outcome first.")
    assert remove(teacher, 1).status_code == 200
    assert rows("SELECT id, number, description FROM learning_outcomes ORDER BY number") == [(2, 1, "Read programs"), (3, 2, "Test programs")]
    assert links() == [(1, 1), (2, 2)]
    assert rows("SELECT learning_outcome_id FROM assessment_learning_outcomes") == [(3,)]
    # The ID is not used again
    assert remove(teacher, 1).status_code == link(teacher, 1).status_code == 404


def test_two_people_cannot_delete_the_last_two_learning_outcomes(app, bscs):
    first, second = 1, 2
    for _ in range(5):
        assert at_the_same_time(app, TEACHER, lambda c: remove(c, first), lambda c: remove(c, second)) == [200, 409]
        execute_query("DELETE FROM learning_outcomes")
        execute_query("INSERT INTO learning_outcomes (class_id, number, description) VALUES (1, 1, 'One'), (1, 2, 'Two')")
        (first,), (second,) = rows("SELECT id FROM learning_outcomes ORDER BY id")


# ---- Links

def test_link_and_unlink(teacher, bscs):
    for _ in range(2):  # the same tick twice is fine
        assert link(teacher).status_code == 200
    assert link(teacher, po=2).status_code == 200
    assert link(teacher, 2, po=1).status_code == 200
    assert links() == [(1, 1), (1, 2), (2, 1)]  # many to many
    assert link(teacher, is_linked=False).status_code == 200
    assert links() == [(1, 2), (2, 1)]
    assert log() == []  # only admin changes are logged


def test_links_need_an_active_outcome(teacher, bscs):
    assert link(teacher, po=3).status_code == 409
    assert link(teacher, po=99).status_code == 409
    execute_query("INSERT INTO learning_outcome_links VALUES (1, 3)")
    assert link(teacher, po=3, is_linked=False).status_code == 200  # an old link can be removed


@pytest.mark.parametrize("wrong", [1, None, "true"])
def test_links_are_checked(teacher, bscs, wrong):
    assert link(teacher, is_linked=wrong).status_code == 400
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
        execute_query("DELETE FROM learning_outcome_links")
        execute_query("DELETE FROM outcomes WHERE id = 1")
        execute_query("""INSERT INTO outcomes (id, program_id, code, description, display_order)
                         OVERRIDING SYSTEM VALUE VALUES (1, 1, 'PO1', 'One', 1)""")


def test_duplicating_copies_the_links(teacher, bscs):
    link(teacher)
    link(teacher, 2, po=2)
    execute_query("INSERT INTO learning_outcome_links VALUES (2, 3)")  # not active anymore
    new_id = duplicate(teacher, CS101).json["id"]
    assert links(new_id) == links() == [(1, 1), (2, 2), (2, 3)]


# ---- Results

def add_quiz(class_id, learning_outcome_id, title="Quiz", max_score=100):
    """An assessment for one LO, once per class. Returns its ID."""
    execute_query("INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (%s, 'All', 1, 1) ON CONFLICT DO NOTHING", (class_id,))
    execute_query(
        "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) "
        "SELECT class_id, %s, '', 'Quiz', '2026-10-01', %s, id FROM grade_categories WHERE class_id = %s AND name = 'All' ON CONFLICT DO NOTHING",
        (title, max_score, class_id)
    )
    assessment_id, = one("SELECT id FROM assessments WHERE class_id = %s AND title = %s", (class_id, title))
    execute_query("INSERT INTO assessment_learning_outcomes VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (assessment_id, learning_outcome_id, class_id))
    return assessment_id


def fill_class(count, program_id=BSCS, scores=None, class_id=CS101, first=100):
    """Students with a score out of 100 for an assessment of LO1."""
    learning_outcome_id, = one("SELECT id FROM learning_outcomes WHERE class_id = %s AND number = 1", (class_id,))
    assessment_id = add_quiz(class_id, learning_outcome_id)
    for index in range(count):
        number = f"2098-{first + index:04}"
        execute_query(
            "INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email) VALUES (%s, 'Secret', 'Person', 1, %s, %s)",
            (number, program_id, f"{number}@example.com")
        )
        student_id, = one("SELECT id FROM students WHERE student_number = %s", (number,))
        enroll(class_id, student_id)
        execute_query(
            "UPDATE scores SET score = %s FROM enrollments e WHERE e.id = enrollment_id AND e.student_id = %s AND assessment_id = %s",
            (scores[index] if scores else 80, student_id, assessment_id)
        )


def class_results(client, class_id=CS101):
    return client.get(url(class_id, "outcomes")).json


def test_not_enough_data_without_links_or_scores(teacher, admin, bscs):
    def result():
        return class_results(teacher)["programs"][0]["outcomes"][0]["result"]

    def total():
        return admin.get(f"{PROGRAMS}/{BSCS}/results").json["outcomes"][0]["result"]

    assert result() is total() is None  # no links
    link(teacher)
    assert result() is total() is None  # no scores
    fill_class(5, scores=[None] * 5)
    assert result() is total() is None  # the work is there, but nothing is scored
    execute_query("UPDATE scores SET score = 0")
    assert result() == total() == {"students": 6, "reached": 0, "attainment": "0.00", "average": "0.00"}  # a real 0, for Ana too


def test_students_only_count_for_their_own_program(teacher, admin, bscs):
    execute_query("""INSERT INTO programs (code, name) VALUES ('BSIT', 'IT'), ('BSX', NULL), ('BSN', 'Nursing');
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (2, 'PO1', 'Support', 1), (4, 'PO1', 'Care', 1);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (2, 1, 'service', 2023)""")
    fill_class(2, 2, [100, 50])
    fill_class(5, BSCS, [60, 59, 80, 80, 80], first=200)
    fill_class(1, None, [10], first=300)
    fill_class(1, 3, [10], first=400)
    fill_class(1, 4, [10], first=500)
    link(teacher)
    link(teacher, po=4)
    data = class_results(teacher)
    assert [(p["code"], p["student_count"]) for p in data["programs"]] == [("BSCS", 6), ("BSIT", 2)]  # Ana is in BSCS without scores
    assert data["programs"][0]["outcomes"][0]["result"] == {"students": 5, "reached": 4, "attainment": "80.00", "average": "71.80"}
    assert data["programs"][1]["outcomes"][0]["result"] == {"students": 2, "reached": 1, "attainment": "50.00", "average": "75.00"}
    # BSN has outcomes, but this course is not in it. BSX has none yet
    assert data["not_counted"] == [{"code": "BSN", "student_count": 1, "is_set_up": True}, {"code": "BSX", "student_count": 1, "is_set_up": False}]
    assert (data["without_program"], data["needs_setup"]) == (1, False)


def test_results_use_the_same_learning_outcome_results(teacher, bscs):
    """LO1 is 1/3 of 100 and LO2 is 2/3, so the PO is the average of the rounded results."""
    execute_query("DELETE FROM enrollments")
    fill_class(1, scores=[33.33])
    lab = add_quiz(CS101, 2, "Lab", 3)
    execute_query("UPDATE scores SET score = 2 WHERE assessment_id = %s", (lab,))
    link(teacher)
    link(teacher, 2)
    shown = teacher.get(url(CS101, "outcome_results")).json["data"][0]["clo_info"]
    assert [item["average_normalized"] for item in shown] == [33.33, 66.67]
    assert class_results(teacher)["programs"][0]["outcomes"][0]["result"]["average"] == "50.00"


def test_links_change_no_grades_or_learning_outcome_results(teacher, bscs):
    fill_class(3, scores=[10, 60, 99])

    def everything():
        return [
            teacher.get(url(CS101, "grades")).json, teacher.get(url(CS101, "outcome_results")).json,
            rows("SELECT * FROM scores ORDER BY 1, 2"), rows("SELECT * FROM learning_outcomes ORDER BY 1"),
        ]
    before = everything()
    link(teacher)
    link(teacher, 2, po=2)
    assert everything() == before


def results(admin, program_id=BSCS, **filters):
    return admin.get(f"{PROGRAMS}/{program_id}/results", query_string=filters)


def test_admins_see_totals_without_names_or_small_groups(admin, teacher, bscs):
    execute_query("INSERT INTO learning_outcomes (class_id, number, description) VALUES (2, 1, 'Sort')")
    link(teacher)
    assert link(teacher, 3, class_id=CS102).status_code == 200
    fill_class(5, scores=[100, 100, 100, 50, 50])
    fill_class(1, scores=[7], class_id=CS102, first=200)

    response = results(admin)
    text = response.get_data(as_text=True)
    assert not any(secret in text for secret in ("2098", "2099", "Secret", "Person", "Ana", "Aquino", "example.com", "Tess", "teacher@"))
    data = response.json
    total = {"students": 5, "reached": 3, "attainment": "60.00", "average": "80.00"}
    assert (data["outcomes"][0]["result"], data["outcomes"][0]["is_partial"]) == (total, True)
    assert [(c["course_code"], c["results"]["1"]) for c in data["classes"]] == [("CS101", total), ("CS102", "hidden")]
    assert data["outcomes"][1]["result"] is None  # PO2 has no links


def test_program_results_of_one_term(admin, teacher, bscs):
    execute_query("""INSERT INTO classes (course_id, term_id, section_code, teacher_id) VALUES (1, 2, 'CS3', 2);
                     INSERT INTO learning_outcomes (class_id, number, description) VALUES (3, 1, 'Later');
                     INSERT INTO learning_outcome_links VALUES (1, 1), (3, 1)""")
    fill_class(5, scores=[100] * 5)
    fill_class(5, scores=[0] * 5, first=200, class_id=3)
    assert results(admin).json["outcomes"][0]["result"]["attainment"] == "50.00"  # classes of every teacher
    data = results(admin, academic_year="2026-2027", semester="2").json
    assert data["outcomes"][0]["result"]["attainment"] == "0.00" and len(data["classes"]) == 1
    assert data["terms"] == [{"academic_year": "2026-2027", "semester": 2}, {"academic_year": "2026-2027", "semester": 1}]
    assert results(admin, 99).status_code == 404 and results(admin, academic_year="2026-2027", semester="9").status_code == 400
