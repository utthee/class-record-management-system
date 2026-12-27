"""Students in the classes of several teachers. Only an admin can correct them."""
from ..database import FetchMode, db_cursor, execute_query
from ..students.model import STUDENTS, clean_details, correct_details, lock_student
from ..utils.change_log import find_changes
from ..utils.errors import ApiError
from .accounts import lock_admins

STUDENT_LIMIT = 50

# Students in classes of two or more teachers, with the names of those teachers
_SHARED = """
    SELECT e.student_id, array_agg(DISTINCT COALESCE(u.name, u.email)) AS teachers
    FROM enrollments e JOIN classes cl ON cl.id = e.class_id JOIN users u ON u.id = cl.teacher_id
    GROUP BY e.student_id HAVING count(DISTINCT cl.teacher_id) > 1
"""


def get_shared_students(search: str) -> dict:
    """Only details and teachers. Classes and scores are left out on purpose."""
    words = [word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") for word in search.split()]
    students = execute_query(
        "SELECT st.id, st.student_number, st.first_name, st.last_name, st.year_level, p.code AS program_code, st.email, st.email_changed_at, shared.teachers "
        f"FROM {STUDENTS} JOIN ({_SHARED}) AS shared ON shared.student_id = st.id "
        "WHERE concat_ws(' ', st.student_number, st.first_name, st.last_name, st.email) ILIKE ALL(%s) "
        "ORDER BY st.last_name, st.first_name, st.student_number LIMIT %s",
        params=([f"%{word}%" for word in words] or ["%"], STUDENT_LIMIT + 1),
        fetch=FetchMode.ALL,
        as_dict=True
    )
    return {"students": students[:STUDENT_LIMIT], "has_more": len(students) > STUDENT_LIMIT}


def correct_shared_student(student_id: int, data: dict, confirm_email):
    details = clean_details(data)
    with db_cursor(as_dict=True) as cursor:
        lock_admins(cursor)
        student = lock_student(cursor, student_id)
        if student is None:
            raise ApiError("This student was not found.", 404)
        cursor.execute(
            "SELECT count(DISTINCT cl.teacher_id) AS teachers FROM enrollments e JOIN classes cl ON cl.id = e.class_id WHERE e.student_id = %s", (student_id,)
        )
        if cursor.fetchone()["teachers"] < 2 and not student["needs_review"]:
            raise ApiError("Only students who need a review, or are in the classes of two or more teachers, can be corrected here.", 403)

        # Grades are emailed to this address, so the admin must have seen both
        expected = {"from": student["email"], "to": details["email"]}
        if student["email"] != details["email"] and confirm_email != expected:
            raise ApiError(f"Confirm the change from {expected['from']} to {expected['to']}.", 409, code="confirm_email")
        if find_changes(student, details, details):
            correct_details(cursor, student, details)
