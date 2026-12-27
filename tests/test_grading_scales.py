"""The grading scale of each class, the school default, and the switch for custom scales."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.grades import grading_scale
from src.utils.sessions import start_session
from tests.conftest import ADMIN, ANA, BEN, CS101, CS102, SCALE, TEACHER, add_student, assessment, class_form, enroll, one, rows, save_score, url

CUSTOM = [95, 90, 85, 80.5, 75, 70, 65, 60, 55.25]


def log():
    return rows("SELECT changed_by, action, target, changes FROM change_log ORDER BY id")


def details(client, class_id=CS101):
    return client.get(url(class_id)).json["grading_scale"]


def preview(client, minimums=CUSTOM, class_id=CS101):
    return client.post(url(class_id, "grading_scale/preview"), json={"minimums": minimums})


def save(client, minimums=CUSTOM, class_id=CS101, token=None):
    token = token or preview(client, minimums, class_id).json.get("token")
    return client.put(url(class_id, "grading_scale"), json={"minimums": minimums, "token": token})


def switch(client, can_customize):
    return client.put("/api/admin/grading_scale/custom", json={"can_customize": can_customize})


def set_default(client, minimums, saved=None):
    saved = saved or client.get("/api/admin/grading_scale").json["minimums"]
    return client.put("/api/admin/grading_scale", json={"minimums": minimums, "saved_minimums": saved})


def read_class(client, class_id=CS101):
    return client.get(url(class_id, "grades")).json


@pytest.fixture
def graded(teacher):
    """Ana has 90%, Ben has 50% and Cara has no score."""
    add_student(3, first_name="Cara", last_name="Cruz")
    enroll(CS101, 2, 3)
    teacher.post(url(CS101, "assessments"), json=assessment(weight=1, max_score=100))
    for student, score in ((ANA, 90), (BEN, 50)):
        assert set_score(teacher, student, score).status_code == 200


def set_score(client, student, score):
    return save_score(client, CS101, "Midterm Exam", score, student)


def saved_grades():
    return rows("SELECT * FROM enrollments ORDER BY 1"), rows("SELECT * FROM scores ORDER BY 1, 2")


# ---- One class

def test_the_preview_shows_old_and_new_grades_and_saves_nothing(teacher, graded):
    shown = preview(teacher).json
    assert shown["changes"] == [
        {"student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "percentage": "90.00", "old": "1.50", "new": "1.25", "is_incomplete": False},
        {"student_number": "2099-0002", "first_name": "Ben", "last_name": "Bautista", "percentage": "50.00", "old": "3.00", "new": "5.00", "is_incomplete": False},
    ]
    assert shown["graded_count"] == 2 and shown["is_default"] is False
    assert details(teacher)["minimums"] == SCALE and log() == []


def test_saving_changes_every_grade_and_no_percentage_or_score(teacher, graded):
    before = saved_grades()
    assert save(teacher).json == {"changed": 2}
    assert saved_grades() == before
    record = read_class(teacher)
    assert [(row["percentage"], row["final_grade"]) for row in record["class_records"]] == [("90.00", "1.25"), ("50.00", "5.00"), (None, "INC")]
    assert record["grading_scale"] == details(teacher) == {"minimums": CUSTOM, "school_default": SCALE, "status": "custom", "can_change": True}
    assert set_score(teacher, ANA, 55.25).json["final_grade"] == "3.00"  # a new score uses it too
    assert details(teacher, CS102)["status"] == "default"  # the other class did not change
    [entry] = log()
    assert entry[:3] == ("teacher@g.msuiit.edu.ph", "change_class_scale", "CS101 CS3, 1st Semester 2026-2027")
    old, new = entry[3]["grading_scale"]
    assert old == "1.00 from 98, 1.25 from 92, 1.50 from 86, 1.75 from 80, 2.00 from 74, 2.25 from 68, 2.50 from 62, 2.75 from 56, 3.00 from 50"
    assert new.startswith("1.00 from 95, 1.25 from 90, 1.50 from 85, 1.75 from 80.5") and new.endswith("3.00 from 55.25")
    assert "Ana" not in json.dumps(entry[3]) and "2099" not in json.dumps(entry[3])


def test_the_preview_says_what_is_only_a_grade_so_far(teacher, graded):
    rows("INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) SELECT 1, 'Later', 'x', 'Quiz', '2026-12-01', 10, min(category_id) FROM assessments WHERE class_id = 1 RETURNING id")
    assert [(change["old"], change["new"], change["is_incomplete"]) for change in preview(teacher).json["changes"]] == [("1.50", "1.25", True), ("3.00", "5.00", True)]


def test_learning_outcome_results_do_not_change(teacher, graded):
    before = teacher.get(url(CS101, "outcome_results")).json
    save(teacher)
    assert teacher.get(url(CS101, "outcome_results")).json == before


@pytest.mark.parametrize("position", range(9))
def test_students_just_below_at_and_above_a_new_cutoff(teacher, graded, position):
    cutoff = CUSTOM[position]
    save(teacher)
    grades = ["1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00", "5.00"]
    found = [set_score(teacher, ANA, round(cutoff + change, 2)).json["final_grade"] for change in (-0.01, 0, 0.01)]
    assert found == [grades[position + 1], grades[position], grades[position]]


def test_reset_to_the_school_default(teacher, graded):
    before = read_class(teacher)["class_records"]
    save(teacher)
    shown = preview(teacher, SCALE).json
    assert shown["is_default"] is True and [(change["old"], change["new"]) for change in shown["changes"]] == [("1.25", "1.50"), ("5.00", "3.00")]
    assert save(teacher, SCALE).status_code == 200
    assert details(teacher)["status"] == "default"
    assert read_class(teacher)["class_records"] == before
    assert one("SELECT has_custom_scale FROM classes WHERE id = 1") == (False,)


def change(position, value):
    return [value if i == position else lowest for i, lowest in enumerate(SCALE)]


@pytest.mark.parametrize("minimums,errors", [
    (change(0, 100.01), {"1.00": "Enter a number from 0 to 100"}),
    (change(8, -1), {"3.00": "Enter a number from 0 to 100"}),
    (change(8, 0), {"3.00": "Must be above 0, because 5.00 starts there"}),
    (change(1, 98), {"1.25": "Must be lower than 98, where 1.00 starts"}),
    (change(1, 85), {"1.50": "Must be lower than 85, where 1.25 starts"}),
    (change(4, 81.5), {"2.00": "Must be lower than 80, where 1.75 starts"}),
    (change(2, 86.005), {"1.50": "Use up to two decimals"}),
    (change(3, "80"), {"1.75": "Enter a number from 0 to 100"}),
    (change(3, None), {"1.75": "Enter a number from 0 to 100"}),
    (change(3, True), {"1.75": "Enter a number from 0 to 100"}),
    (change(3, float("nan")), {"1.75": "Enter a number from 0 to 100"}),
    (list(reversed(SCALE)), None), (SCALE[:8], None), (SCALE + [40], None), ("98", None), (None, None), ({}, None),
])
def test_a_broken_scale_is_refused_everywhere(teacher, admin, minimums, errors):
    token = preview(teacher).json["token"]
    answers = [preview(teacher, minimums), save(teacher, minimums, token=token), set_default(admin, minimums)]
    for answer in answers:
        assert answer.status_code == 400
        if errors:
            assert answer.json["errors"] == errors
    assert details(teacher) == {"minimums": SCALE, "school_default": SCALE, "status": "default", "can_change": True} and log() == []


def test_the_widest_and_narrowest_scales_work(teacher):
    for minimums in ([100, 99.99, 99.98, 99.97, 99.96, 99.95, 99.94, 99.93, 99.92], [0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01]):
        assert save(teacher, minimums).status_code == 200
        assert details(teacher)["minimums"] == minimums


def test_only_what_the_preview_showed_can_be_saved(teacher, graded):
    token = preview(teacher).json["token"]
    assert save(teacher, [96, *CUSTOM[1:]], token=token).json["code"] == "preview_changed"
    set_score(teacher, BEN, 90)
    assert save(teacher, token=token).status_code == 409
    assert save(teacher, token="x").status_code == 409
    assert details(teacher)["minimums"] == SCALE and log() == []
    save(teacher)
    assert preview(teacher).json["code"] == "same_scale"


def test_nothing_is_saved_if_one_part_fails(teacher, graded, monkeypatch):
    def broken(*args):
        raise RuntimeError

    token = preview(teacher).json["token"]
    before = read_class(teacher)
    monkeypatch.setattr(grading_scale, "add_to_log", broken)
    assert save(teacher, token=token).status_code == 500
    assert read_class(teacher) == before


# ---- The school default

def test_a_new_default_is_only_for_new_classes(admin, teacher, graded):
    before = read_class(teacher)["class_records"]
    save(teacher, class_id=CS102)
    assert set_default(admin, CUSTOM[:8] + [51]).status_code == 200
    assert read_class(teacher)["class_records"] == before
    assert (details(teacher)["minimums"], details(teacher)["status"]) == (SCALE, "earlier")
    assert details(teacher, CS102)["status"] == "custom"
    added = teacher.post("/api/classes", json=class_form())
    new = details(teacher, added.json["id"])
    assert new["minimums"] == new["school_default"] == CUSTOM[:8] + [51] and new["status"] == "default"
    entry = log()[-1]
    assert entry[:3] == ("admin@g.msuiit.edu.ph", "change_default_scale", "for new classes") and entry[3]["grading_scale"][1].endswith("3.00 from 51")
    assert admin.get("/api/admin/grading_scale").json["earlier_count"] == 1


def test_two_admins_do_not_overwrite_each_other(admin):
    assert set_default(admin, CUSTOM, saved=SCALE).status_code == 200
    assert set_default(admin, [99, *SCALE[1:]], saved=SCALE).status_code == 409
    assert set_default(admin, CUSTOM).status_code == 200 and len(log()) == 1  # nothing new


# ---- The switch

def test_the_switch_never_changes_a_scale_or_grade(admin, teacher, graded):
    save(teacher)
    before = read_class(teacher)["class_records"]
    assert switch(admin, False).status_code == 200
    assert read_class(teacher)["class_records"] == before
    assert details(teacher) == {"minimums": CUSTOM, "school_default": SCALE, "status": "custom", "can_change": False}
    for minimums in (SCALE, [96, *CUSTOM[1:]]):  # resetting changes grades too
        assert preview(teacher, minimums).json["code"] == "scales_switched_off"
        assert save(teacher, minimums, token="x").status_code == 403
    assert admin.get("/api/admin/grading_scale").json["custom_classes"] == [{
        "id": CS101,
        "section_code": "CS3", "course_code": "CS101", "academic_year": "2026-2027", "semester": "1st Semester",
        "course_name": "Programming", "teacher": "Tess Teacher", "minimums": CUSTOM, "status": "custom",
    }]
    switch(admin, False)  # nothing new
    switch(admin, True)
    assert read_class(teacher)["class_records"] == before and save(teacher, SCALE).status_code == 200
    assert [row[1:] for row in log()[1:3]] == [
        ("allow_custom_scales", "by teachers", {"can_customize_scale": ["on", "off"]}),
        ("allow_custom_scales", "by teachers", {"can_customize_scale": ["off", "on"]}),
    ]
    assert switch(admin, "yes").status_code == 400 and switch(admin, None).status_code == 400


def test_an_admin_who_teaches_has_the_same_rule(app, admin):
    own = admin.post("/api/classes", json=class_form(section_code="A1")).json["id"]
    assert save(admin, class_id=own).status_code == 200
    switch(admin, False)
    assert save(admin, SCALE, class_id=own, token="x").status_code == 403


def test_deleted_classes_are_not_listed_and_keep_their_scale(admin, teacher):
    save(teacher)
    teacher.delete(url(CS101), json={"typed_section_code": "CS3"})
    assert admin.get("/api/admin/grading_scale").json["custom_classes"] == []
    teacher.post(url(CS101, "restore"))
    assert details(teacher)["minimums"] == CUSTOM


@pytest.mark.parametrize("can_customize", [True, False])
@pytest.mark.parametrize("include_assessments", [True, False])
def test_duplicating_a_class(admin, teacher, can_customize, include_assessments):
    save(teacher)
    switch(admin, can_customize)
    copy = {"section_code": "CS9", "academic_year": "2026-2027", "semester": "1st Semester", "include_assessments": include_assessments}
    found = details(teacher, teacher.post(url(CS101, "duplicate"), json=copy).json["id"])
    assert (found["minimums"], found["status"]) == ((CUSTOM, "custom") if can_customize else (SCALE, "default"))
    assert details(teacher)["minimums"] == CUSTOM


def test_the_class_list_says_which_scales_are_custom(teacher):
    save(teacher)
    assert {row["course_code"]: row["has_custom_scale"] for row in teacher.get("/api/classes").json["classes"]} == {"CS101": True, "CS102": False}


# ---- At the same time

def at_the_same_time(app, *requests):
    def run(request):
        user_id, send = request
        client = app.test_client()
        client.set_cookie("auth_token", start_session(user_id))
        response = send(client)
        return response.status_code, response.json.get("code")

    with ThreadPoolExecutor(len(requests)) as pool:
        return list(pool.map(run, requests))


def test_a_scale_and_a_score_at_the_same_time(app, teacher, graded):
    """The scale is only saved if the preview is still right."""
    for number in range(10):
        minimums = [100 - number / 10, *CUSTOM[1:]]
        token = preview(teacher, minimums).json["token"]
        score = 60 + number * 3
        saved, _ = at_the_same_time(app, (TEACHER, lambda c: save(c, minimums, token=token)), (TEACHER, lambda c: set_score(c, BEN, score)))
        assert saved in ((200, None), (409, "preview_changed"))
        assert details(teacher)["minimums"][0] == minimums[0] or saved[0] == 409


def test_the_switch_waits_for_a_scale_that_is_being_saved(app, admin, teacher):
    for number in range(10):
        minimums = [99 - number / 10, *SCALE[1:]]
        token = preview(teacher, minimums).json["token"]
        saved, switched = at_the_same_time(app, (TEACHER, lambda c: save(c, minimums, token=token)), (ADMIN, lambda c: switch(c, False)))
        assert switched == (200, None) and saved in ((200, None), (403, "scales_switched_off"))
        actions = [row[1] for row in log()]
        # Never a new scale after the switch was turned off
        assert actions[-2:] == ["change_class_scale", "allow_custom_scales"] or saved[0] == 403
        switch(admin, True)
