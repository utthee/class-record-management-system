import pytest

from tests.conftest import CS101, CS102, assessment, one


@pytest.mark.parametrize("title", [
    "Rizal's Quiz",
    "Quiz_1",
    "50% Exam",
    "X') Over (), (Select 1) As \"Y",
    "A Very Long Midterm Examination Title That Is More Than Sixty Three Characters",
])
def test_any_title_works_in_the_class_record(teacher, title):
    assert teacher.post("/api/section/assessments/add", json=assessment(title)).status_code == 200
    saved_title = title.title()

    save = teacher.put("/api/v2/class_record", json={
        **CS101, "asmtId": saved_title, "asmtScore": 45, "percentage": "27.00", "student_id": "2099-0001",
    })
    assert save.status_code == 200

    record = teacher.get("/api/class_record", query_string=CS101).json
    assert record["class_records"][0][saved_title] == 45
    assert record["assessments"][saved_title]["max_score"] == 50
    assert one("SELECT grade FROM enrolls") == (27.0,)

    achievement = teacher.get("/api/achievements", query_string=CS101).json["data"][0]
    assert achievement["clo_info"][0]["average_normalized"] == 90


def test_class_record_without_assessments(teacher):
    assert teacher.get("/api/class_record", query_string=CS101).json == {
        "class_records": None, "assessments": None,
    }


def test_missing_and_zero_are_different(teacher):
    def save(score):
        body = {**CS101, "asmtId": "Midterm Exam", "asmtScore": score, "percentage": "0.00", "student_id": "2099-0001"}
        assert teacher.put("/api/v2/class_record", json=body).status_code == 200
        shown = teacher.get("/api/class_record", query_string=CS101).json["class_records"][0]["Midterm Exam"]
        return shown, one("SELECT score, needs_review FROM takes")

    teacher.post("/api/section/assessments/add", json=assessment())
    assert one("SELECT score, needs_review FROM takes") == (None, False)  # new cells start empty
    assert save(0) == (0, (0, False))
    assert save(None) == (None, (None, False))


def test_new_students_start_without_scores(teacher):
    teacher.post("/api/section/assessments/add", json=assessment())
    teacher.post("/api/add/student", query_string=CS101, json={"student_id": "2099-0002"})
    assert one("SELECT score FROM takes WHERE student_id = '2099-0002'") == (None,)
    assert one("SELECT grade FROM enrolls WHERE student_id = '2099-0002'") == (None,)


def test_saving_an_unknown_assessment_is_an_error(teacher):
    body = {**CS101, "asmtId": "Nope", "asmtScore": 1, "percentage": "99", "student_id": "2099-0001"}
    assert teacher.put("/api/v2/class_record", json=body).status_code == 404
    assert one("SELECT grade FROM enrolls") == (0,)


def test_same_section_code_in_two_subjects(teacher):
    response = teacher.post("/api/add/student", query_string=CS102, json={"student_id": "2099-0001"})
    assert response.status_code == 200
    assert response.json["first_name"] == "Ana"


def test_enroll_errors(teacher):
    def enroll(student_id):
        response = teacher.post("/api/add/student", query_string=CS101, json={"student_id": student_id})
        return response.status_code, response.json["error"]

    assert enroll("2099-0001") == (409, "Student 2099-0001 is already enrolled.")
    assert enroll("2099-9999") == (404, "Student 2099-9999 does not exist in the database.")
    assert enroll("") == (400, "Student ID cannot be empty.")


@pytest.mark.parametrize("change,message", [
    ({"first_name": " "}, "First name cannot be empty."),
    ({"year_level": "x"}, "Year level must be a number."),
    ({"email": "ana@example"}, "Enter a complete email address."),
    ({"email": "ben@example.com"}, "Student ID and Email must be unique."),
])
def test_edit_student_errors(teacher, change, message):
    body = {
        "originalId": "2099-0001", "student_id": "2099-0001", "first_name": "Ana", "last_name": "Aquino",
        "year_level": 3, "program_code": "", "email": "ana@example.com", **change,
    }
    assert teacher.post("/api/edit/student", json=body).json["error"] == message
    assert one("SELECT first_name, email FROM students WHERE student_id = '2099-0001'") == ("Ana", "ana@example.com")


def test_unenroll_reports_when_nothing_was_removed(teacher):
    body = {**CS101, "student_id": "2099-0001"}
    assert teacher.post("/api/unenroll", json=body).json == {"success": True}
    assert teacher.post("/api/unenroll", json=body).status_code == 404


def test_import_students(teacher):
    from io import BytesIO
    data = {"file": (BytesIO(b"student_id\n2099-0001\n2099-0002\n2099-9999\n"), "students.csv")}
    result = teacher.post("/api/import/student", query_string=CS101, data=data).json
    assert [s["student_id"] for s in result["viable_data"]] == ["2099-0002"]
    assert result["already_enrolled"] == ["2099-0001"]
    assert result["non_existent"] == ["2099-9999"]
    assert one("SELECT count(*) FROM enrolls") == (2,)


def test_edit_and_delete_assessment(teacher):
    teacher.post("/api/section/assessments/add", json=assessment())
    assert teacher.post("/api/section/assessments/add", json=assessment()).status_code == 409
    edited = assessment("Final Exam", old_title="Midterm Exam")
    assert teacher.put("/api/section/assessments/edit", json=edited).status_code == 200
    assert teacher.put("/api/section/assessments/edit", json=edited).status_code == 404

    listed = teacher.get("/api/section/assessments", query_string=CS101).json["assessments"]
    assert [(a["title"], a["linked_outcomes"], a["date_taken"]) for a in listed] == [("Final Exam", [1], "2026-10-01")]

    delete = {**CS101, "title": "Final Exam"}
    assert teacher.delete("/api/section/assessments/delete", json=delete).status_code == 200
    assert teacher.delete("/api/section/assessments/delete", json=delete).status_code == 404


def test_failed_assessment_is_not_half_saved(teacher):
    response = teacher.post("/api/section/assessments/add", json=assessment(selectedOutcomes=[1, 99]))
    assert (response.status_code, response.json["error"]) == (400, "Choose a learning outcome from the list.")
    assert one("SELECT count(*) FROM assessment") == (0,)


def test_title_that_is_too_long(teacher):
    response = teacher.post("/api/section/assessments/add", json=assessment("A" * 101))
    assert (response.status_code, response.json["message"]) == (400, "Title can't be longer than 100 characters.")


def section_form(**changes):
    return {
        "sectionCodeValue": "CS4", "subjectCodeValue": "CS101", "subjectNameValue": "Programming",
        "academicYearValue": "2026-2027", "semesterValue": "1", "learningOutcomeValues": ["One", "Two"], **changes,
    }


def test_add_edit_and_read_section(teacher):
    assert teacher.post("/api/section", json=section_form()).status_code == 201
    assert teacher.post("/api/section", json=section_form()).status_code == 409

    cs4 = {**CS101, "section_code": "CS4"}
    edited = section_form(sectionCodeValue="CS5", learningOutcomeValues=["One", "Second", "Third"])
    assert teacher.put("/api/section", json={**cs4, **edited}).status_code == 200
    assert teacher.get("/api/section/details", query_string=cs4).status_code == 404
    assert teacher.get("/api/section/details", query_string={**cs4, "section_code": "CS5"}).json == {
        "subject_name": "Programming", "learning_outcomes": ["One", "Second", "Third"],
        "outcome_target": 60, "own_targets": [None, None, None],
    }


def test_duplicate_section(teacher):
    teacher.post("/api/section/assessments/add", json=assessment())
    url = "/api/section/duplicate"
    copy = {
        **CS101, "new_academic_year": "2026-2027", "new_semester": "2nd Semester", "new_section_code": "CS3", "include_asmts": True,
    }
    assert teacher.post(url, json=copy).status_code == 200
    assert teacher.post(url, json=copy).status_code == 409
    copied = teacher.get("/api/section/assessments", query_string={**CS101, "semester": 2}).json
    assert copied["assessments"][0]["linked_outcomes"] == [1]


def test_section_list_has_student_counts(teacher, monkeypatch):
    from src.section import model

    queries = []
    run_query = model.execute_query
    monkeypatch.setattr(model, "execute_query", lambda *a, **k: queries.append(a) or run_query(*a, **k))

    teacher.post("/api/add/student", query_string=CS101, json={"student_id": "2099-0002"})
    sections = teacher.get("/api/section").json["subjects"]

    assert {s["subject_code"]: s["student_count"] for s in sections} == {"CS101": 2, "CS102": 0}
    assert len(queries) == 1
    # The fields that were there before must stay the same
    assert {k: v for k, v in sections[0].items() if k not in ("student_count", "needs_setup", "high_score_count")} == {
        "subject_code": "CS101", "section_code": "CS3", "academic_year": "2026-2027",
        "subject_name": "Programming", "semester": "1st Semester",
    }
