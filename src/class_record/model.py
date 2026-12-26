from ..database import db_cursor, execute_query, FetchMode
from ..utils.errors import ApiError
from ..utils.grades import average_result
from ..utils.validation import read_score
from ..utils.class_grades import IN_SECTION, describe, lock_section, lock_student, read_grades, recalculate

def get_class_record(*section):
    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            f"SELECT title, weight, max_score FROM assessment WHERE {IN_SECTION} ORDER BY date_taken, title",
            section
        )
        asmts = cursor.fetchall()
        if not asmts:
            return {'class_records': None, 'assessments': None}

        cursor.execute(
            "SELECT student_id, first_name, last_name, email FROM students "
            f"JOIN enrolls USING (student_id) WHERE {IN_SECTION} "
            "ORDER BY last_name, first_name, student_id",
            section
        )
        students = cursor.fetchall()
        grades = read_grades(cursor, section)

    # One row per student with one entry per assessment title. Titles are always
    # in title case, so they never clash with the lowercase keys.
    return {
        'class_records': [
            {**student, **grades[student['student_id']].scores, **describe(grades[student['student_id']])}
            for student in students if student['student_id'] in grades
        ] or None,
        'assessments': {
            a['title']: {'weight': a['weight'], 'max_score': a['max_score']}
            for a in asmts
        }
    }

def update_class_record(*section, asmt_title: str, data: dict, student_id: str) -> dict:
    """Save one score and the student's new percentage. Returns what was saved."""
    with db_cursor() as cursor:
        lock_section(cursor, section)
        lock_student(cursor, section, student_id)
        cursor.execute(f"SELECT max_score FROM assessment WHERE {IN_SECTION} AND title = %s", (*section, asmt_title))
        assessment = cursor.fetchone()
        if assessment is None:
            raise ApiError("Student or assessment not found in this section.", 404)

        cursor.execute(
            f"UPDATE takes SET score = %s, needs_review = false WHERE {IN_SECTION} AND student_id = %s AND title = %s",
            (read_score(data, max_score=assessment[0]), *section, student_id, asmt_title)
        )
        result = recalculate(cursor, section, student_id)[student_id]
    return {"score": result.scores[asmt_title], **describe(result)}

def get_clo(section_code, subject_code, academic_year, semester):
    return execute_query(
        "SELECT * FROM learning_outcome WHERE "
        "section_code = %s AND "
        "subject_code = %s AND "
        "academic_year = %s AND "
        "semester = %s",
        params=(section_code, subject_code, academic_year, semester),
        fetch=FetchMode.ALL,
        as_dict=True
    )

def get_data_for_achievement(*section):
    """The average result of each student per learning outcome."""
    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            f"SELECT learning_outcome_code, title, max_score FROM assessment_learning_outcome "
            f"JOIN assessment USING (title, section_code, subject_code, academic_year, semester) WHERE {IN_SECTION} "
            "ORDER BY learning_outcome_code, title",
            section
        )
        outcomes = {}
        for row in cursor.fetchall():
            outcomes.setdefault(row['learning_outcome_code'], {})[row['title']] = row

        cursor.execute(
            "SELECT student_id, first_name, last_name FROM students "
            f"JOIN enrolls USING (student_id) WHERE {IN_SECTION} ORDER BY last_name, first_name, student_id",
            section
        )
        students = cursor.fetchall()
        grades = read_grades(cursor, section)

    def average(student_id, assessments):
        result = average_result(grades[student_id].scores, assessments)
        return None if result is None else float(result)

    return [
        {
            **student,
            'total_students': len(students),
            'clo_info': [
                {'learning_outcome_code': code, 'average_normalized': average(student['student_id'], assessments)}
                for code, assessments in outcomes.items()
            ]
        }
        for student in students if student['student_id'] in grades
    ]
