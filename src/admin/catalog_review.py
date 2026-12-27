"""
Reviewing what was imported from the catalog, for admins.

An admin approves everything of a college or of a program at once. A program has its outcomes, its
courses and the links to them. A college has its departments, the courses that they offer, and its programs.
Only imported records are here: a course that a teacher added is reviewed on its own page.
"""
from ..database import db_cursor
from ..grades.class_grades import fetch_dicts
from ..utils.change_log import add_to_log
from ..utils.errors import ApiError
from .accounts import lock_admins
from .catalog import FILES, count_items

OTHER = "Other courses and programs"


def _read_waiting(cursor) -> dict:
    """Everything that waits for a review, in groups of IDs per table: {"colleges": {...}, "programs": {...}, "other": ...}"""
    colleges = fetch_dicts(cursor, "SELECT id, code, name, needs_review, source FROM colleges ORDER BY code")
    programs = fetch_dicts(cursor, "SELECT id, code, name, college_id, needs_review, source FROM programs ORDER BY code")
    departments = fetch_dicts(cursor, "SELECT id, college_id FROM departments WHERE needs_review")
    outcomes = fetch_dicts(cursor, "SELECT id, program_id FROM outcomes WHERE needs_review")
    links = fetch_dicts(cursor, "SELECT id, program_id, course_id, needs_review FROM program_courses")
    courses = {
        row["id"]: row for row in fetch_dicts(
            cursor, "SELECT c.id, c.code, c.name IS NULL AS is_nameless, d.college_id FROM courses c LEFT JOIN departments d ON d.id = c.department_id "
            "WHERE c.needs_review AND c.source IS NOT NULL ORDER BY c.code"
        )
    }
    empty = lambda: {table: set() for table in FILES}
    of_program, of_college = {row["id"]: empty() for row in programs}, {row["id"]: empty() for row in colleges}
    everything = empty()
    for row in programs:
        if row["needs_review"]:
            of_program[row["id"]]["programs"].add(row["id"])
    for row in outcomes:
        if row["program_id"] is not None:
            of_program[row["program_id"]]["outcomes"].add(row["id"])
        everything["outcomes"].add(row["id"])
    for row in links:
        if row["needs_review"]:
            of_program[row["program_id"]]["program_courses"].add(row["id"])
        if row["course_id"] in courses:
            of_program[row["program_id"]]["courses"].add(row["course_id"])
    for row in colleges:
        if row["needs_review"]:
            of_college[row["id"]]["colleges"].add(row["id"])
    for row in departments:
        everything["departments"].add(row["id"])
        if row["college_id"] is not None:
            of_college[row["college_id"]]["departments"].add(row["id"])
    for row in courses.values():
        if row["college_id"] is not None:
            of_college[row["college_id"]]["courses"].add(row["id"])
    for row in programs:
        if row["college_id"] is not None:
            for table, ids in of_program[row["id"]].items():
                of_college[row["college_id"]][table] |= ids
    everything["programs"] = {row["id"] for row in programs if row["needs_review"]}
    everything["program_courses"] = {row["id"] for row in links if row["needs_review"]}
    everything["courses"] = set(courses)
    # What belongs to no college, together with the programs that have none
    other = {table: ids - set().union(*(group[table] for group in of_college.values())) for table, ids in everything.items()}
    return {"college_rows": colleges, "program_rows": programs, "colleges": of_college, "programs": of_program, "other": other, "courses": courses, "everything": everything}


def _describe(waiting: dict, group: dict) -> dict:
    """The size of a group. Courses without a name can't be approved, because an admin has to choose it first."""
    nameless = sorted(waiting["courses"][course_id]["code"] for course_id in group["courses"] if waiting["courses"][course_id]["is_nameless"])
    counts = {table: len(ids) for table, ids in group.items()}
    counts["courses"] -= len(nameless)
    return {"count": sum(counts.values()), "text": count_items(counts), "nameless": nameless}


def get_review() -> dict:
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        waiting = _read_waiting(cursor)
    programs = [
        {"id": row["id"], "code": row["code"], "name": row["name"], "college_id": row["college_id"], "source": row["source"], **_describe(waiting, waiting["programs"][row["id"]])}
        for row in waiting["program_rows"]
    ]
    is_shown = lambda row: row["count"] or row["nameless"]
    colleges = [
        {"id": row["id"], "code": row["code"], "name": row["name"], "source": row["source"], **_describe(waiting, waiting["colleges"][row["id"]]),
         "programs": [program for program in programs if program["college_id"] == row["id"] and is_shown(program)]}
        for row in waiting["college_rows"]
    ]
    return {
        "count": _describe(waiting, waiting["everything"])["count"],
        "colleges": [row for row in colleges if is_shown(row)],
        "other": {**_describe(waiting, waiting["other"]), "programs": [program for program in programs if program["college_id"] is None and is_shown(program)]},
    }


def approve(data) -> dict:
    """Approve everything of one college, one program, or what belongs to no college. count is what the admin saw."""
    kind, record_id = data.get("kind"), data.get("id")
    with db_cursor() as cursor:
        lock_admins(cursor)
        cursor.execute("LOCK TABLE colleges, departments, programs, courses, program_courses, outcomes IN SHARE ROW EXCLUSIVE MODE")
        waiting = _read_waiting(cursor)
        if kind == "other":
            group, name = waiting["other"], OTHER
        elif kind in ("colleges", "programs") and type(record_id) is int and record_id in waiting[kind]:
            group = waiting[kind][record_id]
            name = next(row["code"] for row in waiting["college_rows" if kind == "colleges" else "program_rows"] if row["id"] == record_id)
        else:
            raise ApiError("This college or program was not found. Refresh the page.", 404)
        found = _describe(waiting, group)
        if found["count"] == 0 or found["count"] != data.get("count"):
            raise ApiError("This list has changed. Look at it again.", 409)
        for table, ids in group.items():
            named = " AND name IS NOT NULL" if table == "courses" else ""
            cursor.execute(f"UPDATE {table} SET needs_review = false WHERE id = ANY(%s){named}", (list(ids),))
        add_to_log(cursor, "approve_catalog", name, {"review": ["needs review", "correct"], "catalog_approved": [None, found["text"]]})
        return {"count": found["count"], "nameless": found["nameless"]}
