"""Programs and their outcomes (POs), for the Admin area. A program always has an active PO."""
from psycopg2.errors import UniqueViolation

from ..class_record.model import read_outcome_results
from ..database import FetchMode, db_cursor, execute_query
from ..utils.change_log import add_to_log
from ..utils.class_grades import IN_SECTION, find_high_scores
from ..utils.errors import ApiError
from ..utils.program_outcomes import (
    CODE_LENGTH, SMALLEST_GROUP, TARGET, ClassResults, clean_program, describe, next_outcome_code, student_result, summarize_for_admins,
)
from ..utils.validation import read_text
from .model import lock_admins

LAST_ACTIVE = "This is the last active outcome of {}. A program needs at least one, so add or activate another one first."
SAME_CODE = "This program already has an outcome with this code."
# Students are matched by the code of their program
STUDENTS = "SELECT upper(btrim(program_code)) AS code, count(*) AS students FROM students WHERE btrim(program_code) <> '' GROUP BY 1"


def _read_code(value) -> str:
    return read_text(value, "Code", 10).upper()


def _read_description(data) -> str:
    if not isinstance(data, dict):
        raise ApiError("The outcomes are not in the right format.")
    return read_text(data.get("description"), "Outcome description", 500)


def _lock_program(cursor, code) -> dict:
    """Changes to the outcomes of one program wait for each other, so one always stays active."""
    cursor.execute("SELECT * FROM program WHERE code = %s FOR UPDATE", (code,))
    program = cursor.fetchone()
    if program is None:
        raise ApiError("This program was not found.", 404)
    return program


def _lock_outcome(cursor, outcome_id: int) -> dict:
    cursor.execute("SELECT program_code FROM program_outcome WHERE id = %s", (outcome_id,))
    found = cursor.fetchone()
    if found:
        _lock_program(cursor, found["program_code"])
        cursor.execute("SELECT * FROM program_outcome WHERE id = %s FOR UPDATE", (outcome_id,))
        found = cursor.fetchone()
    if not found:
        raise ApiError("This outcome was not found. Refresh the page.", 404)
    return found


def _keep_one_active(cursor, outcome: dict):
    cursor.execute(
        "SELECT 1 FROM program_outcome WHERE program_code = %s AND is_active AND id <> %s LIMIT 1",
        (outcome["program_code"], outcome["id"])
    )
    if outcome["is_active"] and cursor.fetchone() is None:
        raise ApiError(LAST_ACTIVE.format(outcome["program_code"]), 409)


def _deleted_codes(cursor, program_code) -> list[str]:
    cursor.execute("SELECT code FROM deleted_outcome_code WHERE program_code = %s", (program_code,))
    return [row["code"] for row in cursor.fetchall()]


def _name(outcome: dict) -> str:
    return f"{outcome['program_code']} {outcome['code']}"


def get_programs() -> list[dict]:
    """Every program, together with codes that students use but that are not set up yet."""
    programs = {
        row["code"]: {**row, "outcomes": []}
        for row in execute_query(
            f"SELECT code, name, COALESCE(s.students, 0) AS student_count FROM program FULL JOIN ({STUDENTS}) AS s USING (code) ORDER BY code",
            fetch=FetchMode.ALL, as_dict=True
        )
    }
    # A link in a deleted class is not shown, but it still keeps the outcome from being deleted
    for outcome in execute_query(
        "SELECT o.*, count(s.section_code) AS link_count, count(l.program_outcome_id) - count(s.section_code) AS deleted_link_count "
        "FROM program_outcome o LEFT JOIN learning_outcome_link l ON l.program_outcome_id = o.id "
        "LEFT JOIN section s ON (s.section_code, s.subject_code, s.academic_year, s.semester) = "
        "(l.section_code, l.subject_code, l.academic_year, l.semester) AND s.deleted_at IS NULL "
        "GROUP BY o.id ORDER BY display_order, o.id",
        fetch=FetchMode.ALL, as_dict=True
    ):
        programs[outcome.pop("program_code")]["outcomes"].append(outcome)
    deleted = {}
    for program_code, code in execute_query("SELECT program_code, code FROM deleted_outcome_code", fetch=FetchMode.ALL):
        deleted.setdefault(program_code, []).append(code)
    return [
        {**program, "next_code": next_outcome_code([outcome["code"] for outcome in program["outcomes"]], deleted.get(program["code"], [])), "needs_setup": not any(outcome["is_active"] for outcome in program["outcomes"])}
        for program in programs.values()
    ]


def add_program(code, name, outcomes):
    code, name = _read_code(code), read_text(name, "Name", 128)
    if not isinstance(outcomes, list) or not outcomes:
        raise ApiError("A program needs at least one outcome.")
    outcomes = [(f"PO{number}", _read_description(outcome)) for number, outcome in enumerate(outcomes, start=1)]
    try:
        # One transaction, so the program is never saved without its outcomes
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            cursor.execute("INSERT INTO program (code, name) VALUES (%s, %s)", (code, name))
            cursor.executemany(
                "INSERT INTO program_outcome (program_code, code, description, display_order) VALUES (%s, %s, %s, %s)",
                [(code, *outcome, order) for order, outcome in enumerate(outcomes, start=1)]
            )
            listed = ", ".join(outcome_code for outcome_code, _ in outcomes)
            add_to_log(cursor, "add_program", code, {"program_name": [None, name], "outcomes": [None, listed]})
    except UniqueViolation:
        raise ApiError("This program already exists.", 409)


def rename_program(code, name):
    name = read_text(name, "Name", 128)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        program = _lock_program(cursor, code)
        if program["name"] != name:
            cursor.execute("UPDATE program SET name = %s WHERE code = %s", (name, code))
            add_to_log(cursor, "rename_program", code, {"program_name": [program["name"], name]})


def delete_program(code):
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        program = _lock_program(cursor, code)
        cursor.execute("SELECT code FROM program_outcome WHERE program_code = %s ORDER BY display_order, id FOR UPDATE", (code,))
        listed = ", ".join(row["code"] for row in cursor.fetchall())
        cursor.execute(f"SELECT 1 FROM ({STUDENTS}) AS s WHERE code = %s", (code,))
        if cursor.fetchone():
            raise ApiError("Students use this program, so it can't be deleted.", 409)
        cursor.execute(
            "SELECT 1 FROM learning_outcome_link JOIN program_outcome o ON o.id = program_outcome_id WHERE o.program_code = %s LIMIT 1",
            (code,)
        )
        if cursor.fetchone():
            raise ApiError("Classes are linked to the outcomes of this program, so it can't be deleted.", 409)
        cursor.execute("DELETE FROM program WHERE code = %s", (code,))
        add_to_log(cursor, "delete_program", code, {"program_name": [program["name"], None], "outcomes": [listed, None]})


def add_outcome(program_code, data) -> str:
    """Returns the code of the new outcome. Two admins who add one at the same time get different codes."""
    description = _read_description(data)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        _lock_program(cursor, program_code)
        cursor.execute("SELECT code FROM program_outcome WHERE program_code = %s ORDER BY display_order, id", (program_code,))
        code = next_outcome_code([row["code"] for row in cursor.fetchall()], _deleted_codes(cursor, program_code))
        cursor.execute(
            "INSERT INTO program_outcome (program_code, code, description, display_order) "
            "SELECT %s, %s, %s, COALESCE(max(display_order), 0) + 1 FROM program_outcome WHERE program_code = %s",
            (program_code, code, description, program_code)
        )
        add_to_log(cursor, "add_outcome", f"{program_code} {code}", {"description": [None, description]})
    return code


def edit_outcome(outcome_id: int, data):
    code, description = read_text(data.get("code"), "Outcome code", CODE_LENGTH), _read_description(data)
    try:
        with db_cursor(as_dict=True) as cursor:
            lock_admins(cursor)
            outcome = _lock_outcome(cursor, outcome_id)
            changes = {}
            if outcome["code"] != code:
                if code.upper() in _deleted_codes(cursor, outcome["program_code"]):
                    raise ApiError(f"{code} belonged to a deleted outcome, so it can't be used again.", 409)
                changes["outcome_code"] = [outcome["code"], code]
            if outcome["description"] != description:
                changes["description"] = [outcome["description"], description]
            if changes:
                cursor.execute("UPDATE program_outcome SET code = %s, description = %s WHERE id = %s", (code, description, outcome_id))
                add_to_log(cursor, "edit_outcome", _name(outcome), changes)
    except UniqueViolation:
        raise ApiError(SAME_CODE, 409)


def set_outcome_active(outcome_id: int, is_active):
    if not isinstance(is_active, bool):
        raise ApiError("Choose active or not active.")
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        outcome = _lock_outcome(cursor, outcome_id)
        if outcome["is_active"] == is_active:
            return
        if not is_active:
            _keep_one_active(cursor, outcome)
        cursor.execute("UPDATE program_outcome SET is_active = %s WHERE id = %s", (is_active, outcome_id))
        add_to_log(cursor, "set_outcome_active", _name(outcome), {"is_active": [not is_active, is_active]})


def delete_outcome(outcome_id: int):
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        outcome = _lock_outcome(cursor, outcome_id)
        _keep_one_active(cursor, outcome)
        cursor.execute("SELECT count(*) AS links FROM learning_outcome_link WHERE program_outcome_id = %s", (outcome_id,))
        if cursor.fetchone()["links"]:
            raise ApiError(f"{outcome['code']} is linked to learning outcomes, so it can't be deleted. You can deactivate it instead.", 409)
        cursor.execute("DELETE FROM program_outcome WHERE id = %s", (outcome_id,))
        cursor.execute(
            "INSERT INTO deleted_outcome_code VALUES (%s, upper(%s)) ON CONFLICT DO NOTHING",
            (outcome["program_code"], outcome["code"])
        )
        add_to_log(cursor, "delete_outcome", _name(outcome), {"description": [outcome["description"], None]})


def order_outcomes(program_code, ids):
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        _lock_program(cursor, program_code)
        cursor.execute("SELECT id, code FROM program_outcome WHERE program_code = %s ORDER BY display_order, id", (program_code,))
        codes = {row["id"]: row["code"] for row in cursor.fetchall()}
        if not isinstance(ids, list) or not all(type(i) is int for i in ids) or sorted(ids) != sorted(codes):
            raise ApiError("The outcomes have changed. Refresh the page and try again.", 409)
        if ids == list(codes):
            return
        cursor.executemany("UPDATE program_outcome SET display_order = %s WHERE id = %s", [(order, i) for order, i in enumerate(ids, start=1)])
        add_to_log(cursor, "order_outcomes", program_code, {"order": [", ".join(codes.values()), ", ".join(codes[i] for i in ids)]})


def get_program_results(program_code, academic_year: str | None, semester: str | None) -> dict:
    """
    Totals for one program: over all its classes, and per class. Has no names or IDs of
    students, and hides groups that are too small, see src/utils/program_outcomes.py.
    """
    with db_cursor() as cursor:
        # Every number comes from the same moment
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT 1 FROM program WHERE code = %s", (program_code,))
        if cursor.fetchone() is None:
            raise ApiError("This program was not found.", 404)
        cursor.execute(
            "SELECT id, code, description FROM program_outcome WHERE program_code = %s AND is_active ORDER BY display_order, id",
            (program_code,)
        )
        outcomes = cursor.fetchall()

        cursor.execute(
            "SELECT l.section_code, l.subject_code, l.academic_year, l.semester, s.subject_name, "
            "array_agg(ARRAY[l.program_outcome_id, l.learning_outcome_code]) "
            "FROM learning_outcome_link l "
            "JOIN section s USING (section_code, subject_code, academic_year, semester) "
            "JOIN program_outcome o ON o.id = l.program_outcome_id "
            "WHERE o.program_code = %s AND o.is_active AND s.deleted_at IS NULL GROUP BY 1, 2, 3, 4, 5 ORDER BY 3 DESC, 4 DESC, 2, 1",
            (program_code,)
        )
        linked_classes = cursor.fetchall()
        terms = list(dict.fromkeys((row[2], row[3]) for row in linked_classes))

        affected = set()  # POs with a score above the highest score of its assessment
        classes, results = [], []  # results: one {PO: [results of students]} per class
        for *section, subject_name, pairs in linked_classes:
            if academic_year and (section[2], str(section[3])) != (academic_year, semester):
                continue
            cursor.execute(f"SELECT student_id, program_code FROM students JOIN enrolls USING (student_id) WHERE {IN_SECTION}", section)
            members = {student for student, program in cursor.fetchall() if clean_program(program) == program_code}
            lo_results = read_outcome_results(cursor, section)
            high = {(item["student_id"], code) for item in find_high_scores(cursor, section) for code in item["learning_outcomes"]}
            by_outcome = {}
            for outcome_id, _, _ in outcomes:
                linked = [code for linked_id, code in pairs if linked_id == outcome_id]
                found = [student_result(lo_results[student], linked) for student in members if student in lo_results]
                by_outcome[outcome_id] = [result for result in found if result is not None]
                # Small classes are hidden, so nothing about them is said here either
                if len(by_outcome[outcome_id]) >= SMALLEST_GROUP and any(s in members and code in linked for s, code in high):
                    affected.add(outcome_id)
            section_code, subject_code, year, term = section
            classes.append({
                "section_code": section_code, "subject_code": subject_code, "subject_name": subject_name,
                "academic_year": year, "semester": term, "results": {},
            })
            results.append(by_outcome)

    totals = []
    for outcome_id, code, description in outcomes:
        rows, total, is_partial = summarize_for_admins([
            ClassResults((item["academic_year"], item["semester"]), by_outcome[outcome_id])
            for item, by_outcome in zip(classes, results)
        ])
        totals.append({"id": outcome_id, "code": code, "description": description, "result": describe(total), "is_partial": is_partial, "is_affected": outcome_id in affected})
        for item, row in zip(classes, rows):
            item["results"][outcome_id] = row if row == "hidden" else describe(row)
    return {
        "outcomes": totals, "classes": classes, "target": int(TARGET), "smallest_group": SMALLEST_GROUP,
        "terms": [{"academic_year": year, "semester": term} for year, term in terms],
    }
