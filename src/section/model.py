from ..database import db_cursor, execute_query, FetchMode
from ..utils.class_grades import IN_SECTION, lock_section
from ..utils.errors import ApiError
from ..utils.grading_scale import describe_scale
from .deleted import already_exists
from psycopg2.errors import UniqueViolation

from typing import Any

_semester_value_map : dict[str,str] = {
    '1': '1st Semester',
    '2': '2nd Semester',
    '3': 'Summer Term',
    '1st Semester': '1',
    '2nd Semester': '2',
    'Summer Term': '3'
}

def get_all_sections(user_id : int):
    return execute_query(
        """
            SELECT subject_code, section_code, academic_year, subject_name,
                   CASE semester
                       WHEN 1 THEN '1st Semester'
                       WHEN 2 THEN '2nd Semester'
                       WHEN 3 THEN 'Summer Term'
                   END AS semester,
                   (
                       SELECT COUNT(*) FROM enrolls e
                       WHERE e.section_code = section.section_code
                         AND e.subject_code = section.subject_code
                         AND e.academic_year = section.academic_year
                         AND e.semester = section.semester
                   ) AS student_count,
                   NOT EXISTS (
                       SELECT 1 FROM learning_outcome lo
                       WHERE lo.section_code = section.section_code
                         AND lo.subject_code = section.subject_code
                         AND lo.academic_year = section.academic_year
                         AND lo.semester = section.semester
                   ) AS needs_setup,
                   (
                       SELECT COUNT(*) FROM takes t
                       JOIN assessment a USING (title, section_code, subject_code, academic_year, semester)
                       JOIN enrolls e USING (student_id, section_code, subject_code, academic_year, semester)
                       WHERE t.section_code = section.section_code
                         AND t.subject_code = section.subject_code
                         AND t.academic_year = section.academic_year
                         AND t.semester = section.semester
                         AND t.score > a.max_score
                   ) AS high_score_count,
                   has_custom_scale AND grading_scale <> (SELECT grading_scale FROM school_setting) AS has_custom_scale
            FROM section
            WHERE user_id=%s AND deleted_at IS NULL
        """,
        params=(user_id,),
        fetch=FetchMode.ALL,
        as_dict=True
    )

def get_academic_years() -> list[str]:
    """
    Function to get the academic years from the offering_schedule table.
    Mainly used for the section form. Returns a list of strings.
    """
    academic_yrs = execute_query(
        "SELECT DISTINCT academic_year AS ay FROM offering_schedule ORDER BY ay DESC",
        fetch=FetchMode.ALL
        )
    cleaned_academic_yrs = [year[0] for year in academic_yrs]
    return cleaned_academic_yrs

def get_semesters(academic_year : str) -> list[int]:

    return execute_query(
        "SELECT semester AS sem FROM offering_schedule WHERE academic_year = %s",
        params=(academic_year,),
        fetch=FetchMode.ALL
        )

def read_learning_outcomes(values) -> list[str]:
    """Check the learning outcomes of a class form. An empty list must be handled by the caller."""
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        raise ApiError("The learning outcomes are not in the right format.")
    cleaned = [value.strip() for value in values]
    if any(not value for value in cleaned) and any(cleaned):
        raise ApiError("Describe every learning outcome, or remove the empty ones.")
    return [value for value in cleaned if value]

def _save_learning_outcomes(cursor, section : tuple, learning_outcomes : list[str]):
    """
    Number the learning outcomes from 1 and save them. Existing ones are updated.
    """
    cursor.executemany(
        "INSERT INTO learning_outcome (code,section_code,subject_code,academic_year,semester,description) "
        "VALUES (%s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (code,section_code,subject_code,academic_year,semester) "
        "DO UPDATE SET description = EXCLUDED.description",
        [(code, *section, description) for code, description in enumerate(learning_outcomes, start=1)]
    )

def _count_learning_outcomes(cursor, section : tuple) -> int:
    cursor.execute(f"SELECT count(*) FROM learning_outcome WHERE {IN_SECTION}", section)
    return cursor.fetchone()[0]

def delete_learning_outcome(section : tuple, code : int, description : str):
    """
    Delete a learning outcome that no assessment uses, and number the later ones again.
    description is what the teacher saw, in case the numbers changed in the meantime.
    """
    with db_cursor() as cursor:
        # Two people can't both delete one of the last two, because the second one waits here
        lock_section(cursor, section, exclusive=True)
        cursor.execute(f"SELECT description FROM learning_outcome WHERE {IN_SECTION} AND code = %s", (*section, code))
        found = cursor.fetchone()
        if found is None or found[0] != description:
            raise ApiError("The learning outcomes have changed. Refresh the page and try again.", 409)
        if _count_learning_outcomes(cursor, section) == 1:
            raise ApiError("This is the last learning outcome. A class needs at least one, so add another one first.", 409)

        cursor.execute(
            f"SELECT count(*) FROM assessment_learning_outcome WHERE {IN_SECTION} AND learning_outcome_code = %s",
            (*section, code)
        )
        used = cursor.fetchone()[0]
        if used:
            assessments = "1 assessment" if used == 1 else f"{used} assessments"
            raise ApiError(f"LO{code} is used by {assessments}. Link {'it' if used == 1 else 'them'} to another learning outcome first.", 409)

        cursor.execute(f"DELETE FROM learning_outcome WHERE {IN_SECTION} AND code = %s", (*section, code))
        cursor.execute(f"SELECT code FROM learning_outcome WHERE {IN_SECTION} AND code > %s ORDER BY code", (*section, code))
        # One at a time and in order, so no two have the same number. Links to them follow
        for (later,) in cursor.fetchall():
            cursor.execute(f"UPDATE learning_outcome SET code = %s WHERE {IN_SECTION} AND code = %s", (later - 1, *section, later))

def _section_label(section_code, subject_code, academic_year, semester) -> str:
    return f"Section {subject_code} {section_code}, A.Y. {academic_year} {_semester_value_map[semester]}"

def add_section_db(
        section_code : str,
        academic_year : str,
        semester : str,
        subject_code : str,
        subject_name : str,
        learning_outcomes : list[str],
        user_id : int
    ) -> tuple[str,int]:
    section = (section_code, subject_code, academic_year, semester)
    if not learning_outcomes:
        raise ApiError("A class needs at least one learning outcome.")
    try:
        with db_cursor() as cursor:
            cursor.execute(
                "INSERT INTO section (section_code,subject_code,academic_year,semester,subject_name,user_id,grading_scale) "
                "SELECT %s, %s, %s, %s, %s, %s, grading_scale FROM school_setting",
                (*section, subject_name, user_id)
            )
            _save_learning_outcomes(cursor, section, learning_outcomes)
    except UniqueViolation:
        raise already_exists(section, user_id, f"{_section_label(*section)} already exists!")
    return (f"{_section_label(*section)} added successfully!", 201)

def get_section(section : tuple) -> dict[str, Any]:
    section_details = execute_query(
        "SELECT subject_name, outcome_target FROM section "
        "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s",
        params=section,
        fetch=FetchMode.ONE,
        as_dict=True
    )
    learning_outcomes = execute_query(
        "SELECT description, target FROM learning_outcome "
        "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s "
        "ORDER BY code ASC",
        params=section,
        fetch=FetchMode.ALL
    )
    with db_cursor() as cursor:
        section_details["grading_scale"] = describe_scale(cursor, section)
    section_details["learning_outcomes"] = [l[0] for l in learning_outcomes]
    section_details["own_targets"] = [l[1] for l in learning_outcomes]  # None uses the target of the class
    return section_details

def edit_section_db(
        orig_section : tuple,
        section_code : str,
        academic_year : str,
        semester : str,
        subject_code : str,
        subject_name : str,
        learning_outcomes : list[str],
        user_id : int,
        saved_outcomes : list[str] | None = None
    ) -> tuple[str,int]:
    """saved_outcomes are the learning outcomes that the form started with."""
    section = (section_code, subject_code, academic_year, semester)
    try:
        with db_cursor() as cursor:
            lock_section(cursor, orig_section, exclusive=True)
            # They are saved by position. If one was deleted in the meantime, the others would get wrong names
            if saved_outcomes is not None:
                cursor.execute(f"SELECT description FROM learning_outcome WHERE {IN_SECTION} ORDER BY code", orig_section)
                if [row[0] for row in cursor.fetchall()] != saved_outcomes:
                    raise ApiError("The learning outcomes were changed somewhere else. Refresh the page and try again.", 409)
            # A class from before this rule can still be renamed while it needs setup
            if not learning_outcomes and _count_learning_outcomes(cursor, orig_section) > 0:
                raise ApiError("A class needs at least one learning outcome.")
            cursor.execute(
                "UPDATE section SET "
                "section_code = %s, subject_code = %s, academic_year = %s, semester = %s, subject_name = %s "
                "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s",
                (*section, subject_name, *orig_section)
            )
            _save_learning_outcomes(cursor, section, learning_outcomes)
    except UniqueViolation:
        raise already_exists(section, user_id, f"{_section_label(*section)} already exists!")
    return (f"{_section_label(*section)} updated successfully!", 200)

def duplicate_section_db(
        orig_section : tuple,
        section_code : str,
        academic_year : str,
        semester : str,
        subject_code : str,
        user_id : int,
        include_asmts : bool
    ) -> tuple[str,int]:
    section = (section_code, subject_code, academic_year, semester)
    # Every query copies rows from the original section to the new one
    params = (*section, *orig_section)
    from_original = "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s"
    try:
        with db_cursor() as cursor:
            # The learning outcomes must not be deleted while they are copied
            lock_section(cursor, orig_section)
            if _count_learning_outcomes(cursor, orig_section) == 0:
                raise ApiError("Add a learning outcome to this class first. Every new class needs at least one.", 409)
            # Without custom scales, the copy starts with the school default like every new class
            cursor.execute(
                "INSERT INTO section (section_code,subject_code,academic_year,semester,subject_name,user_id,outcome_target,"
                "grading_scale,has_custom_scale) "
                "SELECT %s, %s, %s, %s, s.subject_name, %s, s.outcome_target, "
                "CASE WHEN can_customize_scale THEN s.grading_scale ELSE school_setting.grading_scale END, "
                "can_customize_scale AND s.has_custom_scale "
                f"FROM section s, school_setting {from_original}",
                (*section, user_id, *orig_section)
            )
            cursor.execute(
                "INSERT INTO learning_outcome (section_code,subject_code,academic_year,semester,code,description,target) "
                f"SELECT %s, %s, %s, %s, code, description, target FROM learning_outcome {from_original}",
                params
            )
            cursor.execute(
                "INSERT INTO learning_outcome_link (section_code,subject_code,academic_year,semester,"
                "learning_outcome_code,program_outcome_id) "
                "SELECT %s, %s, %s, %s, learning_outcome_code, program_outcome_id "
                f"FROM learning_outcome_link {from_original}",
                params
            )
            if include_asmts:
                cursor.execute(
                    "INSERT INTO assessment (section_code,subject_code,academic_year,semester,"
                    "title,max_score,date_taken,description,type,weight) "
                    "SELECT %s, %s, %s, %s, title, max_score, date_taken, description, type, weight "
                    f"FROM assessment {from_original}",
                    params
                )
                cursor.execute(
                    "INSERT INTO assessment_learning_outcome (section_code,subject_code,academic_year,semester,"
                    "title,learning_outcome_code) "
                    "SELECT %s, %s, %s, %s, title, learning_outcome_code "
                    f"FROM assessment_learning_outcome {from_original}",
                    params
                )
    except UniqueViolation:
        raise already_exists(section, user_id, f"{_section_label(*section)} already exists!")
    return (f"{_section_label(*section)} duplicated successfully from {_section_label(*orig_section)}", 200)
