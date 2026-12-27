"""Colleges and their departments, for admins. A department offers courses, and teachers can belong to one."""
from psycopg2.errors import UniqueViolation

from ..database import db_cursor
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError
from ..utils.validation import read_text
from .accounts import lock_admins


def get_departments() -> dict:
    with db_cursor() as cursor:
        return {
            "colleges": fetch_dicts(cursor, "SELECT id, code, name, needs_review, source, (SELECT count(*) FROM departments d WHERE d.college_id = c.id) AS department_count, (SELECT count(*) FROM programs p WHERE p.college_id = c.id) AS program_count FROM colleges c ORDER BY code"),
            "departments": fetch_dicts(
                cursor,
                "SELECT d.id, d.name, d.college_id, d.needs_review, d.source, c.code AS college, (SELECT count(*) FROM courses WHERE department_id = d.id) AS course_count, "
                "(SELECT count(*) FROM users WHERE department_id = d.id) AS teacher_count, (SELECT count(*) FROM programs WHERE department_id = d.id) AS program_count "
                "FROM departments d LEFT JOIN colleges c ON c.id = d.college_id ORDER BY c.code NULLS FIRST, lower(d.name)"
            ),
        }


def _count(number: int, one: str) -> str:
    return f"{number} {one}" if number == 1 else f"{number} {one}s"


def _refuse_if_used(name: str, numbers: tuple, things: tuple):
    used = [_count(number, one) for number, one in zip(numbers, things) if number]
    if used:
        raise ApiError(f"{name} has {' and '.join(used)}, so it can't be deleted.", 409)


def _lock(cursor, table: str, row_id: int, what: str) -> dict:
    found = fetch_dicts(cursor, f"SELECT * FROM {table} WHERE id = %s FOR UPDATE", (row_id,))
    if not found:
        raise ApiError(f"This {what} was not found.", 404)
    return found[0]


# ---- Colleges

def save_college(college_id: int | None, code, name) -> int:
    """Add a college, or change the one with this ID."""
    new = {"college": read_text(code, "Code", 10).upper(), "college_name": read_text(name, "Name", 128)}
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            if college_id is None:
                cursor.execute("INSERT INTO colleges (code, name) VALUES (%s, %s) RETURNING id", (new["college"], new["college_name"]))
                college_id = cursor.fetchone()[0]
                add_to_log(cursor, "add_college", new["college"], {"college_name": [None, new["college_name"]]})
                return college_id
            college = _lock(cursor, "colleges", college_id, "college")
            changes = find_changes({"college": college["code"], "college_name": college["name"]}, new, new)
            if college["needs_review"]:
                changes["review"] = ["needs review", "correct"]
            if changes:
                cursor.execute("UPDATE colleges SET needs_review = false, code = %s, name = %s WHERE id = %s", (new["college"], new["college_name"], college_id))
                add_to_log(cursor, "edit_college", college["code"], changes)
            return college_id
    except UniqueViolation:
        raise ApiError("Another college already has this code.", 409)


def delete_college(college_id: int):
    with db_cursor() as cursor:
        lock_admins(cursor)
        college = _lock(cursor, "colleges", college_id, "college")
        cursor.execute(
            "SELECT (SELECT count(*) FROM departments WHERE college_id = %s), (SELECT count(*) FROM programs WHERE college_id = %s)", (college_id, college_id)
        )
        _refuse_if_used(college["code"], cursor.fetchone(), ("department", "program"))
        cursor.execute("DELETE FROM colleges WHERE id = %s", (college_id,))
        add_to_log(cursor, "delete_college", college["code"], {"college_name": [college["name"], None]})


# ---- Departments

def save_department(department_id: int | None, name, college_id) -> int:
    name = read_text(name, "Name", 128)
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            if type(college_id) is not int:
                raise ApiError("Choose a college.")
            college = _lock(cursor, "colleges", college_id, "college")
            if department_id is None:
                cursor.execute("INSERT INTO departments (name, college_id) VALUES (%s, %s) RETURNING id", (name, college_id))
                department_id = cursor.fetchone()[0]
                add_to_log(cursor, "add_department", name, {"college": [None, college["code"]]})
                return department_id
            department = _lock(cursor, "departments", department_id, "department")
            cursor.execute("SELECT code FROM colleges WHERE id = %s", (department["college_id"],))
            old_college = cursor.fetchone()
            changes = find_changes(
                {"department_name": department["name"], "college": old_college and old_college[0]},
                {"department_name": name, "college": college["code"]}, ("department_name", "college")
            )
            if department["needs_review"]:
                changes["review"] = ["needs review", "correct"]
            if changes:
                cursor.execute("UPDATE departments SET needs_review = false, name = %s, college_id = %s WHERE id = %s", (name, college_id, department_id))
                add_to_log(cursor, "edit_department", department["name"], changes)
            return department_id
    except UniqueViolation:
        raise ApiError("Another department already has this name.", 409)


def delete_department(department_id: int):
    with db_cursor() as cursor:
        lock_admins(cursor)
        department = _lock(cursor, "departments", department_id, "department")
        cursor.execute(
            "SELECT (SELECT count(*) FROM courses WHERE department_id = %s), (SELECT count(*) FROM users WHERE department_id = %s), "
            "(SELECT count(*) FROM programs WHERE department_id = %s)", (department_id,) * 3
        )
        _refuse_if_used(department["name"], cursor.fetchone(), ("course", "teacher", "program"))
        cursor.execute("DELETE FROM departments WHERE id = %s", (department_id,))
        add_to_log(cursor, "delete_department", department["name"], {"department_name": [department["name"], None]})
