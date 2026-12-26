"""Program outcomes (POs) for the teacher of a class: the links of its learning outcomes, and the results."""
from ..class_record.model import read_outcome_results
from ..database import db_cursor
from ..utils.class_grades import IN_SECTION, find_high_scores, lock_section
from ..utils.errors import ApiError
from ..utils.program_outcomes import TARGET, clean_program, describe, student_result, summarize


def get_class_outcomes(section) -> dict:
    """The learning outcomes, the active POs of every program, their links, and the results of this class."""
    with db_cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute(f"SELECT code, description FROM learning_outcome WHERE {IN_SECTION} ORDER BY code", section)
        learning_outcomes = cursor.fetchall()

        cursor.execute(
            f"SELECT program_outcome_id, learning_outcome_code FROM learning_outcome_link WHERE {IN_SECTION} ORDER BY 2", section
        )
        links = {}
        for outcome_id, code in cursor.fetchall():
            links.setdefault(outcome_id, []).append(code)

        cursor.execute(f"SELECT student_id, program_code FROM students JOIN enrolls USING (student_id) WHERE {IN_SECTION}", section)
        members = {}
        for student, program in cursor.fetchall():
            members.setdefault(clean_program(program), []).append(student)
        lo_results = read_outcome_results(cursor, section)
        high_scores = find_high_scores(cursor, section)

        cursor.execute(
            "SELECT p.code, p.name, o.id, o.code, o.description FROM program p "
            "JOIN program_outcome o ON o.program_code = p.code AND o.is_active ORDER BY p.code, o.display_order, o.id"
        )
        programs = {}
        for program_code, name, outcome_id, code, description in cursor.fetchall():
            students = members.get(program_code, [])
            program = programs.setdefault(program_code, {
                "code": program_code, "name": name, "student_count": len(students), "outcomes": [],
            })
            linked = links.get(outcome_id, [])
            results = [student_result(lo_results[student], linked) for student in students if student in lo_results]
            program["outcomes"].append({
                "id": outcome_id, "code": code, "description": description, "linked": linked, "result": describe(summarize(results)),
            })

    return {
        "learning_outcomes": [{"code": code, "description": description} for code, description in learning_outcomes],
        # The programs of the students in this class come first
        "programs": sorted(programs.values(), key=lambda program: (-program["student_count"], program["code"])),
        "not_set_up": [
            {"code": code, "student_count": len(students)}
            for code, students in sorted(members.items(), key=lambda item: item[0] or "")
            if code is not None and code not in programs
        ],
        "without_program": len(members.get(None, [])),
        "target": int(TARGET),
        "high_scores": high_scores,
    }


def set_link(section, code, description, outcome_id, is_linked):
    """
    Link a learning outcome to a PO or remove the link. description is the learning outcome
    that the teacher saw, in case the numbers changed in the meantime.
    """
    if type(code) is not int or type(outcome_id) is not int or not isinstance(is_linked, bool):
        raise ApiError("Choose a learning outcome and a program outcome.")
    with db_cursor() as cursor:
        lock_section(cursor, section)
        cursor.execute(f"SELECT description FROM learning_outcome WHERE {IN_SECTION} AND code = %s", (*section, code))
        if cursor.fetchone() != (description,):
            raise ApiError("The learning outcomes have changed. Refresh the page and try again.", 409)

        if not is_linked:
            cursor.execute(
                f"DELETE FROM learning_outcome_link WHERE {IN_SECTION} AND learning_outcome_code = %s AND program_outcome_id = %s",
                (*section, code, outcome_id)
            )
            return
        # The lock keeps an admin from deactivating or deleting it before this is saved
        cursor.execute("SELECT is_active FROM program_outcome WHERE id = %s FOR SHARE", (outcome_id,))
        if cursor.fetchone() != (True,):
            raise ApiError("This program outcome is not active anymore. Refresh the page.", 409)
        cursor.execute(
            "INSERT INTO learning_outcome_link "
            "(section_code, subject_code, academic_year, semester, learning_outcome_code, program_outcome_id) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (*section, code, outcome_id)
        )
