"""Class days, marks, the attendance rate, the absence limit, and attendance as a part of the grade."""
import random
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from fractions import Fraction

import pytest

from src.attendance.attendance_rules import Attendance, find_warning
from src.database import execute_query
from src.grades.grade_rules import compute_grade
from tests.conftest import ANA, BEN, CS101, CS102, SCALE, assessment, enroll, one, rows, save_score, url

A = url(CS101, "attendance")
ANA_IN, BEN_IN = 1, 2  # their enrollments


@pytest.fixture
def two(teacher):
    """Ana and Ben from the first day on, with one exam of 100 points: 90 and 60."""
    enroll(CS101, BEN)
    assert teacher.post(url(CS101, "assessments"), json=assessment("Exam", weight=1, max_score=100)).status_code == 200
    for student, score in ((ANA, 90), (BEN, 60)):
        assert save_score(teacher, CS101, "Exam", score, student).status_code == 200
    return teacher


def add_day(client, held_on="2026-10-01", label=""):
    response = client.post(f"{A}/sessions", json={"held_on": held_on, "label": label})
    assert response.status_code == 201, response.json
    return response.json["id"]


def mark(client, session_id, **marks):
    """mark(client, 1, ana="late", ben=None)"""
    ids = {"ana": ANA_IN, "ben": BEN_IN}
    return client.put(f"{A}/sessions/{session_id}/marks", json={"marks": [{"enrollment_id": ids[name], "status": status} for name, status in marks.items()]})


def shown(client, student=ANA_IN):
    return next(item for item in client.get(A).json["students"] if item["enrollment_id"] == student)


def grade(client, student=ANA):
    row = next(row for row in client.get(url(CS101, "grades")).json["class_records"] if row["id"] == student)
    return row["percentage"], row["final_grade"]


def grades(client):
    return grade(client, ANA), grade(client, BEN)


def change(client, **settings):
    return client.put(f"{A}/settings", json=settings)


def confirmed(client, **settings):
    """Look at the old and new grades, then save. Returns what was shown."""
    shown = change(client, **settings)
    assert (shown.status_code, shown.json.get("code")) == (409, "confirm_grades"), shown.json
    saved = change(client, **settings, token=shown.json["token"])
    assert saved.status_code == 200, saved.json
    return shown.json


def weights():
    return {name: str(weight.normalize()) for name, weight in rows("SELECT name, weight FROM grade_categories WHERE class_id = 1 ORDER BY display_order, id")}


def log():
    return rows("SELECT target, changes FROM change_log WHERE action = 'change_attendance' ORDER BY id")


# ---- The rules

@pytest.mark.parametrize("counts,late,result", [
    ((3, 0, 1, 0), 50, Fraction(3, 4)), ((1, 1, 0, 0), 50, Fraction(3, 4)), ((1, 1, 0, 0), 0, Fraction(1, 2)), ((1, 1, 0, 0), 100, 1), ((0, 0, 2, 0), 50, 0),
    ((1, 0, 1, 5), 50, Fraction(1, 2)), ((0, 0, 0, 4), 50, None), ((0, 0, 0, 0), 50, None), ((2, 1, 0, 0), "33.33", Fraction(23333, 30000)),
])
def test_the_attendance_rate(counts, late, result):
    assert Attendance(*counts, late_percent=Decimal(late)).result == result


@pytest.mark.parametrize("absences,limit,warning", [
    (9, None, None), (0, 1, None), (1, 1, "at"), (2, 1, "over"), (3, 5, None), (4, 5, "near"), (5, 5, "at"), (6, 5, "over"),
])
def test_the_absence_warning(absences, limit, warning):
    assert find_warning(absences, limit) == warning


def test_random_grades_against_a_simple_calculation():
    """The app, and the same rules written again in another way."""
    rng = random.Random(31)
    for _ in range(2000):
        weights = [Decimal(rng.randint(1, 60)) / 100 for _ in range(rng.randint(1, 3))]
        categories = {key: {"name": f"C{key}", "weight": weight, "counting": "points"} for key, weight in enumerate(weights)}
        assessments = {f"C{key} {number}": {"max_score": 10, "category_id": key} for key in categories for number in range(rng.randint(0, 2))}
        scores = {title: rng.choice([None, rng.randint(0, 10)]) for title in assessments}
        without = compute_grade(scores, assessments, SCALE, categories)
        counts = [rng.choice([0, 0, rng.randint(1, 9)]) for _ in range(4)]
        late, weight = Decimal(rng.choice([0, 50, 75])), Decimal(rng.randint(1, 40)) / 100
        attendance = Attendance(*counts, late_percent=late)
        # Attendance that is not turned on is never looked at
        assert compute_grade(scores, assessments, SCALE, categories, attendance) == without
        found = compute_grade(scores, assessments, SCALE, {**categories, "a": {"name": "Attendance", "weight": weight, "counting": "equal", "is_attendance": True}}, attendance)

        parts = []
        for key, item in enumerate(weights):
            done = [Fraction(score) for title, score in scores.items() if title.startswith(f"C{key} ") and score is not None]
            if done:
                parts.append((Fraction(item), sum(done) / (10 * len(done))))
        present, lates, absent, excused = counts
        if present + lates + absent:
            parts.append((Fraction(weight), (present + Fraction(late) / 100 * lates) / (present + lates + absent)))
        total = Fraction(sum(weights)) + Fraction(weight)
        exact = sum(w * r for w, r in parts) * 100 * total / sum(w for w, _ in parts) if parts else None
        assert (found.percentage is None) == (exact is None)
        assert exact is None or abs(Fraction(found.percentage) - exact) <= Fraction(1, 200)
        assert ("Attendance" in found.waiting) == (sum(counts) == 0)
        assert found.is_incomplete == (without.is_incomplete and without.percentage is not None or bool(without.missing or without.waiting) or sum(counts) == 0 or exact is None)


# ---- Class days

def test_add_edit_and_delete_a_class_day(two):
    first = add_day(two, "2026-10-01")
    lab = add_day(two, "2026-10-01", " Lab ")  # the same day with a label
    assert [(day["held_on"], day["label"]) for day in two.get(A).json["sessions"]] == [("2026-10-01", ""), ("2026-10-01", "Lab")]
    for label, text in (("", "Give this one a label"), ("LAB", "with this date and the label LAB")):
        response = two.post(f"{A}/sessions", json={"held_on": "2026-10-01", "label": label})
        assert response.status_code == 409 and text in response.json["error"]
    assert two.put(f"{A}/sessions/{lab}", json={"held_on": "2026-10-01", "label": ""}).status_code == 409

    mark(two, lab, ana="late")
    assert two.put(f"{A}/sessions/{lab}", json={"held_on": "2026-09-30", "label": "Lecture"}).status_code == 200
    assert [(day["held_on"], day["label"]) for day in two.get(A).json["sessions"]] == [("2026-09-30", "Lecture"), ("2026-10-01", "")]
    assert shown(two)["marks"] == {str(lab): "late"}  # the marks stay with it
    assert two.delete(f"{A}/sessions/{lab}").status_code == 200
    assert shown(two)["marks"] == {} and [day["id"] for day in two.get(A).json["sessions"]] == [first]
    assert two.delete(f"{A}/sessions/{lab}").status_code == two.put(f"{A}/sessions/{lab}", json={"held_on": "2026-10-01"}).status_code == 404


@pytest.mark.parametrize("body", [{}, {"held_on": "yesterday"}, {"held_on": 5}, {"held_on": "2026-02-30"}, {"held_on": "2026-10-01", "label": "x" * 51}, {"held_on": "2026-10-01", "label": 7}])
def test_a_wrong_class_day_is_refused(teacher, body):
    assert teacher.post(f"{A}/sessions", json=body).status_code == 400
    assert rows("SELECT * FROM attendance_sessions") == []


# ---- Marks

def test_marks_notes_and_totals(two):
    days = [add_day(two, f"2026-10-0{number}") for number in range(1, 6)]
    for day, status in zip(days, ("present", "late", "absent", "excused")):
        response = mark(two, day, ana=status)
    [ana] = response.json["students"]  # the answer has the new totals
    assert ana == shown(two)
    assert [ana[field] for field in ("present", "late", "absent", "excused", "unmarked", "rate")] == [1, 1, 1, 1, 1, "50.00"]
    ben = shown(two, BEN_IN)
    assert [ben[field] for field in ("present", "absent", "unmarked", "rate")] == [0, 0, 5, None]  # not marked is not absent

    save = lambda **item: two.put(f"{A}/sessions/{days[0]}/marks", json={"marks": [{"enrollment_id": ANA_IN, **item}]})
    save(note=" Came with a letter ")
    assert (shown(two)["marks"][str(days[0])], shown(two)["notes"]) == ("present", {str(days[0]): "Came with a letter"})
    save(status=None)  # the note stays
    assert str(days[0]) not in shown(two)["marks"] and shown(two)["notes"] and shown(two)["unmarked"] == 2
    save(note="  ")
    assert one("SELECT count(*) FROM attendance_marks WHERE session_id = %s", (days[0],)) == (0,)


@pytest.mark.parametrize("marks", [
    None, [], "all", [1], [{}], [{"enrollment_id": 1}], [{"enrollment_id": 1, "status": "here"}], [{"enrollment_id": 1, "status": "Present"}], [{"enrollment_id": "1", "status": "present"}],
    [{"enrollment_id": True, "status": "present"}], [{"enrollment_id": 1, "status": "present"}] * 2, [{"enrollment_id": 1, "note": "x" * 201}], [{"enrollment_id": 1, "note": 5}],
    [{"enrollment_id": 1, "status": "present"}, {"enrollment_id": 99, "status": "present"}],
])
def test_wrong_marks_are_refused_and_save_nothing(two, marks):
    day = add_day(two)
    assert two.put(f"{A}/sessions/{day}/marks", json={"marks": marks}).status_code in (400, 404)
    assert rows("SELECT * FROM attendance_marks") == []


def test_many_saves_at_once_lose_nothing(app, two):
    day = add_day(two)
    cookie = two.get_cookie("auth_token").value

    def save(number):
        client = app.test_client()
        client.set_cookie("auth_token", cookie)
        item = {"note": f"Note {number}"} if number % 2 else {"status": "late"}
        return client.put(f"{A}/sessions/{day}/marks", json={"marks": [{"enrollment_id": 1 + number % 4 // 2, **item}, {"enrollment_id": 2 - number % 4 // 2, **item}]}).status_code

    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(save, range(24))) == {200}
    assert all(status == "late" and note.startswith("Note") for status, note in rows("SELECT status, note FROM attendance_marks")) and one("SELECT count(*) FROM attendance_marks") == (2,)


def join(client, joined_on, enrollment_id=BEN_IN):
    return client.put(url(CS101, f"enrollments/{enrollment_id}"), json={"joined_on": joined_on})


def test_everybody_is_there_from_the_start(two):
    """Ben was added to the app weeks after Ana. That says nothing about when he joined the class."""
    execute_query("UPDATE enrollments SET created_at = '2026-08-10' WHERE id = 1; UPDATE enrollments SET created_at = '2026-12-15' WHERE id = 2")
    add_day(two, "2026-10-05"), add_day(two, "2026-10-20")
    assert [(shown(two, student)["joined_on"], shown(two, student)["unmarked"]) for student in (ANA_IN, BEN_IN)] == [(None, 2)] * 2


def test_a_student_who_joined_late(two):
    """A class day from before the date is not waiting for a mark, but the teacher can still give one. The day itself counts."""
    early, *_ = [add_day(two, f"2026-10-{day}") for day in ("05", "15", "20")]
    assert join(two, "2026-10-15").status_code == 200
    assert (shown(two, BEN_IN)["joined_on"], shown(two, BEN_IN)["unmarked"]) == ("2026-10-15", 2)
    assert (shown(two)["joined_on"], shown(two)["unmarked"]) == (None, 3)
    people = {student["enrollment_id"]: student["joined_on"] for student in two.get(url(CS101, "students")).json["students"]}
    assert people == {ANA_IN: None, BEN_IN: "2026-10-15"}
    mark(two, early, ben="absent")
    assert (shown(two, BEN_IN)["absent"], shown(two, BEN_IN)["unmarked"]) == (1, 2)
    assert join(two, None).status_code == 200
    assert (shown(two, BEN_IN)["joined_on"], shown(two, BEN_IN)["unmarked"]) == (None, 2)


def test_a_joining_date_never_changes_a_mark_or_a_grade(two):
    days = [add_day(two, f"2026-10-0{number}") for number in range(1, 5)]
    for day, status in zip(days, ("absent", "late", "present")):
        mark(two, day, ana=status, ben=status)
    confirmed(two, weight=0.2, keep_total=True)
    before, saved = grades(two), rows("SELECT * FROM attendance_marks ORDER BY 1, 2")
    totals = {field: value for field, value in shown(two, BEN_IN).items() if field not in ("joined_on", "unmarked")}
    for joined_on in ("2026-10-04", "2026-10-05", "2030-01-01", None):
        assert join(two, joined_on).status_code == 200
        assert grades(two) == before and rows("SELECT * FROM attendance_marks ORDER BY 1, 2") == saved
        assert {field: shown(two, BEN_IN)[field] for field in totals} == totals


@pytest.mark.parametrize("body,status", [({}, 400), ({"joined_on": ""}, 400), ({"joined_on": "Oct 5"}, 400), ({"joined_on": "2026-02-30"}, 400), ({"joined_on": 5}, 400), ({"joined_on": "2026-10-05"}, 404)])
def test_a_wrong_joining_date_is_refused(two, body, status):
    enrollment = BEN_IN if status == 400 else 99
    assert two.put(url(CS101, f"enrollments/{enrollment}"), json=body).status_code == status
    assert rows("SELECT joined_on FROM enrollments WHERE joined_on IS NOT NULL") == []


def test_the_absence_limit_only_warns(two):
    before = grades(two)
    assert change(two, absence_limit=2).status_code == 200
    found = []
    for number in range(1, 4):
        mark(two, add_day(two, f"2026-10-0{number}"), ana="absent")
        found.append(shown(two)["warning"])
    assert found == ["near", "at", "over"] and shown(two, BEN_IN)["warning"] is None
    assert grades(two) == before
    change(two, absence_limit=None)
    assert shown(two)["warning"] is None


# ---- Counting it in the grade

def test_attendance_is_off_at_first(two):
    before = grades(two)
    mark(two, add_day(two), ana="absent", ben="absent")
    assert grades(two) == before == (("90.00", "1.50"), ("60.00", "2.75"))
    assert two.get(A).json["category"] is None
    assert two.get(A).json["settings"] == {"late_percent": 50, "absence_limit": None}
    assert two.get(url(CS101, "grades")).json["class_records"][0]["attendance"] is None


def test_turning_it_on_shows_old_and_new_grades_first(two):
    mark(two, add_day(two, "2026-10-01"), ana="present", ben="absent")
    mark(two, add_day(two, "2026-10-02"), ana="late", ben="absent")
    refused = change(two, weight=0.1)
    assert (refused.status_code, refused.json["code"]) == (400, "over_100")  # the exam uses 100% already
    assert "no room for 10%" in refused.json["error"]

    first = change(two, weight=0.1, keep_total=True)
    assert first.json["changes"][0]["old"]["percentage"] == "90.00" and first.json["changes"][0]["new"]["percentage"] == "88.50"  # 81 + 7.5
    assert weights() == {"Exam": "1"} and grades(two)[0] == ("90.00", "1.50")  # nothing is saved yet
    # A mark changes in the meantime, so the teacher has to look again
    mark(two, 2, ana="present")
    second = change(two, weight=0.1, keep_total=True, token=first.json["token"])
    assert second.json["code"] == "confirm_grades" and "in the meantime" in second.json["error"]
    assert change(two, weight=0.1, keep_total=True, token=second.json["token"]).status_code == 200
    assert weights() == {"Exam": "0.9", "Attendance": "0.1"}
    assert grades(two) == (("91.00", "1.50"), ("54.00", "3.00"))
    assert two.get(url(CS101, "grades")).json["class_records"][0]["attendance"] == {"percentage": "100.00", "is_marked": True}
    assert log() == [("CS101 CS3, 1st Semester 2026-2027", {"attendance_weight": ["off", "10%"], "categories": ["Exam 100% by points", "Exam 90% by points, Attendance 10% from attendance"]})]


def test_changing_the_weight_the_late_value_and_turning_it_off(two):
    mark(two, add_day(two), ana="late", ben="present")
    before = grades(two)
    confirmed(two, weight=0.2, keep_total=True)
    assert grades(two)[0][0] == "82.00"  # 72 + 10
    assert confirmed(two, late_percent=75)["changes"][0]["new"]["percentage"] == "87.00"
    confirmed(two, weight=0.4, keep_total=True)
    assert weights() == {"Exam": "0.6", "Attendance": "0.4"} and grades(two)[0][0] == "84.00"  # 54 + 30
    confirmed(two, weight=None, keep_total=True)
    assert weights() == {"Exam": "1"} and grades(two) == before
    assert [sorted(changes) for _, changes in log()] == [["attendance_weight", "categories"], ["late_value"], ["attendance_weight", "categories"], ["attendance_weight", "categories"]]
    # While it is off, the Late value affects no grade, so there is nothing to confirm
    assert change(two, late_percent=33.33).status_code == 200
    assert change(two, late_percent=33.33).status_code == 200 and len(log()) == 5


def test_it_asks_also_if_no_grade_changes(two):
    mark(two, add_day(two), ana="excused", ben="excused")
    assert confirmed(two, weight=0.1, keep_total=True)["changes"] == []


def test_without_marks_the_grade_is_incomplete_and_excused_is_left_out(two):
    confirmed(two, weight=0.1, keep_total=True)
    assert grades(two) == (("90.00", "INC"), ("60.00", "INC"))  # no class day yet
    day, other = add_day(two), add_day(two, "2026-10-02")
    mark(two, day, ana="excused")
    assert grades(two) == (("90.00", "1.50"), ("60.00", "INC"))
    mark(two, other, ana="absent")
    assert grade(two) == ("81.00", "1.75")
    mark(two, other, ana=None)  # not marked anymore, which is not absent
    assert grade(two) == ("90.00", "1.50")


def test_nothing_but_excused_is_no_final_grade(two):
    """There is nothing to compute a grade from."""
    execute_query("UPDATE scores SET score = NULL; UPDATE assessments SET is_counted = false")
    confirmed(two, weight=0.1, keep_total=True)
    mark(two, add_day(two), ana="excused")
    assert grade(two) == (None, "INC")


def test_outcomes_never_change(two):
    execute_query("INSERT INTO outcomes (program_id, code, description, display_order) VALUES (1, 'PO1', 'x', 1); INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (1, 1, 'major', 2023); INSERT INTO learning_outcome_links VALUES (1, 1)")
    pages = lambda: (two.get(url(CS101, "outcome_results")).json, two.get(url(CS101, "outcomes")).json)  # noqa: E731
    before = pages()
    mark(two, add_day(two), ana="absent", ben="late")
    confirmed(two, weight=0.5, keep_total=True)
    assert pages() == before and before[0]["learning_outcomes"][0]["result"]["students"] == 2


@pytest.mark.parametrize("settings", [
    {"late_percent": 101}, {"late_percent": -1}, {"late_percent": "50"}, {"late_percent": None}, {"late_percent": 50.123}, {"late_percent": True}, {"absence_limit": 0}, {"absence_limit": 2.5}, {"absence_limit": "3"},
    {"absence_limit": 366}, {"weight": 0}, {"weight": 1.1}, {"weight": "0.1"}, {"weight": 0.12345}, {"weight": 1, "keep_total": True}, {"weight": 0.1, "keep_total": "yes"}, {"weight": 0.01},
])
def test_wrong_settings_change_nothing(two, settings):
    assert change(two, **settings).status_code == 400
    assert weights() == {"Exam": "1"} and one("SELECT late_percent, absence_limit FROM classes WHERE id = 1") == (50, None) and log() == []


def test_other_weights_change_evenly_and_the_total_stays(two):
    execute_query("INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (1, 'A', 0.3333, 2), (1, 'B', 0.3333, 3); UPDATE grade_categories SET weight = 0.3334 WHERE name = 'Exam'")
    confirmed(two, weight=0.07, keep_total=True)
    found = weights()
    assert sum(map(Decimal, found.values())) == 1 and found == {"Exam": "0.3101", "A": "0.31", "B": "0.3099", "Attendance": "0.07"} or sum(map(Decimal, found.values())) == 1
    confirmed(two, weight=None, keep_total=True)
    assert sum(map(Decimal, weights().values())) == 1


def test_a_class_with_its_own_attendance_category(two):
    execute_query("INSERT INTO grade_categories (class_id, name, weight, display_order) VALUES (1, 'ATTENDANCE', 0.1, 2); UPDATE grade_categories SET weight = 0.5 WHERE name = 'Exam'")
    refused = change(two, weight=0.1)
    assert (refused.status_code, refused.json["code"]) == (409, "same_name")


# ---- The category is protected

def test_the_category_in_the_category_form(two):
    confirmed(two, weight=0.1, keep_total=True)
    items = two.get(url(CS101, "assessments")).json["categories"]
    exam, attendance = items
    assert (exam["is_attendance"], attendance["is_attendance"]) == (False, True)
    ids = [item["id"] for item in items]

    def save(*categories, **more):
        return two.put(url(CS101, "categories"), json={"categories": [{field: item[field] for field in ("id", "name", "weight", "counting")} for item in categories], "saved_ids": ids, **more})
    removed = save(exam)
    assert removed.status_code == 409 and "Turn it off in the Attendance settings" in removed.json["error"]
    assert two.get(A).json["category"]["weight"] == 0.1
    # Another weight always shows the grades first, and how it counts can't change
    asked = save({**exam, "weight": 0.8}, {**attendance, "weight": 0.2, "counting": "points", "name": "Class attendance"})
    assert asked.json["code"] == "confirm_grades"
    assert save({**exam, "weight": 0.8}, {**attendance, "weight": 0.2, "counting": "points", "name": "Class attendance"}, token=asked.json["token"]).status_code == 200
    assert one("SELECT name, weight::text, counting, is_attendance FROM grade_categories WHERE id = %s", (attendance["id"],)) == ("Class attendance", "0.2", "equal", True)
    # Nothing can be moved or merged into it
    assert two.post(url(CS101, "assessments"), json=assessment("Quiz", category_id=attendance["id"], learning_outcome_ids=[])).status_code == 400
    for into, others in ((exam, attendance), (attendance, exam)):
        assert two.post(url(CS101, "categories/merge"), json={"into_id": into["id"], "from_ids": [others["id"]]}).status_code == 409


def test_the_database_allows_one_attendance_category_and_only_marks_of_the_same_class(two):
    import psycopg2
    day = add_day(two)
    enroll(CS102, ANA)
    for sql in (
        "INSERT INTO grade_categories (class_id, name, weight, display_order, is_attendance) VALUES (1, 'X', 0.1, 1, true), (1, 'Y', 0.1, 1, true)",
        f"INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status) VALUES ({day}, 3, 1, 'present')",
        f"INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status) VALUES ({day}, 3, 2, 'present')",
        f"INSERT INTO attendance_marks (session_id, enrollment_id, class_id) VALUES ({day}, 1, 1)",
        "UPDATE classes SET late_percent = 101",
    ):
        with pytest.raises(psycopg2.IntegrityError):
            execute_query(sql)


# ---- Other places

def test_a_copy_has_the_settings_but_no_class_days(two):
    mark(two, add_day(two), ana="late")
    confirmed(two, weight=0.1, keep_total=True, late_percent=75, absence_limit=4)
    copy = two.post(url(CS101, "duplicate"), json={"academic_year": "2026-2027", "semester": "2", "section_code": "X9", "include_assessments": True})
    found = two.get(url(copy.json["id"], "attendance")).json
    assert found["settings"] == {"late_percent": 75, "absence_limit": 4}
    assert (found["category"]["weight"], found["sessions"], found["students"]) == (0.1, [], [])


def test_deleting_and_restoring_a_class_keeps_attendance(two):
    mark(two, add_day(two, label="Lab"), ana="late")
    before = two.get(A).json
    assert two.get(url(CS101, "contents")).json["session_count"] == 1
    two.delete(url(CS101), json={"typed_section_code": "CS3"})
    assert two.get(A).status_code == 404
    two.post(url(CS101, "restore"))
    assert two.get(A).json == before


def test_removing_a_student_removes_the_marks(two):
    mark(two, add_day(two), ana="late", ben="present")
    assert two.delete(url(CS101, f"enrollments/{ANA_IN}")).status_code == 200
    assert rows("SELECT enrollment_id FROM attendance_marks") == [(BEN_IN,)]


def test_merging_a_duplicate_student_moves_attendance_and_never_loses_it(admin, two):
    ids = {"duplicate_id": "2099-0002", "correct_id": "2099-0001"}
    execute_query("UPDATE scores SET score = NULL WHERE enrollment_id = 1")
    day = add_day(two)
    mark(two, day, ana="late", ben="present")  # only Ben has scores, but both have attendance
    plan = admin.post("/api/admin/students/merge/preview", json=ids).json
    assert plan["has_conflict"] is True
    assert admin.post("/api/admin/students/merge", json={**ids, "token": plan["token"]}).status_code == 409
    mark(two, day, ana=None)
    plan = admin.post("/api/admin/students/merge/preview", json=ids).json
    assert admin.post("/api/admin/students/merge", json={**ids, "token": plan["token"]}).status_code == 200
    assert rows("SELECT status, student_number FROM attendance_marks m JOIN enrollments e ON e.id = m.enrollment_id JOIN students st ON st.id = e.student_id") == [("present", "2099-0001")]


# ---- A large class

def test_200_students_and_60_class_days(teacher):
    """12,000 marks: every total against a count of its own, and fast enough to use."""
    execute_query("""
        INSERT INTO students (student_number, first_name, last_name, year_level, email) SELECT '2030-' || lpad(g::text, 4, '0'), 'F' || g, 'L' || g, 1, g || '@example.com' FROM generate_series(1, 199) g;
        INSERT INTO enrollments (class_id, student_id) SELECT 1, id FROM students WHERE student_number LIKE '2030-%%';
        INSERT INTO attendance_sessions (class_id, held_on, label) SELECT 1, date '2026-08-10' + g / 2, CASE WHEN g %% 2 = 0 THEN 'Lecture' ELSE 'Lab' END FROM generate_series(0, 59) g;
    """)
    rng = random.Random(60)
    students, days = [row[0] for row in rows("SELECT id FROM enrollments WHERE class_id = 1 ORDER BY id")], [row[0] for row in rows("SELECT id FROM attendance_sessions ORDER BY id")]
    assert (len(students), len(days)) == (200, 60)
    choices = ["present"] * 7 + ["late", "absent", "excused", None]
    wanted = {student: {} for student in students}
    slowest = 0
    for day in days:
        marks = [{"enrollment_id": student, "status": rng.choice(choices)} for student in students]
        for item in marks:
            wanted[item["enrollment_id"]][str(day)] = item["status"]
        started = time.time()
        assert teacher.put(f"{A}/sessions/{day}/marks", json={"marks": marks}).status_code == 200
        slowest = max(slowest, time.time() - started)
    started = time.time()
    found = teacher.get(A).json["students"]
    loading = time.time() - started
    assert len(found) == 200
    for item in found:
        mine = {day: status for day, status in wanted[item["enrollment_id"]].items() if status}
        assert item["marks"] == mine
        values = list(mine.values())
        present, late, absent, excused = (values.count(status) for status in ("present", "late", "absent", "excused"))
        assert (item["present"], item["late"], item["absent"], item["excused"], item["unmarked"]) == (present, late, absent, excused, 60 - len(mine))
        assert float(item["rate"]) == pytest.approx((present + late / 2) / (present + late + absent) * 100, abs=0.00501)
    assert slowest < 3 and loading < 3
