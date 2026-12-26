"""Adding students who are not in the system yet: by a teacher, from a file, and by an admin."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from src.database import FetchMode, execute_query
from src.student.new_students import is_similar_id
from src.utils.sessions import start_session
from tests.conftest import CS101, CS102, OTHER_TEACHER, TEACHER, assessment, one

NINA = {
    "student_id": "2099-1000", "first_name": "Nina", "last_name": "New", "email": "nina.new@g.msuiit.edu.ph",
    "program_code": "BSCS", "year_level": "1",
}
OMAR = {**NINA, "student_id": "2099-2000", "first_name": "Omar", "email": "omar.new@g.msuiit.edu.ph"}
MINE = {**CS101, "section_code": "X1", "subject_code": "MINE"}
PRIVATE = ("ana@example.com", "ben@example.com", "BSCS")


@pytest.fixture(autouse=True)
def other_class(clean_database):
    execute_query("INSERT INTO section VALUES ('X1', 'MINE', 'Mine', '2026-2027', 1, 2)")


def rows(query, params=()):
    return execute_query(query, params, FetchMode.ALL)


def log():
    return rows("SELECT changed_by, action, target, changes FROM change_log ORDER BY id")


def look_up(client, student_id, section=CS101):
    return client.get("/api/student/lookup", query_string={**section, "student_id": student_id})


def create(client, student=NINA, section=CS101, **more):
    return client.post("/api/student/create", json={**section, "student": student, **more})


def preview(client, *students):
    return client.post("/api/import/preview", json={**CS101, "rows": list(students)}).json["results"]


def import_all(client, *students, section=CS101, **more):
    return client.post("/api/import/student", json={**section, "rows": list(students), **more})


def enrolled(section="CS101"):
    return [row[0] for row in rows("SELECT student_id FROM enrolls WHERE subject_code = %s ORDER BY 1", (section,))]


# ---- One student

def test_look_up_shows_only_the_name_and_id(teacher):
    found = look_up(teacher, " 2099-0002 ")
    assert found.json == {"status": "existing", "student": {"student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista"}}
    assert look_up(teacher, "2099-0001").json["status"] == "enrolled"
    assert look_up(teacher, "2099-1000").json == {"status": "new"}
    assert enrolled() == ["2099-0001"] and log() == []  # looking changes nothing
    added = teacher.post("/api/add/student", query_string=CS101, json={"student_id": "2099-0002"})
    assert added.json == {"student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista"}
    assert enrolled() == ["2099-0001", "2099-0002"]


@pytest.mark.parametrize("student_id", ["", "20991000", "2099-10", "2099-10000", "abcd-0001", "2099_1000", "２０９９-1000"])
def test_a_new_id_needs_the_right_format(teacher, student_id):
    assert look_up(teacher, student_id).status_code == 400
    assert create(teacher, {**NINA, "student_id": student_id}).status_code == 400
    assert one("SELECT count(*) FROM students") == (2,)


def test_an_old_id_with_another_format_still_works(teacher):
    execute_query("INSERT INTO students VALUES ('OLD1', 'Old', 'Format', 1, 'BSCS', 'old@example.com')")
    assert look_up(teacher, "OLD1").json["status"] == "existing"


def test_create_and_enroll_together(teacher):
    assert create(teacher, {**NINA, "email": " Nina.New@G.MSUIIT.edu.ph ", "first_name": " Nina  Mae ", "program_code": "bscs", "year_level": 1}).status_code == 201
    assert rows("SELECT first_name, last_name, year_level, program_code, email, needs_review, added_by FROM students WHERE student_id = '2099-1000'") == [
        ("Nina Mae", "New", 1, "BSCS", "nina.new@g.msuiit.edu.ph", True, TEACHER),
    ]
    assert enrolled() == ["2099-0001", "2099-1000"]
    assert log() == [("teacher@g.msuiit.edu.ph", "create_student", "2099-1000", {
        "first_name": [None, "Nina Mae"], "last_name": [None, "New"], "email": [None, "nina.new@g.msuiit.edu.ph"],
        "program_code": [None, "BSCS"], "year_level": [None, "1"],
    })]
    # The student can be graded while waiting for a review
    teacher.post("/api/section/assessments/add", json=assessment())
    assert teacher.put("/api/v2/class_record", json={**CS101, "student_id": "2099-1000", "asmtId": "Midterm Exam", "asmtScore": 40}).status_code == 200


@pytest.mark.parametrize("change,field", [
    ({"first_name": " "}, "first_name"), ({"last_name": ""}, "last_name"), ({"last_name": "x" * 51}, "last_name"),
    ({"email": "nina@gmail.com"}, "email"), ({"email": "nina"}, "email"), ({"email": "a b@g.msuiit.edu.ph"}, "email"),
    ({"email": "nina@g.msuiit.edu.ph.evil.com"}, "email"), ({"email": ""}, "email"),
    ({"program_code": "NOPE"}, "program_code"), ({"program_code": ""}, "program_code"),
    ({"year_level": "0"}, "year_level"), ({"year_level": "10"}, "year_level"), ({"year_level": "one"}, "year_level"),
])
def test_every_detail_is_checked(teacher, change, field):
    response = create(teacher, {**NINA, **change})
    assert response.status_code == 400 and list(response.json["errors"]) == [field], response.json
    assert one("SELECT count(*) FROM students") == (2,) and enrolled() == ["2099-0001"] and log() == []


def test_an_email_is_used_once_without_looking_at_capitals(teacher):
    execute_query("UPDATE students SET email = 'Ben.B@g.msuiit.edu.ph' WHERE student_id = '2099-0002'")
    response = create(teacher, {**NINA, "email": "ben.b@G.msuiit.edu.ph"})
    assert response.json["errors"] == {"email": "Another student already uses this email"}
    assert "Ben" not in response.text and "2099-0002" not in response.text  # not whose


def test_an_existing_student_is_never_changed(teacher):
    before = rows("SELECT * FROM students ORDER BY 1")
    assert create(teacher, {**NINA, "student_id": "2099-0002"}).json["code"] == "just_added"
    assert rows("SELECT * FROM students ORDER BY 1") == before


def test_nothing_is_saved_if_one_part_fails(teacher, monkeypatch):
    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr("src.student.new_students.add_to_log", broken)
    assert create(teacher).status_code == 500
    assert one("SELECT count(*) FROM students") == (2,) and enrolled() == ["2099-0001"]


@pytest.mark.parametrize("a,b,similar", [
    ("2022-0011", "2022-0012", True), ("2022-0112", "2022-0121", True), ("2022-0112", "20220112", True), ("2022-011", "2022-0111", True),
    ("2022-0011", "2023-0012", False), ("2022-1234", "2022-4321", False), ("2022-0112", "2022-1210", False),
])
def test_similar_ids(a, b, similar):
    assert is_similar_id(a, b) is is_similar_id(b, a) is similar


def test_warns_about_a_possible_duplicate_without_private_details(teacher):
    twin = {**NINA, "student_id": "2099-0003", "first_name": "BEN", "last_name": "bautista"}
    response = create(teacher, twin)
    assert (response.status_code, response.json["code"]) == (409, "possible_duplicate")
    assert response.json["similar"] == [{"student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista"}]
    assert not any(secret in response.text for secret in PRIVATE)
    assert one("SELECT count(*) FROM students") == (2,)
    assert create(teacher, twin, not_duplicates=["2099-0003"]).status_code == 201
    # The same name with another ID, or a similar ID with another name, is fine
    assert create(teacher, {**twin, "student_id": "2077-5555", "email": "b2@g.msuiit.edu.ph"}).status_code == 201
    assert create(teacher, {**NINA, "student_id": "2099-0004", "email": "n4@g.msuiit.edu.ph"}).status_code == 201


def at_the_same_time(app, *requests):
    start = Barrier(len(requests))

    def run(request):
        user_id, send = request
        client = app.test_client()
        client.set_cookie("auth_token", start_session(user_id))
        start.wait()
        response = send(client)
        return response.status_code, response.json.get("code")

    with ThreadPoolExecutor(len(requests)) as pool:
        return sorted(pool.map(run, requests), key=str)


def test_two_teachers_add_the_same_student_at_the_same_time(app, teacher, other_teacher):
    for number in range(40):
        student = {**NINA, "student_id": f"2098-10{number:02}", "first_name": f"Nina {number}", "email": f"n{number}@g.msuiit.edu.ph"}
        answers = at_the_same_time(app, (TEACHER, lambda c: create(c, student)), (OTHER_TEACHER, lambda c: create(c, student, MINE)))
        assert answers == [(201, None), (409, "just_added")]
        assert one("SELECT count(*) FROM students WHERE student_id = %s", (student["student_id"],)) == (1,)
        # The second teacher finds the student now, and confirms
        assert one("SELECT count(*) FROM enrolls WHERE student_id = %s", (student["student_id"],)) == (1,)


def test_two_files_with_the_same_students_in_another_order(app, teacher):
    for number in range(5):
        people = [{**NINA, "student_id": f"209{number}-30{i:02}", "first_name": f"N{number} {i}", "email": f"n{number}.{i}@g.msuiit.edu.ph"} for i in range(20)]
        answers = at_the_same_time(
            app, (TEACHER, lambda c: import_all(c, *people)), (OTHER_TEACHER, lambda c: import_all(c, *reversed(people), section=MINE))
        )
        assert answers[0] == (200, None) and answers[1] in ((200, None), (409, "just_added"), (409, None)), answers
        assert one("SELECT count(*) FROM students WHERE student_id LIKE %s", (f"209{number}-30%",)) == (20,)


# ---- A file for one class

def test_the_preview_sorts_every_row_and_saves_nothing(teacher):
    results = preview(
        teacher, {"student_id": "2099-0001"}, {"student_id": "2099-0002", "first_name": "Benny", "email": "other@g.msuiit.edu.ph"}, NINA,
        {"student_id": "2099-9999"}, {**OMAR, "email": NINA["email"]}, NINA, {**OMAR, "student_id": "2099-1001", "first_name": "Nina"},
    )
    assert [result["status"] for result in results] == ["enrolled", "existing", "new", "error", "error", "error", "new"]
    assert results[1]["is_different"] is True and results[1]["student"]["first_name"] == "Ben"
    assert not any(secret in str(results) for secret in ("ben@example.com", "ana@example.com"))
    assert set(results[3]["errors"]) == {"first_name", "last_name", "email", "program_code", "year_level"}
    assert results[4]["errors"] == {"email": "This email is in the list twice"}
    assert results[5]["errors"] == {"student_id": "This ID is in the list twice"}
    assert results[6]["similar"] == [{"student_id": "2099-1000", "first_name": "Nina", "last_name": "New"}]  # in the same file
    assert one("SELECT count(*) FROM students") == (2,) and enrolled() == ["2099-0001"]


def test_details_that_are_the_same_or_empty_are_not_different(teacher):
    same = {"student_id": "2099-0002", "first_name": "BEN", "last_name": " Bautista", "program_code": "bscs", "year_level": "3", "email": "BEN@example.com"}
    assert [r["is_different"] for r in preview(teacher, same)] == [False]
    assert [r["is_different"] for r in preview(teacher, {"student_id": "2099-0002"})] == [False]


def test_import_creates_and_enrolls_without_changing_anyone(teacher):
    before = rows("SELECT * FROM students WHERE student_id < '2099-1' ORDER BY 1")
    changed = {"student_id": "2099-0002", "first_name": "Benny", "email": "other@g.msuiit.edu.ph"}
    assert import_all(teacher, {"student_id": "2099-0001"}, changed, OMAR, NINA).json == {"created": 2, "enrolled": 3}
    assert rows("SELECT * FROM students WHERE student_id < '2099-1' ORDER BY 1") == before
    assert enrolled() == ["2099-0001", "2099-0002", "2099-1000", "2099-2000"]
    assert [row[1:3] for row in log()] == [("create_student", "2099-1000"), ("create_student", "2099-2000")]


def test_a_file_with_a_mistake_saves_nothing(teacher):
    assert import_all(teacher, NINA, {**OMAR, "email": "x"}).status_code == 409
    twin = {**OMAR, "student_id": "2099-0003", "first_name": "Ben", "last_name": "Bautista"}
    assert import_all(teacher, NINA, twin).json["code"] == "possible_duplicate"
    assert one("SELECT count(*) FROM students") == (2,) and enrolled() == ["2099-0001"]
    assert import_all(teacher, NINA, twin, not_duplicates=["2099-0003"]).status_code == 200


@pytest.mark.parametrize("wrong", [None, [], "x", [1], [{"student_id": ["a"]}], [{"student_id": True}], [{"student_id": "2099-0002"}] * 501])
def test_other_lists_are_refused(teacher, wrong):
    for route in ("/api/import/preview", "/api/import/student"):
        assert teacher.post(route, json={**CS101, "rows": wrong}).status_code == 400
    assert teacher.post("/api/import/student", json={**CS101, "rows": [NINA], "not_duplicates": "all"}).status_code == 400


def test_programs_come_from_admins_and_students(teacher):
    execute_query("INSERT INTO program VALUES ('BSIT', 'Information Technology'); UPDATE students SET program_code = ' bsx' WHERE student_id = '2099-0002'")
    assert teacher.get("/api/programs").json["programs"] == [
        {"code": "BSCS", "name": None}, {"code": "BSIT", "name": "Information Technology"}, {"code": "BSX", "name": None},
    ]
    assert create(teacher, {**NINA, "program_code": "BSIT"}).status_code == 201


# ---- Admin: needs review

def test_an_admin_reviews_students_that_teachers_added(admin, teacher):
    create(teacher)
    [waiting] = admin.get("/api/admin/students/review").json["students"]
    assert waiting["added_by"] == "Tess Teacher" and waiting["student_id"] == "2099-1000"
    assert not {"classes", "scores"} & set(waiting)
    # Correcting is allowed now, although the student is in the classes of one teacher
    fixed = {**{field: waiting[field] for field in NINA}, "first_name": "Nina Mae"}
    assert admin.put("/api/admin/students", json={**fixed, "originalId": "2099-1000"}).status_code == 200
    assert admin.put("/api/admin/students/review", json=waiting).status_code == 409  # not what is saved now
    assert admin.put("/api/admin/students/review", json={**waiting, "first_name": "Nina Mae"}).status_code == 200
    assert admin.get("/api/admin/students/review").json["students"] == []
    assert admin.put("/api/admin/students/review", json={**waiting, "first_name": "Nina Mae"}).status_code == 404
    assert admin.put("/api/admin/students", json={**fixed, "originalId": "2099-1000"}).status_code == 403  # the old rule again
    assert [row[1] for row in log()] == ["create_student", "correct_student", "review_student"]


def test_a_correction_by_a_teacher_is_logged(teacher):
    ana = {"student_id": "2099-0001", "first_name": "Anna", "last_name": "Aquino", "year_level": 3, "program_code": "BSCS", "email": "ana@example.com"}
    for _ in range(2):  # the second time nothing changes
        assert teacher.post("/api/edit/student", json={**ana, "originalId": "2099-0001"}).status_code == 200
    assert log() == [("teacher@g.msuiit.edu.ph", "edit_student", "2099-0001", {"first_name": ["Ana", "Anna"]})]


# ---- Admin: the official list

def admin_preview(client, *students):
    return client.post("/api/admin/students/import/preview", json={"rows": list(students)}).json


def admin_import(client, *students, token=None):
    return client.post("/api/admin/students/import", json={"rows": list(students), "token": token or admin_preview(client, *students)["token"]})


BEN = {"student_id": "2099-0002", "first_name": "Ben", "last_name": "Bautista", "email": "ben@example.com", "program_code": "BSCS", "year_level": "3"}


def test_the_official_list_shows_every_change_first(admin):
    changed = {**BEN, "email": "ben.b@g.msuiit.edu.ph", "year_level": "4"}
    found = admin_preview(admin, changed, {"student_id": "2099-0001"}, NINA, {**OMAR, "email": "bad"}, {**OMAR, "student_id": "2099-2001", "program_code": "BSNEW"})
    assert [r["status"] for r in found["results"]] == ["changed", "same", "new", "error", "new"]
    assert found["results"][0]["changes"] == {"email": ["ben@example.com", "ben.b@g.msuiit.edu.ph"], "year_level": [3, 4]}
    assert found["new_programs"] == ["BSNEW"]
    assert one("SELECT count(*) FROM students") == (2,) and log() == []


def test_importing_the_official_list(admin, teacher):
    create(teacher)  # waits for a review
    changed = {**BEN, "email": "ben.b@g.msuiit.edu.ph"}
    assert admin_import(admin, changed, OMAR, NINA, {"student_id": "2099-0001"}).json == {"created": 1, "changed": 1, "reviewed": 1}
    assert one("SELECT email, email_changed_at IS NOT NULL, first_name FROM students WHERE student_id = '2099-0002'") == ("ben.b@g.msuiit.edu.ph", True, "Ben")
    assert one("SELECT needs_review FROM students WHERE student_id = '2099-2000'") == (False,)
    assert admin.get("/api/admin/students/review").json["students"] == []
    assert [(row[1], row[2], row[3]) for row in log()[1:]] == [
        ("import_students", "1 student", {"student_ids": [None, "2099-2000"]}),
        ("update_student", "2099-0002", {"email": ["ben@example.com", "ben.b@g.msuiit.edu.ph"]}),
        ("review_student", "2099-1000", {"review": ["needs review", "in the official list"]}),
    ]
    assert enrolled("CS102") == []  # the list does not enroll anyone


def test_only_what_the_preview_showed_is_imported(admin):
    changed = {**BEN, "year_level": "4"}
    token = admin_preview(admin, changed)["token"]
    assert admin_import(admin, {**changed, "year_level": "1"}, token=token).json["code"] == "preview_changed"
    execute_query("UPDATE students SET year_level = 2 WHERE student_id = '2099-0002'")
    assert admin_import(admin, changed, token=token).status_code == 409
    assert admin_import(admin, changed, token="x").status_code == 409
    assert admin_import(admin, changed, {**OMAR, "email": "bad"}).status_code == 400
    assert one("SELECT year_level FROM students WHERE student_id = '2099-0002'") == (2,) and log() == []


def test_old_details_that_stay_are_not_checked_again(admin):
    """Ben has an address that is not a school email. Changing only the year must work."""
    assert admin_preview(admin, {"student_id": "2099-0002", "year_level": "4"})["results"][0]["status"] == "changed"
    assert "errors" in admin_preview(admin, {"student_id": "2099-0002", "email": "x@gmail.com"})["results"][0]


def test_a_large_list_names_every_new_student_in_the_log(admin):
    people = [{**NINA, "student_id": f"20{i // 10000:02}-{i % 10000:04}", "email": f"n{i}@g.msuiit.edu.ph", "first_name": f"N{i}"} for i in range(1200)]
    assert admin_import(admin, *people).json["created"] == 1200
    logged = [row[3]["student_ids"][1].split(", ") for row in log()]
    assert [len(ids) for ids in logged] == [500, 500, 200] and sorted(sum(logged, [])) == sorted(p["student_id"] for p in people)


# ---- Admin: merging

def merge_preview(client, duplicate="2099-0002", correct="2099-0001"):
    return client.post("/api/admin/students/merge/preview", json={"duplicate_id": duplicate, "correct_id": correct})


def merge(client, duplicate="2099-0002", correct="2099-0001", token=None):
    token = token or merge_preview(client, duplicate, correct).json.get("token")
    return client.post("/api/admin/students/merge", json={"duplicate_id": duplicate, "correct_id": correct, "token": token})


@pytest.fixture
def two_classes(teacher):
    """Ana is in CS101. Ben is in CS101 without scores and has 45 in CS102."""
    execute_query("INSERT INTO enrolls VALUES ('2099-0002', 'CS3', 'CS101', '2026-2027', 1), ('2099-0002', 'CS3', 'CS102', '2026-2027', 1)")
    execute_query("INSERT INTO learning_outcome VALUES (1, 'CS3', '2026-2027', 1, 'One', 'CS102')")
    for section in (CS101, CS102):
        teacher.post("/api/section/assessments/add", json={**assessment(), **section})
    score(teacher, CS102, "2099-0002", 45)


def score(client, section, student_id, value):
    assert client.put("/api/v2/class_record", json={**section, "student_id": student_id, "asmtId": "Midterm Exam", "asmtScore": value}).status_code == 200


def test_merging_moves_the_classes_and_scores(admin, teacher, two_classes):
    score(teacher, CS101, "2099-0001", 30)
    shown = merge_preview(admin)
    assert [(c["subject_code"], c["duplicate_scores"], c["is_conflict"]) for c in shown.json["classes"]] == [("CS101", 0, False), ("CS102", 1, False)]
    assert shown.json["score_count"] == 1 and shown.json["has_conflict"] is False
    assert not any(secret in shown.text for secret in ("ben@example.com", "45", "Tess") if secret not in shown.json["token"])
    grade = one("SELECT grade FROM enrolls WHERE student_id = '2099-0002' AND subject_code = 'CS102'")
    assert merge(admin).json == {"score_count": 1, "class_count": 2}
    assert rows("SELECT student_id, subject_code, score FROM takes ORDER BY 2") == [("2099-0001", "CS101", 30), ("2099-0001", "CS102", 45)]
    assert one("SELECT grade FROM enrolls WHERE student_id = '2099-0001' AND subject_code = 'CS102'") == grade
    assert rows("SELECT student_id FROM students") == [("2099-0001",)]
    [entry] = log()
    assert entry[1:3] == ("merge_student", "2099-0002 into 2099-0001")
    assert entry[3]["email"] == ["ben@example.com", None] and "CS102 CS3" in entry[3]["classes"][1]
    assert "45" not in str(entry)  # never a score


def test_the_side_with_scores_wins_in_a_shared_class(admin, teacher, two_classes):
    score(teacher, CS101, "2099-0002", 20)  # Ana has none there
    assert merge(admin).status_code == 200
    assert one("SELECT student_id, score FROM takes WHERE subject_code = 'CS101'") == ("2099-0001", 20)
    assert rows("SELECT student_id, subject_code FROM enrolls ORDER BY 2") == [("2099-0001", "CS101"), ("2099-0001", "CS102")]


@pytest.mark.parametrize("is_deleted", [False, True])
def test_stops_if_both_have_scores_in_the_same_class(admin, teacher, two_classes, is_deleted):
    score(teacher, CS101, "2099-0001", 0)  # a zero is a score too
    score(teacher, CS101, "2099-0002", 20)
    if is_deleted:
        execute_query("UPDATE section SET deleted_at = now() WHERE subject_code = 'CS101'")
    before = rows("SELECT * FROM takes ORDER BY 1, 6"), rows("SELECT * FROM students ORDER BY 1"), rows("SELECT * FROM enrolls ORDER BY 1, 3")
    assert merge_preview(admin).json["has_conflict"] is True
    response = merge(admin)
    assert response.status_code == 409 and "scores in the same class" in response.json["message"]
    assert (rows("SELECT * FROM takes ORDER BY 1, 6"), rows("SELECT * FROM students ORDER BY 1"), rows("SELECT * FROM enrolls ORDER BY 1, 3")) == before
    assert log() == []


def test_only_the_shown_merge_can_be_confirmed(admin, teacher, two_classes):
    token = merge_preview(admin).json["token"]
    score(teacher, CS101, "2099-0002", 20)
    assert merge(admin, token=token).json["code"] == "preview_changed"
    assert merge(admin, "2099-0001", "2099-0002", token=token).status_code == 409  # not the other way around


@pytest.mark.parametrize("duplicate,correct,status", [("2099-0001", "2099-0001", 400), ("", "2099-0001", 400), ("2099-9999", "2099-0001", 404), (None, None, 400)])
def test_a_merge_needs_two_students(admin, duplicate, correct, status):
    assert merge_preview(admin, duplicate, correct).status_code == status
    assert merge(admin, duplicate, correct, token="x").status_code == status


def test_a_score_is_never_lost_while_merging(app, admin, teacher, two_classes):
    """Either the score is saved before the merge and stops it, or it is refused."""
    token = merge_preview(admin).json["token"]
    body = {**CS101, "student_id": "2099-0002", "asmtId": "Midterm Exam", "asmtScore": 20}
    answers = at_the_same_time(
        app, (TEACHER, lambda c: c.put("/api/v2/class_record", json=body)),
        (3, lambda c: c.post("/api/admin/students/merge", json={"duplicate_id": "2099-0002", "correct_id": "2099-0001", "token": token})),
    )
    saved = one("SELECT count(*) FROM takes WHERE subject_code = 'CS101' AND score = 20")[0]
    assert answers in ([(200, None), (404, None)], [(200, None), (409, "preview_changed")])
    assert saved == (1 if (409, "preview_changed") in answers else 0)
