"""
Courses for admins: correcting them, linking them to programs, and their default learning outcomes.

Nothing is changed without an admin. A course can need attention for these reasons:
- "review": a teacher added it, or classes used different names before courses had their own table
- "setup": it is not linked to any program, and it is not general education (GE)
- "names": some classes have another name than the course
- "swapped": the course and the section of a class may have been typed the wrong way around. Its code is
  the section of another class, or its section looks like a course code and its own code does not
"""
from psycopg2.errors import UniqueViolation

from ..classes.class_fields import CLASS_FIELDS, CLASSES, class_label, with_semester_name
from ..classes.courses import NAME_LENGTH, read_course_code
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts
from ..outcomes.program_outcome_rules import GE
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError
from ..utils.validation import read_text
from .accounts import lock_admins

TYPES = {"major": "Major", "service": "Service", "elective": "Elective", "ge": "GE"}
COURSE_LIMIT = 100

# c is the course and cl a class. A course code has three digits, such as CCC101
_LOOKS_LIKE_A_COURSE = "~ '^[A-Za-z]{2,5}[ -]?[0-9]{3}'"
_IS_SECTION = "upper(btrim(cl.section_code)) = upper(c.code)"
_IN_SECTION = f"cl.course_id = c.id AND cl.section_code {_LOOKS_LIKE_A_COURSE} AND NOT c.code {_LOOKS_LIKE_A_COURSE}"

# Every course and why it needs attention. The counts are made once for all courses, so many classes stay fast
_COURSES = f"""
    WITH used AS (
        SELECT course_id, count(*) FILTER (WHERE deleted_at IS NULL) AS class_count, count(deleted_at) AS deleted_class_count,
               count(custom_name) AS other_names
        FROM classes GROUP BY course_id
    ), swapped AS (
        SELECT c.id FROM courses c JOIN classes cl ON {_IS_SECTION}
        UNION
        SELECT c.id FROM courses c JOIN classes cl ON {_IN_SECTION}
    )
    SELECT c.id, c.code, c.name, c.is_ge, c.needs_review, c.source, c.department_id, d.name AS department,
           COALESCE(u.class_count, 0) AS class_count, COALESCE(u.deleted_class_count, 0) AS deleted_class_count,
           array_remove(ARRAY[
               CASE WHEN c.needs_review OR c.name IS NULL THEN 'review' END,
               CASE WHEN NOT c.is_ge AND NOT EXISTS (SELECT 1 FROM program_courses WHERE course_id = c.id) THEN 'setup' END,
               CASE WHEN u.other_names > 0 THEN 'names' END,
               CASE WHEN c.id IN (SELECT id FROM swapped) THEN 'swapped' END
           ], NULL) AS attention,
           c.needs_review AND c.source IS NOT NULL AS is_imported
    FROM courses c LEFT JOIN used u ON u.course_id = c.id LEFT JOIN departments d ON d.id = c.department_id
"""


# An imported course that no class uses waits in its own list, so the others are still easy to find
_NEEDS_ATTENTION = "cardinality(attention) > 0 AND NOT (is_imported AND class_count + deleted_class_count = 0)"
_LISTS = {"attention": _NEEDS_ATTENTION, "imported": "is_imported"}


def get_courses(search: str, show: str | None) -> dict:
    words = [word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") for word in search.split()]
    with db_cursor() as cursor:
        courses = fetch_dicts(
            cursor,
            f"SELECT * FROM ({_COURSES}) AS c WHERE concat_ws(' ', code, name, department) ILIKE ALL(%s) "
            f"AND {_LISTS.get(show, 'true')} ORDER BY upper(code) LIMIT %s",
            ([f"%{word}%" for word in words] or ["%"], COURSE_LIMIT + 1)
        )
        [counts] = fetch_dicts(
            cursor, f"SELECT count(*) FILTER (WHERE {_NEEDS_ATTENTION}) AS attention_count, count(*) FILTER (WHERE is_imported) AS imported_count FROM ({_COURSES}) AS c"
        )
        return {"courses": courses[:COURSE_LIMIT], "has_more": len(courses) > COURSE_LIMIT, **counts}


def _suggest_programs(cursor, course_id: int) -> list[dict]:
    """
    Programs that this course is probably for, with the reason: its learning outcomes are linked to their
    outcomes already, or their students are in its classes. An admin has to confirm each one.
    """
    return fetch_dicts(
        cursor,
        "SELECT p.id, p.code, p.name, COALESCE(s.students, 0) AS student_count, COALESCE(l.links, 0) AS link_count FROM programs p "
        "LEFT JOIN (SELECT st.program_id, count(DISTINCT st.id) AS students FROM classes cl JOIN enrollments e ON e.class_id = cl.id "
        "  JOIN students st ON st.id = e.student_id WHERE cl.course_id = %s AND cl.deleted_at IS NULL GROUP BY 1) s ON s.program_id = p.id "
        "LEFT JOIN (SELECT o.program_id, count(*) AS links FROM classes cl JOIN learning_outcomes lo ON lo.class_id = cl.id "
        "  JOIN learning_outcome_links k ON k.learning_outcome_id = lo.id JOIN outcomes o ON o.id = k.outcome_id "
        "  WHERE cl.course_id = %s AND cl.deleted_at IS NULL GROUP BY 1) l ON l.program_id = p.id "
        "WHERE (s.students IS NOT NULL OR l.links IS NOT NULL) "
        "AND NOT EXISTS (SELECT 1 FROM program_courses pc WHERE pc.program_id = p.id AND pc.course_id = %s) "
        "ORDER BY link_count DESC, student_count DESC, p.code",
        (course_id, course_id, course_id)
    )


def get_course(course_id: int) -> dict:
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        found = fetch_dicts(cursor, f"SELECT * FROM ({_COURSES}) AS c WHERE id = %s", (course_id,))
        if not found:
            raise ApiError("This course was not found.", 404)
        classes = fetch_dicts(
            cursor,
            f"SELECT {CLASS_FIELDS}, cl.custom_name, COALESCE(u.name, u.email) AS teacher, cl.deleted_at IS NOT NULL AS is_deleted "
            f"FROM {CLASSES} JOIN users u ON u.id = cl.teacher_id WHERE c.id = %s AND cl.custom_name IS NOT NULL "
            "ORDER BY t.academic_year DESC, t.semester DESC, cl.section_code",
            (course_id,)
        )
        swapped = fetch_dicts(
            cursor,
            # c is the course that was asked for, and own is the course of the class
            f"SELECT cl.id, own.code AS course_code, COALESCE(cl.custom_name, own.name, own.code) AS course_name, cl.section_code, t.academic_year, "
            "t.semester, COALESCE(u.name, u.email) AS teacher FROM courses c JOIN classes cl ON "
            f"(({_IS_SECTION}) OR ({_IN_SECTION})) JOIN courses own ON own.id = cl.course_id JOIN terms t ON t.id = cl.term_id JOIN users u ON u.id = cl.teacher_id "
            "WHERE c.id = %s ORDER BY t.academic_year DESC, t.semester DESC, own.code",
            (course_id,)
        )
        programs = fetch_dicts(
            cursor,
            "SELECT pc.id, pc.program_id, p.code, p.name, pc.type, pc.curriculum_year, pc.needs_review FROM program_courses pc JOIN programs p ON p.id = pc.program_id "
            "WHERE pc.course_id = %s ORDER BY p.code, pc.curriculum_year DESC", (course_id,)
        )
        learning_outcomes = fetch_dicts(
            cursor,
            "SELECT lo.description, ARRAY(SELECT outcome_id FROM course_learning_outcome_links l WHERE l.course_learning_outcome_id = lo.id ORDER BY 1) AS outcome_ids "
            "FROM course_learning_outcomes lo WHERE lo.course_id = %s ORDER BY lo.number", (course_id,)
        )
        return {
            **found[0], "programs": programs, "learning_outcomes": learning_outcomes,
            "suggested_programs": _suggest_programs(cursor, course_id),
            # Classes with another name than the course, and classes where this code is the section
            "other_names": [with_semester_name(row) for row in classes],
            "swapped_classes": [with_semester_name(row) for row in swapped],
            "available_outcomes": _available_outcomes(cursor, course_id),
        }


def _available_outcomes(cursor, course_id: int) -> list[dict]:
    """The active outcomes that a default learning outcome can support, per program. The same rule as in a class."""
    groups = {}
    for row in fetch_dicts(
        cursor,
        "SELECT o.id, o.code, o.description, o.program_id, p.code AS program_code, p.name FROM outcomes o LEFT JOIN programs p ON p.id = o.program_id "
        "JOIN courses c ON c.id = %s WHERE o.is_active AND ((o.program_id IS NULL AND c.is_ge) "
        "OR o.program_id IN (SELECT program_id FROM program_courses WHERE course_id = c.id)) "
        "ORDER BY p.code NULLS FIRST, o.display_order, o.id", (course_id,)
    ):
        group = groups.setdefault(row["program_id"], {
            "id": row["program_id"], "code": row["program_code"] or GE["code"], "name": row["name"] or GE["name"], "outcomes": [],
        })
        group["outcomes"].append({field: row[field] for field in ("id", "code", "description")})
    return list(groups.values())


# ---- The course itself

def _lock_course(cursor, course_id: int) -> dict:
    found = fetch_dicts(
        cursor,
        "SELECT c.id, c.code AS course_code, c.name AS course_name, c.is_ge, c.needs_review, c.department_id, "
        "(SELECT name FROM departments d WHERE d.id = c.department_id) AS department_name FROM courses c WHERE c.id = %s FOR UPDATE", (course_id,)
    )
    if not found:
        raise ApiError("This course was not found.", 404)
    return found[0]


def save_course(course_id: int | None, data: dict) -> int:
    """Add a course, or correct the one with this ID. Saving it also finishes its review."""
    code, name = read_course_code(data.get("code")), read_text(data.get("name"), "Course name", NAME_LENGTH)
    is_ge, department_id = data.get("is_ge"), data.get("department_id")
    if not isinstance(is_ge, bool):
        raise ApiError("Choose if this is a general education course.")
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            department = None
            if department_id is not None:
                found = fetch_dicts(cursor, "SELECT name FROM departments WHERE id = %s FOR SHARE", (department_id if type(department_id) is int else 0,))
                if not found:
                    raise ApiError("This department was not found.", 404)
                department = found[0]["name"]
            new = {"course_code": code, "course_name": name, "department_name": department, "is_ge": is_ge}
            if course_id is None:
                cursor.execute("INSERT INTO courses (code, name, department_id, is_ge) VALUES (%s, %s, %s, %s) RETURNING id", (code, name, department_id, is_ge))
                course_id = cursor.fetchone()[0]
                add_to_log(cursor, "add_course", code, {field: [None, value] for field, value in new.items() if value not in (None, False) and field != "course_code"})
                return course_id

            course = _lock_course(cursor, course_id)
            if course["is_ge"] and not is_ge:
                cursor.execute("SELECT 1 FROM program_courses WHERE course_id = %s AND type = 'ge' LIMIT 1", (course_id,))
                if cursor.fetchone():
                    raise ApiError("This course is linked to a program as GE. Change or remove this link first.", 409)
            changes = find_changes(course, new, new)
            if course["needs_review"]:
                changes["review"] = ["needs review", "correct"]
            if not changes:
                return course_id
            cursor.execute(
                "UPDATE courses SET code = %s, name = %s, department_id = %s, is_ge = %s, needs_review = false WHERE id = %s",
                (code, name, department_id, is_ge, course_id)
            )
            # A class whose own name is now the same uses the one of the course again
            cursor.execute("UPDATE classes SET custom_name = NULL WHERE course_id = %s AND custom_name = %s", (course_id, name))
            add_to_log(cursor, "edit_course", course["course_code"], changes)
            return course_id
    except UniqueViolation:
        raise ApiError(f"Another course already has the code {code}.", 409)


def delete_course(course_id: int):
    with db_cursor() as cursor:
        lock_admins(cursor)
        course = _lock_course(cursor, course_id)
        cursor.execute("SELECT count(*), count(deleted_at) FROM classes WHERE course_id = %s", (course_id,))
        used, deleted = cursor.fetchone()
        if used:
            classes = "1 class" if used == 1 else f"{used} classes"
            raise ApiError(f"{course['course_code']} has {classes}{f', including {deleted} deleted' if deleted else ''}, so it can't be deleted.", 409)
        cursor.execute("DELETE FROM courses WHERE id = %s", (course_id,))  # with its links to programs and default outcomes
        add_to_log(cursor, "delete_course", course["course_code"], {"course_name": [course["course_name"], None]})


def use_course_name(course_id: int, class_ids):
    """Give classes with another name the one of the course. Grades and scores do not change."""
    if not isinstance(class_ids, list) or not class_ids or not all(type(class_id) is int for class_id in class_ids):
        raise ApiError("Choose at least one class.")
    with db_cursor() as cursor:
        lock_admins(cursor)
        course = _lock_course(cursor, course_id)
        if course["course_name"] is None:
            raise ApiError("Give the course a name first.", 409)
        classes = fetch_dicts(
            cursor,
            f"SELECT {CLASS_FIELDS} FROM {CLASSES} WHERE cl.course_id = %s AND cl.id = ANY(%s) AND cl.custom_name IS NOT NULL ORDER BY cl.id FOR UPDATE OF cl",
            (course_id, class_ids)
        )
        for row in classes:
            cursor.execute("UPDATE classes SET custom_name = NULL WHERE id = %s", (row["id"],))
            add_to_log(cursor, "use_course_name", class_label(row), {"course_name": [row["course_name"], course["course_name"]]})


# ---- Links to programs

def _read_link(cursor, course: dict, data: dict) -> dict:
    kind, year = data.get("type"), data.get("curriculum_year")
    if kind not in TYPES:
        raise ApiError("Choose a type: major, service, elective or GE.")
    if kind == "ge" and not course["is_ge"]:
        raise ApiError("Mark this course as general education first.", 409)
    if type(year) is not int or not 1950 <= year <= 2100:
        raise ApiError("Enter the year in which the curriculum started, such as 2023.")
    return {"course_type": TYPES[kind], "curriculum_year": year, "type": kind}


SAME_LINK = "This program already has this course in the curriculum of {}."


def add_program_link(course_id: int, data: dict) -> int:
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            course = _lock_course(cursor, course_id)
            link = _read_link(cursor, course, data)
            program_id = data.get("program_id")
            program = fetch_dicts(cursor, "SELECT id, code FROM programs WHERE id = %s FOR SHARE", (program_id if type(program_id) is int else 0,))
            if not program:
                raise ApiError("Choose a program.")
            cursor.execute(
                "INSERT INTO program_courses (program_id, course_id, type, curriculum_year) VALUES (%s, %s, %s, %s) RETURNING id",
                (program_id, course_id, link["type"], link["curriculum_year"])
            )
            link_id = cursor.fetchone()[0]
            add_to_log(cursor, "link_course", course["course_code"], {
                "program": [None, program[0]["code"]], "course_type": [None, link["course_type"]], "curriculum_year": [None, link["curriculum_year"]],
            })
            return link_id
    except UniqueViolation:
        raise ApiError(SAME_LINK.format(data["curriculum_year"]), 409)


def _lock_link(cursor, course_id: int, link_id: int) -> dict:
    found = fetch_dicts(
        cursor,
        "SELECT pc.id, pc.type, pc.curriculum_year, pc.needs_review, p.code AS program FROM program_courses pc JOIN programs p ON p.id = pc.program_id "
        "WHERE pc.id = %s AND pc.course_id = %s FOR UPDATE OF pc", (link_id, course_id)
    )
    if not found:
        raise ApiError("This link was not found. Refresh the page.", 404)
    return {**found[0], "course_type": TYPES[found[0]["type"]]}


def edit_program_link(course_id: int, link_id: int, data: dict):
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            course = _lock_course(cursor, course_id)
            old, new = _lock_link(cursor, course_id, link_id), _read_link(cursor, course, data)
            changes = find_changes(old, new, ("course_type", "curriculum_year"))
            if old["needs_review"]:
                changes["review"] = ["needs review", "correct"]
            if changes:
                cursor.execute("UPDATE program_courses SET needs_review = false, type = %s, curriculum_year = %s WHERE id = %s", (new["type"], new["curriculum_year"], link_id))
                add_to_log(cursor, "edit_course_link", f"{course['course_code']} in {old['program']}", changes)
    except UniqueViolation:
        raise ApiError(SAME_LINK.format(data["curriculum_year"]), 409)


def remove_program_link(course_id: int, link_id: int):
    """Links of learning outcomes that classes already made are kept, and still count."""
    with db_cursor() as cursor:
        lock_admins(cursor)
        course, link = _lock_course(cursor, course_id), _lock_link(cursor, course_id, link_id)
        cursor.execute("DELETE FROM program_courses WHERE id = %s", (link_id,))
        add_to_log(cursor, "unlink_course", course["course_code"], {
            "program": [link["program"], None], "course_type": [link["course_type"], None], "curriculum_year": [link["curriculum_year"], None],
        })


# ---- Default learning outcomes

def _describe_defaults(cursor, course_id: int) -> str | None:
    rows = fetch_dicts(
        cursor,
        "SELECT lo.number, lo.description, (SELECT string_agg(COALESCE(p.code, 'GE') || ' ' || o.code, ', ' ORDER BY p.code, o.display_order) "
        "FROM course_learning_outcome_links l JOIN outcomes o ON o.id = l.outcome_id LEFT JOIN programs p ON p.id = o.program_id "
        "WHERE l.course_learning_outcome_id = lo.id) AS links FROM course_learning_outcomes lo WHERE lo.course_id = %s ORDER BY lo.number", (course_id,)
    )
    return "; ".join(f"LO{row['number']} {row['description']}{' (' + row['links'] + ')' if row['links'] else ''}" for row in rows) or None


def save_default_outcomes(course_id: int, learning_outcomes, saved_outcomes):
    """
    Replace the default learning outcomes of a course. Only classes that are created later get them.
    saved_outcomes is what the admin started with, in case another one changed them in the meantime.
    """
    if not isinstance(learning_outcomes, list):
        raise ApiError("The learning outcomes are not in the right format.")
    rows = []
    for item in learning_outcomes:
        if not isinstance(item, dict) or not isinstance(item.get("outcome_ids"), list) or not all(type(i) is int for i in item["outcome_ids"]):
            raise ApiError("The learning outcomes are not in the right format.")
        rows.append((read_text(item.get("description"), "Learning outcome", 1000), sorted(set(item["outcome_ids"]))))
    if len({description for description, _ in rows}) != len(rows):
        raise ApiError("Two learning outcomes are the same.")
    with db_cursor() as cursor:
        lock_admins(cursor)
        course = _lock_course(cursor, course_id)
        current = fetch_dicts(
            cursor,
            "SELECT description, ARRAY(SELECT outcome_id FROM course_learning_outcome_links l WHERE l.course_learning_outcome_id = lo.id ORDER BY 1) AS outcome_ids "
            "FROM course_learning_outcomes lo WHERE course_id = %s ORDER BY number", (course_id,)
        )
        if saved_outcomes != current:
            raise ApiError("Another administrator changed the learning outcomes just now. Refresh the page and look again.", 409)
        # Links that exist already are kept, also if the outcome is not active anymore
        allowed = {outcome["id"] for group in _available_outcomes(cursor, course_id) for outcome in group["outcomes"]} | {i for row in current for i in row["outcome_ids"]}
        if any(outcome_id not in allowed for _, outcome_ids in rows for outcome_id in outcome_ids):
            raise ApiError("One of the outcomes is not for this course anymore. Refresh the page.", 409)

        before = _describe_defaults(cursor, course_id)
        cursor.execute("DELETE FROM course_learning_outcomes WHERE course_id = %s", (course_id,))
        for number, (description, outcome_ids) in enumerate(rows, start=1):
            cursor.execute(
                "INSERT INTO course_learning_outcomes (course_id, number, description) VALUES (%s, %s, %s) RETURNING id", (course_id, number, description)
            )
            new_id = cursor.fetchone()[0]
            cursor.executemany("INSERT INTO course_learning_outcome_links VALUES (%s, %s)", [(new_id, outcome_id) for outcome_id in outcome_ids])
        after = _describe_defaults(cursor, course_id)
        if before != after:
            add_to_log(cursor, "change_default_outcomes", course["course_code"], {"learning_outcomes": [before, after]})
