"""
Adding students who are not in the system yet, one at a time or from a CSV file.

Every row is checked by the same rules. A teacher only sees the name and ID of a student who
already exists, and never changes the saved details this way.
"""
import re

from psycopg2.errors import DeadlockDetected, UniqueViolation
from psycopg2.extras import execute_values

from config import SCHOOL_EMAIL_DOMAIN
from ..database import FetchMode, execute_query
from ..grades.class_grades import fetch_dicts, lock_class
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .model import STUDENT_COLUMNS, STUDENTS, enroll, find_programs

FIELDS = {
    "student_number": "Student ID", "first_name": "First name", "last_name": "Last name",
    "email": "School email", "program_code": "Program", "year_level": "Year level",
}
LENGTHS = {"student_number": 10, "first_name": 50, "last_name": 50, "email": 255, "program_code": 10, "year_level": 1}
CLASS_ROWS = 500  # the most a teacher can import at once
CHANGED = "The students have changed since you checked them. Check again."


# ---- Checking what was typed

def read_row(row) -> dict[str, str]:
    """All fields as clean text. A missing one is empty."""
    if not isinstance(row, dict):
        raise ApiError("The students are not in the right format.")
    values = {}
    for field in FIELDS:
        value = row.get(field)
        if value is not None and (isinstance(value, bool) or not isinstance(value, (str, int))):
            raise ApiError("The students are not in the right format.")
        # Names typed with two spaces are the same name
        values[field] = " ".join(str("" if value is None else value).split())
    values["email"] = values["email"].lower()
    values["program_code"] = values["program_code"].upper()
    return values


def read_rows(rows, limit: int) -> list[dict[str, str]]:
    if not isinstance(rows, list) or not rows:
        raise ApiError("There are no students in this file.")
    if len(rows) > limit:
        raise ApiError(f"This file has {len(rows)} students. Import up to {limit} at once.")
    return [read_row(row) for row in rows]


def is_school_email(email: str) -> bool:
    return re.fullmatch(rf"[^@\s]+@{re.escape(SCHOOL_EMAIL_DOMAIN)}", email) is not None


def find_errors(row: dict[str, str], programs: set[str] | None) -> dict[str, str]:
    """{field: what to fix} for the details of a new student. programs is None if any code is fine."""
    errors = {field: f"{label} is missing" for field, label in FIELDS.items() if not row[field]}
    checks = {
        "student_number": (re.fullmatch(r"[0-9]{4}-[0-9]{4}", row["student_number"]), "Use the format 2026-0001"),
        "email": (is_school_email(row["email"]), f"Use an email that ends in @{SCHOOL_EMAIL_DOMAIN}"),
        "year_level": (re.fullmatch(r"[1-9]", row["year_level"]), "Use a year from 1 to 9"),
        "program_code": (programs is None or row["program_code"] in programs, "Choose a program from the list"),
    }
    for field, limit in LENGTHS.items():
        if field not in errors and len(row[field]) > limit and field != "year_level":
            errors[field] = f"{FIELDS[field]} can't be longer than {limit} characters"
    for field, (is_fine, message) in checks.items():
        if field not in errors and not is_fine:
            errors[field] = message
    return errors


def get_program_list() -> list[dict]:
    """Every program. One without a name still has to be set up by an admin."""
    return execute_query("SELECT code, name FROM programs ORDER BY code", fetch=FetchMode.ALL, as_dict=True)


# ---- Finding students who exist

def is_similar_id(a: str, b: str) -> bool:
    """One digit is different, missing or extra, or two neighbors are swapped. Dashes don't count."""
    a, b = a.replace("-", ""), b.replace("-", "")
    if a == b:
        return True
    if len(a) == len(b):
        different = [i for i in range(len(a)) if a[i] != b[i]]
        return len(different) == 1 or (
            len(different) == 2 and different[1] == different[0] + 1 and a[different[0]] == b[different[1]] and a[different[1]] == b[different[0]]
        )
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and any(long[:i] + long[i + 1:] == short for i in range(len(long)))


class Existing:
    """The saved students that matter for some rows. Every query uses an index."""

    def __init__(self, cursor, rows):
        def fetch(query, *params):
            return fetch_dicts(cursor, query, params)

        # IDs come last. A student who is saved between these queries is then found by ID, and not only as
        # someone with the same email or name
        self.emails = {
            student["email"].lower(): student["student_number"]
            for student in fetch("SELECT student_number, email FROM students WHERE lower(email) = ANY(%s)", [row["email"] for row in rows if row["email"]])
        }
        names = list({(row["last_name"].lower(), row["first_name"].lower()) for row in rows if row["last_name"]})
        self.names = {}
        if names:
            found = fetch(
                "SELECT student_number, first_name, last_name FROM students JOIN unnest(%s::text[], %s::text[]) AS wanted (last, first) "
                "ON lower(last_name) = wanted.last AND lower(first_name) = wanted.first",
                [last for last, _ in names], [first for _, first in names]
            )
            for student in found:
                self.names.setdefault((student["last_name"].lower(), student["first_name"].lower()), []).append(student)
        self.students = {
            student["student_number"]: student
            for student in fetch(f"SELECT {STUDENT_COLUMNS} FROM {STUDENTS} WHERE st.student_number = ANY(%s)", [row["student_number"] for row in rows])
        }

    def similar(self, row) -> list[dict]:
        """Students with the same name and nearly the same ID. Only names and IDs."""
        found = self.names.get((row["last_name"].lower(), row["first_name"].lower()), [])
        return [student for student in found if is_similar_id(student["student_number"], row["student_number"])]


def public(student) -> dict:
    """All that a teacher may see before the student is in their class."""
    return {field: student[field] for field in ("student_number", "first_name", "last_name")}


def _saved_text(student, field) -> str:
    return " ".join(str(student[field] if student[field] is not None else "").split())


def is_different(row, student) -> bool:
    """Whether the file has other details than the saved ones. Empty fields don't count."""
    return any(row[field] and row[field].lower() != _saved_text(student, field).lower() for field in FIELDS)


# ---- One class

def check_rows(cursor, class_id: int, rows) -> list[dict]:
    """
    What would happen to each row: "enrolled" (already in the class), "existing", "new" or
    "error". A new one may have "similar" students that the teacher must look at.
    """
    existing = Existing(cursor, rows)
    known = {student["id"]: number for number, student in existing.students.items()}
    enrolled = {
        known[row["student_id"]]
        for row in fetch_dicts(cursor, "SELECT student_id FROM enrollments WHERE class_id = %s AND student_id = ANY(%s)", (class_id, list(known)))
    }
    programs = {program["code"] for program in get_program_list()}

    results, ids, emails, new = [], {}, {}, []
    for number, row in enumerate(rows, start=1):
        student_number = row["student_number"]
        student = existing.students.get(student_number)
        if student_number and student_number in ids:
            results.append({"status": "error", "errors": {"student_number": "This ID is in the list twice"}})
            continue
        ids[student_number] = number
        if student:
            status = "enrolled" if student_number in enrolled else "existing"
            results.append({"status": status, "student": public(student), "is_different": is_different(row, student)})
            continue

        errors = find_errors(row, programs)
        if "email" not in errors and row["email"] in existing.emails:
            errors["email"] = "Another student already uses this email"
        elif "email" not in errors and row["email"] in emails:
            errors["email"] = "This email is in the list twice"
        emails[row["email"]] = number
        if errors:
            results.append({"status": "error", "errors": errors})
            continue
        # Also compare with the other new students in the same file
        twins = [public(other) for other in new if (other["last_name"].lower(), other["first_name"].lower())
                 == (row["last_name"].lower(), row["first_name"].lower()) and is_similar_id(other["student_number"], student_number)]
        new.append(row)
        results.append({"status": "new", "similar": [public(other) for other in existing.similar(row)] + twins})
    return results


def look_up(cursor, class_id: int, student_number) -> dict:
    """The first step of adding a student."""
    row = read_row({"student_number": student_number})
    if not row["student_number"]:
        raise ApiError("Student ID cannot be empty.")
    [result] = check_rows(cursor, class_id, [row])
    if result["status"] == "error":
        # The other fields are only asked for in the next step
        if result["errors"].get("student_number"):
            raise ApiError(f"There is no student with this ID. {result['errors']['student_number']} for a new one.")
        return {"status": "new"}
    return {"status": result["status"], "student": result["student"]}


def _create(cursor, rows, user_id) -> list[int]:
    """Save new students and return their IDs. The change log and an admin can see who added them."""
    programs = find_programs(cursor, {row["program_code"] for row in rows})
    ids = execute_values(
        cursor,
        "INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email, needs_review, created_by) VALUES %s RETURNING id",
        [
            (row["student_number"], row["first_name"], row["last_name"], int(row["year_level"]), programs[row["program_code"]], row["email"], True, user_id)
            for row in rows
        ],
        fetch=True
    )
    for row in rows:
        details = {field: [None, row[field]] for field in FIELDS if field != "student_number"}
        add_to_log(cursor, "create_student", row["student_number"], details)
    return [student_id for (student_id,) in ids]


def _confirmed(value) -> set[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ApiError("The confirmed students are not in the right format.")
    return set(value)


def save_students(cursor, class_id: int, rows, user_id, not_duplicates, only_new=False) -> list[dict]:
    """
    Create the new students and enroll them with the existing ones, all together or not at all.
    not_duplicates are the IDs of new students that the teacher confirmed, although a similar one exists.
    only_new refuses students who exist by now, because the teacher has not seen and confirmed them.
    """
    not_duplicates = _confirmed(not_duplicates)
    # The class can't be deleted, and an assessment added right now would miss the new students
    lock_class(cursor, class_id)
    results = check_rows(cursor, class_id, rows)
    if only_new and any(result["status"] in ("existing", "enrolled") for result in results):
        raise ApiError("A student with this ID already exists.", 409, code="just_added")
    wrong = [message for result in results if result["status"] == "error" for message in result["errors"].values()]
    if wrong:
        raise ApiError(f"{wrong[0]}." if len(rows) == 1 else CHANGED, 409 if len(rows) > 1 else 400,
                       data={"errors": results[0]["errors"]} if len(rows) == 1 else None)
    for row, result in zip(rows, results):
        if result.get("similar") and row["student_number"] not in not_duplicates:
            raise ApiError("A student with the same name has nearly the same ID. Check if this is the same person.", 409,
                           code="possible_duplicate", data={"similar": result["similar"]})

    # Sorted, so two files with the same students wait for each other instead of getting stuck
    new = sorted((row for row, result in zip(rows, results) if result["status"] == "new"), key=lambda row: row["student_number"])
    try:
        ids = _create(cursor, new, user_id) if new else []
        found = [row["student_number"] for row, result in zip(rows, results) if result["status"] == "existing"]
        ids += [row["id"] for row in fetch_dicts(cursor, "SELECT id FROM students WHERE student_number = ANY(%s) ORDER BY id FOR SHARE", (found,))]
        enroll(cursor, class_id, sorted(ids))
    except (UniqueViolation, DeadlockDetected):
        # Someone else added the same student at the same moment. Nothing of this request is saved
        raise ApiError("Someone just added a student with this ID or email. Check again.", 409, code="just_added")
    return results
