"""Weighted categories: their weights, moving and merging, work that is not counted, and the classes from before them."""
import random
from decimal import Decimal
from fractions import Fraction

import psycopg2
import pytest

from src.database import execute_query
from src.grades.class_grades import all_classes, read_grades
from src.grades.grade_rules import compute_grade, find_shares
from src.grades.model import get_outcome_results
from tests.conftest import ANA, BEN, SCALE, assessment, class_form, enroll, one, one_each, rows, save_score, url
from tests.test_migrations import newest, query_dicts, run  # noqa: F401 (newest is a fixture)
from tests.test_class_grades import together

SUGGESTED = [("Quizzes", 0.25, "points"), ("Projects", 0.25, "points"), ("Midterm exam", 0.2, "points"), ("Final exam", 0.3, "points")]
NUMBERS = [Decimal(number) for number in SCALE]


def log(action):
    return rows("SELECT target, changes FROM change_log WHERE action = %s ORDER BY id", (action,))


def work(client, class_id):
    return client.get(url(class_id, "assessments")).json


def categories(client, class_id):
    return {item["name"]: item["id"] for item in work(client, class_id)["categories"]}


def shown(client, class_id):
    return [(item["name"], item["weight"], item["counting"]) for item in work(client, class_id)["categories"]]


def add(client, class_id, title, category, **changes):
    return client.post(url(class_id, "assessments"), json=assessment(title, learning_outcome_ids=[], category_id=categories(client, class_id)[category], **changes))


def edit(client, class_id, title, **changes):
    saved = next(item for item in work(client, class_id)["assessments"] if item["title"] == title)
    body = {**saved, "learning_outcome_ids": saved["learning_outcome_ids"] or [], **changes}
    return client.put(url(class_id, f"assessments/{saved['id']}"), json=body)


def grades(client, class_id):
    return {row["student_number"][-1]: (row["percentage"], row["grade_so_far"] if row["is_incomplete"] else row["final_grade"], row["is_incomplete"]) for row in client.get(url(class_id, "grades")).json["class_records"]}


def put(client, class_id, changes, **more):
    """Save the categories. changes are {name: {...}} on top of the saved ones. None removes one, and a new name adds one."""
    now = work(client, class_id)["categories"]
    names = {item["name"] for item in now}
    wanted = [{**item, **changes.get(item["name"], {})} for item in now if changes.get(item["name"], {}) is not None]
    wanted += [{"name": name, "counting": "points", **values} for name, values in changes.items() if values and name not in names]
    return client.put(url(class_id, "categories"), json={"categories": wanted, "saved_ids": [item["id"] for item in now], **more})


def confirmed(send):
    """Send again with the token of the preview. send(**more) does the request."""
    answer = send()
    assert (answer.status_code, answer.json["code"]) == (409, "confirm_grades"), answer.json
    return send(token=answer.json["token"])


@pytest.fixture
def new(teacher):
    """A class from the app, with Ana and Ben."""
    class_id = teacher.post("/api/classes", json=class_form(section_code="NEW")).json["id"]
    enroll(class_id, ANA, BEN)
    return class_id


@pytest.fixture
def scored(teacher, new):
    """Quiz 1 (90%) and Quiz 2 (50%) in Quizzes, Midterm (80%) and Final (70%) for Ana. Projects is gone and Final exam is 55%."""
    put(teacher, new, {"Projects": None, "Final exam": {"weight": 0.55}})
    for title, category, top, score in (("Quiz 1", "Quizzes", 10, 9), ("Quiz 2", "Quizzes", 40, 20), ("Midterm", "Midterm exam", 100, 80), ("Final", "Final exam", 100, 70)):
        assert add(teacher, new, title, category, max_score=top).status_code == 200
        save_score(teacher, new, title, score)
    return new


# ---- What a class starts with, and how it is graded

def test_new_classes_start_with_the_suggestions(teacher, new):
    assert shown(teacher, new) == SUGGESTED


def test_an_assessment_is_in_a_category_of_its_class(teacher, new):
    ids = categories(teacher, new)
    assert add(teacher, new, "Quiz 1", "Quizzes").status_code == 200
    [item] = work(teacher, new)["assessments"]
    assert (item["category_id"], item["share"], item["is_counted"], "weight" in item) == (ids["Quizzes"], 0.25, True, False)
    other = teacher.post("/api/classes", json=class_form(section_code="OTHER")).json["id"]
    for class_id, wrong in ((new, None), (new, 999), (new, "1"), (new, True), (other, ids["Quizzes"])):
        assert teacher.post(url(class_id, "assessments"), json=assessment("X", category_id=wrong, learning_outcome_ids=[])).json["message"] == "Choose a category from the list."


def test_by_points_and_equally(teacher, new):
    add(teacher, new, "Quiz 1", "Quizzes", max_score=10)
    add(teacher, new, "Quiz 2", "Quizzes", max_score=90)
    save_score(teacher, new, "Quiz 1", 10)
    save_score(teacher, new, "Quiz 2", 45)
    assert grades(teacher, new)["1"][:2] == ("55.00", "3.00")  # 55 of 100 points
    shares = lambda: {item["title"]: round(item["share"], 4) for item in work(teacher, new)["assessments"]}
    assert shares() == {"Quiz 1": 0.025, "Quiz 2": 0.225}
    assert confirmed(lambda **token: put(teacher, new, {"Quizzes": {"counting": "equal"}}, **token)).status_code == 200
    assert grades(teacher, new)["1"][:2] == ("75.00", "2.00")  # the average of 100% and 50%
    assert shares() == {"Quiz 1": 0.125, "Quiz 2": 0.125}


def test_what_is_not_scored_is_left_out_and_the_grade_is_incomplete(teacher, new):
    for title, name in (("Quiz 1", "Quizzes"), ("Quiz 2", "Quizzes"), ("Project", "Projects"), ("Midterm", "Midterm exam"), ("Final", "Final exam")):
        add(teacher, new, title, name, max_score=100)
    assert grades(teacher, new)["1"] == (None, None, True)
    save_score(teacher, new, "Quiz 1", 80)
    assert grades(teacher, new)["1"] == ("80.00", "1.75", True)  # only Quizzes counts, scaled up to 100%
    save_score(teacher, new, "Midterm", 50)
    assert grades(teacher, new)["1"][0] == "66.67"  # (80 x 25 + 50 x 20) / 45
    for title, score in (("Quiz 2", 60), ("Project", 90), ("Final", 70)):
        save_score(teacher, new, title, score)
    assert grades(teacher, new)["1"] == ("71.00", "2.25", False)  # 17.5 + 22.5 + 10 + 21
    # A category without assessments is a part of the grade that is still missing
    confirmed(lambda **token: put(teacher, new, {"Final exam": {"weight": 0.2}, "Attendance": {"weight": 0.1}}, **token))
    record = teacher.get(url(new, "grades")).json["class_records"][0]
    assert (record["missing"], record["is_incomplete"], record["percentage"], record["final_grade"], record["grade_so_far"]) == ([], True, "71.11", "INC", "2.25")


def test_random_classes_against_a_simple_calculation():
    """The app, and the same rules written again in another way."""
    rng = random.Random(7)
    for _ in range(500):
        cats = {i: {"name": f"C{i}", "weight": rng.choice([0.05, 0.1, 0.15, 0.2]), "counting": rng.choice(["points", "equal"])} for i in range(rng.randint(1, 5))}
        items = {f"T{i}": {"max_score": rng.choice([10, 20, 35, 50, 100]), "category_id": rng.choice(list(cats))} for i in range(rng.randint(1, 9))}
        scores = {title: None if rng.random() < 0.25 else rng.randint(0, item["max_score"] * 2) / 2 for title, item in items.items()}
        done, total = [], sum(Fraction(str(cat["weight"])) for cat in cats.values())
        for key, cat in cats.items():
            pairs = [(Fraction(scores[t]), i["max_score"]) for t, i in items.items() if i["category_id"] == key and scores[t] is not None]
            if pairs:
                result = sum(s / m for s, m in pairs) / len(pairs) if cat["counting"] == "equal" else sum(s for s, _ in pairs) / sum(m for _, m in pairs)
                done.append((Fraction(str(cat["weight"])), result))
        grade, used = compute_grade(scores, items, NUMBERS, cats), {item["category_id"] for item in items.values()}
        if done:
            assert abs(Fraction(grade.percentage) - sum(w * r for w, r in done) * 100 * total / sum(w for w, _ in done)) <= Fraction(1, 200)
        else:
            assert grade.percentage is None
        assert grade.is_incomplete == (None in scores.values() or used != set(cats))
        assert sum(find_shares(items, cats).values()) == sum(Fraction(str(cats[key]["weight"])) for key in used)


# ---- Changing categories

def test_add_rename_reorder_and_remove(teacher, new):
    before, now = categories(teacher, new), work(teacher, new)["categories"]
    wanted = [{**now[3], "name": "Exams", "weight": 0.5}, {"name": "Recitation", "weight": 0.25, "counting": "equal"}, {**now[0], "name": "Projects"}]
    assert teacher.put(url(new, "categories"), json={"categories": wanted, "saved_ids": list(before.values())}).status_code == 200
    assert shown(teacher, new) == [("Exams", 0.5, "points"), ("Recitation", 0.25, "equal"), ("Projects", 0.25, "points")]
    after = categories(teacher, new)
    assert (after["Exams"], after["Projects"]) == (before["Final exam"], before["Quizzes"])  # the same ones with another name
    assert log("change_categories") == [("CS101 NEW, 1st Semester 2026-2027", {"categories": [
        "Quizzes 25% by points, Projects 25% by points, Midterm exam 20% by points, Final exam 30% by points", "Exams 50% by points, Recitation 25% equally, Projects 25% by points"]})]


def test_a_category_with_assessments_stays_until_they_are_moved(teacher, new):
    add(teacher, new, "Quiz 1", "Quizzes")
    answer = put(teacher, new, {"Quizzes": None})
    assert (answer.status_code, answer.json["message"]) == (409, "Quizzes has 1 assessment. Move it to another category first.")
    assert shown(teacher, new) == SUGGESTED and log("change_categories") == []
    assert confirmed(lambda **token: edit(teacher, new, "Quiz 1", category_id=categories(teacher, new)["Projects"], **token)).status_code == 200
    assert put(teacher, new, {"Quizzes": None}).status_code == 200


@pytest.mark.parametrize("changes, message", [
    ({"Quizzes": {"weight": 0.2501}}, "The categories add up to 100.01%. They can't go over 100%."),
    ({"Extra": {"weight": 0.01}}, "The categories add up to 101%. They can't go over 100%."),
    *(({"Quizzes": {"weight": weight}}, "The weight of Quizzes must be a number from 0.01% to 100%.") for weight in (0, -1, 7, 1.01, "0.2", None, True, float("nan"))),
    ({"Quizzes": {"weight": 0.12345}}, "The weight of Quizzes can have up to two decimals."),
    ({"Quizzes": {"name": " "}}, "Category name cannot be empty."), ({"Quizzes": {"name": "x" * 101}}, "Category name can't be longer than 100 characters."),
    ({"Projects": {"name": "quizzes"}}, "There are two categories named quizzes."), ({"Quizzes": {"counting": "best"}}, "Choose how the assessments in Quizzes count."),
    ({name: None for name, *_ in SUGGESTED}, "A class needs 1 to 100 categories."), ({"Quizzes": {"id": 999}}, "The categories were changed somewhere else. Refresh the page and try again."),
])
def test_categories_that_are_not_possible(teacher, new, changes, message):
    answer = put(teacher, new, changes)
    assert answer.status_code in (400, 409) and answer.json["message"] == message
    assert shown(teacher, new) == SUGGESTED


@pytest.mark.parametrize("body", [{}, {"categories": []}, {"categories": "x"}, {"categories": [1]}, {"categories": [], "saved_ids": 5}])
def test_requests_that_are_not_right(teacher, new, body):
    assert teacher.put(url(new, "categories"), json=body).status_code in (400, 409)
    assert teacher.put(url(new, "categories"), json={"saved_ids": list(categories(teacher, new).values()), **body}).status_code in (400, 409)


def test_categories_changed_somewhere_else(teacher, new):
    old = list(categories(teacher, new).values())
    put(teacher, new, {"Final exam": {"weight": 0.2}, "Attendance": {"weight": 0.1}})
    assert put(teacher, new, {}, saved_ids=old).json["code"] == "categories_changed"


def test_two_people_cannot_pass_100_together(app, teacher, new):
    put(teacher, new, {"Final exam": None})
    now = work(teacher, new)["categories"]
    bodies = [{"categories": [*now, {"name": f"New {i}", "weight": 0.3, "counting": "points"}], "saved_ids": [c["id"] for c in now]} for i in range(3)]
    codes = together(app, [lambda c, b=body: c.put(url(new, "categories"), json=b) for body in bodies])
    assert sorted(codes) == [200, 409, 409] and one("SELECT sum(weight) FROM grade_categories WHERE class_id = %s", (new,)) == (1,)


def test_a_class_over_100_keeps_working_and_only_goes_down(teacher, new):
    add(teacher, new, "Quiz", "Quizzes", max_score=100)
    save_score(teacher, new, "Quiz", 80)
    execute_query("UPDATE grade_categories SET weight = 0.8 WHERE class_id = %s AND name = 'Quizzes'", (new,))  # as from before categories
    assert grades(teacher, new)["1"][0] == "124.00" and save_score(teacher, new, "Quiz", 50).status_code == 200
    lower = lambda **weights: put(teacher, new, {name.replace("_", " "): {"weight": weight} for name, weight in weights.items()})
    assert lower(Quizzes=0.81).json["message"] == "The categories add up to 156%. They can't go over 155%, and should be 100%."
    assert put(teacher, new, {"Quizzes": {"name": "Tests"}}).status_code == 200  # nothing else changed
    assert lower(Projects=0.2, Final_exam=0.35).status_code == 200  # the same total
    assert confirmed(lambda **token: put(teacher, new, {"Tests": {"weight": 0.7}}, **token)).status_code == 200
    assert lower(Tests=0.75).status_code == 400  # it can't go up again
    assert confirmed(lambda **token: put(teacher, new, {"Tests": {"weight": 0.2}}, **token)).status_code == 200


def test_a_weight_with_many_decimals_stays_exactly_the_same(teacher, new):
    execute_query("UPDATE grade_categories SET weight = 0.123456789012345678901 WHERE class_id = %s AND name = 'Quizzes'", (new,))
    assert put(teacher, new, {"Quizzes": {"name": "Tests"}}).status_code == 200
    assert str(one("SELECT weight FROM grade_categories WHERE name = 'Tests'")[0]) == "0.123456789012345678901"


# ---- Moving and merging show the old and new grades first

def test_move_an_assessment(teacher, scored):
    ids, before = categories(teacher, scored), grades(teacher, scored)
    assert before["1"] == ("69.00", "2.25", False)  # 58% of 25, 80% of 20 and 70% of 55
    move = lambda **token: edit(teacher, scored, "Quiz 1", category_id=ids["Final exam"], **token)
    answer = move()
    assert answer.json["code"] == "confirm_grades" and answer.json["graded_count"] == 1
    assert answer.json["changes"] == [{"student_number": "2099-0001", "first_name": "Ana", "last_name": "Aquino",
        "old": {"percentage": "69.00", "final_grade": "2.25", "grade_so_far": None, "is_incomplete": False},
        "new": {"percentage": "68.00", "final_grade": "2.25", "grade_so_far": None, "is_incomplete": False}}]
    assert grades(teacher, scored) == before and log("change_assessment") == []  # nothing is saved yet
    save_score(teacher, scored, "Final", 71)
    late = move(token=answer.json["token"])
    assert late.json["code"] == "confirm_grades" and "in the meantime" in late.json["message"]
    assert move(token=late.json["token"]).status_code == 200
    assert log("change_assessment") == [("Quiz 1 in CS101 NEW, 1st Semester 2026-2027", {"category": ["Quizzes", "Final exam"]})]
    # The token only fits this one change
    assert edit(teacher, scored, "Quiz 1", category_id=ids["Quizzes"], token=late.json["token"]).status_code == 409


def test_merge_adds_the_weights(teacher, scored):
    ids = categories(teacher, scored)
    merge = lambda **more: teacher.post(url(scored, "categories/merge"), json={"into_id": ids["Midterm exam"], "from_ids": [ids["Final exam"]], "name": "Exams", **more})
    answer = merge()
    assert [(c["old"]["percentage"], c["new"]["percentage"]) for c in answer.json["changes"]] == [("69.00", "70.75")]  # 58% of 25, and 75% of 75
    assert "Final exam" in categories(teacher, scored)
    assert merge(token=answer.json["token"]).status_code == 200
    assert shown(teacher, scored) == [("Quizzes", 0.25, "points"), ("Exams", 0.75, "points")] and grades(teacher, scored)["1"][0] == "70.75"
    assert log("merge_categories") == [("CS101 NEW, 1st Semester 2026-2027", {"categories": [
        "Quizzes 25% by points, Midterm exam 20% by points, Final exam 55% by points", "Quizzes 25% by points, Exams 75% by points"]})]
    assert {item["category_id"] for item in work(teacher, scored)["assessments"]} == {ids["Quizzes"], ids["Midterm exam"]}


def test_merge_several_and_choose_how_they_count(teacher, scored):
    ids = categories(teacher, scored)
    body = {"into_id": ids["Quizzes"], "from_ids": [ids["Midterm exam"], ids["Final exam"]], "name": "Final exam", "counting": "equal"}
    assert confirmed(lambda **token: teacher.post(url(scored, "categories/merge"), json={**body, **token})).status_code == 200
    assert shown(teacher, scored) == [("Final exam", 1, "equal")] and grades(teacher, scored)["1"][0] == "72.50"  # the average of 90, 50, 80 and 70


def test_a_merge_always_asks_even_if_no_grade_changes(teacher, new):
    ids = categories(teacher, new)
    answer = teacher.post(url(new, "categories/merge"), json={"into_id": ids["Quizzes"], "from_ids": [ids["Projects"]]})
    assert (answer.json["code"], answer.json["changes"], answer.json["graded_count"]) == ("confirm_grades", [], 0)


def test_merges_that_are_not_possible(teacher, scored):
    ids = categories(teacher, scored)
    other = one("SELECT min(id) FROM grade_categories WHERE class_id = %s", (teacher.post("/api/classes", json=class_form(section_code="O")).json["id"],))[0]
    merge = lambda **body: teacher.post(url(scored, "categories/merge"), json={"into_id": ids["Quizzes"], "from_ids": [ids["Final exam"]], "token": "x", **body}).status_code
    for body in ({"from_ids": []}, {"from_ids": None}, {"from_ids": ["1"]}, {"from_ids": [ids["Quizzes"]]}, {"from_ids": [ids["Final exam"]] * 2}, {"into_id": None}, {"into_id": True}, {"name": ""}, {"counting": "x"}):
        assert merge(**body) == 400, body
    assert merge(from_ids=[other]) == merge(into_id=other) == merge(name="midterm exam") == 409
    assert len(shown(teacher, scored)) == 3


# ---- Practice work

def test_not_counted_changes_no_grade_and_no_outcome(teacher, scored):
    lo = one("SELECT id FROM learning_outcomes WHERE class_id = %s", (scored,))[0]
    edit(teacher, scored, "Quiz 1", learning_outcome_ids=[lo])
    read = lambda: (grades(teacher, scored), teacher.get(url(scored, "outcome_results")).json, [(i["title"], i["share"]) for i in work(teacher, scored)["assessments"] if i["title"] != "Practice"])
    before = read()
    body = assessment("Practice", category_id=categories(teacher, scored)["Quizzes"], is_counted=False, learning_outcome_ids=[lo], max_score=10)
    assert teacher.post(url(scored, "assessments"), json=body).status_code == 200
    assert read() == before  # no missing score either
    assert save_score(teacher, scored, "Practice", 1).json["percentage"] == "69.00" and read() == before
    execute_query("UPDATE scores SET score = 50 WHERE assessment_id = (SELECT id FROM assessments WHERE title = 'Practice') AND score = 1")
    assert teacher.get(url(scored, "outcome_results")).json["high_scores"][0]["learning_outcomes"] == []  # it affects no outcome
    save_score(teacher, scored, "Practice", 1)
    practice = next(item for item in work(teacher, scored)["assessments"] if item["title"] == "Practice")
    assert (practice["share"], practice["is_counted"]) == (0, False)
    # Counting it changes grades, so they are shown first
    assert confirmed(lambda **token: edit(teacher, scored, "Practice", is_counted=True, **token)).status_code == 200
    assert read() != before and log("change_assessment")[-1][1] == {"is_counted": [False, True]}
    assert confirmed(lambda **token: edit(teacher, scored, "Practice", is_counted=False, **token)).status_code == 200 and read() == before
    assert edit(teacher, scored, "Practice", is_counted="no").status_code == 400


def test_a_category_with_only_practice_work_waits(teacher, new):
    add(teacher, new, "Practice", "Quizzes", is_counted=False)
    save_score(teacher, new, "Practice", 10)
    assert grades(teacher, new)["1"] == (None, None, True)


# ---- Copies, and the rules of the database

def test_duplicate_copies_categories_and_choices(teacher, scored):
    confirmed(lambda **token: put(teacher, scored, {"Quizzes": {"counting": "equal", "weight": 0.2}, "Final exam": {"name": "Finals"}}, **token))
    add(teacher, scored, "Practice", "Quizzes", is_counted=False)
    placed = lambda class_id: rows("SELECT a.title, g.name, a.is_counted FROM assessments a JOIN grade_categories g ON g.id = a.category_id WHERE a.class_id = %s ORDER BY 1", (class_id,))
    for with_assessments in (True, False):
        body = {"section_code": f"C{with_assessments}", "academic_year": "2026-2027", "semester": "1st Semester", "include_assessments": with_assessments}
        copy = teacher.post(url(scored, "duplicate"), json=body).json["id"]
        assert shown(teacher, copy) == shown(teacher, scored) and placed(copy) == (placed(scored) if with_assessments else [])
        assert not set(categories(teacher, copy).values()) & set(categories(teacher, scored).values())


def test_the_database_keeps_categories_and_classes_together(teacher, scored):
    ids = categories(teacher, scored)
    insert = "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) VALUES (%s, 'X', 'x', 'Exam', '2026-10-01', 10, %s)"
    for query, params in ((insert, (1, ids["Quizzes"])), (insert, (scored, None)), ("DELETE FROM grade_categories WHERE id = %s", (ids["Quizzes"],)),
                          ("UPDATE grade_categories SET name = 'QUIZZES' WHERE id = %s", (ids["Final exam"],)), ("UPDATE grade_categories SET weight = 0 WHERE id = %s", (ids["Final exam"],))):
        with pytest.raises(psycopg2.IntegrityError):
            execute_query(query, params)


# ---- Classes from before categories

@pytest.fixture
def old(newest):
    """Random classes in the tables of before 030, with odd names and weights, missing scores, and totals below and above 100%."""
    run(newest, "rollbacks", "032_joined_on.sql")
    run(newest, "rollbacks", "031_attendance.sql")
    run(newest, "rollbacks", "030_grade_categories.sql")
    newest.execute("DROP TABLE rollback_030_categories, rollback_030_assessments; SET search_path TO public")
    rng = random.Random(30)
    for number in range(40):
        newest.execute("INSERT INTO classes (course_id, term_id, section_code, teacher_id, deleted_at) VALUES (1, 1, %s, 1, %s) RETURNING id", (f"R{number}", None if number % 9 else "2026-12-01"))
        [(class_id,)] = newest.fetchall()
        newest.execute("INSERT INTO enrollments (class_id, student_id) SELECT %s, id FROM students", (class_id,))
        newest.execute("INSERT INTO learning_outcomes (class_id, number, description) VALUES (%s, 1, 'x') RETURNING id", (class_id,))
        [(outcome,)] = newest.fetchall()
        names = rng.sample(["Quiz 1", "quiz 1", "Quiz 1 (2)", "Final", "FINAL", "Final (2)", "Exam", "x" * 100, "X" * 100, "Lab"], rng.randint(0, 10) if number else 10)
        for name in names:
            weight = rng.choice([0.1, 0.15, 0.25, 0.4, Fraction(1, 3)]) if number % 2 else round(1 / max(1, len(names)), 4)
            newest.execute(
                "INSERT INTO assessments (class_id, title, description, type, date_given, max_score, weight) VALUES (%s, %s, 'x', 'Exam', %s, %s, %s) RETURNING id",
                (class_id, name, f"2026-10-0{rng.randint(1, 5)}", rng.choice([10, 30, 50, 100]), str(Decimal(1) / 3) if isinstance(weight, Fraction) else str(weight)))
            newest.execute("INSERT INTO assessment_learning_outcomes SELECT max(id), %s, %s FROM assessments", (outcome, class_id))
    newest.execute("ALTER TABLE assessments DISABLE TRIGGER set_updated_at; UPDATE assessments SET updated_at = '2026-10-20'; ALTER TABLE assessments ENABLE TRIGGER set_updated_at")
    newest.execute("SELECT enrollment_id, assessment_id, max_score FROM scores JOIN assessments ON id = assessment_id")
    for enrollment, item, top in newest.fetchall():
        if rng.random() > 0.15:
            newest.execute("UPDATE scores SET score = %s WHERE enrollment_id = %s AND assessment_id = %s", (rng.randint(0, top * 4 + 8) / 4, enrollment, item))
    return newest


def weights(cursor):
    return query_dicts(cursor, "SELECT id, class_id, title, weight::text FROM assessments ORDER BY id")


def test_every_grade_of_an_old_class_stays_the_same(old):
    expected = {}
    for item in query_dicts(old, "SELECT id, grading_scale FROM classes"):
        items = {row["title"]: row for row in query_dicts(old, f"SELECT title, max_score, weight FROM assessments WHERE class_id = {item['id']} ORDER BY date_given, title")}
        for student in query_dicts(old, f"SELECT id, student_id FROM enrollments WHERE class_id = {item['id']}"):
            scores = {row["title"]: row["score"] for row in query_dicts(old, f"SELECT title, score FROM scores JOIN assessments a ON a.id = assessment_id WHERE enrollment_id = {student['id']}")}
            # The formula from before categories, written out
            done = [(Fraction(str(items[title]["weight"])), Fraction(str(score)) / items[title]["max_score"]) for title, score in scores.items() if score is not None]
            total = sum(Fraction(str(row["weight"])) for row in items.values())
            exact = sum(w * r for w, r in done) * 100 * total / sum(w for w, _ in done) if done else None
            with_scale = compute_grade(scores, one_each(items)[0], item["grading_scale"], one_each(items)[1])
            assert (with_scale.percentage is None) == (exact is None) and (exact is None or abs(Fraction(with_scale.percentage) - exact) <= Fraction(1, 200))
            expected[item["id"], student["student_id"]] = with_scale.percentage, with_scale.final_grade, tuple(sorted(with_scale.missing))
    changed = "SELECT id, created_at, updated_at FROM assessments ORDER BY id"
    original, times = weights(old), query_dicts(old, changed)

    run(old, "migrations", "030_grade_categories.sql")
    run(old, "migrations", "031_attendance.sql")  # the code of today reads it
    old.execute("SET search_path TO public")
    found = {}
    for item in query_dicts(old, "SELECT id FROM classes"):
        for student, result in read_grades(old, item["id"]).items():
            # A class without assessments has the suggestions now. It had no grade, and has none
            found[item["id"], student] = result.grade.percentage, result.grade.final_grade, tuple(sorted(result.grade.missing))
    assert found == expected and len(found) > 80 and sum(value[0] is not None for value in found.values()) > 50

    assert query_dicts(old, changed) == times

    # One category for each, with the same weight. The second name that is the same gets a number
    assert query_dicts(old, "SELECT count(*) FROM assessments a JOIN grade_categories g ON g.id = a.category_id")[0]["count"] == len(original)
    kept = {row["id"]: row["weight"] for row in query_dicts(old, "SELECT a.id, g.weight::text FROM assessments a JOIN grade_categories g ON g.id = a.category_id")}
    assert kept == {row["id"]: row["weight"] for row in original}
    names = [row["name"] for row in query_dicts(old, "SELECT g.name FROM grade_categories g JOIN classes c ON c.id = class_id WHERE section_code = 'R0' ORDER BY display_order")]
    assert len(names) == len({name.lower() for name in names}) == 10 and {"Quiz 1 (2)", "Lab"} <= set(names)
    assert get_outcome_results(all_classes(old)[0]["id"])  # opens

    run(old, "rollbacks", "030_grade_categories.sql")
    old.execute("SET search_path TO public")
    assert weights(old) == original and query_dicts(old, changed) == times
    assert query_dicts(old, "SELECT count(*) FROM removed_data")[0]["count"] == 0


def test_the_rollback_brings_old_weights_back_after_changes(old):
    old.execute("DELETE FROM assessment_learning_outcomes; DELETE FROM scores; DELETE FROM assessments WHERE class_id <> (SELECT id FROM classes WHERE section_code = 'R0')")
    original = weights(old)
    run(old, "migrations", "030_grade_categories.sql")
    old.execute("""
        SET search_path TO public;
        UPDATE assessments a SET category_id = (SELECT min(id) FROM grade_categories WHERE class_id = a.class_id), is_counted = title <> 'Lab';
        DELETE FROM grade_categories g WHERE NOT EXISTS (SELECT 1 FROM assessments WHERE category_id = g.id);
        UPDATE grade_categories SET weight = 0.9, counting = 'equal';
        INSERT INTO assessments (class_id, title, description, type, date_given, max_score, category_id) SELECT class_id, 'Later', 'x', 'Exam', '2026-11-01', 10, id FROM grade_categories;
    """)
    run(old, "rollbacks", "030_grade_categories.sql")
    old.execute("SET search_path TO public")
    after = weights(old)
    assert after[:-1] == original and after[-1]["title"] == "Later" and abs(float(after[-1]["weight"]) - 0.9 / 11) < 1e-9
    saved = query_dicts(old, "SELECT (SELECT count(*) FROM rollback_030_categories) AS categories, (SELECT count(*) FROM rollback_030_assessments WHERE NOT is_counted) AS practice")
    assert saved == [{"categories": 1, "practice": 1}]
