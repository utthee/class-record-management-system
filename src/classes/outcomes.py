"""
Outcomes for the teacher of a class: the program outcomes (POs) and outcomes of general education (GE)
that its learning outcomes (LOs) support, and the results.

A class only shows what matters for its course:
- a GE course shows the GE outcomes, and the POs of programs that an admin linked it to
- any other course shows the POs of the programs it is linked to
Outcomes that an LO of the class is linked to already are always shown, so no link is ever hidden.
"""
from ..class_record.model import read_outcome_results
from ..database import db_cursor
from ..utils.class_grades import fetch_dicts, find_high_scores, lock_class
from ..utils.errors import ApiError
from ..utils.program_outcomes import GE, TARGET, describe, student_result, summarize

# The active outcomes of a class. The parameters are the class, twice
RELEVANT_OUTCOMES = """
    SELECT o.id, o.program_id, o.code, o.description, o.display_order FROM classes cl
    JOIN courses c ON c.id = cl.course_id
    JOIN outcomes o ON o.is_active AND (
        (o.program_id IS NULL AND c.is_ge)
        OR o.program_id IN (SELECT program_id FROM program_courses WHERE course_id = c.id)
        OR EXISTS (
            SELECT 1 FROM learning_outcome_links l JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id
            JOIN outcomes linked ON linked.id = l.outcome_id
            WHERE lo.class_id = %s AND linked.program_id IS NOT DISTINCT FROM o.program_id
        )
    )
    WHERE cl.id = %s
"""


def get_class_outcomes(class_id: int) -> dict:
    """The LOs, the outcomes that matter for this class per program, their links, and the results of this class."""
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        learning_outcomes = fetch_dicts(cursor, "SELECT id, number AS code, description FROM learning_outcomes WHERE class_id = %s ORDER BY number", (class_id,))
        [course] = fetch_dicts(
            cursor,
            "SELECT c.is_ge, EXISTS (SELECT 1 FROM program_courses pc WHERE pc.course_id = c.id) AS has_programs "
            "FROM classes cl JOIN courses c ON c.id = cl.course_id WHERE cl.id = %s", (class_id,)
        )
        links = {}
        cursor.execute(
            "SELECT l.outcome_id, lo.number FROM learning_outcome_links l JOIN learning_outcomes lo ON lo.id = l.learning_outcome_id "
            "WHERE lo.class_id = %s ORDER BY 2", (class_id,)
        )
        for outcome_id, number in cursor.fetchall():
            links.setdefault(outcome_id, []).append(number)

        members = {}  # the students of each program. None is for students without one
        cursor.execute("SELECT st.program_id, st.id FROM students st JOIN enrollments e ON e.student_id = st.id WHERE e.class_id = %s", (class_id,))
        for program_id, student in cursor.fetchall():
            members.setdefault(program_id, []).append(student)
        everyone = [student for students in members.values() for student in students]
        lo_results = read_outcome_results(cursor, class_id)
        high_scores = find_high_scores(cursor, class_id)

        # Also programs that are not shown, because students of this class may be in them
        programs = {
            program["id"]: program for program in fetch_dicts(
                cursor,
                "SELECT id, code, name, EXISTS (SELECT 1 FROM outcomes WHERE program_id = programs.id AND is_active) AS is_set_up "
                "FROM programs WHERE id = ANY(%s) OR EXISTS (SELECT 1 FROM outcomes WHERE program_id = programs.id AND is_active)",
                ([program_id for program_id in members if program_id is not None],)
            )
        }
        shown = {}
        for outcome in fetch_dicts(cursor, f"{RELEVANT_OUTCOMES} ORDER BY o.program_id NULLS FIRST, o.display_order, o.id", (class_id, class_id)):
            program_id = outcome["program_id"]
            # Every student counts for GE, and only the students of a program for its POs
            students = everyone if program_id is None else members.get(program_id, [])
            group = shown.setdefault(program_id, {
                **({"id": None, **GE} if program_id is None else {field: programs[program_id][field] for field in ("id", "code", "name")}),
                "is_ge": program_id is None, "student_count": len(students), "outcomes": [],
            })
            linked = links.get(outcome["id"], [])
            results = [student_result(lo_results[student], linked) for student in students if student in lo_results]
            group["outcomes"].append({
                "id": outcome["id"], "code": outcome["code"], "description": outcome["description"],
                "linked": linked, "result": describe(summarize(results)),
            })

    others = [
        {"code": programs[program_id]["code"], "student_count": len(students), "is_set_up": programs[program_id]["is_set_up"]}
        for program_id, students in members.items() if program_id is not None and program_id not in shown
    ]
    return {
        "learning_outcomes": learning_outcomes,
        # General education first, then the programs of the students in this class
        "programs": sorted(shown.values(), key=lambda program: (not program["is_ge"], -program["student_count"], program["code"])),
        # An admin still has to link the course to a program, or mark it as GE
        "needs_setup": not course["is_ge"] and not course["has_programs"],
        # Students of these programs count nowhere. In a GE course, everyone counts for GE
        "not_counted": [] if course["is_ge"] else sorted(others, key=lambda program: program["code"]),
        "without_program": 0 if course["is_ge"] else len(members.get(None, [])),
        "target": int(TARGET),
        "high_scores": high_scores,
    }


def set_link(class_id: int, learning_outcome_id: int, outcome_id: int, is_linked):
    """Link a learning outcome to an outcome, or remove the link."""
    if not isinstance(is_linked, bool):
        raise ApiError("Choose a learning outcome and a program outcome.")
    with db_cursor() as cursor:
        lock_class(cursor, class_id)
        cursor.execute("SELECT 1 FROM learning_outcomes WHERE id = %s AND class_id = %s", (learning_outcome_id, class_id))
        if cursor.fetchone() is None:
            raise ApiError("This learning outcome was not found. Refresh the page and try again.", 404)
        if not is_linked:
            cursor.execute("DELETE FROM learning_outcome_links WHERE learning_outcome_id = %s AND outcome_id = %s", (learning_outcome_id, outcome_id))
            return
        # The lock keeps an admin from deactivating or deleting it before this is saved
        cursor.execute("SELECT is_active FROM outcomes WHERE id = %s FOR SHARE", (outcome_id,))
        if cursor.fetchone() != (True,):
            raise ApiError("This outcome is not active anymore. Refresh the page.", 409)
        cursor.execute(f"SELECT 1 FROM ({RELEVANT_OUTCOMES}) AS relevant WHERE id = %s", (class_id, class_id, outcome_id))
        if cursor.fetchone() is None:
            raise ApiError("This outcome is not for this course anymore. Refresh the page.", 409)
        cursor.execute(
            "INSERT INTO learning_outcome_links (learning_outcome_id, outcome_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (learning_outcome_id, outcome_id)
        )
