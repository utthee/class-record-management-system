"""The grading scale of each class, the school default, and the switch for custom scales."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.database import FetchMode, execute_query
from src.utils import grading_scale
from src.utils.sessions import start_session
from tests.conftest import ADMIN, CS101, CS102, SCALE, TEACHER, assessment, one

CUSTOM = [95, 90, 85, 80.5, 75, 70, 65, 60, 55.25]


def rows(query, params=()):
    return execute_query(query, params, FetchMode.ALL)


def log():
    return rows("SELECT changed_by, action, target, changes FROM change_log ORDER BY id")


def details(client, section=CS101):
    return client.get("/api/section/details", query_string=section).json["grading_scale"]


def preview(client, minimums=CUSTOM, section=CS101):
    return client.post("/api/section/grading_scale/preview", json={**section, "minimums": minimums})


def save(client, minimums=CUSTOM, section=CS101, token=None):
    token = token or preview(client, minimums, section).json.get("token")
    return client.put("/api/section/grading_scale", json={**section, "minimums": minimums, "token": token})


def switch(client, can_customize):
    return client.put("/api/admin/grading_scale/custom", json={"can_customize": can_customize})


def set_default(client, minimums, saved=None):
    saved = saved or client.get("/api/admin/grading_scale").json["minimums"]
    return client.put("/api/admin/grading_scale", json={"minimums": minimums, "saved_minimums": saved})


def class_record(client, section=CS101):
    return client.get("/api/class_record", query_string=section).json


@pytest.fixture
def graded(teacher):
    """Ana has 90%, Ben has 50% and Cara has no score."""
    execute_query("INSERT INTO students VALUES ('2099-0003', 'Cara', 'Cruz', 3, 'BSCS', 'cara@example.com')")
    execute_query("INSERT INTO enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1), ('2099-0003', 'CS3', 'CS101', '2026-2027', 1)")
    teacher.post("/api/section/assessments/add", json=assessment(weight=1, max_score=100))
    for student, score in (("2099-0001", 90), ("2099-0002", 50)):
        assert set_score(teacher, student, score).status_code == 200


def set_score(client, student, score):
    return client.put("/api/v2/class_record", json={**CS101, "student_id": student, "asmtId": "Midterm Exam", "asmtScore": score})


def saved_grades():
    return rows("SELECT student_id, subject_code, grade FROM enrolls ORDER BY 1, 2"), rows("SELECT * FROM takes ORDER BY 1, 2")


# ---- One class

def test_the_preview_shows_old_and_new_grades_and_saves_nothing(teacher, graded):
    shown = preview(teacher).json
    assert shown["changes"] == [
        {"student_id": "2099-0001", "first_name": "Ana", "last_name": "Aquino", "percentage": "90.00", "old": "1.50", "new": "1.25"},
        {"student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista", "percentage": "50.00", "old": "3.00", "new": "5.00"},
    ]
    assert shown["graded_count"] == 2 and shown["is_default"] is False
    assert details(teacher)["minimums"] == SCALE and log() == []


def test_saving_changes_every_grade_and_no_percentage_or_score(teacher, graded):
    before = saved_grades()
    assert save(teacher).json == {"changed": 2}
    assert saved_grades() == before
    record = class_record(teacher)
    assert [(row["percentage"], row["final_grade"]) for row in record["class_records"]] == [("90.00", "1.25"), ("50.00", "5.00"), (None, None)]
    assert record["grading_scale"] == details(teacher) == {"minimums": CUSTOM, "school_default": SCALE, "status": "custom", "can_change": True}
    assert set_score(teacher, "2099-0001", 55.25).json["final_grade"] == "3.00"  # a new score uses it too
    assert details(teacher, CS102)["status"] == "default"  # the other class did not change
    [entry] = log()
    assert entry[:3] == ("teacher@g.msuiit.edu.ph", "change_class_scale", "CS101 CS3, 1st Semester 2026-2027")
    old, new = entry[3]["grading_scale"]
    assert old == "1.00 from 98, 1.25 from 92, 1.50 from 86, 1.75 from 80, 2.00 from 74, 2.25 from 68, 2.50 from 62, 2.75 from 56, 3.00 from 50"
    assert new.startswith("1.00 from 95, 1.25 from 90, 1.50 from 85, 1.75 from 80.5") and new.endswith("3.00 from 55.25")
    assert "Ana" not in json.dumps(entry[3]) and "2099" not in json.dumps(entry[3])


def test_learning_outcome_results_do_not_change(teacher, graded):
    before = teacher.get("/api/achievements", query_string=CS101).json
    save(teacher)
    assert teacher.get("/api/achievements", query_string=CS101).json == before


@pytest.mark.parametrize("position", range(9))
def test_students_just_below_at_and_above_a_new_cutoff(teacher, graded, position):
    cutoff = CUSTOM[position]
    save(teacher)
    grades = ["1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00", "5.00"]
    found = [set_score(teacher, "2099-0001", round(cutoff + change, 2)).json["final_grade"] for change in (-0.01, 0, 0.01)]
    assert found == [grades[position + 1], grades[position], grades[position]]


def test_reset_to_the_school_default(teacher, graded):
    before = class_record(teacher)["class_records"]
    save(teacher)
    shown = preview(teacher, SCALE).json
    assert shown["is_default"] is True and [(change["old"], change["new"]) for change in shown["changes"]] == [("1.25", "1.50"), ("5.00", "3.00")]
    assert save(teacher, SCALE).status_code == 200
    assert details(teacher)["status"] == "default"
    assert class_record(teacher)["class_records"] == before
    assert one("SELECT has_custom_scale FROM section WHERE subject_code = 'CS101'") == (False,)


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
    set_score(teacher, "2099-0002", 90)
    assert save(teacher, token=token).status_code == 409
    assert save(teacher, token="x").status_code == 409
    assert details(teacher)["minimums"] == SCALE and log() == []
    save(teacher)
    assert preview(teacher).json["code"] == "same_scale"


def test_nothing_is_saved_if_one_part_fails(teacher, graded, monkeypatch):
    def broken(*args):
        raise RuntimeError

    token = preview(teacher).json["token"]
    before = class_record(teacher)
    monkeypatch.setattr(grading_scale, "add_to_log", broken)
    assert save(teacher, token=token).status_code == 500
    assert class_record(teacher) == before


# ---- The school default

def test_a_new_default_is_only_for_new_classes(admin, teacher, graded):
    before = class_record(teacher)["class_records"]
    save(teacher, section=CS102)
    assert set_default(admin, CUSTOM[:8] + [51]).status_code == 200
    assert class_record(teacher)["class_records"] == before
    assert (details(teacher)["minimums"], details(teacher)["status"]) == (SCALE, "earlier")
    assert details(teacher, CS102)["status"] == "custom"
    form = {
        "sectionCodeValue": "NEW", "subjectCodeValue": "CS101", "subjectNameValue": "Programming", "academicYearValue": "2026-2027",
        "semesterValue": "1", "learningOutcomeValues": ["One"],
    }
    assert teacher.post("/api/section", json=form).status_code == 201
    new = details(teacher, {**CS101, "section_code": "NEW"})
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
    before = class_record(teacher)["class_records"]
    assert switch(admin, False).status_code == 200
    assert class_record(teacher)["class_records"] == before
    assert details(teacher) == {"minimums": CUSTOM, "school_default": SCALE, "status": "custom", "can_change": False}
    for minimums in (SCALE, [96, *CUSTOM[1:]]):  # resetting changes grades too
        assert preview(teacher, minimums).json["code"] == "scales_switched_off"
        assert save(teacher, minimums, token="x").status_code == 403
    assert admin.get("/api/admin/grading_scale").json["custom_classes"] == [{
        "section_code": "CS3", "subject_code": "CS101", "academic_year": "2026-2027", "semester": "1st Semester",
        "subject_name": "Programming", "teacher": "Tess Teacher", "minimums": CUSTOM, "status": "custom",
    }]
    switch(admin, False)  # nothing new
    switch(admin, True)
    assert class_record(teacher)["class_records"] == before and save(teacher, SCALE).status_code == 200
    assert [row[1:] for row in log()[1:3]] == [
        ("allow_custom_scales", "by teachers", {"can_customize_scale": ["on", "off"]}),
        ("allow_custom_scales", "by teachers", {"can_customize_scale": ["off", "on"]}),
    ]
    assert switch(admin, "yes").status_code == 400 and switch(admin, None).status_code == 400


def test_an_admin_who_teaches_has_the_same_rule(app, admin):
    execute_query("INSERT INTO section VALUES ('A1', 'OWN', 'Own', '2026-2027', 1, 3)")
    own = {**CS101, "section_code": "A1", "subject_code": "OWN"}
    assert save(admin, section=own).status_code == 200
    switch(admin, False)
    assert save(admin, SCALE, section=own, token="x").status_code == 403


def test_deleted_classes_are_not_listed_and_keep_their_scale(admin, teacher):
    save(teacher)
    teacher.delete("/api/section", json={**CS101, "typed_section_code": "CS3"})
    assert admin.get("/api/admin/grading_scale").json["custom_classes"] == []
    teacher.post("/api/section/restore", json=CS101)
    assert details(teacher)["minimums"] == CUSTOM


@pytest.mark.parametrize("can_customize", [True, False])
@pytest.mark.parametrize("include_asmts", [True, False])
def test_duplicating_a_class(admin, teacher, can_customize, include_asmts):
    save(teacher)
    switch(admin, can_customize)
    copy = {"new_section_code": "CS9", "new_academic_year": "2026-2027", "new_semester": "1st Semester", "include_asmts": include_asmts}
    assert teacher.post("/api/section/duplicate", json={**CS101, **copy}).status_code == 200
    found = details(teacher, {**CS101, "section_code": "CS9"})
    assert (found["minimums"], found["status"]) == ((CUSTOM, "custom") if can_customize else (SCALE, "default"))
    assert details(teacher)["minimums"] == CUSTOM


def test_the_class_list_says_which_scales_are_custom(teacher):
    save(teacher)
    assert {row["subject_code"]: row["has_custom_scale"] for row in teacher.get("/api/section").json["subjects"]} == {"CS101": True, "CS102": False}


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
        saved, _ = at_the_same_time(app, (TEACHER, lambda c: save(c, minimums, token=token)), (TEACHER, lambda c: set_score(c, "2099-0002", score)))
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
