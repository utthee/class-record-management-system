"""
Programs and their outcomes (POs), and the outcomes of general education (GE), for the Admin area.

Both kinds of outcomes are in one table and work the same way. A GE outcome has no program, so
program_id is None for GE everywhere here. A program that is set up always has an active PO.
"""
from psycopg2.errors import UniqueViolation

from ..classes.class_fields import CLASS_FIELDS, CLASSES
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts, find_high_scores
from ..grades.model import read_outcome_results
from ..utils.change_log import add_to_log, find_changes
from ..utils.errors import ApiError
from ..outcomes.program_outcome_rules import (
    CODE_LENGTH, GE, SMALLEST_GROUP, TARGET, ClassResults, describe, next_outcome_code, student_result, summarize, summarize_for_admins, visible_groups,
)
from ..utils.validation import read_text
from .accounts import lock_admins

LAST_ACTIVE = "This is the last active outcome of {}. A program needs at least one, so add or activate another one first."
SAME_CODE = "There is already an outcome with this code."
IN_GROUP = "program_id IS NOT DISTINCT FROM %s"  # the outcomes of one program, or of GE


def _read_description(data) -> str:
    if not isinstance(data, dict):
        raise ApiError("The outcomes are not in the right format.")
    return read_text(data.get("description"), "Outcome description", 500)


def _lock_group(cursor, program_id: int | None) -> dict:
    """Changes to the outcomes of one program wait for each other, so one always stays active. The same for GE."""
    if program_id is None:
        cursor.execute("SELECT 1 FROM school_settings FOR UPDATE")
        return {"id": None, **GE}
    found = fetch_dicts(cursor, "SELECT id, code, name FROM programs WHERE id = %s FOR UPDATE", (program_id,))
    if not found:
        raise ApiError("This program was not found.", 404)
    return found[0]


def _lock_outcome(cursor, outcome_id: int) -> dict:
    """The outcome with the code of its program as program_code."""
    found = fetch_dicts(cursor, "SELECT program_id FROM outcomes WHERE id = %s", (outcome_id,))
    if found:
        group = _lock_group(cursor, found[0]["program_id"])
        found = fetch_dicts(cursor, "SELECT id, program_id, code, description, is_active FROM outcomes WHERE id = %s FOR UPDATE", (outcome_id,))
    if not found:
        raise ApiError("This outcome was not found. Refresh the page.", 404)
    return {**found[0], "program_code": group["code"]}


def _keep_one_active(cursor, outcome: dict):
    if outcome["program_id"] is None or not outcome["is_active"]:
        return
    cursor.execute("SELECT 1 FROM outcomes WHERE program_id = %s AND is_active AND id <> %s LIMIT 1", (outcome["program_id"], outcome["id"]))
    if cursor.fetchone() is None:
        raise ApiError(LAST_ACTIVE.format(outcome["program_code"]), 409)


def _deleted_codes(cursor, program_id: int | None) -> list[str]:
    return [row["code"] for row in fetch_dicts(cursor, f"SELECT code FROM deleted_outcome_codes WHERE {IN_GROUP}", (program_id,))]


def _name(outcome: dict) -> str:
    return f"{outcome['program_code']} {outcome['code']}"


# ---- Showing them

def _read_outcomes(cursor) -> dict[int | None, list[dict]]:
    """The outcomes of every program. A link in a deleted class is counted apart, but it still keeps the outcome from being deleted."""
    groups = {}
    for outcome in fetch_dicts(
        cursor,
        "SELECT o.id, o.program_id, o.code, o.description, o.display_order, o.is_active, o.needs_review, "
        "count(cl.id) FILTER (WHERE cl.deleted_at IS NULL) AS link_count, count(cl.deleted_at) AS deleted_link_count, "
        "(SELECT count(*) FROM course_learning_outcome_links d WHERE d.outcome_id = o.id) AS course_link_count "
        "FROM outcomes o LEFT JOIN learning_outcome_links l ON l.outcome_id = o.id "
        "LEFT JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id LEFT JOIN classes cl ON cl.id = lo.class_id "
        "GROUP BY o.id ORDER BY o.display_order, o.id"
    ):
        groups.setdefault(outcome.pop("program_id"), []).append(outcome)
    return groups


def _next_code(outcomes: list[dict], deleted: list[str], program_id: int | None) -> str:
    return next_outcome_code([outcome["code"] for outcome in outcomes], deleted, "PO" if program_id else "GEO")


def get_programs() -> list[dict]:
    """Every program. One that is only known from students has no name yet, and needs setup."""
    with db_cursor() as cursor:
        programs = fetch_dicts(
            cursor,
            "SELECT id, code, name, college_id, department_id, needs_review, source, "
            "(SELECT code FROM colleges c WHERE c.id = p.college_id) AS college, (SELECT name FROM departments d WHERE d.id = p.department_id) AS department, "
            "(SELECT count(*) FROM students s WHERE s.program_id = p.id) AS student_count, "
            "(SELECT count(DISTINCT course_id) FROM program_courses pc WHERE pc.program_id = p.id) AS course_count FROM programs p ORDER BY code"
        )
        outcomes = _read_outcomes(cursor)
        deleted = {}
        cursor.execute("SELECT program_id, code FROM deleted_outcome_codes")
        for program_id, code in cursor.fetchall():
            deleted.setdefault(program_id, []).append(code)
    return [
        {
            **program,
            "outcomes": outcomes.get(program["id"], []),
            "next_code": _next_code(outcomes.get(program["id"], []), deleted.get(program["id"], []), program["id"]),
            "needs_setup": program["name"] is None or not any(outcome["is_active"] for outcome in outcomes.get(program["id"], [])),
        }
        for program in programs
    ]


def get_general_education() -> dict:
    """The GE outcomes and the GE courses."""
    with db_cursor() as cursor:
        outcomes = _read_outcomes(cursor).get(None, [])
        return {
            "id": None, **GE, "outcomes": outcomes, "next_code": _next_code(outcomes, _deleted_codes(cursor, None), None),
            "courses": fetch_dicts(cursor, "SELECT id, code, name FROM courses WHERE is_ge ORDER BY upper(code)"),
        }


# ---- Programs

def _add_first_outcomes(cursor, program_id: int, outcomes) -> str:
    if not isinstance(outcomes, list) or not outcomes:
        raise ApiError("A program needs at least one outcome.")
    descriptions = [_read_description(outcome) for outcome in outcomes]
    cursor.executemany(
        "INSERT INTO outcomes (program_id, code, description, display_order) VALUES (%s, %s, %s, %s)",
        [(program_id, f"PO{number}", description, number) for number, description in enumerate(descriptions, start=1)]
    )
    return ", ".join(f"PO{number}" for number in range(1, len(descriptions) + 1))


def add_program(code, name, outcomes) -> int:
    code, name = read_text(code, "Code", 10).upper(), read_text(name, "Name", 128)
    try:
        # One transaction, so the program is never saved without its outcomes
        with db_cursor() as cursor:
            lock_admins(cursor)
            cursor.execute("INSERT INTO programs (code, name) VALUES (%s, %s) RETURNING id", (code, name))
            program_id = cursor.fetchone()[0]
            listed = _add_first_outcomes(cursor, program_id, outcomes)
            add_to_log(cursor, "add_program", code, {"program_name": [None, name], "outcomes": [None, listed]})
            return program_id
    except UniqueViolation:
        raise ApiError("This program already exists.", 409)


def set_up_program(program_id: int, name, outcomes):
    """Give a program that was only known from students its name and outcomes."""
    name = read_text(name, "Name", 128)
    with db_cursor() as cursor:
        lock_admins(cursor)
        program = _lock_group(cursor, program_id)
        cursor.execute("SELECT 1 FROM outcomes WHERE program_id = %s LIMIT 1", (program_id,))
        if program["name"] is not None or cursor.fetchone():
            raise ApiError("This program is set up already.", 409)
        cursor.execute("UPDATE programs SET name = %s WHERE id = %s", (name, program_id))
        listed = _add_first_outcomes(cursor, program_id, outcomes)
        add_to_log(cursor, "add_program", program["code"], {"program_name": [None, name], "outcomes": [None, listed]})


def edit_program(program_id: int, data: dict):
    """Correct the name, and the college and department if they were sent. This also finishes the review of the program itself."""
    name = read_text(data.get("name"), "Name", 128)
    with db_cursor() as cursor:
        lock_admins(cursor)
        program = fetch_dicts(
            cursor,
            "SELECT p.code, p.name AS program_name, p.college_id, p.department_id, p.needs_review, "
            "(SELECT code FROM colleges WHERE id = p.college_id) AS college, (SELECT name FROM departments WHERE id = p.department_id) AS department_name "
            "FROM programs p WHERE p.id = %s FOR UPDATE", (program_id,)
        )
        if not program:
            raise ApiError("This program was not found.", 404)
        [program] = program
        college_id, department_id = data.get("college_id", program["college_id"]), data.get("department_id", program["department_id"])
        new = {"program_name": name, "college": None, "department_name": None}
        if college_id is not None:
            found = fetch_dicts(cursor, "SELECT code FROM colleges WHERE id = %s FOR SHARE", (college_id if type(college_id) is int else 0,))
            if not found:
                raise ApiError("This college was not found.", 404)
            new["college"] = found[0]["code"]
        if department_id is not None:
            found = fetch_dicts(cursor, "SELECT name, college_id FROM departments WHERE id = %s FOR SHARE", (department_id if type(department_id) is int else 0,))
            if not found:
                raise ApiError("This department was not found.", 404)
            if found[0]["college_id"] != college_id and "department_id" in data:
                raise ApiError("This department belongs to another college.")
            new["department_name"] = found[0]["name"]
        changes = find_changes(program, new, new)
        if program["needs_review"]:
            changes["review"] = ["needs review", "correct"]
        if not changes:
            return
        cursor.execute(
            "UPDATE programs SET name = %s, college_id = %s, department_id = %s, needs_review = false WHERE id = %s", (name, college_id, department_id, program_id)
        )
        add_to_log(cursor, "rename_program" if set(changes) == {"program_name"} else "edit_program", program["code"], changes)


def delete_program(program_id: int):
    with db_cursor() as cursor:
        lock_admins(cursor)
        program = _lock_group(cursor, program_id)
        outcomes = fetch_dicts(cursor, "SELECT id, code FROM outcomes WHERE program_id = %s ORDER BY display_order, id FOR UPDATE", (program_id,))
        for query, message in (
            ("SELECT 1 FROM students WHERE program_id = %s LIMIT 1", "Students use this program, so it can't be deleted."),
            ("SELECT 1 FROM program_courses WHERE program_id = %s LIMIT 1", "Courses are linked to this program, so it can't be deleted."),
            ("SELECT 1 FROM learning_outcome_links l JOIN outcomes o ON o.id = l.outcome_id WHERE o.program_id = %s LIMIT 1",
             "Classes are linked to the outcomes of this program, so it can't be deleted."),
            ("SELECT 1 FROM course_learning_outcome_links l JOIN outcomes o ON o.id = l.outcome_id WHERE o.program_id = %s LIMIT 1",
             "Courses are linked to the outcomes of this program, so it can't be deleted."),
        ):
            cursor.execute(query, (program_id,))
            if cursor.fetchone():
                raise ApiError(message, 409)
        cursor.execute("DELETE FROM outcomes WHERE program_id = %s", (program_id,))
        cursor.execute("DELETE FROM programs WHERE id = %s", (program_id,))
        listed = ", ".join(outcome["code"] for outcome in outcomes)
        add_to_log(cursor, "delete_program", program["code"], {"program_name": [program["name"], None], **({"outcomes": [listed, None]} if listed else {})})


# ---- Outcomes. program_id is None for GE

def read_group(value) -> int | None:
    if value is not None and type(value) is not int:
        raise ApiError("This program was not found.", 404)
    return value


def add_outcome(program_id: int | None, data) -> str:
    """Returns the code of the new outcome. Two admins who add one at the same time get different codes."""
    description = _read_description(data)
    with db_cursor() as cursor:
        lock_admins(cursor)
        group = _lock_group(cursor, program_id)
        if program_id is not None and group["name"] is None:
            raise ApiError("Set up this program first.", 409)
        outcomes = fetch_dicts(cursor, f"SELECT code FROM outcomes WHERE {IN_GROUP} ORDER BY display_order, id", (program_id,))
        code = _next_code(outcomes, _deleted_codes(cursor, program_id), program_id)
        cursor.execute(
            "INSERT INTO outcomes (program_id, code, description, display_order) "
            f"SELECT %s, %s, %s, COALESCE(max(display_order), 0) + 1 FROM outcomes WHERE {IN_GROUP}",
            (program_id, code, description, program_id)
        )
        add_to_log(cursor, "add_outcome", f"{group['code']} {code}", {"description": [None, description]})
    return code


def edit_outcome(outcome_id: int, data):
    code, description = read_text(data.get("code"), "Outcome code", CODE_LENGTH), _read_description(data)
    try:
        with db_cursor() as cursor:
            lock_admins(cursor)
            outcome = _lock_outcome(cursor, outcome_id)
            changes = {}
            if outcome["code"] != code:
                if code.upper() in _deleted_codes(cursor, outcome["program_id"]):
                    raise ApiError(f"{code} belonged to a deleted outcome, so it can't be used again.", 409)
                changes["outcome_code"] = [outcome["code"], code]
            if outcome["description"] != description:
                changes["description"] = [outcome["description"], description]
            if changes:
                cursor.execute("UPDATE outcomes SET code = %s, description = %s, needs_review = false WHERE id = %s", (code, description, outcome_id))
                add_to_log(cursor, "edit_outcome", _name(outcome), changes)
    except UniqueViolation:
        raise ApiError(SAME_CODE, 409)


def set_outcome_active(outcome_id: int, is_active):
    if not isinstance(is_active, bool):
        raise ApiError("Choose active or not active.")
    with db_cursor() as cursor:
        lock_admins(cursor)
        outcome = _lock_outcome(cursor, outcome_id)
        if outcome["is_active"] == is_active:
            return
        if not is_active:
            _keep_one_active(cursor, outcome)
        cursor.execute("UPDATE outcomes SET is_active = %s WHERE id = %s", (is_active, outcome_id))
        add_to_log(cursor, "set_outcome_active", _name(outcome), {"is_active": [not is_active, is_active]})


def delete_outcome(outcome_id: int):
    with db_cursor() as cursor:
        lock_admins(cursor)
        outcome = _lock_outcome(cursor, outcome_id)
        _keep_one_active(cursor, outcome)
        for table, name in (("learning_outcome_links", "learning outcomes"), ("course_learning_outcome_links", "default learning outcomes of courses")):
            cursor.execute(f"SELECT 1 FROM {table} WHERE outcome_id = %s LIMIT 1", (outcome_id,))
            if cursor.fetchone():
                raise ApiError(f"{outcome['code']} is linked to {name}, so it can't be deleted. You can deactivate it instead.", 409)
        cursor.execute("DELETE FROM outcomes WHERE id = %s", (outcome_id,))
        cursor.execute("INSERT INTO deleted_outcome_codes (program_id, code) VALUES (%s, upper(%s)) ON CONFLICT DO NOTHING", (outcome["program_id"], outcome["code"]))
        add_to_log(cursor, "delete_outcome", _name(outcome), {"description": [outcome["description"], None]})


def order_outcomes(program_id: int | None, ids):
    with db_cursor() as cursor:
        lock_admins(cursor)
        group = _lock_group(cursor, program_id)
        codes = {row["id"]: row["code"] for row in fetch_dicts(cursor, f"SELECT id, code FROM outcomes WHERE {IN_GROUP} ORDER BY display_order, id", (program_id,))}
        if not isinstance(ids, list) or not all(type(i) is int for i in ids) or sorted(ids) != sorted(codes):
            raise ApiError("The outcomes have changed. Refresh the page and try again.", 409)
        if ids == list(codes):
            return
        cursor.executemany("UPDATE outcomes SET display_order = %s WHERE id = %s", [(order, i) for order, i in enumerate(ids, start=1)])
        add_to_log(cursor, "order_outcomes", group["code"], {"order": [", ".join(codes.values()), ", ".join(codes[i] for i in ids)]})


# ---- Results

def get_results(program_id: int | None, academic_year: str | None, semester: int | None, only_program_id: int | None = None) -> dict:
    """
    Totals for the POs of one program or for GE: over all classes, and per class. Has no names or IDs
    of students, and hides groups that are too small, see outcomes/program_outcome_rules.py.

    Only the students of a program count for its POs. All students count for GE, and only_program_id
    shows the GE results of the students of one program.
    """
    with db_cursor() as cursor:
        # Every number comes from the same moment
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for wanted in (program_id, only_program_id):
            if wanted is not None and not fetch_dicts(cursor, "SELECT 1 AS found FROM programs WHERE id = %s", (wanted,)):
                raise ApiError("This program was not found.", 404)
        outcomes = fetch_dicts(cursor, f"SELECT id, code, description FROM outcomes WHERE {IN_GROUP} AND is_active ORDER BY display_order, id", (program_id,))
        linked_classes = fetch_dicts(
            cursor,
            f"SELECT {CLASS_FIELDS}, links.pairs FROM {CLASSES} JOIN ("
            "  SELECT lo.class_id, array_agg(ARRAY[l.outcome_id, lo.number]) AS pairs FROM learning_outcome_links l "
            "  JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN outcomes o ON o.id = l.outcome_id "
            f"  WHERE o.{IN_GROUP} AND o.is_active GROUP BY lo.class_id"
            ") AS links ON links.class_id = cl.id WHERE cl.deleted_at IS NULL "
            "ORDER BY t.academic_year DESC, t.semester DESC, c.code, cl.section_code",
            (program_id,)
        )
        terms = list(dict.fromkeys((row["academic_year"], row["semester"]) for row in linked_classes))

        affected = set()  # outcomes with a score above the highest score of its assessment
        classes, results = [], []  # results: one {outcome: [results of students]} per class. None is hidden
        for row in linked_classes:
            class_id, pairs = row["id"], row.pop("pairs")
            if academic_year and (row["academic_year"], row["semester"]) != (academic_year, semester):
                continue
            students = {
                student["id"]: student for student in fetch_dicts(
                    cursor, "SELECT st.id, st.student_number, st.program_id FROM students st JOIN enrollments e ON e.student_id = st.id WHERE e.class_id = %s", (class_id,)
                )
            }
            lo_results = read_outcome_results(cursor, class_id)
            high = {(item["student_number"], number) for item in find_high_scores(cursor, class_id) for number in item["learning_outcomes"]}
            by_outcome = {}
            for outcome in outcomes:
                linked = [number for linked_id, number in pairs if linked_id == outcome["id"]]
                found = {student: student_result(lo_results[student], linked) for student in students if student in lo_results}
                found = {student: result for student, result in found.items() if result is not None}
                counted = program_id if program_id is not None else only_program_id
                if counted is not None:
                    is_hidden = False
                    if program_id is None:
                        sizes = {}
                        for student in found:
                            sizes[students[student]["program_id"]] = sizes.get(students[student]["program_id"], 0) + 1
                        is_hidden = sizes.get(counted, 0) > 0 and counted not in visible_groups(sizes)
                    found = {student: result for student, result in found.items() if students[student]["program_id"] == counted}
                    if is_hidden:
                        by_outcome[outcome["id"]] = None
                        continue
                by_outcome[outcome["id"]] = list(found.values())
                # Small classes are hidden, so nothing about them is said here either
                numbers = {students[student]["student_number"] for student in found}
                if len(found) >= SMALLEST_GROUP and any(student in numbers and number in linked for student, number in high):
                    affected.add(outcome["id"])
            classes.append({**row, "results": {}})
            results.append(by_outcome)

    totals = []
    for outcome in outcomes:
        found = [by_outcome[outcome["id"]] for by_outcome in results]
        if program_id is None and only_program_id is not None:
            # The total only has the classes that are shown, so nothing can be found out about the others
            rows = ["hidden" if result is None else summarize(result) for result in found]
            total, is_partial = summarize([value for result in found if result for value in result]), None in found
        else:
            rows, total, is_partial = summarize_for_admins([
                ClassResults((item["academic_year"], item["semester"]), result) for item, result in zip(classes, found)
            ])
        totals.append({**outcome, "result": describe(total), "is_partial": is_partial, "is_affected": outcome["id"] in affected})
        for item, row in zip(classes, rows):
            item["results"][outcome["id"]] = row if row == "hidden" else describe(row)
    return {
        "outcomes": totals, "classes": classes, "target": int(TARGET), "smallest_group": SMALLEST_GROUP,
        "terms": [{"academic_year": year, "semester": term} for year, term in terms],
    }
