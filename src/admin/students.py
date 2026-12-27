"""Students for admins: the ones teachers added, the official list, and merging a duplicate."""
import hashlib
import json

from psycopg2.errors import UniqueViolation
from psycopg2.extras import execute_values

from ..classes.class_fields import CLASS_FIELDS, CLASSES, class_label, with_semester_name
from ..database import FetchMode, db_cursor, execute_query
from ..grades.class_grades import fetch_dicts
from ..students.model import STUDENT_COLUMNS, STUDENT_FIELDS, STUDENTS, find_programs, lock_student
from ..students.new_students import CHANGED, Existing, find_errors, get_program_list, public, read_row, read_rows
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .accounts import lock_admins

LIST_ROWS = 20_000  # the most an admin can import at once
IDS_PER_ENTRY = 500  # one log entry names this many new students
REVIEW_LIMIT = 200


def _token(*values) -> str:
    """Changes when anything in a preview changes, so only what the admin saw can be confirmed."""
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def _check_token(token, expected):
    if token != expected:
        raise ApiError(CHANGED, 409, code="preview_changed")


# ---- Needs review

def get_review_list() -> dict:
    """Students that teachers added, the oldest first. Has no classes or scores."""
    students = execute_query(
        f"SELECT {STUDENT_COLUMNS}, COALESCE(u.name, u.email) AS added_by FROM {STUDENTS} LEFT JOIN users u ON u.id = st.created_by "
        "WHERE st.needs_review ORDER BY st.created_at, st.student_number LIMIT %s",
        (REVIEW_LIMIT + 1,), FetchMode.ALL, as_dict=True
    )
    return {
        "students": [
            {**{field: student[field] for field in ("id", *STUDENT_FIELDS, "added_by")}, "added_at": student["created_at"].isoformat()}
            for student in students[:REVIEW_LIMIT]
        ],
        "has_more": len(students) > REVIEW_LIMIT,
    }


def finish_review(student_id: int, data: dict):
    """Mark a student as correct. data has the details that the admin saw."""
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        student = lock_student(cursor, student_id)
        if student is None or not student["needs_review"]:
            raise ApiError("This student is not waiting for a review anymore.", 404)
        if any(data.get(field) != student[field] for field in STUDENT_FIELDS):
            raise ApiError("This student was changed just now. Refresh the page and look again.", 409)
        cursor.execute("UPDATE students SET needs_review = false WHERE id = %s", (student_id,))
        add_to_log(cursor, "review_student", student["student_number"], {"review": ["needs review", "correct"]})


# ---- The official list

def _check_list(cursor, rows) -> list[dict]:
    """
    What would happen to each student: "new", "changed" with {field: [old, new]}, "same" or "error".
    Empty fields keep the saved value.
    """
    existing = Existing(cursor, rows)
    results, ids, emails = [], set(), {}
    for row in rows:
        student_number, errors = row["student_number"], {}
        student = existing.students.get(student_number)
        details = row if student is None else {
            field: row[field] or str(student[field] if student[field] is not None else "") for field in STUDENT_FIELDS
        }
        changed = [] if student is None else [
            field for field in STUDENT_FIELDS if field != "student_number" and row[field] and row[field] != str(student[field] if student[field] is not None else "")
        ]
        if student is not None and "email" in changed and row["email"] == student["email"].lower():
            changed.remove("email")  # only the capitals are different
        if student_number and student_number in ids:
            errors["student_number"] = "This ID is in the list twice"
        # Old details that the list does not change are not checked again
        found = find_errors(details, None)
        errors |= {field: message for field, message in found.items() if field not in errors and (student is None or field in changed)}
        if (student is None or "email" in changed) and "email" not in errors:
            if existing.emails.get(row["email"], student_number) != student_number:
                errors["email"] = "Another student already uses this email"
            elif row["email"] in emails:
                errors["email"] = "This email is in the list twice"
        ids.add(student_number)
        if row["email"]:
            emails[row["email"]] = student_number

        if errors:
            results.append({"status": "error", "errors": errors})
        elif student is None:
            results.append({"status": "new", "similar": [public(other) for other in existing.similar(row)]})
        else:
            new = {field: int(row[field]) if field == "year_level" else row[field] for field in changed}
            results.append({
                "status": "changed" if changed else "same", "student": public(student), "was_waiting": student["needs_review"],
                "changes": {field: [student[field], value] for field, value in new.items()},
            })
    return results


def _describe_list(cursor, rows) -> dict:
    results = _check_list(cursor, rows)
    known = {program["code"] for program in get_program_list()}
    programs = sorted({row["program_code"] for row, result in zip(rows, results) if result["status"] in ("new", "changed") and row["program_code"]} - known)
    return {"results": results, "new_programs": programs, "token": _token(rows, results)}


def preview_list(rows) -> dict:
    rows = read_rows(rows, LIST_ROWS)
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _describe_list(cursor, rows)


def import_list(rows, token) -> dict:
    """Save exactly what the preview showed, all together or not at all."""
    rows = read_rows(rows, LIST_ROWS)
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            cursor.execute("SELECT 1 FROM students WHERE student_number = ANY(%s) ORDER BY student_number FOR UPDATE", ([row["student_number"] for row in rows],))
            preview = _describe_list(cursor, rows)
            _check_token(token, preview["token"])
            results = preview["results"]
            if any(result["status"] == "error" for result in results):
                raise ApiError("Fix or skip the students with errors first.")

            # A code that is new in this list becomes a program that an admin sets up later
            cursor.executemany("INSERT INTO programs (code) VALUES (%s) ON CONFLICT DO NOTHING", [(code,) for code in preview["new_programs"]])
            for code in preview["new_programs"]:
                add_to_log(cursor, "add_program", code, {"program_name": [None, "from the official list"]})
            programs = find_programs(cursor, {row["program_code"] for row in rows if row["program_code"]})

            new = sorted((row for row, result in zip(rows, results) if result["status"] == "new"), key=lambda row: row["student_number"])
            if new:
                execute_values(
                    cursor, "INSERT INTO students (student_number, first_name, last_name, year_level, program_id, email) VALUES %s",
                    [(row["student_number"], row["first_name"], row["last_name"], int(row["year_level"]), programs[row["program_code"]], row["email"]) for row in new],
                    page_size=1000
                )
            for start in range(0, len(new), IDS_PER_ENTRY):
                part = [row["student_number"] for row in new[start:start + IDS_PER_ENTRY]]
                add_to_log(cursor, "import_students", "1 student" if len(part) == 1 else f"{len(part)} students", {"student_numbers": [None, ", ".join(part)]})

            for result in results:
                if result["status"] != "changed":
                    continue
                student_number, changes = result["student"]["student_number"], result["changes"]
                # Teachers are told that the address for grades is different
                dated = ", email_changed_at = now()" if "email" in changes else ""
                columns = {field: value for field, (_, value) in changes.items()}
                if "program_code" in columns:
                    columns["program_id"] = programs[columns.pop("program_code")]
                cursor.execute(
                    f"UPDATE students SET {', '.join(f'{column} = %s' for column in columns)}{dated} WHERE student_number = %s",
                    (*columns.values(), student_number)
                )
                add_to_log(cursor, "update_student", student_number, changes)

            waiting = [result["student"]["student_number"] for result in results if result.get("was_waiting")]
            if waiting:
                cursor.execute("UPDATE students SET needs_review = false WHERE student_number = ANY(%s)", (waiting,))
                for student_number in waiting:
                    add_to_log(cursor, "review_student", student_number, {"review": ["needs review", "in the official list"]})
    except UniqueViolation:
        raise ApiError(CHANGED, 409, code="preview_changed")
    return {"created": len(new), "changed": sum(result["status"] == "changed" for result in results), "reviewed": len(waiting)}


# ---- Merging a duplicate

def _read_merge(data) -> tuple[str, str]:
    duplicate, correct = (read_row({"student_number": data.get(name)})["student_number"] for name in ("duplicate_id", "correct_id"))
    if not duplicate or not correct:
        raise ApiError("Enter the ID of both students.")
    if duplicate == correct:
        raise ApiError("Choose two different students.")
    return duplicate, correct


# Every class of both students, also deleted ones, because those can be restored. The parameters are IDs
_CLASS_LIST = f"""
    SELECT {CLASS_FIELDS}, cl.deleted_at IS NOT NULL AS is_deleted, mine.id AS duplicate_enrollment, other.id AS correct_enrollment,
           (SELECT count(score) FROM scores WHERE enrollment_id = mine.id) AS duplicate_scores,
           (SELECT count(score) FROM scores WHERE enrollment_id = other.id) AS correct_scores,
           (SELECT count(*) FROM attendance_marks WHERE enrollment_id = mine.id) AS duplicate_marks,
           (SELECT count(*) FROM attendance_marks WHERE enrollment_id = other.id) AS correct_marks
    FROM {CLASSES} JOIN enrollments mine ON mine.class_id = cl.id AND mine.student_id = %s
    LEFT JOIN enrollments other ON other.class_id = cl.id AND other.student_id = %s
    ORDER BY t.academic_year, t.semester, c.code, cl.section_code
"""


def _has_work(row: dict, who: str) -> bool:
    """If this enrollment has a score or an attendance mark, so it can't just be removed."""
    return row[f"{who}_scores"] + row[f"{who}_marks"] > 0


def _describe_merge(cursor, duplicate, correct) -> tuple[dict, dict, list[dict]]:
    """What moves, both students, and the classes with the IDs of the enrollments. Classes are named, but scores are only counted."""
    students = {
        student["student_number"]: student
        for student in fetch_dicts(cursor, f"SELECT {STUDENT_COLUMNS} FROM {STUDENTS} WHERE st.student_number = ANY(%s)", ([duplicate, correct],))
    }
    for student_number in (duplicate, correct):
        if student_number not in students:
            raise ApiError(f"There is no student with the ID {student_number}.", 404)
    classes = fetch_dicts(cursor, _CLASS_LIST, (students[duplicate]["id"], students[correct]["id"]))
    shown = [
        {
            **{field: value for field, value in with_semester_name(row).items() if not field.endswith("_enrollment")}, "has_duplicate": True, "has_correct": row["correct_enrollment"] is not None,
            "is_conflict": _has_work(row, "duplicate") and _has_work(row, "correct"),
        }
        for row in classes
    ]
    return {
        "duplicate": public(students[duplicate]), "correct": public(students[correct]), "classes": shown,
        "score_count": sum(row["duplicate_scores"] for row in classes),
        "has_conflict": any(row["is_conflict"] for row in shown),
        "token": _token(students[duplicate], students[correct], shown),
    }, students, classes


def preview_merge(data) -> dict:
    duplicate, correct = _read_merge(data)
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _describe_merge(cursor, duplicate, correct)[0]


def merge_students(data) -> dict:
    """Move the classes and scores of a duplicate to the correct student, then remove the duplicate."""
    duplicate, correct = _read_merge(data)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        # The same order as saving scores and enrolling: classes first, then students
        cursor.execute(
            "SELECT 1 FROM classes WHERE id IN (SELECT class_id FROM enrollments e JOIN students st ON st.id = e.student_id "
            "WHERE st.student_number = ANY(%s)) ORDER BY id FOR UPDATE",
            ([duplicate, correct],)
        )
        cursor.execute("SELECT 1 FROM students WHERE student_number = ANY(%s) ORDER BY student_number FOR UPDATE", ([duplicate, correct],))
        plan, students, classes = _describe_merge(cursor, duplicate, correct)
        _check_token(data.get("token"), plan["token"])
        if plan["has_conflict"]:
            raise ApiError("Both students have scores or attendance in the same class. The teacher has to decide which ones are right first.", 409)

        for row in classes:
            if row["correct_enrollment"] is not None:
                # Only one of them has scores or attendance. The empty enrollment goes, together with its empty scores
                empty = row["correct_enrollment"] if _has_work(row, "duplicate") else row["duplicate_enrollment"]
                cursor.execute("DELETE FROM scores WHERE enrollment_id = %s AND score IS NULL", (empty,))
                cursor.execute("DELETE FROM enrollments WHERE id = %s", (empty,))
                if empty == row["duplicate_enrollment"]:
                    continue
            # Scores and attendance belong to the enrollment, so they move along
            cursor.execute("UPDATE enrollments SET student_id = %s WHERE id = %s", (students[correct]["id"], row["duplicate_enrollment"]))

        # The details of the duplicate stay in the log
        removed = students[duplicate]
        cursor.execute("DELETE FROM students WHERE id = %s", (removed["id"],))
        names = ", ".join(class_label(row) for row in classes)
        add_to_log(cursor, "merge_student", f"{duplicate} into {correct}", {
            **{field: [removed[field], None] for field in STUDENT_FIELDS if field != "student_number"},
            **({"classes": [None, names]} if names else {}),
        })
    return {"score_count": plan["score_count"], "class_count": len(classes)}
