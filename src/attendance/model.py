"""
Class days (sessions) and the marks of the students. A mark that does not exist means "not marked", which
is never the same as absent. The calculation is in attendance_rules.py.
"""
from psycopg2.errors import UniqueViolation
from psycopg2.extras import execute_values

from ..database import db_cursor
from ..grades.class_grades import fetch_dicts, lock_class, read_categories
from ..grades.grade_rules import round_half_up
from ..utils.errors import ApiError
from ..utils.validation import read_date
from .attendance_rules import STATUSES, Attendance, find_warning

LABEL_LENGTH, NOTE_LENGTH, LARGEST_SAVE = 50, 200, 1000

# When a student was added after the first ones, or nothing. Who was there from the start can also be
# marked for class days from before the class was in the app
JOINED_ON = (
    "CASE WHEN e.created_at::date > (SELECT min(created_at::date) FROM enrollments WHERE class_id = e.class_id) THEN e.created_at::date END AS joined_on"
)


def read_settings(cursor, class_id: int) -> dict:
    [found] = fetch_dicts(cursor, "SELECT late_percent, absence_limit FROM classes WHERE id = %s", (class_id,))
    return found


def read_sessions(cursor, class_id: int) -> list[dict]:
    return fetch_dicts(cursor, "SELECT id, held_on, label FROM attendance_sessions WHERE class_id = %s ORDER BY held_on, created_at, id", (class_id,))


def read_students(cursor, class_id: int, enrollment_ids: list[int] | None = None) -> list[dict]:
    """Every student, or some of them, with their marks and notes by the ID of the session, and what follows from them."""
    settings, sessions = read_settings(cursor, class_id), read_sessions(cursor, class_id)
    students = fetch_dicts(
        cursor,
        f"SELECT e.id AS enrollment_id, st.id AS student_id, student_number, first_name, last_name, {JOINED_ON} "
        "FROM enrollments e JOIN students st ON st.id = e.student_id WHERE e.class_id = %(class)s AND (%(some)s::integer[] IS NULL OR e.id = ANY(%(some)s)) "
        "ORDER BY last_name, first_name, student_number", {"class": class_id, "some": enrollment_ids}
    )
    marks, notes = {}, {}
    for row in fetch_dicts(
        cursor, "SELECT enrollment_id, session_id, status, note FROM attendance_marks WHERE class_id = %(class)s AND (%(some)s::integer[] IS NULL OR enrollment_id = ANY(%(some)s))",
        {"class": class_id, "some": enrollment_ids}
    ):
        if row["status"]:
            marks.setdefault(row["enrollment_id"], {})[row["session_id"]] = row["status"]
        if row["note"]:
            notes.setdefault(row["enrollment_id"], {})[row["session_id"]] = row["note"]
    return [
        {**student, "marks": (mine := marks.get(student["enrollment_id"], {})), "notes": notes.get(student["enrollment_id"], {}), **_sum_up(student, mine, sessions, settings)}
        for student in students
    ]


def _sum_up(student: dict, marks: dict, sessions: list[dict], settings: dict) -> dict:
    counts = {status: sum(mark == status for mark in marks.values()) for status in STATUSES}
    result = Attendance(**counts, late_percent=settings["late_percent"]).result
    return {
        **counts,
        # Class days from before the student joined are not waiting for a mark
        "unmarked": sum(session["id"] not in marks and not is_before(session, student) for session in sessions),
        "rate": None if result is None else str(round_half_up(result * 100)),
        "warning": find_warning(counts["absent"], settings["absence_limit"]),
    }


def is_before(session: dict, student: dict) -> bool:
    """If the student joined the class after this class day."""
    return student["joined_on"] is not None and session["held_on"] < student["joined_on"]


def _public(student: dict) -> dict:
    return {**student, "joined_on": student["joined_on"] and student["joined_on"].isoformat()}


def get_attendance(class_id: int) -> dict:
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        categories = read_categories(cursor, class_id)
        return {
            "sessions": [{**session, "held_on": session["held_on"].isoformat()} for session in read_sessions(cursor, class_id)],
            "students": [_public(student) for student in read_students(cursor, class_id)],
            "settings": read_settings(cursor, class_id),
            # The category in the grade, or None while attendance does not count
            "category": next((category for category in categories if category["is_attendance"]), None),
            "total_weight": sum(category["weight"] for category in categories),
        }


# ---- Class days

def _read_session(data: dict) -> tuple:
    label = data.get("label", "")
    if not isinstance(label, str) or len(label.strip()) > LABEL_LENGTH:
        raise ApiError(f"The label can't be longer than {LABEL_LENGTH} characters.")
    return read_date(data.get("held_on")), label.strip()


def _same_day(label: str) -> ApiError:
    text = f"There is already a class day with this date and the label {label}." if label else "There is already a class day with this date. Give this one a label, such as Lab."
    return ApiError(text, 409, code="same_day")


def add_session(class_id: int, data: dict) -> int:
    held_on, label = _read_session(data)
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id)
            cursor.execute("INSERT INTO attendance_sessions (class_id, held_on, label) VALUES (%s, %s, %s) RETURNING id", (class_id, held_on, label))
            return cursor.fetchone()[0]
    except UniqueViolation:
        raise _same_day(label)


def edit_session(class_id: int, session_id: int, data: dict):
    held_on, label = _read_session(data)
    try:
        with db_cursor() as cursor:
            lock_class(cursor, class_id)
            _lock_session(cursor, class_id, session_id, "UPDATE")
            cursor.execute("UPDATE attendance_sessions SET held_on = %s, label = %s WHERE id = %s", (held_on, label, session_id))
    except UniqueViolation:
        raise _same_day(label)


def delete_session(class_id: int, session_id: int):
    """The teacher confirmed that its marks go too."""
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        _lock_session(cursor, class_id, session_id, "UPDATE")  # waits for marks that are being saved
        cursor.execute("DELETE FROM attendance_marks WHERE session_id = %s", (session_id,))
        cursor.execute("DELETE FROM attendance_sessions WHERE id = %s", (session_id,))


def _lock_session(cursor, class_id: int, session_id: int, lock: str):
    cursor.execute(f"SELECT 1 FROM attendance_sessions WHERE id = %s AND class_id = %s FOR {lock}", (session_id, class_id))
    if cursor.fetchone() is None:
        raise ApiError("This class day was not found. It may have been deleted.", 404)


# ---- Marks

def _read_marks(values) -> dict[int, dict]:
    if not isinstance(values, list) or not 1 <= len(values) <= LARGEST_SAVE or not all(isinstance(value, dict) for value in values):
        raise ApiError("Choose the students to mark.")
    marks = {}
    for value in values:
        enrollment_id = value.get("enrollment_id")
        if type(enrollment_id) is not int or enrollment_id in marks or not {"status", "note"} & set(value):
            raise ApiError("Choose the students to mark.")
        if value.get("status") is not None and value["status"] not in STATUSES:
            raise ApiError("Choose Present, Late, Absent or Excused.")
        note = value.get("note")
        if note is not None and (not isinstance(note, str) or len(note.strip()) > NOTE_LENGTH):
            raise ApiError(f"A note can't be longer than {NOTE_LENGTH} characters.")
        marks[enrollment_id] = {**value, "note": (note or "").strip() or None}
        if "note" not in value:
            del marks[enrollment_id]["note"]
    return marks


def save_marks(class_id: int, session_id: int, values) -> list[dict]:
    """
    Save the status, the note or both, for one student or many at once. What is left out stays as it is,
    and None removes it. Returns these students with their new totals.
    """
    marks = _read_marks(values)
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        _lock_session(cursor, class_id, session_id, "SHARE")
        # A second save for the same student waits. The order keeps two saves from waiting for each other
        cursor.execute("SELECT id FROM enrollments WHERE class_id = %s AND id = ANY(%s) ORDER BY id FOR UPDATE", (class_id, list(marks)))
        if len(cursor.fetchall()) != len(marks):
            raise ApiError("A student is not in this class anymore. Refresh the page.", 404)
        cursor.execute("SELECT enrollment_id, status, note FROM attendance_marks WHERE session_id = %s AND enrollment_id = ANY(%s)", (session_id, list(marks)))
        saved = {enrollment_id: {"status": status, "note": note} for enrollment_id, status, note in cursor.fetchall()}
        new = {key: {**saved.get(key, {"status": None, "note": None}), **{field: value for field, value in mark.items() if field in ("status", "note")}} for key, mark in marks.items()}
        kept = [(session_id, key, class_id, mark["status"], mark["note"]) for key, mark in new.items() if mark["status"] or mark["note"]]
        if kept:
            execute_values(
                cursor, "INSERT INTO attendance_marks (session_id, enrollment_id, class_id, status, note) VALUES %s "
                "ON CONFLICT (session_id, enrollment_id) DO UPDATE SET status = EXCLUDED.status, note = EXCLUDED.note", kept, page_size=LARGEST_SAVE
            )
        empty = [key for key, mark in new.items() if not mark["status"] and not mark["note"]]
        cursor.execute("DELETE FROM attendance_marks WHERE session_id = %s AND enrollment_id = ANY(%s)", (session_id, empty))
        return [_public(student) for student in read_students(cursor, class_id, list(marks))]
