"""Merging a duplicate course into the correct one."""
import pytest

from src.database import execute_query
from tests.conftest import ANA, CS101, CS102, assessment, class_form, enroll, one, rows, save_score, url

MERGE = "/api/admin/courses/merge"
IDS = {"duplicate_id": 2, "correct_id": 1}


@pytest.fixture
def ready(teacher):
    """CS102 is the duplicate of CS101. Its class has another section, so they can be merged."""
    execute_query("UPDATE classes SET section_code = 'CS4' WHERE id = 2")
    enroll(CS102, ANA)
    teacher.post(url(CS102, "/assessments"), json=assessment(learning_outcome_ids=[]))
    save_score(teacher, CS102, "Midterm Exam", 43)
    return teacher


def preview(admin, **changes):
    return admin.post(f"{MERGE}/preview", json={**IDS, **changes})


def merge(admin, **changes):
    return admin.post(MERGE, json={**IDS, "token": preview(admin).json["token"], **changes})


def everything_in_classes():
    """All that a merge must never change."""
    return [rows(f"SELECT to_jsonb(t) - 'updated_at' FROM {table} t ORDER BY t::text") for table in ("scores", "enrollments", "assessments", "learning_outcomes", "learning_outcome_links")]


def test_moves_classes_and_keeps_scores_and_grades(ready, admin):
    grades, results, before = ready.get(url(CS102, "/grades")).json, ready.get(url(CS102, "/outcome_results")).json, everything_in_classes()
    shown = preview(admin).json
    assert [(c["id"], c["course_code"], c["section_code"], c["teacher"]) for c in shown["classes"]] == [(2, "CS102", "CS4", "Tess Teacher")]
    assert (shown["blocked"], shown["problems"], shown["changes_ge"]) == (None, [], False)
    assert merge(admin).json == {"id": 1, "class_count": 1}

    assert ready.get(url(CS102, "/grades")).json == grades and ready.get(url(CS102, "/outcome_results")).json == results and everything_in_classes() == before
    details = ready.get(url(CS102)).json
    assert (details["course_code"], details["course_name"]) == ("CS101", "Data Structures")  # the name that the class showed before
    assert rows("SELECT id, course_id, custom_name FROM classes ORDER BY id") == [(1, 1, None), (2, 1, "Data Structures")]
    assert rows("SELECT code FROM courses") == [("CS101",)]
    assert rows("SELECT action, target, changes FROM change_log") == [("merge_courses", "CS101", {
        "course_code": ["CS102", "CS101"], "course_name": ["Data Structures", "Programming"], "classes": [None, "CS102 CS4, 1st Semester 2026-2027"],
    })]


def test_a_class_does_not_get_an_own_name_that_is_the_same(ready, admin):
    execute_query("UPDATE classes SET custom_name = 'Programming' WHERE id = 2")
    merge(admin)
    assert one("SELECT custom_name FROM classes WHERE id = 2") == (None,)


def test_courses_without_a_name(ready, admin):
    execute_query("UPDATE classes SET custom_name = 'Mine' WHERE id = 1; UPDATE courses SET name = NULL WHERE id = 1")
    merge(admin)
    assert rows("SELECT custom_name FROM classes ORDER BY id") == [("Mine",), ("Data Structures",)]


@pytest.mark.parametrize("deleted", [None, 1, 2])
def test_stops_if_two_classes_would_become_one(teacher, admin, deleted):
    if deleted:
        execute_query("UPDATE classes SET deleted_at = now() WHERE id = %s", (deleted,))
    shown = preview(admin).json
    assert "would become the same class" in shown["blocked"] and len(shown["problems"]) == 1 and "CS102 CS3, 1st Semester 2026-2027" in shown["problems"][0]
    assert ("(deleted)" in shown["problems"][0]) == (deleted is not None)
    answer = merge(admin)
    assert answer.status_code == 409 and "Change the section" in answer.json["message"]
    assert one("SELECT count(*) FROM courses") == (2,) and one("SELECT count(*) FROM change_log") == (0,)


def test_program_links_and_default_outcomes_move_once(ready, admin):
    execute_query("""
        UPDATE programs SET name = 'Computer Science'; INSERT INTO programs (code, name) VALUES ('BSIT', 'IT');
        INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'Solve', 1), (1, 'PO2', 'Build', 2);
        INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2018), (1, 2, 'service', 2018), (1, 2, 'major', 2023), (2, 2, 'elective', 2018);
        INSERT INTO course_learning_outcomes (course_id, number, description) VALUES (1, 1, 'Code'), (2, 1, 'Test'), (2, 2, 'Code');
        INSERT INTO course_learning_outcome_links VALUES (1, 1), (2, 1), (3, 1), (3, 2);
    """)
    shown = preview(admin).json
    assert [(p["code"], p["curriculum_year"], p["type"], p["existing_type"]) for p in shown["programs"]] == [
        ("BSCS", 2023, "major", None), ("BSCS", 2018, "service", "major"), ("BSIT", 2018, "elective", None)]
    assert [(o["description"], o["links"], o["existing_id"]) for o in shown["learning_outcomes"]] == [("Test", "BSCS PO1", None), ("Code", "BSCS PO1, BSCS PO2", 1)]
    assert merge(admin).status_code == 200
    assert rows("SELECT program_id, course_id, type, curriculum_year FROM program_courses ORDER BY 1, 4") == [(1, 1, "major", 2018), (1, 1, "major", 2023), (2, 1, "elective", 2018)]
    assert rows("SELECT course_id, number, description, ARRAY(SELECT outcome_id FROM course_learning_outcome_links l WHERE l.course_learning_outcome_id = d.id ORDER BY 1) "
                "FROM course_learning_outcomes d ORDER BY number") == [(1, 1, "Code", [1, 2]), (1, 2, "Test", [1])]
    [(changes,)] = rows("SELECT changes FROM change_log")
    assert changes["program"] == [None, "BSCS 2023 Major; BSIT 2018 Elective"] and changes["program_double"] == ["BSCS 2018 Service", None] and changes["learning_outcomes"] == [None, "Test"]


def test_general_education(ready, admin):
    execute_query("UPDATE courses SET is_ge = true WHERE id = 2")
    assert preview(admin).json["changes_ge"] is True and preview(admin).json["blocked"] is None
    execute_query("INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 2, 'ge', 2018)")
    assert "not general education" in preview(admin).json["blocked"] and merge(admin).status_code == 409


def test_a_change_after_the_preview_stops_it(ready, admin):
    token = preview(admin).json["token"]
    assert ready.post("/api/classes", json=class_form(course_id=2, section_code="CS5")).status_code == 201
    answer = admin.post(MERGE, json={**IDS, "token": token})
    assert answer.status_code == 409 and "changed just now" in answer.json["message"] and one("SELECT count(*) FROM courses") == (2,)


@pytest.mark.parametrize("ids, status", [({"correct_id": 2}, 400), ({"correct_id": "1"}, 400), ({"correct_id": None}, 400), ({"correct_id": True}, 400), ({"correct_id": 99}, 404)])
def test_wrong_courses(ready, admin, ids, status):
    assert preview(admin, **ids).status_code == status and merge(admin, **ids).status_code == status


def test_only_admins(ready):
    assert ready.post(MERGE, json=IDS).status_code == 403 and ready.post(f"{MERGE}/preview", json=IDS).status_code == 403
