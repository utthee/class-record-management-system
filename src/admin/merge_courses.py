"""
Merging a duplicate course into the correct one, for admins.

Classes, links to programs and default learning outcomes move to the correct course, and the duplicate
is deleted. Students, scores and grades belong to a class, so they are not touched. A class keeps the
name that it shows now.
"""
import hashlib
import json

from ..classes.class_fields import CLASS_FIELDS, CLASSES, class_label, with_semester_name
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .accounts import lock_admins
from .courses import TYPES


def _read_ids(data) -> tuple[int, int]:
    duplicate, correct = data.get("duplicate_id"), data.get("correct_id")
    if type(duplicate) is not int or type(correct) is not int:
        raise ApiError("Choose the correct course.")
    if duplicate == correct:
        raise ApiError("Choose another course. This is the same one.")
    return duplicate, correct


def _describe(cursor, duplicate_id: int, correct_id: int) -> dict:
    """Everything that the merge would do. The token changes if any of it does."""
    courses = {
        course["id"]: course for course in fetch_dicts(cursor, "SELECT id, code, name, is_ge FROM courses WHERE id = ANY(%s)", ([duplicate_id, correct_id],))
    }
    if len(courses) != 2:
        raise ApiError("One of these courses was not found. Refresh the page.", 404)
    duplicate, correct = courses[duplicate_id], courses[correct_id]

    classes = fetch_dicts(
        cursor,
        f"SELECT {CLASS_FIELDS}, COALESCE(u.name, u.email) AS teacher, cl.deleted_at IS NOT NULL AS is_deleted, "
        "(SELECT COALESCE(ou.name, ou.email) || CASE WHEN o.deleted_at IS NULL THEN '' ELSE ' (deleted)' END FROM classes o JOIN users ou ON ou.id = o.teacher_id "
        " WHERE o.course_id = %s AND o.term_id = cl.term_id AND o.section_code = cl.section_code) AS same_as "
        f"FROM {CLASSES} JOIN users u ON u.id = cl.teacher_id WHERE cl.course_id = %s ORDER BY t.academic_year DESC, t.semester DESC, cl.section_code",
        (correct_id, duplicate_id)
    )
    links = fetch_dicts(
        cursor,
        "SELECT pc.id, p.code, p.name, pc.type, pc.curriculum_year, "
        "(SELECT o.type FROM program_courses o WHERE o.course_id = %s AND o.program_id = pc.program_id AND o.curriculum_year = pc.curriculum_year) AS existing_type "
        "FROM program_courses pc JOIN programs p ON p.id = pc.program_id WHERE pc.course_id = %s ORDER BY p.code, pc.curriculum_year DESC",
        (correct_id, duplicate_id)
    )
    outcomes = fetch_dicts(
        cursor,
        "SELECT d.id, d.description, (SELECT c.id FROM course_learning_outcomes c WHERE c.course_id = %s AND c.description = d.description LIMIT 1) AS existing_id, "
        "(SELECT string_agg(COALESCE(p.code, 'GE') || ' ' || o.code, ', ' ORDER BY p.code, o.display_order) FROM course_learning_outcome_links l "
        " JOIN outcomes o ON o.id = l.outcome_id LEFT JOIN programs p ON p.id = o.program_id WHERE l.course_learning_outcome_id = d.id) AS links "
        "FROM course_learning_outcomes d WHERE d.course_id = %s ORDER BY d.number", (correct_id, duplicate_id)
    )

    problems = [
        f"{class_label(row)} by {row['teacher']}{' (deleted)' if row['is_deleted'] else ''} and the same section and term of {correct['code']} by {row['same_as']}"
        for row in classes if row["same_as"]
    ]
    blocked = None
    if problems:
        blocked = (
            "These classes would become the same class, because a course can only have a section once per term. Merging would mix their students and scores. "
            "Change the section of one of them first."
        )
    elif not correct["is_ge"] and any(link["type"] == "ge" for link in links):
        blocked = f"{duplicate['code']} is linked to a program as GE, but {correct['code']} is not general education. Edit {correct['code']} first, or change the link."
    shown = {
        "duplicate": duplicate, "correct": correct, "classes": [{**with_semester_name(row), "label": class_label(row)} for row in classes],
        "programs": links, "learning_outcomes": outcomes, "blocked": blocked, "problems": problems,
        # Classes of a GE course show the GE outcomes, so this changes what teachers can link to
        "changes_ge": duplicate["is_ge"] != correct["is_ge"] and bool(classes),
    }
    return {**shown, "token": hashlib.sha256(json.dumps(shown, sort_keys=True, default=str).encode()).hexdigest()}


def preview_merge(data) -> dict:
    ids = _read_ids(data)
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _describe(cursor, *ids)


def merge_courses(data) -> dict:
    duplicate_id, correct_id = _read_ids(data)
    with db_cursor() as cursor:
        lock_admins(cursor)
        # A teacher who creates a class at this moment waits, or is waited for
        cursor.execute("SELECT 1 FROM courses WHERE id = ANY(%s) ORDER BY id FOR UPDATE", ([duplicate_id, correct_id],))
        cursor.execute("SELECT 1 FROM classes WHERE course_id = ANY(%s) ORDER BY id FOR UPDATE", ([duplicate_id, correct_id],))
        plan = _describe(cursor, duplicate_id, correct_id)
        if plan["blocked"]:
            raise ApiError(plan["blocked"], 409)
        if data.get("token") != plan["token"]:
            raise ApiError("One of these courses changed just now. Look at the preview again.", 409)
        duplicate, correct = plan["duplicate"], plan["correct"]

        # A class keeps the name that it shows, and has no own name if it is the one of the correct course
        cursor.execute(
            "UPDATE classes SET course_id = %s, custom_name = NULLIF(COALESCE(custom_name, %s::varchar), %s::varchar) WHERE course_id = %s",
            (correct_id, duplicate["name"], correct["name"], duplicate_id)
        )
        for link in plan["programs"]:
            if link["existing_type"] is None:
                cursor.execute("UPDATE program_courses SET course_id = %s WHERE id = %s", (correct_id, link["id"]))
        for outcome in plan["learning_outcomes"]:
            if outcome["existing_id"] is None:
                cursor.execute(
                    "UPDATE course_learning_outcomes SET course_id = %s, number = "
                    "(SELECT COALESCE(max(number), 0) + 1 FROM course_learning_outcomes WHERE course_id = %s) WHERE id = %s", (correct_id, correct_id, outcome["id"])
                )
            else:  # the same text: the correct one also gets its links
                cursor.execute(
                    "INSERT INTO course_learning_outcome_links SELECT %s, outcome_id FROM course_learning_outcome_links WHERE course_learning_outcome_id = %s ON CONFLICT DO NOTHING",
                    (outcome["existing_id"], outcome["id"])
                )
        cursor.execute("DELETE FROM courses WHERE id = %s", (duplicate_id,))  # with what was double

        moved_links = [link for link in plan["programs"] if link["existing_type"] is None]
        double_links = [link for link in plan["programs"] if link["existing_type"] is not None]
        name = lambda link: f"{link['code']} {link['curriculum_year']} {TYPES[link['type']]}"
        moved = [outcome["description"] for outcome in plan["learning_outcomes"] if outcome["existing_id"] is None]
        changes = {"course_code": [duplicate["code"], correct["code"]], "course_name": [duplicate["name"], correct["name"]]}
        if plan["classes"]:
            changes["classes"] = [None, "; ".join(row["label"] for row in plan["classes"])]
        if moved_links:
            changes["program"] = [None, "; ".join(name(link) for link in moved_links)]
        if double_links:
            changes["program_double"] = ["; ".join(name(link) for link in double_links), None]
        if moved:
            changes["learning_outcomes"] = [None, "; ".join(moved)]
        add_to_log(cursor, "merge_courses", correct["code"], changes)
        return {"id": correct_id, "class_count": len(plan["classes"])}
