from ..utils.class_grades import lock_section, recalculate
from ..database import db_cursor
from ..utils.errors import ApiError
from psycopg2.errors import ForeignKeyViolation, UniqueViolation

# In these functions, section is (section_code, subject_code, academic_year, semester)

def get_assessments(section):
    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            """
                SELECT code, description
                FROM learning_outcome
                WHERE section_code = %s
                  AND subject_code = %s
                  AND academic_year = %s
                  AND semester = %s
                ORDER BY code
            """,
            section
        )
        learning_outcomes = cursor.fetchall()

        cursor.execute(
            """
                SELECT
                    a.*,
                    ARRAY_AGG(DISTINCT alo.learning_outcome_code)
                        FILTER (WHERE alo.learning_outcome_code IS NOT NULL) as linked_outcomes
                FROM assessment a
                LEFT JOIN assessment_learning_outcome alo
                    ON a.title = alo.title
                    AND a.section_code = alo.section_code
                    AND a.academic_year = alo.academic_year
                    AND a.semester = alo.semester
                    AND a.subject_code = alo.subject_code
                WHERE a.section_code = %s
                  AND a.subject_code = %s
                  AND a.academic_year = %s
                  AND a.semester = %s
                GROUP BY a.title, a.section_code, a.academic_year, a.semester, a.subject_code
                ORDER BY a.date_taken DESC
            """,
            section
        )
        assessments = cursor.fetchall()

    return {
        'assessments': assessments,
        'learning_outcomes': learning_outcomes
    }

def delete_assessment_db(section, title):
    with db_cursor() as cursor:
        lock_section(cursor, section, exclusive=True)
        cursor.execute(
            """
                DELETE FROM assessment
                WHERE title = %s
                AND section_code = %s
                AND subject_code = %s
                AND academic_year = %s
                AND semester = %s
            """,
            (title, *section)
        )
        if cursor.rowcount == 0:
            raise ApiError('Assessment not found', 404)
        recalculate(cursor, section)

def _link_learning_outcomes(cursor, section, title, learning_outcome_codes):
    try:
        cursor.executemany(
            """
                INSERT INTO assessment_learning_outcome
                (title, section_code, subject_code, academic_year, semester, learning_outcome_code)
                VALUES (%s, %s, %s, %s, %s, %s)
            """,
            [(title, *section, code) for code in set(learning_outcome_codes)]
        )
    except ForeignKeyViolation:
        raise ApiError('Choose a learning outcome from the list.')

def _check_lower_max_score(cursor, section, title, max_score):
    """Lowering the highest score must not leave saved scores above it."""
    cursor.execute(
        """
            SELECT max_score FROM assessment
            WHERE title = %s AND section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s
        """,
        (title, *section)
    )
    current = cursor.fetchone()
    if current is None:
        raise ApiError('Assessment not found', 404)
    if max_score >= current[0]:
        return

    cursor.execute(
        """
            SELECT count(*), max(score) FROM takes
            WHERE title = %s AND section_code = %s AND subject_code = %s AND academic_year = %s AND semester = %s
            AND score > %s
        """,
        (title, *section, max_score)
    )
    count, highest = cursor.fetchone()
    if count:
        scores = '1 saved score is' if count == 1 else f'{count} saved scores are'
        raise ApiError(f"The highest score can't be {max_score}, because {scores} above it (up to {highest:g}). Change the scores first.", 409)

def add_assessment_db(section, title, date_held, description, max_score, benchmark,
                      type_val, weight, learning_outcome_codes):
    try:
        with db_cursor() as cursor:
            lock_section(cursor, section, exclusive=True)
            cursor.execute(
                """
                    INSERT INTO assessment
                    (title, description, max_score, type, weight, date_taken, benchmark,
                     section_code, subject_code, academic_year, semester)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (title, description, max_score, type_val, weight, date_held, benchmark, *section)
            )
            _link_learning_outcomes(cursor, section, title, learning_outcome_codes)
            recalculate(cursor, section)
    except UniqueViolation:
        raise ApiError('This assessment title already exists', 409)

def edit_assessment_db(section, old_title, title, date_held, description, max_score, benchmark,
                       type_val, weight, learning_outcome_codes):
    try:
        with db_cursor() as cursor:
            lock_section(cursor, section, exclusive=True)
            _check_lower_max_score(cursor, section, old_title, max_score)
            cursor.execute(
                """
                    UPDATE assessment
                    SET title = %s, description = %s, max_score = %s, type = %s,
                        weight = %s, date_taken = %s, benchmark = %s
                    WHERE title = %s
                    AND section_code = %s
                    AND subject_code = %s
                    AND academic_year = %s
                    AND semester = %s
                """,
                (title, description, max_score, type_val, weight, date_held, benchmark, old_title, *section)
            )
            cursor.execute(
                """
                    DELETE FROM assessment_learning_outcome
                    WHERE title = %s
                    AND section_code = %s
                    AND subject_code = %s
                    AND academic_year = %s
                    AND semester = %s
                """,
                (title, *section)
            )
            _link_learning_outcomes(cursor, section, title, learning_outcome_codes)
            recalculate(cursor, section)
    except UniqueViolation:
        raise ApiError('This assessment title already exists', 409)
