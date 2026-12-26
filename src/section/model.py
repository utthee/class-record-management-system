from ..database import db_cursor, execute_query, FetchMode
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
                   ) AS student_count
            FROM section
            WHERE user_id=%s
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
    try:
        with db_cursor() as cursor:
            cursor.execute(
                "INSERT INTO section (section_code,subject_code,academic_year,semester,subject_name,user_id) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (*section, subject_name, user_id)
            )
            _save_learning_outcomes(cursor, section, learning_outcomes)
    except UniqueViolation:
        return (f"{_section_label(*section)} already exists!", 409)
    return (f"{_section_label(*section)} added successfully!", 201)

def get_section(section : tuple) -> dict[str, Any]:
    section_details = execute_query(
        "SELECT subject_name FROM section "
        "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s",
        params=section,
        fetch=FetchMode.ONE,
        as_dict=True
    )
    learning_outcomes = execute_query(
        "SELECT description FROM learning_outcome "
        "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s "
        "ORDER BY code ASC",
        params=section,
        fetch=FetchMode.ALL
    )
    section_details["learning_outcomes"] = [l[0] for l in learning_outcomes]
    return section_details

def edit_section_db(
        orig_section : tuple,
        section_code : str,
        academic_year : str,
        semester : str,
        subject_code : str,
        subject_name : str,
        learning_outcomes : list[str]
    ) -> tuple[str,int]:
    section = (section_code, subject_code, academic_year, semester)
    try:
        with db_cursor() as cursor:
            cursor.execute(
                "UPDATE section SET "
                "section_code = %s, subject_code = %s, academic_year = %s, semester = %s, subject_name = %s "
                "WHERE section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s",
                (*section, subject_name, *orig_section)
            )
            _save_learning_outcomes(cursor, section, learning_outcomes)
    except UniqueViolation:
        return (f"{_section_label(*section)} already exists!", 409)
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
            cursor.execute(
                "INSERT INTO section (section_code,subject_code,academic_year,semester,subject_name,user_id) "
                f"SELECT %s, %s, %s, %s, subject_name, %s FROM section {from_original}",
                (*section, user_id, *orig_section)
            )
            cursor.execute(
                "INSERT INTO learning_outcome (section_code,subject_code,academic_year,semester,code,description) "
                f"SELECT %s, %s, %s, %s, code, description FROM learning_outcome {from_original}",
                params
            )
            if include_asmts:
                cursor.execute(
                    "INSERT INTO assessment (section_code,subject_code,academic_year,semester,"
                    "title,max_score,date_taken,benchmark,description,type,weight) "
                    "SELECT %s, %s, %s, %s, title, max_score, date_taken, benchmark, description, type, weight "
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
        return (f"{_section_label(*section)} already exists!", 409)
    return (f"{_section_label(*section)} duplicated successfully from {_section_label(*orig_section)}", 200)
