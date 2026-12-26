"""School years: admins add and remove them, and teachers create classes in them."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from src.admin import school_years as admin_years
from src.database import FetchMode, execute_query
from src.utils.school_years import current_year, is_school_year, next_year
from src.utils.sessions import start_session
from tests.conftest import ADMIN, CS101, TEACHER, one


@pytest.fixture(autouse=True)
def december_2026(monkeypatch):
    """The tests must give the same result next year."""
    monkeypatch.setattr(admin_years, "current_year", lambda: "2026-2027")


def years(client):
    return client.get("/api/admin/school_years").json


def add(client, academic_year):
    return client.post("/api/admin/school_years", json={"academic_year": academic_year})


def remove(client, academic_year):
    return client.delete("/api/admin/school_years", json={"academic_year": academic_year})


def new_class(academic_year, semester="1", section="NEW"):
    return {
        "sectionCodeValue": section, "subjectCodeValue": "CS101", "subjectNameValue": "Programming", "academicYearValue": academic_year,
        "semesterValue": semester, "learningOutcomeValues": ["One"],
    }


def log():
    return execute_query("SELECT changed_by, action, target, changes FROM change_log ORDER BY id", fetch=FetchMode.ALL)


@pytest.mark.parametrize("today,expected", [
    (date(2026, 7, 31), "2025-2026"), (date(2026, 8, 1), "2026-2027"), (date(2026, 12, 31), "2026-2027"),
    (date(2027, 1, 1), "2026-2027"), (date(2027, 7, 31), "2026-2027"), (date(2099, 12, 1), "2099-2100"),
])
def test_a_school_year_starts_in_august(today, expected):
    assert current_year(today) == expected and is_school_year(expected)
    assert next_year("2026-2027") == "2027-2028" and next_year("2099-2100") == "2100-2101"


def test_add_the_next_year(admin, teacher):
    assert years(admin) == {
        "years": [{"academic_year": "2026-2027", "class_count": 2, "deleted_count": 0}],
        "current_year": "2026-2027", "is_current_missing": False, "next_year": "2027-2028",
    }
    assert teacher.post("/api/section", json=new_class("2027-2028")).json["code"] == "term_closed"
    assert add(admin, " 2027-2028 ").status_code == 201
    assert years(admin)["next_year"] == "2028-2029"
    assert teacher.get("/api/section/academic_years").json["academic_years"] == ["2027-2028", "2026-2027"]
    for semester in "123":
        assert teacher.post("/api/section", json=new_class("2027-2028", semester)).status_code == 201
    assert log() == [("admin@g.msuiit.edu.ph", "add_school_year", "2027-2028", {"year_status": ["not open", "open"]})]


@pytest.mark.parametrize("value,status", [
    ("2026-2027", 409), ("2027-2029", 400), ("2028-2027", 400), ("2027-2027", 400), ("2027", 400), ("2027-28", 400), ("2027/2028", 400),
    ("next", 400), ("", 400), (None, 400), (2027, 400), (["2027-2028"], 400), ("1999-2000", 400), ("2032-2033", 400), ("２０２７-２０２８", 400), ("2027-2028\n1", 400),
])
def test_duplicates_and_invalid_years_are_refused(admin, value, status):
    response = add(admin, value)
    assert response.status_code == status, response.json
    assert one("SELECT count(*) FROM offering_schedule") == (2,) and log() == []


def test_the_first_and_last_possible_years(admin):
    assert add(admin, "2000-2001").status_code == 201 and add(admin, "2031-2032").status_code == 201


def test_a_reminder_when_the_current_year_is_missing(admin, monkeypatch):
    monkeypatch.setattr(admin_years, "current_year", lambda: "2028-2029")
    found = years(admin)
    assert found["is_current_missing"] is True and found["next_year"] == "2028-2029"
    add(admin, "2028-2029")
    assert (years(admin)["is_current_missing"], years(admin)["next_year"]) == (False, "2029-2030")


def test_works_without_any_year(admin):
    execute_query("DELETE FROM section; DELETE FROM offering_schedule")
    assert years(admin) == {"years": [], "current_year": "2026-2027", "is_current_missing": True, "next_year": "2026-2027"}


def test_a_used_year_cannot_be_removed(admin, teacher):
    assert "used by 2 classes, so" in remove(admin, "2026-2027").json["message"]
    execute_query("DELETE FROM section WHERE subject_code = 'CS102'")
    teacher.delete("/api/section", json={**CS101, "typed_section_code": "CS3"})
    response = remove(admin, "2026-2027")
    assert response.status_code == 409 and "used by 1 class, including 1 deleted" in response.json["message"]
    assert years(admin)["years"] == [{"academic_year": "2026-2027", "class_count": 0, "deleted_count": 1}]
    assert teacher.post("/api/section/restore", json=CS101).status_code == 200


def test_remove_an_unused_year(admin):
    add(admin, "2027-2028")
    assert remove(admin, "2027-2028").status_code == 200
    assert remove(admin, "2027-2028").status_code == 404 and remove(admin, None).status_code == remove(admin, ["2026-2027"]).status_code == 400
    assert [row[1:] for row in log()][1:] == [("remove_school_year", "2027-2028", {"year_status": ["open", "not open"]})]


def test_editing_and_duplicating_into_a_closed_term(teacher):
    edited = {**CS101, **new_class("2027-2028"), "learningOutcomeValues": ["Write programs"]}
    assert teacher.put("/api/section", json=edited).json["code"] == "term_closed"
    copy = {"new_section_code": "CS3", "new_academic_year": "2027-2028", "new_semester": "Summer Term", "include_asmts": True}
    response = teacher.post("/api/section/duplicate", json={**CS101, **copy})
    assert response.status_code == 409 and "Summer Term of 2027-2028 is not open yet" in response.json["message"]


def at_the_same_time(app, *requests):
    def run(request):
        user_id, send = request
        client = app.test_client()
        client.set_cookie("auth_token", start_session(user_id))
        return send(client).status_code

    with ThreadPoolExecutor(len(requests)) as pool:
        return list(pool.map(run, requests))


def test_two_admins_add_the_same_year(app, admin):
    for start in range(2027, 2031):
        year = f"{start}-{start + 1}"
        assert sorted(at_the_same_time(app, *[(ADMIN, lambda c: add(c, year))] * 2)) == [201, 409]
        assert one("SELECT count(*) FROM offering_schedule WHERE academic_year = %s", (year,)) == (3,)


def test_removing_a_year_while_a_class_is_created(app, admin, teacher):
    for number in range(15):
        add(admin, "2027-2028")
        removed, created = at_the_same_time(app, (ADMIN, lambda c: remove(c, "2027-2028")), (TEACHER, lambda c: c.post("/api/section", json=new_class("2027-2028"))))
        assert (removed, created) in ((200, 409), (409, 201))
        execute_query("DELETE FROM section WHERE section_code = 'NEW'")
        remove(admin, "2027-2028")
