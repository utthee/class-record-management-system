import re

from psycopg2.errors import UniqueViolation

from ..database import FetchMode, db_cursor, execute_query
from ..grades.class_grades import fetch_dicts, lock_class
from ..outcomes.program_outcome_rules import clean_program
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError
from ..utils.validation import read_date

STUDENT_FIELDS = {
    "student_number": "Student ID",
    "first_name": "First name",
    "last_name": "Last name",
    "year_level": "Year level",
    "program_code": "Program",
    "email": "Email",
}

# A student with the code of the program. Everywhere else, the program is linked by its ID
STUDENTS = "students st LEFT JOIN programs p ON p.id = st.program_id"
STUDENT_COLUMNS = (
    "st.id, st.student_number, st.first_name, st.last_name, st.year_level, p.code AS program_code, st.email, "
    "st.email_changed_at, st.needs_review, st.created_by, st.created_at"
)

# The date of an email change, or NULL if this teacher has already dismissed it.
# st is the student, and the parameter is the ID of the teacher
EMAIL_NOTICE = """
    CASE WHEN EXISTS (
        SELECT 1 FROM dismissed_email_notices d
        WHERE d.student_id = st.id AND d.user_id = %s AND d.email_changed_at >= st.email_changed_at
    ) THEN NULL ELSE st.email_changed_at END AS email_changed_at
"""


def lock_student(cursor, student_id) -> dict | None:
    """Read a student and keep others from changing it. The ID is the permanent one."""
    if type(student_id) is not int:
        return None
    found = fetch_dicts(cursor, f"SELECT {STUDENT_COLUMNS} FROM {STUDENTS} WHERE st.id = %s FOR UPDATE OF st", (student_id,))
    return found[0] if found else None


def find_student(student_number) -> dict | None:
    return execute_query(f"SELECT {STUDENT_COLUMNS} FROM {STUDENTS} WHERE st.student_number = %s", (student_number,), FetchMode.ONE, as_dict=True)


def get_class_students(user_id: int, class_id: int) -> list[dict]:
    """
    is_shared: also in a class of another teacher, so the details can't be edited. A deleted
    class counts too, because it can be restored.
    """
    return execute_query(
        f"SELECT st.id, e.id AS enrollment_id, st.student_number, st.first_name, st.last_name, st.year_level, p.code AS program_code, st.email, e.joined_on::text, "
        f"{EMAIL_NOTICE}, EXISTS (SELECT 1 FROM enrollments o JOIN classes cl ON cl.id = o.class_id WHERE o.student_id = st.id AND cl.teacher_id <> %s) AS is_shared "
        f"FROM {STUDENTS} JOIN enrollments e ON e.student_id = st.id WHERE e.class_id = %s",
        (user_id, user_id, class_id), FetchMode.ALL, as_dict=True
    )


# ---- The students of a class

def remove_from_class(class_id: int, enrollment_id: int):
    """The student stays in the system. The teacher confirmed that the scores and attendance in this class go too."""
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        cursor.execute("SELECT 1 FROM enrollments WHERE id = %s AND class_id = %s FOR UPDATE", (enrollment_id, class_id))
        if cursor.fetchone() is None:
            raise ApiError("This student is not in this class anymore.", 404)
        cursor.execute("DELETE FROM scores WHERE enrollment_id = %s", (enrollment_id,))
        cursor.execute("DELETE FROM attendance_marks WHERE enrollment_id = %s", (enrollment_id,))
        cursor.execute("DELETE FROM enrollments WHERE id = %s", (enrollment_id,))


def set_joined_on(class_id: int, enrollment_id: int, data: dict):
    """
    When a student joined the class late, or None for from the start. Class days before it are not waiting for a
    mark. The marks that are there already stay and count, so no grade changes.
    """
    if "joined_on" not in data:
        raise ApiError("Choose a date.")
    joined_on = None if data["joined_on"] is None else read_date(data["joined_on"])
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        cursor.execute("UPDATE enrollments SET joined_on = %s WHERE id = %s AND class_id = %s", (joined_on, enrollment_id, class_id))
        if cursor.rowcount == 0:
            raise ApiError("This student is not in this class anymore.", 404)


def enroll(cursor, class_id: int, student_ids: list[int]):
    """The class must be locked, because an assessment added at the same moment would miss the new students."""
    cursor.executemany("INSERT INTO enrollments (class_id, student_id) VALUES (%s, %s)", [(class_id, student_id) for student_id in student_ids])


def enroll_student(class_id: int, student_number: str) -> dict:
    """Add a student who is in the system. Returns only the name and ID, because the teacher confirmed nothing else."""
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id)
            found = fetch_dicts(cursor, "SELECT id, student_number, first_name, last_name FROM students WHERE student_number = %s FOR SHARE", (student_number,))
            if not found:
                raise ApiError(f"Student {student_number} does not exist in the database.", 404)
            enroll(cursor, class_id, [found[0].pop("id")])
            return found[0]
    except UniqueViolation:
        raise ApiError(f"Student {student_number} is already enrolled.", 409)


def get_taught_emails(user_id: int) -> set[str]:
    """Grades may only be emailed to students in the teacher's own classes."""
    rows = execute_query(
        "SELECT DISTINCT lower(st.email) FROM enrollments e JOIN classes cl ON cl.id = e.class_id JOIN students st ON st.id = e.student_id "
        "WHERE cl.teacher_id = %s AND cl.deleted_at IS NULL",
        (user_id,), FetchMode.ALL
    )
    return {email for (email,) in rows}


# ---- The details of a student

def clean_details(details) -> dict:
    """Clean the details of a student. Only the program may be empty."""
    cleaned = {field: str(details.get(field) or "").strip() for field in STUDENT_FIELDS}
    for field, label in STUDENT_FIELDS.items():
        if not cleaned[field] and field != "program_code":
            raise ApiError(f"{label} cannot be empty.")
    if not re.fullmatch(r"[1-9]", cleaned["year_level"]):
        raise ApiError("Year level must be a number from 1 to 9.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned["email"]):
        raise ApiError("Enter a complete email address.")
    return {**cleaned, "year_level": int(cleaned["year_level"]), "program_code": clean_program(cleaned["program_code"])}


def find_programs(cursor, codes) -> dict[str, int]:
    """{code: ID} of the programs that exist."""
    return {row["code"]: row["id"] for row in fetch_dicts(cursor, "SELECT code, id FROM programs WHERE code = ANY(%s)", (list(codes),))}


def update_details(cursor, student_id: int, details: dict):
    code = details["program_code"]
    program_id = find_programs(cursor, [code]).get(code)
    if code and program_id is None:
        raise ApiError(f"There is no program with the code {code}. An administrator can add it.")
    try:
        cursor.execute(
            "UPDATE students SET student_number = %s, first_name = %s, last_name = %s, year_level = %s, program_id = %s, email = %s WHERE id = %s",
            (details["student_number"], details["first_name"], details["last_name"], details["year_level"], program_id, details["email"], student_id)
        )
    except UniqueViolation:
        raise ApiError("Student ID and Email must be unique.", 409)


def correct_details(cursor, current: dict, details: dict, changed_by=None):
    """
    A correction by an admin or the maintainer. It is logged, and the teachers of the student are told
    when the email changed. current is what the person saw.
    """
    if lock_student(cursor, current["id"]) != current:
        raise ApiError("This student was changed by someone else just now. Try again.", 409)
    changes = find_changes(current, details, STUDENT_FIELDS)
    update_details(cursor, current["id"], details)
    if "email" in changes:
        cursor.execute("UPDATE students SET email_changed_at = now() WHERE id = %s", (current["id"],))
    add_to_log(cursor, "correct_student", current["student_number"], changes, changed_by)


def edit_student(user_id: int, student_id: int, details: dict):
    """
    Student details are used in every class of the student. A teacher may only edit them if the
    student is in one of their classes and in none of another teacher.
    """
    details = clean_details(details)
    with db_cursor(as_dict=True) as cursor:
        # The lock keeps another teacher from adding the student during the edit
        student = lock_student(cursor, student_id)
        cursor.execute("SELECT cl.teacher_id, cl.deleted_at FROM enrollments e JOIN classes cl ON cl.id = e.class_id WHERE e.student_id = %s", (student_id,))
        classes = cursor.fetchall()
        if not any(row["teacher_id"] == user_id and row["deleted_at"] is None for row in classes):
            raise ApiError("Student not found in your classes.", 404)
        if {row["teacher_id"] for row in classes} != {user_id}:
            raise ApiError(
                "This student is also in another teacher's class, so you can't change their details. "
                "Ask an administrator to correct them.", 403
            )
        # The teacher knows about their own change, so an older notice is not needed
        cursor.execute("UPDATE students SET email_changed_at = NULL WHERE id = %s AND email <> %s", (student_id, details["email"]))
        update_details(cursor, student_id, details)
        changes = find_changes(student, details, STUDENT_FIELDS)
        if changes:
            add_to_log(cursor, "edit_student", student["student_number"], changes)


def dismiss_email_notice(user_id: int, student_id: int, email):
    """Hide the notice for one teacher. email is the address that the teacher saw."""
    with db_cursor(as_dict=True) as cursor:
        # The lock keeps the email from changing again before this is saved
        cursor.execute("SELECT email, email_changed_at FROM students WHERE id = %s FOR SHARE", (student_id,))
        student = cursor.fetchone()
        cursor.execute(
            "SELECT 1 FROM enrollments e JOIN classes cl ON cl.id = e.class_id WHERE e.student_id = %s AND cl.teacher_id = %s AND cl.deleted_at IS NULL LIMIT 1",
            (student_id, user_id)
        )
        if student is None or cursor.fetchone() is None:
            raise ApiError("Student not found in your classes.", 404)
        if student["email"] != email:
            raise ApiError("The email has changed again. Refresh the page to see the new address.", 409)
        if student["email_changed_at"] is None:
            return
        cursor.execute(
            "INSERT INTO dismissed_email_notices (user_id, student_id, email_changed_at) VALUES (%s, %s, %s) "
            "ON CONFLICT (user_id, student_id) DO UPDATE SET email_changed_at = EXCLUDED.email_changed_at",
            (user_id, student_id, student["email_changed_at"])
        )
