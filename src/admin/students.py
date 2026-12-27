"""Students for admins: the ones teachers added, the official list, and merging a duplicate."""
import hashlib
import json

from psycopg2.errors import UniqueViolation
from psycopg2.extras import execute_values

from ..database import FetchMode, db_cursor, execute_query
from ..student.model import STUDENT_FIELDS
from ..student.new_students import CHANGED, Existing, find_errors, get_program_list, public, read_row, read_rows
from ..utils.change_log import add_to_log
from ..utils.class_grades import IN_SECTION
from ..utils.errors import ApiError
from .model import lock_admins

LIST_ROWS = 20_000  # the most an admin can import at once
IDS_PER_ENTRY = 500  # one log entry names this many new students
REVIEW_LIMIT = 200
SEMESTERS = {1: "1st Semester", 2: "2nd Semester", 3: "Summer Term"}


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
        f"SELECT {', '.join(f's.{field}' for field in STUDENT_FIELDS)}, s.added_at, COALESCE(u.name, u.email) AS added_by "
        "FROM students s LEFT JOIN users u ON u.id = s.added_by WHERE s.needs_review ORDER BY s.added_at, s.student_id LIMIT %s",
        (REVIEW_LIMIT + 1,), FetchMode.ALL, as_dict=True
    )
    return {
        "students": [{**student, "added_at": student["added_at"].isoformat()} for student in students[:REVIEW_LIMIT]],
        "has_more": len(students) > REVIEW_LIMIT,
    }


def finish_review(data: dict):
    """Mark a student as correct. data has the details that the admin saw."""
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        cursor.execute("SELECT * FROM students WHERE student_id = %s FOR UPDATE", (data.get("student_id"),))
        student = cursor.fetchone()
        if student is None or not student["needs_review"]:
            raise ApiError("This student is not waiting for a review anymore.", 404)
        if any(data.get(field) != student[field] for field in STUDENT_FIELDS):
            raise ApiError("This student was changed just now. Refresh the page and look again.", 409)
        cursor.execute("UPDATE students SET needs_review = false WHERE student_id = %s", (student["student_id"],))
        add_to_log(cursor, "review_student", student["student_id"], {"review": ["needs review", "correct"]})


# ---- The official list

def _check_list(cursor, rows) -> list[dict]:
    """
    What would happen to each student: "new", "changed" with {field: [old, new]}, "same" or "error".
    Empty fields keep the saved value.
    """
    existing = Existing(cursor, rows)
    results, ids, emails = [], set(), {}
    for row in rows:
        student_id, errors = row["student_id"], {}
        student = existing.students.get(student_id)
        details = row if student is None else {
            field: row[field] or str(student[field] if student[field] is not None else "") for field in STUDENT_FIELDS
        }
        changed = [] if student is None else [
            field for field in STUDENT_FIELDS if field != "student_id" and row[field] and row[field] != str(student[field] if student[field] is not None else "")
        ]
        if student is not None and "email" in changed and row["email"] == student["email"].lower():
            changed.remove("email")  # only the capitals are different
        if student_id and student_id in ids:
            errors["student_id"] = "This ID is in the list twice"
        # Old details that the list does not change are not checked again
        found = find_errors(details, None)
        errors |= {field: message for field, message in found.items() if field not in errors and (student is None or field in changed)}
        if (student is None or "email" in changed) and "email" not in errors:
            if existing.emails.get(row["email"], student_id) != student_id:
                errors["email"] = "Another student already uses this email"
            elif row["email"] in emails:
                errors["email"] = "This email is in the list twice"
        ids.add(student_id)
        if row["email"]:
            emails[row["email"]] = student_id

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
            cursor.execute("SELECT 1 FROM students WHERE student_id = ANY(%s) ORDER BY student_id FOR UPDATE", ([row["student_id"] for row in rows],))
            preview = _describe_list(cursor, rows)
            _check_token(token, preview["token"])
            results = preview["results"]
            if any(result["status"] == "error" for result in results):
                raise ApiError("Fix or skip the students with errors first.")

            new = sorted((row for row, result in zip(rows, results) if result["status"] == "new"), key=lambda row: row["student_id"])
            if new:
                execute_values(
                    cursor, "INSERT INTO students (student_id, first_name, last_name, year_level, program_code, email) VALUES %s",
                    [(row["student_id"], row["first_name"], row["last_name"], int(row["year_level"]), row["program_code"], row["email"]) for row in new],
                    page_size=1000
                )
            for start in range(0, len(new), IDS_PER_ENTRY):
                part = [row["student_id"] for row in new[start:start + IDS_PER_ENTRY]]
                add_to_log(cursor, "import_students", "1 student" if len(part) == 1 else f"{len(part)} students", {"student_ids": [None, ", ".join(part)]})

            for result in results:
                if result["status"] != "changed":
                    continue
                student_id, changes = result["student"]["student_id"], result["changes"]
                # Teachers are told that the address for grades is different
                dated = ", email_changed_at = now()" if "email" in changes else ""
                cursor.execute(
                    f"UPDATE students SET {', '.join(f'{field} = %s' for field in changes)}{dated} WHERE student_id = %s",
                    (*(new_value for _, new_value in changes.values()), student_id)
                )
                add_to_log(cursor, "update_student", student_id, changes)

            waiting = [result["student"]["student_id"] for result in results if result.get("was_waiting")]
            if waiting:
                cursor.execute("UPDATE students SET needs_review = false WHERE student_id = ANY(%s)", (waiting,))
                for student_id in waiting:
                    add_to_log(cursor, "review_student", student_id, {"review": ["needs review", "in the official list"]})
    except UniqueViolation:
        raise ApiError(CHANGED, 409, code="preview_changed")
    return {"created": len(new), "changed": sum(result["status"] == "changed" for result in results), "reviewed": len(waiting)}


# ---- Merging a duplicate

def _read_merge(data) -> tuple[str, str]:
    duplicate, correct = (read_row({"student_id": data.get(name)})["student_id"] for name in ("duplicate_id", "correct_id"))
    if not duplicate or not correct:
        raise ApiError("Enter the ID of both students.")
    if duplicate == correct:
        raise ApiError("Choose two different students.")
    return duplicate, correct


# Every class of both students, also deleted ones, because those can be restored
_CLASSES = """
    SELECT s.section_code, s.subject_code, s.academic_year, s.semester, s.deleted_at IS NOT NULL AS is_deleted,
           bool_or(e.student_id = %(duplicate)s) AS has_duplicate, bool_or(e.student_id = %(correct)s) AS has_correct,
           sum((SELECT count(*) FROM takes t WHERE e.student_id = %(duplicate)s AND t.student_id = e.student_id AND t.score IS NOT NULL
                AND (t.section_code, t.subject_code, t.academic_year, t.semester) = (e.section_code, e.subject_code, e.academic_year, e.semester)))::int
               AS duplicate_scores,
           sum((SELECT count(*) FROM takes t WHERE e.student_id = %(correct)s AND t.student_id = e.student_id AND t.score IS NOT NULL
                AND (t.section_code, t.subject_code, t.academic_year, t.semester) = (e.section_code, e.subject_code, e.academic_year, e.semester)))::int
               AS correct_scores
    FROM enrolls e JOIN section s USING (section_code, subject_code, academic_year, semester)
    WHERE e.student_id IN (%(duplicate)s, %(correct)s)
    GROUP BY 1, 2, 3, 4, 5 HAVING bool_or(e.student_id = %(duplicate)s)
    ORDER BY 3, 4, 2, 1
"""


def _describe_merge(cursor, duplicate, correct) -> dict:
    """What moves. Classes are named, but scores are only counted."""
    cursor.execute("SELECT * FROM students WHERE student_id = ANY(%s)", ([duplicate, correct],))
    students = {student["student_id"]: student for student in cursor.fetchall()}
    for student_id in (duplicate, correct):
        if student_id not in students:
            raise ApiError(f"There is no student with the ID {student_id}.", 404)
    cursor.execute(_CLASSES, {"duplicate": duplicate, "correct": correct})
    classes = [{**row, "semester": SEMESTERS[row["semester"]], "is_conflict": row["duplicate_scores"] > 0 and row["correct_scores"] > 0} for row in cursor.fetchall()]
    return {
        "duplicate": public(students[duplicate]), "correct": public(students[correct]), "classes": classes,
        "score_count": sum(row["duplicate_scores"] for row in classes),
        "has_conflict": any(row["is_conflict"] for row in classes),
        "token": _token(students[duplicate], students[correct], classes),
    }


def preview_merge(data) -> dict:
    duplicate, correct = _read_merge(data)
    with db_cursor(as_dict=True) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _describe_merge(cursor, duplicate, correct)


def merge_students(data) -> dict:
    """Move the classes and scores of a duplicate to the correct student, then remove the duplicate."""
    duplicate, correct = _read_merge(data)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        # The same order as saving scores and enrolling: classes first, then students
        cursor.execute(
            "SELECT 1 FROM section WHERE (section_code, subject_code, academic_year, semester) IN "
            "(SELECT section_code, subject_code, academic_year, semester FROM enrolls WHERE student_id = ANY(%s)) "
            "ORDER BY section_code, subject_code, academic_year, semester FOR UPDATE",
            ([duplicate, correct],)
        )
        cursor.execute("SELECT 1 FROM students WHERE student_id = ANY(%s) ORDER BY student_id FOR UPDATE", ([duplicate, correct],))
        plan = _describe_merge(cursor, duplicate, correct)
        _check_token(data.get("token"), plan["token"])
        if plan["has_conflict"]:
            raise ApiError("Both students have scores in the same class. The teacher has to decide which ones are right first.", 409)

        numbers = {name: number for number, name in SEMESTERS.items()}
        for row in plan["classes"]:
            section = (row["section_code"], row["subject_code"], row["academic_year"], numbers[row["semester"]])
            if row["has_correct"]:
                # Only one of them has scores. The empty enrollment goes, together with its empty scores
                empty = correct if row["duplicate_scores"] else duplicate
                cursor.execute(f"DELETE FROM enrolls WHERE {IN_SECTION} AND student_id = %s", (*section, empty))
                if empty == duplicate:
                    continue
            # The scores follow their enrollment, except in a database where migration 017 still has to be run
            for table in ("enrolls", "takes"):
                cursor.execute(f"UPDATE {table} SET student_id = %s WHERE {IN_SECTION} AND student_id = %s", (correct, *section, duplicate))

        # The details of the duplicate stay in the log
        cursor.execute("DELETE FROM students WHERE student_id = %s RETURNING *", (duplicate,))
        removed = cursor.fetchone()
        names = ", ".join(f"{row['subject_code']} {row['section_code']} ({row['semester']} {row['academic_year']})" for row in plan["classes"])
        add_to_log(cursor, "merge_student", f"{duplicate} into {correct}", {
            **{field: [removed[field], None] for field in STUDENT_FIELDS if field != "student_id"},
            **({"classes": [None, names]} if names else {}),
        })
    return {"score_count": plan["score_count"], "class_count": len(plan["classes"])}
